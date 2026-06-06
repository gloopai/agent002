# 部署说明

当前项目默认接入 GloopAPI qwen-plus 方案增强，图片生成支持阿里云百炼 Qwen-Image 官方接口和 GloopAPI Images API 两套 Provider，前端和后端可本地开发，也可部署到生产环境。

## 本地开发

```bash
npm install
cp .env.example .env
npm run dev
```

启动 API：

```bash
python3 api_server.py
```

推荐 `.env`：

```env
VITE_API_BASE_URL=http://localhost:8090
API_PORT=8090
LLM_PROVIDER=gloopapi
LLM_MODEL=qwen-plus
LLM_ENDPOINT=https://gloopapi.com/v1/chat/completions
GLOOPAPI_LLM_API_KEY=sk-...
IMAGE_PROVIDER=bailian
IMAGE_MODEL=qwen-image-2.0-pro
DASHSCOPE_API_KEY=sk-...
# 如果切换到 GloopAPI 图片 Provider：
# IMAGE_PROVIDER=gloopapi
# GLOOPAPI_API_KEY=sk-...
```

## 前端静态部署

构建：

```bash
npm run build
```

产物在 `dist/`，可部署到：

- Vercel
- Netlify
- Cloudflare Pages
- Nginx 静态站点
- 对象存储静态网站

如果前端需要访问后端 API，请在部署环境配置：

```env
VITE_API_BASE_URL=https://your-api.example.com
```

## 后端部署

当前 `api_server.py` 是轻量开发服务，适合 demo 和本地联调。生产环境建议迁移到 FastAPI，并加上：

- 认证和用户隔离
- 数据库持久化
- 文件上传限制
- 对象存储
- 任务队列
- 日志和监控

本地运行：

```bash
API_HOST=0.0.0.0 API_PORT=8090 python3 api_server.py
```

## LLM 方案增强模型

```env
DESIGN_PLAN_MODE=real
LLM_PROVIDER=gloopapi
LLM_MODEL=qwen-plus
LLM_ENDPOINT=https://gloopapi.com/v1/chat/completions
GLOOPAPI_LLM_API_KEY=sk-...
```

`GLOOPAPI_LLM_API_KEY` 只用于 LLM 方案增强，不复用图片生成的 `DASHSCOPE_API_KEY` 或 `GLOOPAPI_API_KEY`。

## 图片生成模型

```env
IMAGE_PROVIDER=bailian
IMAGE_MODEL=qwen-image-2.0-pro
IMAGE_QUALITY=medium
DASHSCOPE_API_KEY=sk-...
```

如果使用 GloopAPI 图片生成：

```env
IMAGE_PROVIDER=gloopapi
IMAGE_MODEL=qwen-image-2.0-pro
IMAGE_QUALITY=medium
GLOOPAPI_API_KEY=sk-...
```

`DASHSCOPE_API_KEY` 和 `GLOOPAPI_API_KEY` 只用于图片生成，不复用 LLM 的 `GLOOPAPI_LLM_API_KEY`。

图片生成默认走阿里云百炼 Qwen-Image 官方同步接口：`POST https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation`；也可以切换到 GloopAPI OpenAI-compatible Images API：`POST https://gloopapi.com/v1/images/generations`。完整说明见 [图片模型 Provider 说明](./MODEL_PROVIDERS.md)。

## 对象存储

生产环境不要把上传图和生成图保存在本地临时目录。建议使用：

- S3
- 阿里云 OSS
- 火山 TOS
- MinIO

`.env.example` 已预留 S3 风格字段。

## 生产化 Checklist

- [ ] 用户登录和权限
- [ ] 任务数据持久化
- [ ] 上传图大小、类型和安全校验
- [ ] 图片生成任务队列
- [ ] 结果图对象存储
- [ ] 下载包签名链接
- [ ] 模型 Key 后端加密存储
- [ ] 计费、额度和并发限制
- [ ] 审计日志
- [ ] 平台规则和版权风险提示
