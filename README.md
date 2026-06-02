# 映造 AI Workbench

开源的 AI 电商图片生成工作台原型，面向主图、详情图、参考图复刻等常见电商视觉生产场景。

项目当前提供 Vue 3 + Vite 前端、Python 标准库 mock API，以及可选的 CrewAI 编排入口。默认无需任何 API Key 即可运行完整 mock 流程；配置模型 Key 后可以逐步接入真实方案生成、图片生成和对象存储。

## 功能

- 主图任务：按商品管理主图生成任务，支持方案确认、版本记录和下载。
- 详情图任务：面向详情页长图，强调模块结构、卖点顺序和平台适配。
- 复刻任务：上传参考图，保留构图/光感/版式，替换为当前商品主体。
- 全部历史：汇总所有任务版本，支持下载、复制任务和再次编辑。
- 素材库：管理商品图、参考产品图、参考详情图和生成结果。
- 模板库：沉淀常用风格、构图、文案结构、默认参数和质检规则。
- 开源设置页：展示 mock/real 模式、模型 Key、图片模型和存储配置状态。
- Mock API：本地即可联调任务、历史、素材、模板、设置、方案生成和生成结果。
- CrewAI 入口：保留 mock、auto、real 三种模式，方便后续接真实 agent 编排。

## 技术栈

- Frontend: Vue 3, Vite
- Backend mock: Python standard library HTTP server
- Optional orchestration: CrewAI
- Optional providers: OpenAI, DashScope, Replicate, Fal, S3/OSS/MinIO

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

启动本地 API mock：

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

`.env` 中只有 `VITE_API_BASE_URL` 会进入浏览器。真实 API Key 必须只放后端环境变量，不要使用 `VITE_` 前缀。

## 运行模式

默认模式是 `mock`：

```env
CREWAI_MODE=mock
```

模式说明：

- `mock`：始终返回确定性 mock 数据，适合本地演示和 UI 联调。
- `auto`：CrewAI 和 LLM Key 可用时使用真实编排，否则回退 mock。
- `real`：强制真实 CrewAI；缺依赖或缺 Key 时返回稳定错误。

## 需要的 API Key

MVP 真实接入至少需要：

- 方案生成 Key：`OPENAI_API_KEY` 或 `DASHSCOPE_API_KEY`
- 图片生成 Key：`OPENAI_IMAGE_API_KEY`、`REPLICATE_API_TOKEN` 或 `FAL_KEY`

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
├── api_server.py            # 本地 mock API server
├── crewai_orchestrator.py   # mock 数据和 CrewAI 编排入口
├── docs/
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── BACKEND_MOCK_API.md
│   ├── DEPLOYMENT.md
│   └── ui-mockups/
├── .env.example
├── package.json
└── README.md
```

## 文档

- [API 文档](./docs/API.md)
- [后端 Mock API 说明](./docs/BACKEND_MOCK_API.md)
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
python3 -m py_compile api_server.py crewai_orchestrator.py
```

API 健康检查：

```bash
curl -sS http://localhost:8090/api/health
```

## 开源协议

本项目使用 [MIT License](./LICENSE)。

## 免责声明

当前项目是开源原型和开发基础，不包含生产级鉴权、计费、合规审核、版权审核和真实图片生成能力。接入第三方模型、图片生成服务或对象存储时，请自行遵守对应平台的 API 条款、电商平台规则和素材版权要求。
