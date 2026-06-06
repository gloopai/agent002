# EVA-5 产品设计与规划（执行版）

> 基于 `agent002` 当前工程体检结果：Vue 单文件前端 + Python 标准库 API + CrewAI 计划链路 + GloopAPI 画像接入。

## 一、项目现状速览（2026-06-05）

### 1) 运行态
- 前端：`src/App.vue` 单文件承载全部工作流（导航、任务编辑、方案、生成、历史、素材、模板、设置）。
- 后端：`api_server.py` 提供统一 HTTP API（`/api/*`），状态与数据持久化在 `crewai_orchestrator.py` 的 JSON Store。
- 编排：`crewai_orchestrator.py` 负责计划（`design-plan`、`generation-briefs`）与出图（`generation-results`）。
- 数据：默认可离线启动，已内置 Seed；支持 `APP_STORE_PATH` 覆盖持久化 JSON。

### 2) 关键链路与健康风险
- `GET /api/bootstrap`、`/api/tasks`、`/api/history`、`/api/assets`、`/api/templates` 已可联动。
- `POST /api/generation-briefs` 与 `POST /api/generation-results` 已具备闭环基础，但关键缺口：
  - 详情图分辨率策略与 750:3200/750:5000 仍有偏差风险。
  - 前端上传仅本地展示，未与 `asset_ids` 串通到后端任务。
  - 失败时返回错误粒度不足，缺少“失败类型 + 可重试建议 + 修复动作”。
- 模块化程度：前端强依赖 fallback mock；API 不可用时会回退，但可混淆真实状态；需按“真实链路优先”降级。

## 二、已确认目标转化为可执行清单

### 目标 A：详情图闭环可控（2 周，P0）
- 解决比例与长图生成一致性问题。
- 支持详情图模块与结果对应关系可追溯。

### 目标 B：素材闭环可复用（2 周，P0）
- 上传素材可变成可引用资产（task 级别）
- 任务重开可复用历史素材

### 目标 C：可解释交付（1 周，P1）
- 明确失败原因、重试建议、QA 状态；让运营能判断是否人工复核。

### 目标 D：运营与交付能力（4 周，P1）
- 素材/模板/历史由展示统计升级为可操作资产系统。

### 目标 E：可观测与生产能力（4-8 周，P2）
- 生成指标、失败归因与最小告警。

## 三、当前优先级排期（里程碑）

## 周期映射
- `T0`：立即起算（本周开始）

### M1（T0~T+6 天）
- 风险冻结与验收口径确认。
- 接口契约冻结（详情图、任务、素材、版本字段）。
- 失败分类字典落地。

### M2（T+1~T+14 天）
- P0 修复与联调上线：
  - `/api/generation-results` 的尺寸策略修正。
  - `asset_ids` 落到 `create_task`、`create_generation_brief`、`create_generation_result` 全链路。
  - 详情图场景结果映射字段加入。

### M3（T+15~T+28 天）
- P1 能力上量：
  - 历史版本和素材/模板可直接复用。
  - 结果页展示失败码、复用操作建议。
  - 历史下载与版本对比最小版。

### M4（T+29~T+56 天）
- P2 能力打磨：
  - 指标收集与告警。
  - 图片任务 queue PoC（不阻断现有标准库 API）。
  - 对象存储接入准备（接口抽象优先）。

## 四、接口级拆解与验收标准

### P0-01：详情图比例与场景大小修复
- 关联文件：`crewai_orchestrator.py`
- 实现项：
  - 修改 `_openai_size_for_ratio` 与 detail 场景 size 映射。
  - 兼容当前 `750:3200`、`750:5000`（输出需明确非 1024x1024）。
  - `build_generation_scenes` 在 detail 模式下仅对 `image_generation` 区块生产 scene。
- 验收：
  - `POST /api/generation-briefs`（detail）返回 `storyboard.canvas.target_height` 与提交 ratio 一致。
  - `POST /api/generation-results` 返回 `version.long_image.height == storyboard.target_height`。
  - `task_type=detail, ratio=750:5000` 不再返回方形尺寸候选。

### P0-02：素材闭环（上传—任务—生成）
- 关联文件：`src/App.vue`、`api_server.py`、`crewai_orchestrator.py`
- 实现项：
  - `POST /api/assets` 返回 `asset.id` 并支持 `type/name/url/tags`。
  - `src/App.vue` 上传文件记录映射，保存时将 `asset_ids` 发送到 `/api/tasks`。
  - `task_payload` 与 `create_generation_result` 使用任务历史资产；`create_generation_brief` 允许已选资产入参。
  - `normalizeTask`/`normalizeHistory` 在列表/详情保留 asset 引用。
- 验收：
  - 一条任务可见到非空 `asset_ids`。
  - 重开任务时可回填至少最近一次使用资产（商品图/参考图分组）。
  - `/api/tasks/{id}` 返回 `assets` 与 `template` 字段。

### P0-03：结果可解释性
- 关联文件：`crewai_orchestrator.py`、`api_server.py`、`src/App.vue`
- 实现项：
  - `create_generation_result` 在异常时抛业务可读错误码（如 `image_key_missing`、`image_provider_error`、`validation_failed`）。
  - 版本返回新增字段：`version_id`、`brief_id`、`scene_id`、`qa_notes`、`quality_score`。
  - 前端增加 QA 面板字段渲染及“失败原因+建议”提示。
- 验收：
  - 触发 missing key 时前端显示“配置缺失，不可生成”；
  - 触发 provider 失败时显示可读错误文本与重试按钮（不修改本地草稿数据）。
  - 成功返回 `qa_notes` 数组长度与 `quality_rules` 对齐。

### P1-01：任务与历史运营字段增强
- 关联文件：`src/App.vue`、`crewai_orchestrator.py`
- 实现项：
  - 任务列表增加 `platform`、`task_type`、`result_count`、`is_downloadable`。
  - 历史列表支持按任务类型/状态筛选。
  - 版本列表可直接创建任务副本并回填 form。
- 验收：
  - `GET /api/tasks?task_type=detail` 仅回显详情类任务。
  - 历史页支持类型切换后无空白退化。

### P1-02：素材库与模板库从“计数”升级为“可复用”
- 关联文件：`src/App.vue`
- 实现项：
  - 素材页展示真实 `thumbnail`/搜索/按类型过滤。
  - 模板页允许“一键套用到新任务”，并携带关键参数快照。
- 验收：
  - 模板套用后，创建任务可直接开始方案生成。
  - 素材支持“选择已上传项”并写入 task。

### P2-01：可观测性（最小）
- 关联文件：`api_server.py`、`crewai_orchestrator.py`
- 实现项：
  - API 成功率、平均耗时、失败码分布快照字段（/api/health 可返回 `runtime.metrics`）。
  - 生成错误写入 `store`，并在设置页给出最近 5 条错误样例。
- 验收：
  - 1) `/api/health` 可见 key、provider、recent_errors。
  - 2) 错误归因可区分用户输入错误与上游模型错误。

## 五、交付物清单（开发者友好）

### 代码变更清单（按文件）
- `crewai_orchestrator.py`
  - `build_generation_scenes`、`_scene_item`、`_openai_size_for_ratio`、`create_generation_result`、`_build_basic_quality_report`、错误分类函数。
- `api_server.py`
  - 保持现有契约的前提下补齐错误响应 payload。
- `src/App.vue`
  - 图片上传到 `asset_ids` 落库、任务表单字段与结果区渲染。
- `src/apiClient.js`
  - 保持不变（已接通 `VITE_API_BASE_URL`）。
- `tests/test_orchestrator_brief.py`
  - 新增比例映射与 `qa_notes`/`version_id` 验证用例。

### 里程碑验收（对外）
- M2 版本（v0.2）：可生成 detail 长图且比例/模块可追溯；资产闭环可演示。
- M3 版本（v0.3）：历史与模板具备最低可用复用能力。
- M4 版本（v0.4）：具备基础可观测性与扩展准备（任务 metrics + 队列 PoC + 存储抽象）。

## 六、依赖与阻塞

### 必要前提
- GloopAPI Key 可用（`GLOOPAPI_API_KEY`）；
- 任务运行环境支持对象上传或外部存储预留（当前仅 URL 级别可行）；
- 前端 `VITE_API_BASE_URL` 始终配置并可到达。

### 已知阻塞
- 未接入对象存储前，真实素材重用仍依赖 URL/内存映射；
- 单文件前端重构成本高，建议并行拆分 App；
- 未接入鉴权，不能进行多租户并发计量。

### 缓解建议（CTO 执行）
- 一次只保留最小增量：先补 P0，再扩展 P1；
- 将 fallback 计数与真实计数完全解耦，避免离线数据污染；
- 优先给出“失败解释 + 重试建议”，再谈队列迁移。

## 七、7 天启动清单（含所有权）

- 第 1 天（CTO）：冻结 P0 需求，确认本周验收标准；给前端、后端工程师分配任务。
- 第 2 天（后端）：补齐 `_openai_size_for_ratio` 与 detail scene 大小映射并给出回归用例。
- 第 3 天（前端）：串联上传素材到 `asset_ids`，补齐任务创建时 asset 透传。
- 第 4 天（前端+后端）：统一错误码字典，落地 `qa_notes`/`version_id`。
- 第 5 天（后端）：补齐 `/api/tasks` 列表排序、筛选字段与历史版本字段。
- 第 6 天（前端）：实现历史页与结果页的失败展示与重试引导。
- 第 7 天（CTO+全员）：端到端验收，形成 `EVA-5 v0.2 关口清单`。
