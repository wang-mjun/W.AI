import os
import requests
import base64
import time
from flask import Flask, render_template, request, jsonify, send_file
from io import BytesIO

app = Flask(__name__)

API_URL = "https://apihub.agnes-ai.com/v1/images/generations"
API_KEY = os.environ.get("AGNES_API_KEY", "")
REQUEST_TIMEOUT = 120
MAX_RETRIES = 3
RETRY_DELAY = 3
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    if not API_KEY:
        return jsonify({"error": "未配置 API 密钥，请在环境变量 AGNES_API_KEY 中设置"}), 500

    # 支持 multipart/form-data（带图片上传）和 application/json（纯文生图）
    if request.content_type and "multipart" in request.content_type:
        prompt = request.form.get("prompt", "").strip()
        size = request.form.get("size", "2K")
        ratio = request.form.get("ratio", "")
        orig_width = request.form.get("orig_width", "")
        orig_height = request.form.get("orig_height", "")
        image_file = request.files.get("image")
    else:
        data = request.get_json() or {}
        prompt = data.get("prompt", "").strip()
        size = data.get("size", "2K")
        ratio = data.get("ratio", "")
        orig_width = data.get("orig_width", "")
        orig_height = data.get("orig_height", "")
        image_file = None

    if not prompt:
        return jsonify({"error": "请输入图片描述"}), 400

    # 构建请求体
    request_body = {
        "model": "agnes-image-2.1-flash",
        "prompt": prompt,
        "size": size,
    }

    # 如果指定了宽高比
    if ratio:
        request_body["ratio"] = ratio

    # 处理上传的图片 -> 转为 Data URI Base64
    image_list = None
    orig_size = None  # "WxH" 格式
    if image_file and image_file.filename:
        try:
            image_bytes = image_file.read()
            ext = image_file.filename.rsplit(".", 1)[-1].lower()
            b64_str = base64.b64encode(image_bytes).decode("utf-8")
            image_list = [f"data:image/{ext};base64,{b64_str}"]
            # 如果有前端传来的尺寸，使用它（图生图用精确像素尺寸）
            if orig_width and orig_height:
                orig_size = f"{int(orig_width)}x{int(orig_height)}"
            # 否则尝试从 PIL 读取
            if not orig_size:
                from PIL import Image
                from io import BytesIO as BIO
                try:
                    img = Image.open(BIO(image_bytes))
                    orig_size = f"{img.width}x{img.height}"
                except Exception:
                    pass
        except Exception as e:
            return jsonify({"error": f"图片处理失败: {str(e)}"}), 400

    # 构建请求体
    request_body = {
        "model": "agnes-image-2.1-flash",
        "prompt": prompt,
        "size": size,
    }

    # 如果指定了宽高比
    if ratio:
        request_body["ratio"] = ratio

    # 图生图：用原图精确尺寸覆盖用户选择的 size
    if image_list and orig_size:
        request_body["size"] = orig_size

    # 构建 extra_body
    extra_body = {}
    if image_list:
        # 图生图：图片放在 extra_body.image 中，返回 base64
        extra_body["image"] = image_list
        extra_body["response_format"] = "b64_json"
    else:
        # 文生图：使用 extra_body.response_format 获取 base64
        extra_body["response_format"] = "b64_json"

    request_body["extra_body"] = extra_body

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        resp = None
        last_error = None

        for attempt in range(MAX_RETRIES):
            try:
                resp = requests.post(
                    API_URL, json=request_body, headers=headers,
                    timeout=REQUEST_TIMEOUT,
                )

                # 503 队列满，触发重试
                if resp.status_code == 503:
                    body = resp.json()
                    err_msg = body.get("error", {}).get("message", "") if isinstance(body, dict) else ""
                    if "queue" in err_msg.lower() or "retry" in err_msg.lower():
                        if attempt < MAX_RETRIES - 1:
                            time.sleep(RETRY_DELAY)
                            continue
                        return jsonify({
                            "error": f"服务繁忙，请稍后重试。原始信息: {err_msg}"
                        }), 503

                if resp.status_code != 200:
                    return jsonify({
                        "error": f"API 请求失败 (HTTP {resp.status_code}): {resp.text[:500]}"
                    }), resp.status_code

                break  # 成功，跳出循环

            except requests.exceptions.Timeout:
                last_error = "请求超时"
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY)
                continue
            except requests.exceptions.RequestException as e:
                last_error = str(e)
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY)
                continue

        if resp is None:
            return jsonify({"error": f"多次重试后仍失败: {last_error}"}), 502

        result = resp.json()

        # 从 data[0].url 获取图片链接
        if result.get("data"):
            img_url = result["data"][0].get("url")
            if img_url:
                return jsonify({"url": img_url})

        # 从 data[0].b64_json 获取 base64 图片
        b64 = result.get("data", [{}])[0].get("b64_json")
        if b64:
            img_data = base64.b64decode(b64)
            return jsonify({
                "image_bytes": base64.b64encode(img_data).decode("utf-8"),
                "format": "png",
            })

        # 尝试直接返回图片二进制流
        if resp.content:
            return jsonify({
                "image_bytes": base64.b64encode(resp.content).decode("utf-8"),
                "format": detect_format(resp),
            })

        return jsonify({"error": "API 返回了空响应，无法获取图片"}), 502

    except requests.exceptions.Timeout:
        return jsonify({"error": "请求超时，请稍后重试"}), 504
    except requests.exceptions.RequestException as e:
        return jsonify({"error": f"网络请求失败: {str(e)}"}), 502
    except Exception as e:
        return jsonify({"error": f"服务器错误: {str(e)}"}), 500


@app.route("/download")
def download():
    img_data = request.args.get("data")
    fmt = request.args.get("format", "png")

    if not img_data:
        return jsonify({"error": "缺少图片数据"}), 400

    try:
        raw = base64.b64decode(img_data)
        return send_file(
            BytesIO(raw),
            mimetype=f"image/{fmt}",
            as_attachment=True,
            download_name=f"ai_image.{fmt}",
        )
    except Exception as e:
        return jsonify({"error": f"下载失败: {str(e)}"}), 500


def detect_format(resp):
    """根据 Content-Type 或魔数检测图片格式"""
    ct = resp.headers.get("Content-Type", "").lower()
    if "png" in ct:
        return "png"
    if "jpeg" in ct or "jpg" in ct:
        return "jpg"
    if "webp" in ct:
        return "webp"
    sig = resp.content[:4]
    if sig[:2] == b"\xff\xd8":
        return "jpg"
    if sig[:4] == b"\x89PNG":
        return "png"
    return "png"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
