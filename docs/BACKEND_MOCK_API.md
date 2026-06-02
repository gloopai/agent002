# 后端 Mock API 说明

当前 mock API 仍只依赖 Python 标准库，但数据不再只存在于进程内存中。

## 持久化

默认数据文件：

```text
backend_data/mock_store.json
```

首次调用 API 时，如果文件不存在，服务会用内置示例数据创建该 JSON 文件。后续任务、素材、模板、设置、历史版本都会从该文件读取。可通过环境变量覆盖路径：

```bash
MOCK_API_STORE_PATH=/tmp/yingzao-mock-store.json python3 api_server.py
```

## 任务更新

`PATCH /api/tasks/{id}` 支持局部更新，返回更新后的任务摘要。

```bash
curl -sS -X PATCH http://localhost:8090/api/tasks/task-hero-1001 \
  -H 'Content-Type: application/json' \
  -d '{"status": "generating", "title": "便携咖啡机活动主图"}'
```

可更新字段：

```text
title, product_name, product_info, status, platform, ratio, resolution,
model, language, image_count, asset_ids, template_id, design_prompt,
task_type, task_kind
```

`status` 必须是 `draft`、`planning`、`generating`、`completed`、`failed` 之一。`image_count` 范围是 1 到 24。

## 生成写入版本

`POST /api/design-plan` 会返回原有方案对象，同时把方案写入任务版本：

- 请求带 `task_id`：写入该任务的 `planning` 版本。
- 请求不带 `task_id`：先创建任务，再写入 `planning` 版本。
- 返回对象会附加 `task_id`、`version_id`、`version`。

`POST /api/generation-results` 会写入新的 `completed` 版本，包含 `results`、`cover_url` 和 `download_url`，并把任务状态更新为 `completed`。

两个生成接口如果只传 `task_id`，会从任务记录中补齐商品、平台、比例、模型等字段。
