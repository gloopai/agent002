# API 文档

本项目的 API 由 `api_server.py` 提供，默认运行在 `http://localhost:8090`。服务使用 Python 标准库实现，不依赖 FastAPI 或 Flask，方便开源项目在本地快速启动。

## 通用响应

大多数接口返回：

```json
{
  "ok": true,
  "data": {}
}
```

错误响应：

```json
{
  "ok": false,
  "error": {
    "code": "invalid_request",
    "message": "product_info is required"
  }
}
```

`POST /api/design-plan` 为兼容前端旧调用，当前直接返回设计方案对象。

## 健康检查

```bash
curl -sS http://localhost:8090/api/health
```

返回当前模式、LLM Key 是否配置、图片生成 Key 是否配置、Provider 列表和端点状态。接口只返回布尔值，不返回任何 Key 内容。

## 启动数据

```bash
curl -sS http://localhost:8090/api/bootstrap
```

返回导航、任务类型、任务状态、默认设置、运行时状态和最近 Agent task run 摘要。`settings`、`runtime` 和 `agent_task_runs` 都不会返回 API Key 明文。

## 任务

任务类型：

- `hero`：主图任务
- `detail`：详情图任务
- `replica`：复刻任务

任务状态：

- `draft`：草稿
- `planning`：方案中
- `generating`：生成中
- `completed`：已完成
- `failed`：失败

列出任务：

```bash
curl -sS 'http://localhost:8090/api/tasks?task_type=hero'
curl -sS 'http://localhost:8090/api/tasks?task_type=detail&status=planning'
```

查看任务：

```bash
curl -sS http://localhost:8090/api/tasks/task-hero-1001
```

查看版本：

```bash
curl -sS http://localhost:8090/api/tasks/task-hero-1001/versions
```

创建任务：

```bash
curl -sS http://localhost:8090/api/tasks \
  -H 'Content-Type: application/json' \
  -d '{
    "task_type": "detail",
    "product_name": "轻弹跑步鞋",
    "product_info": "回弹缓震，适合通勤慢跑",
    "platform": "京东",
    "ratio": "3:4",
    "image_count": 6
  }'
```

## 历史

```bash
curl -sS http://localhost:8090/api/history
curl -sS 'http://localhost:8090/api/history?task_type=replica'
```

返回所有任务版本，包含任务类型、商品名、封面图、版本号、状态和 `download_url`。

## 全局 Agent Task Runs

```bash
curl -sS http://localhost:8090/api/agent-task-runs
curl -sS 'http://localhost:8090/api/agent-task-runs?task_type=detail&status=planning&limit=10'
```

返回全局任务中心可用的最近 Agent 运行摘要，数据来自已持久化的 `briefs` 和任务 `versions`，不会触发图片生成或外部网络调用。`limit` 默认为 `25`，最大 `100`。

响应字段：

- `items`：按 `created_at` 倒序排列的 run 摘要
- `total`：本次返回的 run 数量
- `filters`：实际应用的 `task_type`、`status` 和 `limit`

每个 `items` 条目包含：

- `id`：全局 run ID
- `source`：`briefs` 或 `versions`
- `source_id`：原始 brief/version ID
- `run_type`：`generation_brief` 或 `generation_version`
- `status`：`planning`、`completed`、`failed` 等任务状态
- `task_id`、`task_type`、`task_kind`、`task_title`
- `product_name`、`platform`
- `brief_id`、`version_id`、`version`
- `summary`
- `agents`：本次运行涉及的 Agent/步骤名称
- `agent_count`：brief scenes 数或版本步骤数

`GET /api/bootstrap` 同时返回 `data.agent_task_runs`，默认包含最近 8 条 run 摘要，便于全局任务中心首屏加载。

## 素材

列出素材：

```bash
curl -sS http://localhost:8090/api/assets
curl -sS 'http://localhost:8090/api/assets?type=product'
```

新增素材：

```bash
curl -sS http://localhost:8090/api/assets \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "新品白底图",
    "type": "product",
    "url": "https://example.com/product.png",
    "tags": ["白底", "主商品"]
  }'
```

素材类型建议：

- `product`：商品图
- `reference`：参考图
- `detail_reference`：参考详情图
- `result`：生成结果

## 模板

```bash
curl -sS http://localhost:8090/api/templates
curl -sS 'http://localhost:8090/api/templates?task_type=hero'
```

模板用于沉淀风格、构图、文案层级、默认参数和质检规则。

## 设置

读取设置：

```bash
curl -sS http://localhost:8090/api/settings
```

更新设置：

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{"generation": {"image_count": 4, "watermark": false}}'
```

更新图片模型 provider：

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{
    "image_provider": {
      "provider": "bailian",
      "model": "qwen-image-2.0-pro",
      "quality": "medium"
    }
  }'
```

设置接口支持保存当前图片 Provider 的 API Key，但明文只写入后端本地配置，不会在读取设置时回显。后端优先读取 Provider 对应的环境变量，其次读取设置页保存的 Key。当前支持 `DASHSCOPE_API_KEY` 和 `GLOOPAPI_API_KEY`。

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{
    "image_provider": {
      "provider": "gloopapi",
      "api_key": "sk-..."
    }
  }'
```

清除当前 provider 的本地 Key：

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{"image_provider": {"provider": "gloopapi", "clear_api_key": true}}'
```

更新 LLM provider：

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{
    "llm_provider": {
      "provider": "gloopapi",
      "model": "qwen-plus",
      "endpoint": "https://gloopapi.com/v1/chat/completions"
    }
  }'
```

设置接口支持保存独立的 GloopAPI LLM API Key。该 Key 只用于 `llm_provider` 的 qwen-plus chat completions，不会复用图片生成的 `DASHSCOPE_API_KEY` 或 `GLOOPAPI_API_KEY`；读取 `/api/settings` 和 `/api/bootstrap` 时只返回 `key_configured` 和 `masked_key`。

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{
    "llm_provider": {
      "provider": "gloopapi",
      "api_key": "sk-..."
    }
  }'
```

清除当前 LLM provider 的本地 Key：

```bash
curl -sS -X PATCH http://localhost:8090/api/settings \
  -H 'Content-Type: application/json' \
  -d '{"llm_provider": {"provider": "gloopapi", "clear_api_key": true}}'
```

## 生成设计方案

```bash
curl -sS http://localhost:8090/api/design-plan \
  -H 'Content-Type: application/json' \
  -d '{
    "task_type": "hero",
    "product_name": "便携咖啡机",
    "product_info": "一键萃取，适合办公室和露营",
    "design_prompt": "科技感、清爽、高端",
    "task_kind": "主图",
    "platform": "天猫",
    "ratio": "1:1",
    "resolution": "2K",
    "image_count": 8,
    "language": "中文",
    "model": "IMG-2"
  }'
```

成功返回字段：

- `title`
- `agents`
- `strategy`
- `prompt`
- `checklist`
- `layouts`
- `copy_blocks`
- `negative_prompt`
- `mode`
- `status`
- `raw_output`

## 生成 Agent Brief

`POST /api/generation-briefs` 会根据任务类型进入不同业务 Flow：`HeroImageFlow`、`DetailImageFlow` 或 `ReplicaImageFlow`。Flow 会先生成本地规则版 Agent Brief；如果已配置独立的 `llm_provider` Key，则调用 GloopAPI `qwen-plus` 增强商品洞察、视觉策略、分镜、提示词和质检规则。后续 `/api/generation-results` 可以传入 `brief_id` 消费该 brief，避免重新临时拼一个通用 prompt。

```bash
curl -sS http://localhost:8090/api/generation-briefs \
  -H 'Content-Type: application/json' \
  -d '{
    "task_type": "detail",
    "product_name": "早教机",
    "product_info": "护眼屏幕、双语启蒙、故事机、可充电",
    "platform": "淘宝",
    "ratio": "750:3200",
    "image_count": 5
  }'
```

返回字段包括：

- `id`：brief ID
- `task_id`：关联任务 ID
- `product_insight`：商品理解和卖点
- `platform_rules`：平台规则和禁用项
- `creative_strategy`：视觉策略、构图和文案层级
- `storyboard`：详情图任务的 `750 × 3200` 或 `750 × 5000` 长图分镜
- `replica_strategy`：复刻任务的低相似风险策略
- `scenes`：按图或详情模块拆分的独立生成 prompt
- `quality_rules`：后续 QA 使用的检查规则

查询 brief：

```bash
curl -sS http://localhost:8090/api/generation-briefs/brief-abc123
```

## 生成图片结果

```bash
curl -sS http://localhost:8090/api/generation-results \
  -H 'Content-Type: application/json' \
  -d '{
    "task_id": "task-hero-1001",
    "task_type": "hero",
    "product_name": "便携咖啡机",
    "product_info": "一键萃取，适合办公室和露营",
    "platform": "天猫",
    "ratio": "1:1",
    "image_count": 4
  }'
```

也可以先创建 brief，再用 `brief_id` 出图：

```bash
curl -sS http://localhost:8090/api/generation-results \
  -H 'Content-Type: application/json' \
  -d '{
    "brief_id": "brief-abc123"
  }'
```

没有 `brief_id` 时，接口会内部创建一个 brief 以兼容旧调用。生成时固定按 `brief.scenes` 逐个调用 GloopAPI，每个 scene 使用独立 prompt。

返回新的任务版本、结果图数组、封面图和 `download_url`，并写入任务版本列表。版本字段新增：

- `brief_id`
- `brief`
- `quality_report`
- `long_image`：详情图任务返回，当前为零依赖 SVG data URL manifest
- `long_image_url`：详情图长图 URL，兼容前端直接展示

每个 `results` item 包含：

- `scene_id`
- `section_id`
- `output_type`
- `prompt`
- `negative_prompt`
- `qa_status`

生成接口按当前 `image_provider.provider` 调用对应 Qwen-Image Provider：默认阿里云百炼官方同步接口，也支持 GloopAPI Images API。缺少当前 Provider 对应 Key、鉴权失败、路径错误、模型名错误或上游报错时，接口会返回错误，不再生成本地兜底图片。
