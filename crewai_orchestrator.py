"""CrewAI-style orchestration and mock data services for the ecommerce image app.

Run:
    python3 crewai_orchestrator.py

Modes are controlled by CREWAI_MODE:
    mock  - always return deterministic local output
    real  - require CrewAI plus an LLM API key for design-plan generation
    auto  - use real mode only when dependencies and keys are present
"""

from __future__ import annotations

import json
import os
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


TASK_TYPES = {
    "hero": {"label": "主图任务", "entry": "/hero", "editor": "/hero/editor"},
    "detail": {"label": "详情图任务", "entry": "/detail", "editor": "/detail/editor"},
    "replica": {"label": "复刻任务", "entry": "/replica", "editor": "/replica/editor"},
}

TASK_STATUS = {
    "draft": "草稿",
    "planning": "方案中",
    "generating": "生成中",
    "completed": "已完成",
    "failed": "失败",
}

AGENTS = [
    "商品洞察 Agent",
    "平台规则 Agent",
    "视觉策略 Agent",
    "提示词生成 Agent",
    "质检 Agent",
]

LLM_KEY_ENV_NAMES = ("OPENAI_API_KEY", "DASHSCOPE_API_KEY")
IMAGE_KEY_ENV_NAMES = (
    "OPENAI_IMAGE_API_KEY",
    "REPLICATE_API_TOKEN",
    "FAL_KEY",
    "VOLCENGINE_ACCESS_KEY_ID",
    "ALIYUN_ACCESS_KEY_ID",
)


@dataclass
class DesignRequest:
    product_name: str
    product_info: str
    design_prompt: str = ""
    task_kind: str = "主图"
    task_type: str = "hero"
    platform: str = "天猫"
    ratio: str = "1:1"
    resolution: str = "2K"
    image_count: int = 8
    language: str = "中文"
    model: str = "IMG-2"
    template_id: str = ""
    asset_ids: list[str] | None = None


@dataclass
class DesignPlan:
    title: str
    agents: list[str]
    strategy: list[str]
    prompt: str
    checklist: list[str]
    mode: str
    status: str
    layouts: list[dict[str, Any]]
    copy_blocks: list[dict[str, Any]]
    negative_prompt: str
    raw_output: str = ""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _mock_image(seed: str, width: int = 1200, height: int = 1200) -> str:
    return f"https://picsum.photos/seed/yingzao-{seed}/{width}/{height}"


MOCK_ASSETS: list[dict[str, Any]] = [
    {
        "id": "asset-bag-01",
        "name": "轻奢托特包白底图",
        "type": "product",
        "url": _mock_image("asset-bag-01"),
        "thumbnail": _mock_image("asset-bag-01", 320, 320),
        "tags": ["箱包", "白底", "主商品"],
        "dimensions": {"width": 1600, "height": 1600},
        "created_at": "2026-05-30T10:12:00Z",
    },
    {
        "id": "asset-coffee-01",
        "name": "便携咖啡机场景图",
        "type": "reference",
        "url": _mock_image("asset-coffee-01"),
        "thumbnail": _mock_image("asset-coffee-01", 320, 320),
        "tags": ["小家电", "露营", "参考图"],
        "dimensions": {"width": 1440, "height": 1080},
        "created_at": "2026-05-31T09:20:00Z",
    },
    {
        "id": "asset-shoe-01",
        "name": "运动鞋透明底素材",
        "type": "product",
        "url": _mock_image("asset-shoe-01"),
        "thumbnail": _mock_image("asset-shoe-01", 320, 320),
        "tags": ["鞋服", "透明底", "抠图"],
        "dimensions": {"width": 1800, "height": 1400},
        "created_at": "2026-06-01T14:30:00Z",
    },
]

MOCK_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "tpl-hero-clean",
        "name": "爆品白底主图",
        "task_type": "hero",
        "platforms": ["天猫", "淘宝", "京东"],
        "ratio": "1:1",
        "thumbnail": _mock_image("tpl-hero-clean", 360, 360),
        "style_tags": ["白底", "强卖点", "移动端缩略图"],
        "prompt_hint": "商品居中，干净白底，顶部短利益点，底部规格标签",
    },
    {
        "id": "tpl-detail-story",
        "name": "详情页卖点长图",
        "task_type": "detail",
        "platforms": ["天猫", "京东"],
        "ratio": "3:4",
        "thumbnail": _mock_image("tpl-detail-story", 360, 480),
        "style_tags": ["分屏", "卖点拆解", "场景说明"],
        "prompt_hint": "首屏利益点，三段功能说明，参数对比和使用场景",
    },
    {
        "id": "tpl-replica-premium",
        "name": "高级质感复刻",
        "task_type": "replica",
        "platforms": ["小红书", "抖音", "天猫"],
        "ratio": "4:5",
        "thumbnail": _mock_image("tpl-replica-premium", 360, 450),
        "style_tags": ["参考图复刻", "光影一致", "版式迁移"],
        "prompt_hint": "保留参考图构图和光影，替换为目标商品，避免复制品牌元素",
    },
]

MOCK_SETTINGS: dict[str, Any] = {
    "workspace": {
        "name": "映造开源工作台",
        "default_platform": "天猫",
        "default_language": "中文",
        "default_ratio": "1:1",
        "default_resolution": "2K",
    },
    "generation": {
        "default_model": "IMG-2",
        "image_count": 8,
        "auto_quality_check": True,
        "watermark": False,
        "download_format": "zip",
    },
    "crewai": {
        "mode": os.environ.get("CREWAI_MODE", "mock"),
        "real_mode_note": "Set CREWAI_MODE=real and configure an LLM key to use real CrewAI for /api/design-plan.",
    },
}

MOCK_TASKS: list[dict[str, Any]] = [
    {
        "id": "task-hero-1001",
        "task_type": "hero",
        "task_kind": "主图",
        "title": "便携咖啡机天猫主图",
        "product_name": "便携咖啡机",
        "product_info": "一键萃取，适合办公室和露营",
        "status": "completed",
        "platform": "天猫",
        "ratio": "1:1",
        "resolution": "2K",
        "model": "IMG-2",
        "language": "中文",
        "image_count": 8,
        "asset_ids": ["asset-coffee-01"],
        "template_id": "tpl-hero-clean",
        "created_at": "2026-06-01T08:30:00Z",
        "updated_at": "2026-06-01T09:10:00Z",
    },
    {
        "id": "task-detail-2001",
        "task_type": "detail",
        "task_kind": "详情图",
        "title": "运动鞋详情页卖点图",
        "product_name": "轻弹跑步鞋",
        "product_info": "回弹缓震，适合通勤慢跑",
        "status": "planning",
        "platform": "京东",
        "ratio": "3:4",
        "resolution": "2K",
        "model": "IMG-2",
        "language": "中文",
        "image_count": 6,
        "asset_ids": ["asset-shoe-01"],
        "template_id": "tpl-detail-story",
        "created_at": "2026-06-02T03:45:00Z",
        "updated_at": "2026-06-02T04:05:00Z",
    },
    {
        "id": "task-replica-3001",
        "task_type": "replica",
        "task_kind": "复刻",
        "title": "轻奢托特包参考图复刻",
        "product_name": "轻奢托特包",
        "product_info": "大容量、通勤、耐磨皮纹",
        "status": "completed",
        "platform": "小红书",
        "ratio": "4:5",
        "resolution": "2K",
        "model": "IMG-2",
        "language": "中文",
        "image_count": 4,
        "asset_ids": ["asset-bag-01"],
        "template_id": "tpl-replica-premium",
        "created_at": "2026-05-31T11:00:00Z",
        "updated_at": "2026-05-31T11:36:00Z",
    },
]

MOCK_VERSIONS: dict[str, list[dict[str, Any]]] = {
    "task-hero-1001": [
        {
            "id": "ver-hero-1001-v2",
            "task_id": "task-hero-1001",
            "version": 2,
            "status": "completed",
            "cover_url": _mock_image("result-coffee-v2", 640, 640),
            "download_url": "https://example.com/mock-downloads/task-hero-1001-v2.zip",
            "created_at": "2026-06-01T09:10:00Z",
            "summary": "加强了移动端缩略图中的卖点可读性。",
        },
        {
            "id": "ver-hero-1001-v1",
            "task_id": "task-hero-1001",
            "version": 1,
            "status": "completed",
            "cover_url": _mock_image("result-coffee-v1", 640, 640),
            "download_url": "https://example.com/mock-downloads/task-hero-1001-v1.zip",
            "created_at": "2026-06-01T08:55:00Z",
            "summary": "首版白底主图和三张场景补充图。",
        },
    ],
    "task-detail-2001": [
        {
            "id": "ver-detail-2001-v1",
            "task_id": "task-detail-2001",
            "version": 1,
            "status": "planning",
            "cover_url": _mock_image("result-shoe-v1", 640, 853),
            "download_url": "",
            "created_at": "2026-06-02T04:05:00Z",
            "summary": "已生成详情页分屏方案，等待出图。",
        }
    ],
    "task-replica-3001": [
        {
            "id": "ver-replica-3001-v3",
            "task_id": "task-replica-3001",
            "version": 3,
            "status": "completed",
            "cover_url": _mock_image("result-bag-v3", 640, 800),
            "download_url": "https://example.com/mock-downloads/task-replica-3001-v3.zip",
            "created_at": "2026-05-31T11:36:00Z",
            "summary": "保留参考图光影，替换商品主体并规避品牌元素。",
        }
    ],
}

STORE_ENV_NAME = "MOCK_API_STORE_PATH"
STORE_PATH = Path("backend_data/mock_store.json")
_SEED_TASKS = deepcopy(MOCK_TASKS)
_SEED_ASSETS = deepcopy(MOCK_ASSETS)
_SEED_TEMPLATES = deepcopy(MOCK_TEMPLATES)
_SEED_SETTINGS = deepcopy(MOCK_SETTINGS)
_SEED_VERSIONS = deepcopy(MOCK_VERSIONS)
_STORE_LOADED = False
_ACTIVE_STORE_PATH: Path | None = None


def load_dotenv(path: str = ".env") -> None:
    """Load simple KEY=VALUE pairs without adding a runtime dependency."""
    env_path = Path(path)
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _store_path() -> Path:
    configured_path = os.environ.get(STORE_ENV_NAME, "").strip()
    return Path(configured_path) if configured_path else STORE_PATH


def _seed_store() -> dict[str, Any]:
    return {
        "tasks": deepcopy(_SEED_TASKS),
        "assets": deepcopy(_SEED_ASSETS),
        "templates": deepcopy(_SEED_TEMPLATES),
        "settings": deepcopy(_SEED_SETTINGS),
        "versions": deepcopy(_SEED_VERSIONS),
    }


def _current_store() -> dict[str, Any]:
    return {
        "tasks": deepcopy(MOCK_TASKS),
        "assets": deepcopy(MOCK_ASSETS),
        "templates": deepcopy(MOCK_TEMPLATES),
        "settings": deepcopy(MOCK_SETTINGS),
        "versions": deepcopy(MOCK_VERSIONS),
    }


def _ensure_store_loaded() -> None:
    global MOCK_TASKS, MOCK_ASSETS, MOCK_TEMPLATES, MOCK_SETTINGS, MOCK_VERSIONS, _STORE_LOADED, _ACTIVE_STORE_PATH

    path = _store_path()
    if _STORE_LOADED and _ACTIVE_STORE_PATH == path:
        return

    _ACTIVE_STORE_PATH = path
    if not path.exists():
        _STORE_LOADED = True
        _save_store()
        return

    try:
        store = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Mock API store is not valid JSON: {path}") from exc

    if not isinstance(store, dict):
        raise ValueError(f"Mock API store must be a JSON object: {path}")

    defaults = _seed_store()
    MOCK_TASKS = store.get("tasks") if isinstance(store.get("tasks"), list) else defaults["tasks"]
    MOCK_ASSETS = store.get("assets") if isinstance(store.get("assets"), list) else defaults["assets"]
    MOCK_TEMPLATES = store.get("templates") if isinstance(store.get("templates"), list) else defaults["templates"]
    MOCK_SETTINGS = store.get("settings") if isinstance(store.get("settings"), dict) else defaults["settings"]
    MOCK_VERSIONS = store.get("versions") if isinstance(store.get("versions"), dict) else defaults["versions"]
    for task in MOCK_TASKS:
        if isinstance(task, dict):
            MOCK_VERSIONS.setdefault(str(task.get("id", "")), [])
    _STORE_LOADED = True
    _save_store()


def _save_store() -> None:
    path = _ACTIVE_STORE_PATH or _store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    store = _current_store()
    tmp_path = path.with_suffix(f"{path.suffix}.tmp")
    tmp_path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(path)


def _has_any_env(names: tuple[str, ...]) -> bool:
    return any(bool(os.environ.get(name)) for name in names)


def crewai_available() -> bool:
    try:
        import crewai  # type: ignore  # noqa: F401
    except ModuleNotFoundError:
        return False
    return True


def get_runtime_status() -> dict[str, Any]:
    load_dotenv()
    _ensure_store_loaded()
    configured_mode = os.environ.get("CREWAI_MODE", "mock").strip().lower() or "mock"
    if configured_mode not in {"mock", "real", "auto"}:
        configured_mode = "mock"

    return {
        "ok": True,
        "service": "crewai-design-api",
        "mode": configured_mode,
        "crewai_available": crewai_available(),
        "llm_key_configured": _has_any_env(LLM_KEY_ENV_NAMES),
        "image_key_configured": _has_any_env(IMAGE_KEY_ENV_NAMES),
        "store_path": str(_store_path()),
        "required_for_real_mode": ["CREWAI_MODE=real", "crewai package", "OPENAI_API_KEY or DASHSCOPE_API_KEY"],
        "required_for_image_generation": list(IMAGE_KEY_ENV_NAMES),
        "mock_capabilities": [
            "task lists for hero/detail/replica",
            "combined history and downloadable versions",
            "asset library",
            "template library",
            "workspace settings",
            "design plans and generated image results",
        ],
    }


def get_bootstrap() -> dict[str, Any]:
    _ensure_store_loaded()
    return {
        "ok": True,
        "data": {
            "navigation": [
                {"id": "hero", "label": "主图任务", "entry": "/hero", "editor": "/hero/editor"},
                {"id": "detail", "label": "详情图任务", "entry": "/detail", "editor": "/detail/editor"},
                {"id": "replica", "label": "复刻任务", "entry": "/replica", "editor": "/replica/editor"},
                {"id": "history", "label": "全部历史", "entry": "/history"},
                {"id": "assets", "label": "素材库", "entry": "/assets"},
                {"id": "templates", "label": "模板库", "entry": "/templates"},
                {"id": "settings", "label": "设置", "entry": "/settings"},
            ],
            "task_types": TASK_TYPES,
            "task_status": TASK_STATUS,
            "settings": deepcopy(MOCK_SETTINGS),
            "runtime": get_runtime_status(),
        },
    }


def list_tasks(task_type: str | None = None, status: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    tasks = deepcopy(MOCK_TASKS)
    if task_type:
        tasks = [task for task in tasks if task["task_type"] == task_type]
    if status:
        tasks = [task for task in tasks if task["status"] == status]

    return {
        "ok": True,
        "data": {
            "items": [_with_task_summary(task) for task in tasks],
            "total": len(tasks),
            "filters": {"task_type": task_type or "all", "status": status or "all"},
        },
    }


def get_task(task_id: str) -> dict[str, Any]:
    _ensure_store_loaded()
    task = _find_task(task_id)
    if not task:
        raise KeyError(f"Task not found: {task_id}")

    task = deepcopy(task)
    task["assets"] = [asset for asset in MOCK_ASSETS if asset["id"] in task.get("asset_ids", [])]
    task["template"] = _find_template(task.get("template_id", ""))
    task["versions"] = deepcopy(MOCK_VERSIONS.get(task_id, []))
    return {"ok": True, "data": task}


def create_task(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    request = _coerce_request(payload, require_product_info=False)
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_id = f"task-{task_type}-{uuid4().hex[:8]}"
    created_at = _now_iso()
    task = {
        "id": task_id,
        "task_type": task_type,
        "task_kind": _task_kind_from_type(task_type),
        "title": str(payload.get("title") or f"{request.product_name}{_task_kind_from_type(task_type)}任务"),
        "product_name": request.product_name,
        "product_info": request.product_info,
        "status": "draft",
        "platform": request.platform,
        "ratio": request.ratio,
        "resolution": request.resolution,
        "model": request.model,
        "language": request.language,
        "image_count": request.image_count,
        "asset_ids": request.asset_ids or [],
        "template_id": request.template_id,
        "created_at": created_at,
        "updated_at": created_at,
    }
    MOCK_TASKS.insert(0, task)
    MOCK_VERSIONS[task_id] = []
    _save_store()
    return {"ok": True, "data": _with_task_summary(deepcopy(task))}


def update_task(task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    task = _find_task(task_id)
    if not task:
        raise KeyError(f"Task not found: {task_id}")

    allowed_fields = {
        "title",
        "product_name",
        "product_info",
        "status",
        "platform",
        "ratio",
        "resolution",
        "model",
        "language",
        "image_count",
        "asset_ids",
        "template_id",
        "design_prompt",
        "task_type",
        "task_kind",
    }
    unknown_fields = sorted(set(payload) - allowed_fields)
    if unknown_fields:
        raise ValueError(f"Unsupported task fields: {', '.join(unknown_fields)}")

    if "status" in payload and str(payload["status"]) not in TASK_STATUS:
        raise ValueError(f"status must be one of: {', '.join(TASK_STATUS)}")
    if "image_count" in payload:
        image_count = int(payload["image_count"])
        if image_count < 1 or image_count > 24:
            raise ValueError("image_count must be between 1 and 24")
        task["image_count"] = image_count
    if "asset_ids" in payload:
        if not isinstance(payload["asset_ids"], list):
            raise ValueError("asset_ids must be an array")
        task["asset_ids"] = [str(asset_id) for asset_id in payload["asset_ids"] if str(asset_id).strip()]

    for field in allowed_fields - {"image_count", "asset_ids"}:
        if field in payload:
            task[field] = str(payload[field]).strip() if payload[field] is not None else ""

    if "task_type" in payload or "task_kind" in payload:
        task_type = _normalize_task_type(str(task.get("task_type", "")), str(task.get("task_kind", "")))
        task["task_type"] = task_type
        task["task_kind"] = _task_kind_from_type(task_type)
    task["updated_at"] = _now_iso()
    _save_store()
    return {"ok": True, "data": _with_task_summary(deepcopy(task))}


def list_task_versions(task_id: str) -> dict[str, Any]:
    _ensure_store_loaded()
    if not _find_task(task_id):
        raise KeyError(f"Task not found: {task_id}")
    versions = deepcopy(MOCK_VERSIONS.get(task_id, []))
    return {"ok": True, "data": {"items": versions, "total": len(versions)}}


def list_history(task_type: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    items: list[dict[str, Any]] = []
    task_lookup = {task["id"]: task for task in MOCK_TASKS}
    for task_id, versions in MOCK_VERSIONS.items():
        task = task_lookup.get(task_id)
        if not task or (task_type and task["task_type"] != task_type):
            continue
        for version in versions:
            item = deepcopy(version)
            item.update(
                {
                    "task_type": task["task_type"],
                    "task_kind": task["task_kind"],
                    "task_title": task["title"],
                    "product_name": task["product_name"],
                    "platform": task["platform"],
                    "ratio": task["ratio"],
                }
            )
            items.append(item)

    items.sort(key=lambda item: item["created_at"], reverse=True)
    return {"ok": True, "data": {"items": items, "total": len(items), "filters": {"task_type": task_type or "all"}}}


def list_assets(asset_type: str | None = None, tag: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    assets = deepcopy(MOCK_ASSETS)
    if asset_type:
        assets = [asset for asset in assets if asset["type"] == asset_type]
    if tag:
        assets = [asset for asset in assets if tag in asset.get("tags", [])]
    return {"ok": True, "data": {"items": assets, "total": len(assets)}}


def create_asset(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    asset_id = f"asset-{uuid4().hex[:8]}"
    asset = {
        "id": asset_id,
        "name": str(payload.get("name") or "未命名素材"),
        "type": str(payload.get("type") or "reference"),
        "url": str(payload.get("url") or _mock_image(asset_id)),
        "thumbnail": str(payload.get("thumbnail") or _mock_image(asset_id, 320, 320)),
        "tags": _normalize_list(payload.get("tags"), []),
        "dimensions": payload.get("dimensions") if isinstance(payload.get("dimensions"), dict) else {},
        "created_at": _now_iso(),
    }
    MOCK_ASSETS.insert(0, asset)
    _save_store()
    return {"ok": True, "data": deepcopy(asset)}


def list_templates(task_type: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    templates = deepcopy(MOCK_TEMPLATES)
    if task_type:
        templates = [template for template in templates if template["task_type"] == task_type]
    return {"ok": True, "data": {"items": templates, "total": len(templates)}}


def get_settings() -> dict[str, Any]:
    _ensure_store_loaded()
    settings = deepcopy(MOCK_SETTINGS)
    settings["crewai"]["mode"] = os.environ.get("CREWAI_MODE", settings["crewai"]["mode"])
    return {"ok": True, "data": settings}


def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    for section, value in payload.items():
        if isinstance(value, dict) and isinstance(MOCK_SETTINGS.get(section), dict):
            MOCK_SETTINGS[section].update(value)
    _save_store()
    return get_settings()


def create_generation_result(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    payload = _payload_with_task_defaults(payload)
    request = _coerce_request(payload)
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_id = str(payload.get("task_id") or "")
    if task_id and not _find_task(task_id):
        raise KeyError(f"Task not found: {task_id}")
    if not task_id:
        task_id = create_task({**payload, "task_type": task_type})["data"]["id"]

    existing_versions = MOCK_VERSIONS.setdefault(task_id, [])
    version_number = len(existing_versions) + 1
    results = [
        {
            "id": f"img-{task_id}-{version_number}-{index + 1}",
            "url": _mock_image(f"{task_id}-{version_number}-{index + 1}", *_dimensions_for_ratio(request.ratio)),
            "thumbnail": _mock_image(f"{task_id}-{version_number}-{index + 1}", 360, 360),
            "score": round(0.92 - index * 0.03, 2),
            "labels": ["可下载", "通过质检"] if index == 0 else ["备选方案"],
        }
        for index in range(request.image_count)
    ]
    version = {
        "id": f"ver-{task_id}-v{version_number}",
        "task_id": task_id,
        "version": version_number,
        "status": "completed",
        "cover_url": results[0]["url"],
        "download_url": f"https://example.com/mock-downloads/{task_id}-v{version_number}.zip",
        "created_at": _now_iso(),
        "summary": f"生成 {request.image_count} 张{_task_kind_from_type(task_type)}结果。",
        "results": results,
    }
    existing_versions.insert(0, version)
    task = _find_task(task_id)
    if task:
        task["status"] = "completed"
        task["updated_at"] = version["created_at"]
    _save_store()
    return {"ok": True, "data": deepcopy(version)}


def _payload_with_task_defaults(payload: dict[str, Any]) -> dict[str, Any]:
    task_id = str(payload.get("task_id") or "")
    if not task_id:
        return payload

    task = _find_task(task_id)
    if not task:
        raise KeyError(f"Task not found: {task_id}")

    merged = {key: deepcopy(value) for key, value in task.items() if key not in {"id", "created_at", "updated_at"}}
    merged.update(payload)
    return merged


def _record_design_plan(payload: dict[str, Any], request: DesignRequest, plan: dict[str, Any]) -> dict[str, Any]:
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_id = str(payload.get("task_id") or "")
    if task_id and not _find_task(task_id):
        raise KeyError(f"Task not found: {task_id}")
    if not task_id:
        task_id = create_task({**payload, "task_type": task_type})["data"]["id"]

    existing_versions = MOCK_VERSIONS.setdefault(task_id, [])
    version_number = len(existing_versions) + 1
    created_at = _now_iso()
    version = {
        "id": f"ver-{task_id}-plan-v{version_number}",
        "task_id": task_id,
        "version": version_number,
        "status": "planning",
        "cover_url": "",
        "download_url": "",
        "created_at": created_at,
        "summary": f"已生成{_task_kind_from_type(task_type)}设计方案。",
        "plan": deepcopy(plan),
    }
    existing_versions.insert(0, version)

    task = _find_task(task_id)
    if task:
        task["status"] = "planning"
        task["updated_at"] = created_at
        task["latest_plan"] = deepcopy(plan)
    _save_store()
    return version


def _resolve_mode(requested_mode: str | None = None) -> str:
    load_dotenv()
    mode = (requested_mode or os.environ.get("CREWAI_MODE", "mock")).strip().lower()
    if mode not in {"mock", "real", "auto"}:
        raise ValueError("CREWAI_MODE must be one of: mock, real, auto")
    if mode == "auto":
        return "real" if crewai_available() and _has_any_env(LLM_KEY_ENV_NAMES) else "mock"
    return mode


def _normalize_list(value: Any, fallback: list[str]) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [line.strip("-*• \t") for line in value.splitlines() if line.strip()]
    return fallback


def _normalize_task_type(task_type: str, task_kind: str = "") -> str:
    normalized = (task_type or "").strip().lower()
    if normalized in TASK_TYPES:
        return normalized
    kind = (task_kind or "").strip()
    if kind in {"主图", "主图任务"}:
        return "hero"
    if kind in {"详情", "详情图", "详情图任务"}:
        return "detail"
    if kind in {"复刻", "复刻任务"}:
        return "replica"
    return "hero"


def _task_kind_from_type(task_type: str) -> str:
    return {"hero": "主图", "detail": "详情图", "replica": "复刻"}.get(task_type, "主图")


def _dimensions_for_ratio(ratio: str) -> tuple[int, int]:
    if ratio == "3:4":
        return (1200, 1600)
    if ratio == "4:5":
        return (1200, 1500)
    if ratio == "16:9":
        return (1600, 900)
    return (1200, 1200)


def _find_task(task_id: str) -> dict[str, Any] | None:
    return next((task for task in MOCK_TASKS if task["id"] == task_id), None)


def _find_template(template_id: str) -> dict[str, Any] | None:
    return next((template for template in MOCK_TEMPLATES if template["id"] == template_id), None)


def _with_task_summary(task: dict[str, Any]) -> dict[str, Any]:
    versions = MOCK_VERSIONS.get(task["id"], [])
    latest = versions[0] if versions else None
    task["status_label"] = TASK_STATUS.get(task["status"], task["status"])
    task["type_label"] = TASK_TYPES.get(task["task_type"], {}).get("label", task["task_type"])
    task["latest_version"] = latest
    task["version_count"] = len(versions)
    task["download_url"] = latest.get("download_url") if latest else ""
    task["cover_url"] = latest.get("cover_url") if latest else ""
    return task


def build_mock_plan(request: DesignRequest) -> DesignPlan:
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_kind = _task_kind_from_type(task_type)
    selling_point = request.product_info.strip().splitlines()[0] if request.product_info.strip() else "商品核心卖点"
    layout_by_type = {
        "hero": [
            {"name": "主视觉", "description": "商品居中占画面 62%，背景干净，保留移动端裁切安全区。"},
            {"name": "利益点", "description": "顶部短句突出核心卖点，底部补充规格或平台权益。"},
        ],
        "detail": [
            {"name": "首屏", "description": "大标题承接购买理由，右侧展示商品或使用场景。"},
            {"name": "卖点模块", "description": "按功能、材质、场景拆成 3-5 个连续模块。"},
        ],
        "replica": [
            {"name": "构图迁移", "description": "保留参考图主体比例、机位和光影方向。"},
            {"name": "合规替换", "description": "替换为目标商品，不复刻品牌 Logo、人物肖像或受限元素。"},
        ],
    }
    prompt_hint = ""
    template = _find_template(request.template_id)
    if template:
        prompt_hint = template["prompt_hint"]

    return DesignPlan(
        title=f"{request.product_name} {request.platform}{task_kind}设计方案",
        agents=AGENTS,
        strategy=[
            f"突出“{selling_point}”，优先展示商品主体和购买利益点。",
            f"按 {request.platform} 电商视觉规范组织文案层级，比例 {request.ratio}，分辨率 {request.resolution}。",
            request.design_prompt or prompt_hint or "采用高转化结构：干净背景、强光影、卖点标签、低噪声版式。",
        ],
        prompt=(
            f"高质感电商{task_kind}，商品主体清晰，棚拍柔光，"
            f"{request.platform}平台风格，{request.language}文案，{request.model}模型"
        ),
        checklist=[
            "商品主体清晰且不被文案遮挡",
            "卖点文字可读，适配移动端缩略图",
            "无平台禁用词和过度营销表达",
            "图片数量、比例、分辨率符合任务配置",
        ],
        mode="mock",
        status="ok",
        layouts=layout_by_type[task_type],
        copy_blocks=[
            {"role": "headline", "text": selling_point[:18]},
            {"role": "support", "text": f"适配{request.platform}，支持{request.resolution}交付"},
        ],
        negative_prompt="低清晰度、文字变形、商品遮挡、错误 Logo、过度锐化、杂乱背景",
    )


def build_real_crew(request: DesignRequest) -> Any:
    """Create a real CrewAI crew when the dependency is available.

    This remains isolated so the mock API can run without CrewAI installed.
    In production, expand these agents and plug image generation/storage after
    the design-plan step while preserving the public API contract.
    """
    try:
        from crewai import Agent, Crew, Task  # type: ignore
    except ModuleNotFoundError as exc:
        raise RuntimeError("CrewAI is not installed. Install `crewai` to run the real crew.") from exc
    if not _has_any_env(LLM_KEY_ENV_NAMES):
        raise RuntimeError("Real CrewAI mode requires OPENAI_API_KEY or DASHSCOPE_API_KEY on the backend.")

    analyst = Agent(
        role="商品洞察 Agent",
        goal="提炼商品卖点、适用人群和高转化表达",
        backstory="你是熟悉电商主图、详情页和参考图复刻策略的商品分析师。",
    )
    designer = Agent(
        role="视觉策略 Agent",
        goal="输出可执行的电商视觉方案、版式模块和图片生成提示词",
        backstory="你擅长将商品信息转化为平台适配的视觉布局。",
    )
    qa = Agent(
        role="质检 Agent",
        goal="检查平台规则、画面完整性、参考图合规和交付清单",
        backstory="你负责让生成方案可交付、可复用、可下载。",
    )
    task = Task(
        description=(
            "为以下电商设计需求生成稳定 JSON 方案。"
            f"需求：{json.dumps(asdict(request), ensure_ascii=False)}"
        ),
        expected_output=(
            "只输出 JSON，不要 Markdown。字段：title:string, agents:string[], "
            "strategy:string[], prompt:string, checklist:string[], layouts:object[], "
            "copy_blocks:object[], negative_prompt:string。"
        ),
        agent=designer,
        context=[
            Task(
                description=f"分析商品卖点、任务类型和平台规则：{asdict(request)}",
                expected_output="商品卖点、目标人群、平台注意事项",
                agent=analyst,
            )
        ],
    )
    qa_task = Task(
        description="检查方案是否满足电商平台生成和交付要求，并保持同一 JSON 结构。",
        expected_output="只输出最终 JSON：title, agents, strategy, prompt, checklist, layouts, copy_blocks, negative_prompt。",
        agent=qa,
        context=[task],
    )
    return Crew(agents=[analyst, designer, qa], tasks=[task, qa_task])


def _coerce_request(payload: dict[str, Any], require_product_info: bool = True) -> DesignRequest:
    image_count = int(payload.get("image_count", 8))
    if image_count < 1 or image_count > 24:
        raise ValueError("image_count must be between 1 and 24")

    asset_ids = payload.get("asset_ids")
    if not isinstance(asset_ids, list):
        asset_ids = []

    task_kind = str(payload.get("task_kind", "")).strip()
    task_type = _normalize_task_type(str(payload.get("task_type", "")).strip(), task_kind)
    request = DesignRequest(
        product_name=str(payload.get("product_name", "未命名商品")).strip() or "未命名商品",
        product_info=str(payload.get("product_info", "")).strip(),
        design_prompt=str(payload.get("design_prompt", "")).strip(),
        task_kind=task_kind or _task_kind_from_type(task_type),
        task_type=task_type,
        platform=str(payload.get("platform", "天猫")).strip() or "天猫",
        ratio=str(payload.get("ratio", "1:1")).strip() or "1:1",
        resolution=str(payload.get("resolution", "2K")).strip() or "2K",
        image_count=image_count,
        language=str(payload.get("language", "中文")).strip() or "中文",
        model=str(payload.get("model", "IMG-2")).strip() or "IMG-2",
        template_id=str(payload.get("template_id", "")).strip(),
        asset_ids=[str(asset_id) for asset_id in asset_ids if str(asset_id).strip()],
    )
    if require_product_info and not request.product_info:
        raise ValueError("product_info is required")
    return request


def _parse_real_output(raw_output: str, fallback: DesignPlan) -> DesignPlan:
    try:
        parsed = json.loads(raw_output)
    except json.JSONDecodeError:
        parsed = {}

    return DesignPlan(
        title=str(parsed.get("title") or fallback.title),
        agents=_normalize_list(parsed.get("agents"), fallback.agents),
        strategy=_normalize_list(parsed.get("strategy"), fallback.strategy),
        prompt=str(parsed.get("prompt") or fallback.prompt),
        checklist=_normalize_list(parsed.get("checklist"), fallback.checklist),
        mode="real",
        status="ok",
        layouts=parsed.get("layouts") if isinstance(parsed.get("layouts"), list) else fallback.layouts,
        copy_blocks=parsed.get("copy_blocks") if isinstance(parsed.get("copy_blocks"), list) else fallback.copy_blocks,
        negative_prompt=str(parsed.get("negative_prompt") or fallback.negative_prompt),
        raw_output=raw_output if not parsed else "",
    )


def create_design_plan(payload: dict[str, Any], mode: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    payload = _payload_with_task_defaults(payload)
    request = _coerce_request(payload)
    resolved_mode = _resolve_mode(mode)
    fallback = build_mock_plan(request)

    if resolved_mode == "mock":
        plan = asdict(fallback)
        version = _record_design_plan(payload, request, plan)
        plan["task_id"] = version["task_id"]
        plan["version_id"] = version["id"]
        plan["version"] = version["version"]
        return plan

    crew = build_real_crew(request)
    raw_result = crew.kickoff()
    raw_output = str(raw_result)
    plan = asdict(_parse_real_output(raw_output, fallback))
    version = _record_design_plan(payload, request, plan)
    plan["task_id"] = version["task_id"]
    plan["version_id"] = version["id"]
    plan["version"] = version["version"]
    return plan


if __name__ == "__main__":
    sample = create_design_plan(
        {
            "product_name": "便携咖啡机",
            "product_info": "一键萃取，适合办公室和露营",
            "design_prompt": "科技感、清爽、高端",
            "platform": "天猫",
            "task_type": "hero",
        }
    )
    for key, value in sample.items():
        print(f"{key}: {value}")
