# 图片生成质量优化产品技术方案

## 目标

当前产品已经具备主图生成、详情图生成、复刻任务、历史和设置等基础框架，但图片结果质量不稳定，详情图尤其容易生成成一张短图或方图。该方案目标是把出图链路从“表单直接拼 prompt 调模型”升级为“多 Agent 规划 + 分任务生成 + 质检返修 + 可追踪交付”的成熟产品链路。

本方案先用于产品和技术对齐，不直接进入实现。

## 当前问题诊断

### 1. 详情图尺寸链路不成立

前端详情图支持 `750:3200`、`750:5000`、`3:4`。但后端当前 OpenAI-compatible 图片尺寸映射只支持：

- `3:4` / `4:5` -> `1024x1536`
- `16:9` -> `1536x1024`
- 其他比例 -> `1024x1024`

所以用户选择 `750:3200` 时，后端实际会请求方图，详情图自然只会是短图。

### 2. 三类任务共用同一套 prompt

主图、详情图、复刻任务的业务目标完全不同：

- 主图：搜索结果页识别、主体清晰、文案克制、转化强。
- 详情图：长图模块结构、卖点展开、参数说明、场景叙事。
- 复刻任务：学习构图和光影，但降低相似度和侵权风险。

当前后端 `_image_prompt()` 只是拼接商品名、商品信息、平台、比例和设计要求，无法表达这些差异。

### 3. 上传图没有进入真实生成链路

前端已经支持商品图和参考图多图预览、删除，但当前生成 payload 并没有把图片文件、素材 ID 或可访问 URL 传给后端生成链路。结果是模型并不知道用户上传的商品图长什么样。

### 4. 详情图不应完全交给图片模型

详情页里的参数表、规格、服务保障、对比信息需要文字准确。图片模型很容易生成错字、乱码或错误参数。因此详情图应拆成：

- 视觉模块：交给图片模型生成。
- 文字/参数/表格模块：用程序化排版渲染。
- 最终长图：由后端拼接。

### 5. Agent 没有充分参与出图前后链路

当前 Agent/Flow 更接近“生成一个粗设计方案”，还没有深度参与：

- 商品理解
- 平台规则
- 长图分镜
- prompt 多版本生成
- 参考图复刻风险判断
- 生成后质检
- 失败返修

这导致图片模型拿到的输入过弱，结果依赖模型随机发挥。

## 推荐产品链路

升级后的链路：

```text
用户创建任务
→ 上传商品图 / 参考图
→ ProductInsightAgent 商品理解
→ PlatformRuleAgent 平台规则
→ CreativeStrategyAgent 创意策略
→ DetailStoryboardAgent / ReplicaRiskAgent 任务专项分析
→ PromptEngineerAgent 生成多版本出图 prompt
→ ImageGenerationAgent 调 GloopAPI qwen-image
→ ImageQAAgent 质检
→ RevisionAgent 自动返修
→ 保存版本 / 历史 / 下载包
```

核心原则：

- 先让 Agent 把“要生成什么”说清楚，再调用图片模型。
- 每张图或每个详情模块都要有独立 prompt。
- 详情图按模块生成和拼接，不直接请求一张所谓长图。
- 文字准确性由程序化排版保障，不交给图片模型瞎画。
- 每次生成都保存 brief、prompt、模型响应、QA 结果，方便复盘。

## Agent 体系设计

### ProductInsightAgent

职责：

- 分析商品名称、商品信息、上传商品图。
- 提炼核心卖点、适用人群、规格参数、材质、使用场景。
- 输出结构化商品理解。

输出示例：

```json
{
  "product_name": "便携咖啡机",
  "category": "小家电",
  "selling_points": ["一键萃取", "便携", "适合办公室和露营"],
  "target_audience": "办公室白领、露营用户",
  "visual_subject": "小型便携咖啡机，金属质感，主体完整展示",
  "risk_notes": ["不要生成错误品牌 logo", "不要虚构不支持的功能"]
}
```

### PlatformRuleAgent

职责：

- 根据天猫、淘宝、京东、小红书等平台输出规则。
- 控制文字密度、促销表达、比例、主体安全区。
- 为 QA 提供规则清单。

输出示例：

```json
{
  "platform": "天猫",
  "hero_constraints": {
    "subject_ratio": "55%-75%",
    "copy_density": "low",
    "safe_area": "center 80%"
  },
  "detail_constraints": {
    "width": 750,
    "recommended_sections": ["首屏", "卖点", "场景", "参数", "保障"]
  },
  "forbidden": ["错误 logo", "过度夸张功效", "不可验证承诺"]
}
```

### CreativeStrategyAgent

职责：

- 决定视觉风格、主卖点、背景、光影和文案层级。
- 为主图、详情图、复刻图生成不同的策略。

输出示例：

```json
{
  "style": "白底高级",
  "visual_goal": "搜索结果页快速识别，突出便携和金属质感",
  "composition": "商品居中，45 度角，柔光，低噪声背景",
  "copy_hierarchy": [
    { "role": "headline", "text": "一键萃取", "max_chars": 8 },
    { "role": "badge", "text": "露营可用", "max_chars": 6 }
  ]
}
```

### DetailStoryboardAgent

职责：

- 只服务详情图。
- 把 `750:3200` 或 `750:5000` 长图拆成多个模块。
- 决定每个模块的高度、内容目标、文案和生成方式。

输出示例：

```json
{
  "canvas": { "width": 750, "target_height": 3200 },
  "sections": [
    {
      "id": "hero",
      "title": "首屏利益点",
      "height": 760,
      "render_mode": "image_generation",
      "goal": "第一屏说明购买理由",
      "copy_blocks": [
        { "role": "headline", "text": "一键萃取，随时喝现磨" }
      ]
    },
    {
      "id": "selling_point_1",
      "title": "核心卖点",
      "height": 640,
      "render_mode": "image_generation",
      "goal": "解释便携和使用场景"
    },
    {
      "id": "parameters",
      "title": "规格参数",
      "height": 520,
      "render_mode": "layout_render",
      "goal": "准确展示参数表"
    },
    {
      "id": "guarantee",
      "title": "服务保障",
      "height": 420,
      "render_mode": "layout_render",
      "goal": "降低购买顾虑"
    }
  ]
}
```

### ReplicaRiskAgent

职责：

- 只服务复刻任务。
- 分析参考图中可学习和必须规避的元素。
- 给出相似度风险策略。

输出示例：

```json
{
  "reference_analysis": {
    "composition": "主体偏右，左侧文案区，柔光背景",
    "lighting": "左上方主光，底部轻阴影",
    "layout_rhythm": "大标题 + 小标签 + 主体图"
  },
  "risk_elements": ["品牌 logo", "独特装饰图案", "人物肖像"],
  "rewrite_strategy": {
    "keep": ["主体占比", "光影方向", "留白节奏"],
    "change": ["配色", "文案", "背景道具", "装饰元素"],
    "similarity_target": "低相似安全版"
  }
}
```

### PromptEngineerAgent

职责：

- 把策略、分镜和规则转成 qwen-image 可执行 prompt。
- 每个结果图或详情模块生成独立 prompt。
- 生成 negative prompt。

输出示例：

```json
{
  "scenes": [
    {
      "id": "hero-v1",
      "output_type": "hero_image",
      "size": "1024x1024",
      "prompt": "专业电商主图，便携咖啡机居中展示...",
      "negative_prompt": "错误文字，错误 logo，商品遮挡，低清晰度"
    }
  ]
}
```

### ImageQAAgent

职责：

- 检查生成结果是否可交付。
- 检查主图主体、文字、平台规则、详情图模块完整性、复刻风险。
- 输出失败原因和返修建议。

输出示例：

```json
{
  "status": "failed",
  "score": 68,
  "issues": [
    { "type": "text", "message": "主标题疑似乱码" },
    { "type": "composition", "message": "商品主体被右侧文案遮挡" }
  ],
  "revision_prompt": "重新生成，减少文字，仅保留清晰商品主体和两个短标签"
}
```

### RevisionAgent

职责：

- 基于 QA 失败原因生成返修 prompt。
- 最多自动返修 1-2 次，避免无限消耗额度。
- 保存原始版本和返修版本。

## 核心数据模型

### GenerationBrief

Agent 输出的完整出图简报，是生成任务的核心中间产物。

```json
{
  "id": "brief-task-hero-1001-v1",
  "task_id": "task-hero-1001",
  "task_type": "hero",
  "product_insight": {},
  "platform_rules": {},
  "creative_strategy": {},
  "storyboard": null,
  "replica_strategy": null,
  "scenes": [],
  "quality_rules": [],
  "created_at": "2026-06-05T00:00:00Z"
}
```

### GenerationScene

一次图片模型调用的最小单元。

```json
{
  "id": "scene-detail-hero",
  "brief_id": "brief-task-detail-2001-v1",
  "section_id": "hero",
  "output_type": "detail_section",
  "render_mode": "image_generation",
  "width": 750,
  "height": 760,
  "model_size": "1024x1024",
  "prompt": "...",
  "negative_prompt": "...",
  "source_asset_ids": ["asset-product-1"],
  "status": "pending"
}
```

### RenderSection

详情图程序化渲染模块。

```json
{
  "id": "section-parameters",
  "render_mode": "layout_render",
  "width": 750,
  "height": 520,
  "title": "规格参数",
  "rows": [
    { "label": "容量", "value": "300ml" },
    { "label": "重量", "value": "约 680g" }
  ]
}
```

### QualityReport

```json
{
  "id": "qa-ver-task-hero-1001-v1",
  "version_id": "ver-task-hero-1001-v1",
  "status": "passed",
  "score": 86,
  "checks": [
    { "name": "主体完整", "status": "passed" },
    { "name": "文字可读", "status": "warning", "message": "小标签偏小" }
  ],
  "revision_count": 0
}
```

## API 设计

### `POST /api/assets/upload`

上传商品图、主图参考图、详情图参考图、复刻参考图。

返回：

```json
{
  "ok": true,
  "data": {
    "id": "asset-product-001",
    "kind": "product",
    "url": "/uploads/asset-product-001.png",
    "thumbnail": "/uploads/asset-product-001-thumb.png",
    "width": 1024,
    "height": 1024
  }
}
```

### `POST /api/generation-brief`

运行 Agent，生成完整出图简报。

输入：

```json
{
  "task_id": "task-detail-2001",
  "task_type": "detail",
  "product_name": "便携咖啡机",
  "product_info": "一键萃取，适合办公室和露营",
  "asset_ids": ["asset-product-001"],
  "reference_asset_ids": ["asset-detail-ref-001"],
  "platform": "天猫",
  "ratio": "750:3200",
  "style": "五段式详情"
}
```

返回 `GenerationBrief`。

### `POST /api/generation-results`

消费 `brief_id`，按 scenes 调用 GloopAPI，并保存结果。

输入：

```json
{
  "task_id": "task-detail-2001",
  "brief_id": "brief-task-detail-2001-v1"
}
```

详情图时返回：

```json
{
  "ok": true,
  "data": {
    "version_id": "ver-task-detail-2001-v1",
    "cover_url": "/results/detail-cover.png",
    "long_image_url": "/results/detail-long.png",
    "sections": [],
    "quality_report": {}
  }
}
```

### `POST /api/quality-check`

可选独立质检接口，用于后续手动重新质检或批量质检。

## 三类任务生成方案

### 主图生成

流程：

```text
商品图/商品信息
→ 商品理解
→ 平台规则
→ 创意策略
→ 生成 4-8 个 prompt variants
→ 调 qwen-image
→ QA
→ 保存候选图
```

质量要求：

- 每张图 prompt 不同，避免一批结果高度重复。
- 商品主体占比稳定。
- 主标题不超过 12 字。
- 避免模型生成复杂小字。
- 失败图标记为不可交付。

### 详情图生成

流程：

```text
商品图/商品信息/参考详情图
→ 商品理解
→ 平台规则
→ DetailStoryboardAgent 生成长图分镜
→ PromptEngineerAgent 为视觉模块生成 prompt
→ GloopAPI 生成视觉模块
→ 程序渲染参数/保障/对比模块
→ 后端拼接 750x3200 / 750x5000 长图
→ QA
→ 保存整图和分段图
```

质量要求：

- 不再直接生成一张所谓详情图。
- 长图必须按用户选择的目标比例交付。
- 至少包含首屏、卖点、场景、参数、保障。
- 参数和保障文字用程序渲染，避免乱码。
- 历史记录可下载整图和分段图。

### 复刻任务

流程：

```text
商品图/复刻参考图
→ 参考图结构分析
→ 风险元素识别
→ 低相似改写策略
→ 多 prompt 生成
→ QA + 相似度风险标注
→ 低风险结果默认交付
```

质量要求：

- 必须上传复刻参考图。
- 只能学习构图、光影、版式节奏。
- 必须规避 logo、人物肖像、独特装饰元素。
- 高风险结果不默认交付。

## 图片模型策略

当前继续使用：

- Base URL: `https://gloopapi.com/v1`
- Endpoint: `/images/generations`
- Model: `qwen-image-2.0-pro`

需要补充 LLM：

- 方案增强统一使用 GloopAPI qwen-plus，对应 `GLOOPAPI_LLM_API_KEY`。
- 图片生成统一使用 GloopAPI qwen-image，对应 `GLOOPAPI_API_KEY`。
- 两个 Key 分开配置，不互相复用。

当前如果 GloopAPI 只支持文生图，则先采用：

```text
上传图保存
→ Agent 根据用户描述和未来可扩展视觉分析生成 prompt
→ 文生图
```

后续如果 GloopAPI 支持 image-to-image、编辑、vision 输入，则升级为：

```text
上传图 URL
→ 视觉理解
→ 图生图 / 编辑
```

接口和数据模型需要预留 `source_asset_ids`、`reference_asset_ids`、`input_images` 字段。

## 详情长图拼接技术方案

### MVP 方案

使用后端程序化拼接：

1. 每个视觉模块单独生成一张图。
2. 参数、保障、对比模块用 HTML/CSS 或 Pillow 画布渲染。
3. 按 storyboard 高度纵向拼成 `750px` 宽长图。
4. 生成缩略封面和完整长图。

### 推荐实现

Python 后端可以先用 Pillow：

- 优点：依赖简单，适合本地开源项目。
- 缺点：复杂排版能力弱。

后续升级到 Playwright HTML 截图：

- 优点：CSS 排版强，文字更稳定。
- 缺点：依赖浏览器环境。

MVP 建议先 Pillow，等详情模板复杂后再引入 HTML 渲染。

## 前端体验调整

### 方案确认区

当前方案区展示 `title / strategy / checklist`。后续应展示：

- 商品洞察
- 平台规则
- 主图 prompt variants
- 详情图分镜模块
- 复刻风险策略
- QA 规则

### 详情图编辑页

新增“模块预览”：

```text
首屏 760px
卖点 1 640px
卖点 2 640px
场景 640px
参数 520px
保障 420px
```

用户确认模块后再生成，避免直接消耗额度。

### 结果页

主图：

- 网格展示候选图。
- 显示每张图的 prompt 摘要和 QA 状态。

详情图：

- 左侧显示长图缩略预览。
- 右侧显示模块列表。
- 支持下载完整长图和分段图。

复刻：

- 显示参考图分析。
- 显示相似度风险标签。
- 高风险图需要用户手动确认。

## 验收标准

### 主图

- 生成 4-8 张候选图时，每张图使用独立 prompt。
- 结果图保存 prompt、model、provider、QA 状态。
- 主体完整、文字不遮挡商品、无错误 logo。

### 详情图

- 选择 `750:3200` 时，最终结果必须是长图，不是方图。
- 至少生成 5 个模块：首屏、卖点、场景、参数、保障。
- 参数和保障模块文字由程序渲染。
- 支持完整长图下载。

### 复刻

- 没有参考图不能开始复刻。
- 生成前输出参考图分析和规避策略。
- 结果包含相似度风险标签。
- 高风险结果不默认作为交付图。

### Agent

- 每个 Agent 的输出可追踪。
- 生成历史里能查看 brief、prompt、QA 报告。
- 失败时能定位是素材不足、prompt 问题、模型问题还是 QA 不通过。

## 实施阶段

### 第一阶段：出图链路质量基础

目标：让每张图都由 Agent 生成的结构化 brief 驱动。

范围：

- 新增 `GenerationBrief`。
- `/api/design-plan` 输出更细结构。
- `/api/generation-results` 使用 brief scenes，不再临时拼通用 prompt。
- 主图每张候选图使用独立 prompt。
- 生成结果保存 prompt、provider、model。

### 第二阶段：详情图模块化和长图拼接

目标：解决详情图短图问题。

范围：

- 新增 `DetailStoryboardAgent`。
- 支持 `750:3200` 和 `750:5000` storyboard。
- 每个视觉模块单独生成。
- 参数/保障模块程序化渲染。
- 后端拼接完整长图。

### 第三阶段：QA 和自动返修

目标：减少明显不可交付结果。

范围：

- 新增 `ImageQAAgent`。
- 保存 `QualityReport`。
- 不合格结果自动生成修正 prompt。
- 自动返修最多 1-2 次。

### 第四阶段：复刻增强

目标：让复刻任务既可用又降低风险。

范围：

- 新增 `ReplicaRiskAgent`。
- 输出参考图分析。
- 生成低相似改写 prompt。
- 标记相似度风险。
- 高风险结果拦截。

## 推荐 MVP 范围

建议优先实现第一阶段和第二阶段的最小闭环：

1. 保留当前 UI 框架。
2. 增加 `GenerationBrief` 和 scenes。
3. 主图改为多 prompt 生成。
4. 详情图改为模块 storyboard。
5. 详情图模块生成后拼成长图。
6. 保存 brief、prompt、结果、基本 QA 状态。

这个范围能直接解决当前最明显的问题：详情图不再是短图，主图结果不再是同一 prompt 的随机采样，同时真正发挥 Agent 在出图前规划上的价值。

## 暂不做的内容

为了控制第一版实现风险，暂不做：

- 支付、额度扣费真实化。
- 多用户权限隔离。
- 复杂对象存储签名下载。
- 图片模型多 provider 切换。
- 高精度图像相似度算法。
- 完整视觉大模型分析上传图。

这些可以在出图质量闭环稳定后再扩展。
