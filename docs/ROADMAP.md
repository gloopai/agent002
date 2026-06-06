# 路线图

## v0.1 当前版本

- Vue 工作台原型
- 主图、详情图、复刻任务入口
- 全部历史、素材库、模板库、设置页
- 自定义模拟 select
- Python 本地 API
- Hero / Detail / Replica 三条业务 Flow
- 全局 Agent 任务中心
- GloopAPI qwen-plus 方案增强
- GloopAPI qwen-image 生产出图接入

## v0.2 建议目标

- 拆分 Vue 组件
- 增加 API client 层
- 前端任务数据完全接入 `/api/bootstrap` 和 `/api/tasks`
- 素材库展示真实缩略图列表
- 模板“使用模板”回填任务配置
- 历史页下载具体版本
- Flow 运行详情落库，支持更细粒度 Agent trace

## v0.3 建议目标

- FastAPI 后端
- SQLite / PostgreSQL 持久化
- 上传文件接口
- 对象存储适配
- 生成任务队列
- Flow / Agent 深度集成，支持更复杂的多 Agent 协作

## v0.4 建议目标

- 图片生成 provider 适配
- 质检报告
- 版本对比
- 批量任务
- 团队协作

## 长期方向

- 多平台规则库
- 模板市场
- 商品素材知识库
- A/B 测试和转化反馈
- 多租户 SaaS 部署
