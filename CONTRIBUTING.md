# 贡献指南

感谢你考虑贡献映造 AI Workbench。

## 本地准备

```bash
npm install
cp .env.example .env
npm run dev
```

可选启动 API：

```bash
python3 api_server.py
```

## 验证

提交前请至少运行：

```bash
npm run build
python3 -m py_compile api_server.py flow_orchestrator.py
```

## 开发约定

- 前端不使用浏览器原生下拉框，统一使用自定义选择器。
- 真实 API Key 不进入前端，不使用 `VITE_` 前缀。
- 默认本地 Flow 必须可运行，生产出图必须走配置的 GloopAPI 图片模型。
- 新功能优先保证主图、详情图、复刻任务三类都能解释清楚。
- 涉及下载、上传、模型调用的功能必须保留清晰错误提示，不做本地图片回退。

## 提交 Pull Request

PR 描述建议包含：

- 改了什么
- 为什么改
- 如何验证
- 是否影响 API 或环境变量
- 截图或录屏，如果是 UI 改动

## Issue 建议

提交问题时请说明：

- 操作系统和 Node/Python 版本
- 复现步骤
- 期望结果
- 实际结果
- 相关截图或日志
