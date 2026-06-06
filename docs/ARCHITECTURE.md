# 架构说明

映造 AI Workbench 当前是一个开源原型，目标是把电商图片生成流程拆成清晰、可扩展的产品模块。

## 模块

```text
Vue Workbench
  ├─ 主图任务
  ├─ 详情图任务
  ├─ 复刻任务
  ├─ 全部历史
  ├─ 素材库
  ├─ 模板库
  └─ 设置

Python API
  ├─ 任务数据
  ├─ 历史版本
  ├─ 素材与模板
  ├─ 设计方案
  ├─ 生成结果
  └─ 运行状态

Flow Orchestrator
  ├─ HeroImageFlow
  ├─ DetailImageFlow
  ├─ ReplicaImageFlow
  ├─ LLM brief enhancer
  └─ Image provider adapters
```

## 前端

前端在 `src/App.vue` 中实现完整工作台：

- 一级导航按产品功能拆分。
- 主图、详情图、复刻任务使用统一任务模型，但展示不同配置项。
- 所有选择器使用自定义选择器，不使用浏览器原生下拉框。
- 生成流程为 `draft -> planning -> generating -> completed/failed`。
- 历史页按版本汇总，面向下载和复用。

当前为了保持原型轻量，没有引入 Pinia、Vue Router 或组件库。后续如果拆分组件，建议按以下结构演进：

```text
src/
├── components/
│   ├── AppSidebar.vue
│   ├── FakeSelect.vue
│   ├── TaskTable.vue
│   ├── TaskEditor.vue
│   └── ResultPanel.vue
├── stores/
│   └── workspace.ts
├── api/
│   └── client.ts
└── views/
```

## 后端

后端当前使用 API 编排文件和业务 Flow 模块：

- `api_server.py`：HTTP 路由、CORS、JSON 读写和错误处理。
- `flow_orchestrator.py`：本地种子数据、任务服务函数、持久化、LLM 增强和图片 Provider 适配。
- `flows/`：主图、详情图、复刻三条业务 Flow，负责结构化 Agent Brief。

这样做的原因是降低开源项目启动门槛：不安装额外 Python 框架也能跑本地 API；真实出图默认通过阿里云百炼 qwen-image 官方接口接入，也可以在设置页切换到 GloopAPI Images API。

后续生产化可替换为：

- FastAPI / Django / Flask
- PostgreSQL / SQLite
- Redis queue / Celery / Dramatiq
- S3 / OSS / MinIO 对象存储

## 数据模型

核心模型：

- Task：一次主图、详情图或复刻任务。
- Asset：商品图、参考图、详情图参考、生成结果。
- Template：可复用的风格、构图、文案和默认参数。
- Version：每次生成或修改后的版本记录。
- DesignPlan：生成前可确认的方案。
- GenerationResult：生成后的图片结果。

## Flow 与 Agent 设计

当前主路径按业务拆成三条 Flow：

- `HeroImageFlow`：主图候选图，重点是主体清晰、构图稳定、缩略图可读。
- `DetailImageFlow`：详情图 Storyboard，重点是模块结构、长图尺寸和分段生成。
- `ReplicaImageFlow`：复刻图，重点是参考图学习、风险元素规避和低相似改写。

Flow 负责确定性结构和状态边界，Agent 负责智能判断和文本生成。

建议 agent 分工：

- 商品洞察 Agent：提炼商品卖点、人群、规格和竞品差异。
- 平台规则 Agent：检查天猫、淘宝、京东、小红书图片规则。
- 视觉策略 Agent：输出构图、风格、文案层级和模块结构。
- 提示词生成 Agent：把策略转成图片模型 prompt。
- 质检 Agent：检查清晰度、遮挡、禁用词、相似度风险和交付清单。

## 安全原则

- 前端只读取 `VITE_` 环境变量。
- 真实模型 Key 只给后端读取。
- API 健康检查只暴露布尔状态，不返回 Key 内容。
- 图片上传和下载在生产环境必须接鉴权和对象存储签名。
