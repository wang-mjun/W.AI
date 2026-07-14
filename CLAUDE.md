# AI 图片生成器项目

## 项目简介
Flask 驱动的 AI 图片生成网站，支持文字生成图片和上传图片编辑两种模式。

## 技术栈
- 后端：Flask + requests
- 前端：原生 HTML/CSS/JS（单页面）
- API：Agnes AI (apihub.agnes-ai.com/v1/images/generations)
- 模型：agnes-image-2.1-flash

## 文件结构
```
image_gen_website/
├── app.py                  # Flask 后端主文件
├── requirements.txt        # Python 依赖
├── .env                    # API 密钥（已配置，勿提交）
├── .env.example            # 环境变量模板
└── templates/
    └── index.html          # 前端页面
```

## 当前功能状态
- [x] 文字生成图片（文生图）
- [x] 上传图片编辑（图生图）
- [x] Tab 切换两种模式
- [x] 拖拽上传 + 图片预览
- [x] 图片尺寸选择（1K/2K/3K/4K）
- [x] 宽高比选择（1:1, 16:9, 9:16 等）
- [x] 503 自动重试（最多3次，间隔3秒）
- [x] 生成结果展示 + 下载
- [x] 历史记录（localStorage，最近20条）
- [x] 移动端适配
- [x] 图片下载功能修复（Blob 方式）

## API 请求格式
- 端点：POST https://apihub.agnes-ai.com/v1/images/generations
- Header：Authorization: Bearer {AGNES_API_KEY}
- 请求体：
  - 顶层：model, prompt, size, ratio(可选)
  - extra_body：
    - 文生图：response_format: "b64_json"
    - 图生图：image: [Data URI Base64数组], response_format: "b64_json"
- 响应：data[0].url 或 data[0].b64_json

## 运行方式
```bash
cd image_gen_website
pip install -r requirements.txt
python app.py
# 访问 http://localhost:5000
```

## API 密钥
已配置在 .env 文件中（AGNES_API_KEY=sk-1GUJlNnUoXgWG76ThDOMXtGcLrzDVHhTj4nlF88ZmXDlx723）

## 已知问题/待优化
- （暂无）
