# 映造 AI Workbench

开源的 AI 电商图片生成工作台原型，面向主图、详情图、参考图复刻等常见电商视觉生产场景。

项目当前提供 Vue 3 + Vite 前端、Python 标准库 API，以及主图、详情图、复刻三条业务 Flow。方案增强链路接入 GloopAPI qwen-plus，图片生成链路支持阿里云百炼 Qwen-Image 官方同步接口和 GloopAPI Images API。

## 功能

- 主图任务：按商品管理主图生成任务，支持方案确认、版本记录和下载。
- 详情图任务：面向详情页长图，强调模块结构、卖点顺序和平台适配。
- 复刻任务：上传参考图，保留构图/光感/版式，替换为当前商品主体。
- 全部历史：汇总所有任务版本，支持下载、复制任务和再次编辑。
- 素材库：管理商品图、参考产品图、参考详情图和生成结果。
- 模板库：沉淀常用风格、构图、文案结构、默认参数和质检规则。
- 开源设置页：展示生产模型 Key、图片模型和存储配置状态。
- 本地 API：可联调任务、历史、素材、模板、设置、方案生成和生产图片生成。
- 三 Flow 编排：主图、详情图、复刻分别走独立业务 Flow，图片生成直接走生产模型。

## 技术栈

- Frontend: Vue 3, Vite
- Backend: Python standard library HTTP server
- Orchestration: local business Flow + production model calls
- Optional providers: S3/OSS/MinIO for production storage

## 快速开始

安装前端依赖：

```bash
npm install
```

启动前端：

```bash
npm run dev
```

默认访问：

```text
http://localhost:8080
```

如果 8080 已占用，可以临时换端口：

```bash
npm run dev -- --port 8081
```

启动本地 API：

```bash
python3 api_server.py
```

默认 API 地址：

```text
http://localhost:8090
```

复制环境变量模板：

```bash
cp .env.example .env
```

`.env` 中只有 `VITE_API_BASE_URL` 会进入浏览器。真实 API Key 不要使用 `VITE_` 前缀；可以放后端环境变量，也可以在本地设置页保存到后端配置。

## LLM 方案增强

方案生成可配置 GloopAPI OpenAI-compatible Chat Completions API：

```env
LLM_PROVIDER=gloopapi
LLM_MODEL=qwen-plus
LLM_ENDPOINT=https://gloopapi.com/v1/chat/completions
GLOOPAPI_LLM_API_KEY=sk-...
```

`GLOOPAPI_LLM_API_KEY` 只用于 LLM 方案增强，不会复用图片生成的 `DASHSCOPE_API_KEY`。

## 图片生成

图片生成默认走阿里云百炼 Qwen-Image 官方同步接口，也可以在设置页切换到 GloopAPI：

```env
IMAGE_PROVIDER=bailian
IMAGE_MODEL=qwen-image-2.0-pro
DASHSCOPE_API_KEY=sk-...

# 可选：切换到 GloopAPI Images API
# IMAGE_PROVIDER=gloopapi
# GLOOPAPI_API_KEY=sk-...
```

`DASHSCOPE_API_KEY` 和 `GLOOPAPI_API_KEY` 都只用于图片生成，不会复用 LLM 的 `GLOOPAPI_LLM_API_KEY`。

没有当前 Provider 对应的 Key 或上游返回错误时，生成接口会直接失败，不再回退本地图片。

## 需要的 API Key

MVP 真实接入至少需要：

- 方案增强 Key：`LLM_PROVIDER=gloopapi` + `LLM_MODEL=qwen-plus` + `GLOOPAPI_LLM_API_KEY`
- Qwen-Image 接入：默认 `IMAGE_PROVIDER=bailian` + `IMAGE_MODEL=qwen-image-2.0-pro` + `DASHSCOPE_API_KEY`；也支持 `IMAGE_PROVIDER=gloopapi` + `GLOOPAPI_API_KEY`

生产化建议再接：

- 对象存储：S3、阿里云 OSS、MinIO 等
- 登录鉴权：Auth Secret / OAuth provider
- 支付订阅：Stripe、微信支付、支付宝等

完整环境变量见 [.env.example](./.env.example)。

## 项目结构

```text
.
├── src/
│   ├── App.vue              # 工作台主界面
│   ├── main.js              # Vue 入口
│   └── styles.css           # 全局样式
├── api_server.py            # 本地 API server
├── flow_orchestrator.py     # 任务服务、模型调用和持久化编排
├── flows/                   # 主图 / 详情图 / 复刻业务 Flow
├── docs/
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── DEPLOYMENT.md
│   └── ui-concepts/
├── .env.example
├── package.json
└── README.md
```

## 文档

- [API 文档](./docs/API.md)
- [图片模型 Provider 说明](./docs/MODEL_PROVIDERS.md)
- [架构说明](./docs/ARCHITECTURE.md)
- [部署说明](./docs/DEPLOYMENT.md)
- [路线图](./docs/ROADMAP.md)
- [贡献指南](./CONTRIBUTING.md)
- [安全说明](./SECURITY.md)

## 本地验证

前端构建：

```bash
npm run build
```

后端语法检查：

```bash
python3 -m py_compile api_server.py flow_orchestrator.py
```

API 健康检查：

```bash
curl -sS http://localhost:8090/api/health
```

## 开源协议

本项目使用 [MIT License](./LICENSE)。

## 免责声明

当前项目是开源原型和开发基础，不包含生产级鉴权、计费、合规审核和版权审核。接入第三方模型、图片生成服务或对象存储时，请自行遵守对应平台的 API 条款、电商平台规则和素材版权要求。
