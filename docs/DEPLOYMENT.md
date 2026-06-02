# 部署说明

当前项目支持本地 mock 运行，也可以逐步接入真实模型和存储。

## 本地开发

```bash
npm install
cp .env.example .env
npm run dev
```

可选启动 mock API：

```bash
python3 api_server.py
```

推荐 `.env`：

```env
VITE_API_BASE_URL=http://localhost:8090
CREWAI_MODE=mock
API_PORT=8090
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

## 真实 CrewAI 模式

```env
CREWAI_MODE=real
OPENAI_API_KEY=sk-...
```

或：

```env
CREWAI_MODE=real
DASHSCOPE_API_KEY=...
```

图片生成需要额外配置一个 provider：

```env
OPENAI_IMAGE_API_KEY=
REPLICATE_API_TOKEN=
FAL_KEY=
```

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

