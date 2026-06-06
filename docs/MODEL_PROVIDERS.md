# 图片模型 Provider 说明

当前项目的方案增强和图片生成分别使用独立 Provider：

- `llm_provider`：GloopAPI qwen-plus，OpenAI-compatible Chat Completions API。
- `image_provider`：默认阿里云百炼 Qwen-Image 官方同步接口，也支持 GloopAPI OpenAI-compatible Images API；录屏或无 key 走查时可切换到 `demo` Provider。
- API Key 只保存在后端侧：优先读取后端环境变量，其次读取设置页保存的本地 Key；接口只回显掩码，不返回明文。不要把真实 Key 写入前端 `.env`，也不要使用 `VITE_` 前缀。
- LLM Key 和图片 Key 独立配置：`GLOOPAPI_LLM_API_KEY` 不复用 `DASHSCOPE_API_KEY` 或 `GLOOPAPI_API_KEY`。

## 推荐选择

| 场景 | 推荐 provider | 推荐模型 | 说明 |
| --- | --- | --- | --- |
| 方案生成、卖点提炼、中文视觉策略 | GloopAPI | `qwen-plus` | 通过 OpenAI-compatible Chat Completions API 调用。 |
| 中文电商图、Qwen-Image 路线 | 阿里云百炼 | `qwen-image-2.0-pro` | 通过百炼官方同步接口调用 Qwen-Image。 |
| 备用图片生成链路 | GloopAPI | `qwen-image-2.0-pro` | 通过 OpenAI-compatible Images API 调用 Qwen-Image。 |
| 录屏演示、功能走查 | 演示图片 Provider | `demo-gallery` | 本地生成稳定假图，不访问外部模型，不需要 API Key。 |

## 环境变量

```env
LLM_PROVIDER=gloopapi
LLM_MODEL=qwen-plus
LLM_ENDPOINT=https://gloopapi.com/v1/chat/completions
GLOOPAPI_LLM_API_KEY=

IMAGE_PROVIDER=bailian
# 录屏演示可改为 demo
# IMAGE_PROVIDER=demo
IMAGE_MODEL=qwen-image-2.0-pro
IMAGE_QUALITY=medium

DASHSCOPE_API_KEY=
GLOOPAPI_API_KEY=
```

## 当前后端支持状态

- GloopAPI LLM：已按 OpenAI-compatible `POST /v1/chat/completions` 接入，默认模型 `qwen-plus`。
- 阿里云百炼图片生成：已按官方同步接口 `POST /api/v1/services/aigc/multimodal-generation/generation` 接入，默认模型 `qwen-image-2.0-pro`，可选 `qwen-image-2.0`、`qwen-image-max`、`qwen-image-plus`、`qwen-image`。
- GloopAPI 图片生成：已按 OpenAI-compatible `POST /v1/images/generations` 接入，默认模型 `qwen-image-2.0-pro`，可选 `qwen-image`。
- 演示图片 Provider：`provider=demo`、`model=demo-gallery`，返回 `public/demo-results/` 下的预置 PNG 图片，适合录屏和验收操作链路。

## 接入原则

- API Key 优先读后端环境变量，其次读设置页保存的后端本地配置。
- LLM 使用 `GLOOPAPI_LLM_API_KEY` 或 `llm_provider.api_key`；图片生成按当前 Provider 使用 `DASHSCOPE_API_KEY`、`GLOOPAPI_API_KEY` 或 `image_provider.api_key`。
- 本地设置页保存的 Key 会写入后端本地配置，适合个人本地部署；生产环境建议改接加密存储或密钥管理服务。
- 没有 Key、401、404 或上游报错时，生成接口会直接返回错误。
- 百炼返回按官方格式解析，优先读取 `output.results[].url`，兼容读取 `output.choices[].message.content[].image`。
- GloopAPI 返回按 OpenAI images 格式解析，优先读取 `data[].url`，其次读取 `data[].b64_json`。
