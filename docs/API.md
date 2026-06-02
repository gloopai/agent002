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

返回当前模式、CrewAI 是否可导入、LLM Key 是否配置、图片生成 Key 是否配置。接口只返回布尔值，不返回任何 Key 内容。

## 启动数据

```bash
curl -sS http://localhost:8090/api/bootstrap
```

返回导航、任务类型、任务状态、默认设置和运行时状态。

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

## 生成图片结果 Mock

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

返回新的任务版本、结果图数组、封面图和 `download_url`，并写入内存中的任务版本列表。

