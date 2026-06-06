# Flow Refactor Development Tasks

目标：把电商图片生成从“一个通用生成流程”重构为三个业务 Flow：主图、详情图、复刻。用户界面保持小白可理解，技术实现保持可扩展、可追踪、可测试。

## 产品界面方向

- 左侧导航继续使用业务名称：主图任务、详情图任务、复刻任务。
- 不向用户暴露 `Flow` 技术词；用户看到的是三个工作台。
- 每个工作台共享同一套两栏骨架：左侧输入与上传，右侧方案摘要、生成参数、结果预览。
- 主图工作台强调快速出图和缩略图可读性。
- 详情图工作台强调 Storyboard、模块生成、最终长图组装。
- 复刻工作台强调参考图分析、低相似改写和风险提示。
- Agent 执行过程不常驻在编辑页右侧，统一进入右下角全局 Agent 任务中心，避免生成界面过载。
- 全局 Agent 任务中心默认显示为浮动条，展开后可查看执行中、待处理、完成/失败任务，以及每个 Agent 的动态步骤。

## 推荐操作界面

1. 任务列表页
   - 点击主图任务，只显示主图任务。
   - 点击详情图任务，只显示详情图任务。
   - 点击复刻任务，只显示复刻任务。
   - 每行提供状态、商品名、更新时间、版本数、编辑、下载、复制任务。

2. 编辑工作台
   - 左栏：商品名称、商品图上传、多图预览与删除、参考图上传、多图预览与删除、商品卖点。
   - 右栏：生成参数、Agent 方案摘要、生成结果、质检报告、版本下载。
   - 不使用浏览器原生下拉框，参数选择统一使用自定义选择器。

3. 三类业务差异
   - 主图：候选主图宫格、缩略图可读性提示、平台搜索结果适配。
   - 详情图：Storyboard 模块列表、模块级生成结果、详情长图预览。
   - 复刻：参考图分析、相似度风险、低相似改写策略、候选图。

4. 全局 Agent 任务中心
   - 右下角浮动条展示运行摘要。
   - 展开后分组查看执行中、待处理、完成/失败任务。
   - 单个任务展开后展示 ProductInsightAgent、PlatformRuleAgent、PromptEngineerAgent、ImageGenerationAgent、ImageQAAgent、VersionAgent。
   - 任务中心可以跳转回对应任务编辑页，也可以下载已完成结果。

## 后端 Flow 方向

```text
BaseImageFlow
├── HeroImageFlow
├── DetailImageFlow
└── ReplicaImageFlow
```

共享能力：

- 输入归一化
- 商品洞察
- 平台规则
- 创意策略
- Prompt scene 生成
- 质量规则
- Agent run 摘要
- 版本保存

业务差异：

- `HeroImageFlow`：主图候选图、多版本 prompt、缩略图可读性。
- `DetailImageFlow`：详情页 Storyboard、模块级 prompt、长图尺寸。
- `ReplicaImageFlow`：参考图学习策略、风险元素、低相似改写。

## 开发任务

1. 拆分 Flow 模块
   - 新增 `flows/` 包。
   - 把本地 Agent Brief 生成逻辑拆成 `BaseImageFlow`、`HeroImageFlow`、`DetailImageFlow`、`ReplicaImageFlow`。
   - `flow_orchestrator.py` 只负责 API 服务、持久化、模型调用编排。

2. 重构 Agent Brief 合约
   - 每个 brief 必须包含 `flow_type`。
   - 每个 scene 必须包含 `flow_type`、`output_type`、`prompt`、`negative_prompt`。
   - 详情图必须包含 `storyboard`。
   - 复刻必须包含 `replica_strategy`。

3. 前端工作台重构
   - 三个任务编辑页共享布局，但字段和结果区按任务类型差异化。
   - 主图：快速输入 + 候选图结果。
   - 详情图：Storyboard 模块列表 + 长图预览。
   - 复刻：参考图分析 + 风险提示 + 候选图。
   - Agent 日志继续放全局任务中心。

4. 清理历史包袱
   - 删除旧演示文档和旧演示命名。
   - 清理不再使用的通用生成 helper。
   - 不再保留“一个大通用 Flow”作为主路径。

5. 验收标准
   - `hero/detail/replica` 三种任务生成的 brief 有明确 `flow_type`。
   - 三种任务的 scenes 不再来自同一个通用函数分支。
   - 详情图的 Storyboard 和复刻的 Risk Strategy 是 Flow 级输出。
   - 全局 Agent 任务中心仍能显示最近 run。
   - `npm run build` 通过。
   - `python3 -m unittest tests/test_orchestrator_brief.py` 通过。
   - 没有浏览器原生下拉框。
