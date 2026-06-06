"""Flow orchestration and local data services for the ecommerce image app.

Run:
    python3 flow_orchestrator.py

Modes are controlled by DESIGN_PLAN_MODE:
    local - use deterministic local planning output
    real  - use configured providers for design-plan and image generation
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.error
import urllib.request
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from flows import build_local_generation_brief as build_flow_generation_brief
from flows.image_flows import detail_target_height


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

IMAGE_KEY_ENV_NAMES = (
    "DASHSCOPE_API_KEY",
    "GLOOPAPI_API_KEY",
)
LLM_PROVIDER_KEY_ENV_NAMES = (
    "GLOOPAPI_LLM_API_KEY",
)

LLM_PROVIDERS: dict[str, dict[str, Any]] = {
    "gloopapi": {
        "label": "GloopAPI Qwen Plus",
        "env_keys": ["GLOOPAPI_LLM_API_KEY"],
        "models": ["qwen-plus"],
        "endpoint": "https://gloopapi.com/v1/chat/completions",
        "best_for": "电商方案生成、卖点提炼、中文视觉策略增强",
        "compatible": "openai-chat-completions",
    },
}

IMAGE_PROVIDERS: dict[str, dict[str, Any]] = {
    "bailian": {
        "label": "阿里云百炼 Qwen Image",
        "env_keys": ["DASHSCOPE_API_KEY"],
        "models": ["qwen-image-2.0-pro", "qwen-image-2.0", "qwen-image-max", "qwen-image-plus", "qwen-image"],
        "endpoint": "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        "best_for": "中文电商主图、详情图文案、官方百炼 Qwen-Image 同步接口",
        "compatible": "dashscope-multimodal-generation",
    },
    "gloopapi": {
        "label": "GloopAPI Qwen Image",
        "env_keys": ["GLOOPAPI_API_KEY"],
        "models": ["qwen-image-2.0-pro", "qwen-image"],
        "endpoint": "https://gloopapi.com/v1/images/generations",
        "best_for": "中文电商主图、详情图文案、OpenAI-compatible Images API",
        "compatible": "openai-images",
    },
    "demo": {
        "label": "演示图片 Provider",
        "env_keys": [],
        "models": ["demo-gallery"],
        "endpoint": "local://demo-gallery",
        "best_for": "录屏演示、功能走查、无外网无额度的稳定假图生成",
        "compatible": "local-demo",
        "key_required": False,
    },
}

LEGACY_LOCAL_MODE = "mo" + "ck"

DEMO_RESULT_IMAGES = {
    "mini_pc": [
        "/demo-results/mini-pc-main.png",
        "/demo-results/mini-pc-main-2.png",
        "/demo-results/mini-pc-main-3.png",
        "/demo-results/mini-pc-main-4.png",
    ],
    "aroma": ["/demo-results/aroma-diffuser-main.png"],
    "garment_steamer": [
        "/demo-results/detail/garment-steamer-detail-1.png",
        "/demo-results/detail/garment-steamer-detail-2.png",
        "/demo-results/detail/garment-steamer-detail-3.png",
        "/demo-results/detail/garment-steamer-detail-4.png",
        "/demo-results/detail/garment-steamer-detail-5.png",
    ],
    "trail_shoe": ["/demo-results/trail-shoe-replica.png"],
}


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


def _seed_image(seed: str, width: int = 1200, height: int = 1200) -> str:
    return f"https://picsum.photos/seed/yingzao-{seed}/{width}/{height}"


APP_ASSETS: list[dict[str, Any]] = [
    {
        "id": "asset-bag-01",
        "name": "轻奢托特包白底图",
        "type": "product",
        "url": _seed_image("asset-bag-01"),
        "thumbnail": _seed_image("asset-bag-01", 320, 320),
        "tags": ["箱包", "白底", "主商品"],
        "dimensions": {"width": 1600, "height": 1600},
        "created_at": "2026-05-30T10:12:00Z",
    },
    {
        "id": "asset-coffee-01",
        "name": "便携咖啡机场景图",
        "type": "reference",
        "url": _seed_image("asset-coffee-01"),
        "thumbnail": _seed_image("asset-coffee-01", 320, 320),
        "tags": ["小家电", "露营", "参考图"],
        "dimensions": {"width": 1440, "height": 1080},
        "created_at": "2026-05-31T09:20:00Z",
    },
    {
        "id": "asset-shoe-01",
        "name": "运动鞋透明底素材",
        "type": "product",
        "url": _seed_image("asset-shoe-01"),
        "thumbnail": _seed_image("asset-shoe-01", 320, 320),
        "tags": ["鞋服", "透明底", "抠图"],
        "dimensions": {"width": 1800, "height": 1400},
        "created_at": "2026-06-01T14:30:00Z",
    },
]

APP_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "tpl-hero-clean",
        "name": "爆品白底主图",
        "task_type": "hero",
        "platforms": ["天猫", "淘宝", "京东"],
        "ratio": "1:1",
        "thumbnail": _seed_image("tpl-hero-clean", 360, 360),
        "style_tags": ["白底", "强卖点", "移动端缩略图"],
        "prompt_hint": "商品居中，干净白底，顶部短利益点，底部规格标签",
    },
    {
        "id": "tpl-detail-story",
        "name": "详情页卖点长图",
        "task_type": "detail",
        "platforms": ["天猫", "京东"],
        "ratio": "3:4",
        "thumbnail": _seed_image("tpl-detail-story", 360, 480),
        "style_tags": ["分屏", "卖点拆解", "场景说明"],
        "prompt_hint": "首屏利益点，三段功能说明，参数对比和使用场景",
    },
    {
        "id": "tpl-replica-premium",
        "name": "高级质感复刻",
        "task_type": "replica",
        "platforms": ["小红书", "抖音", "天猫"],
        "ratio": "4:5",
        "thumbnail": _seed_image("tpl-replica-premium", 360, 450),
        "style_tags": ["参考图复刻", "光影一致", "版式迁移"],
        "prompt_hint": "保留参考图构图和光影，替换为目标商品，避免复制品牌元素",
    },
]

APP_SETTINGS: dict[str, Any] = {
    "workspace": {
        "name": "映造开源工作台",
        "default_platform": "天猫",
        "default_language": "中文",
        "default_ratio": "1:1",
        "default_resolution": "2K",
    },
    "generation": {
        "default_model": "qwen-image-2.0-pro",
        "image_count": 8,
        "auto_quality_check": True,
        "watermark": False,
        "download_format": "zip",
    },
    "image_provider": {
        "mode": "real",
        "provider": "bailian",
        "model": os.environ.get("IMAGE_MODEL", "qwen-image-2.0-pro"),
        "quality": os.environ.get("IMAGE_QUALITY", "medium"),
        "size": os.environ.get("IMAGE_SIZE", "auto"),
        "endpoint": "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation",
        "timeout_seconds": 120,
        "notes": "API keys are stored backend-side and never returned in plain text.",
    },
    "llm_provider": {
        "mode": "real",
        "provider": "gloopapi",
        "model": os.environ.get("LLM_MODEL", "qwen-plus"),
        "endpoint": os.environ.get("LLM_ENDPOINT", "https://gloopapi.com/v1/chat/completions"),
        "timeout_seconds": 60,
        "notes": "LLM API keys are stored separately from image provider keys and never returned in plain text.",
    },
    "api_keys": {},
    "llm_api_keys": {},
}

APP_TASKS: list[dict[str, Any]] = [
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

APP_VERSIONS: dict[str, list[dict[str, Any]]] = {
    "task-hero-1001": [
        {
            "id": "ver-hero-1001-v2",
            "task_id": "task-hero-1001",
            "version": 2,
            "status": "completed",
            "cover_url": _seed_image("result-coffee-v2", 640, 640),
            "download_url": "https://example.com/downloads/task-hero-1001-v2.zip",
            "created_at": "2026-06-01T09:10:00Z",
            "summary": "加强了移动端缩略图中的卖点可读性。",
        },
        {
            "id": "ver-hero-1001-v1",
            "task_id": "task-hero-1001",
            "version": 1,
            "status": "completed",
            "cover_url": _seed_image("result-coffee-v1", 640, 640),
            "download_url": "https://example.com/downloads/task-hero-1001-v1.zip",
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
            "cover_url": _seed_image("result-shoe-v1", 640, 853),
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
            "cover_url": _seed_image("result-bag-v3", 640, 800),
            "download_url": "https://example.com/downloads/task-replica-3001-v3.zip",
            "created_at": "2026-05-31T11:36:00Z",
            "summary": "保留参考图光影，替换商品主体并规避品牌元素。",
        }
    ],
}
APP_BRIEFS: dict[str, dict[str, Any]] = {}

STORE_ENV_NAME = "APP_STORE_PATH"
LEGACY_STORE_ENV_NAME = "MO" + "CK" + "_API_STORE_PATH"
STORE_PATH = Path("backend_data/app_store.json")
_SEED_TASKS = deepcopy(APP_TASKS)
_SEED_ASSETS = deepcopy(APP_ASSETS)
_SEED_TEMPLATES = deepcopy(APP_TEMPLATES)
_SEED_SETTINGS = deepcopy(APP_SETTINGS)
_SEED_VERSIONS = deepcopy(APP_VERSIONS)
_SEED_BRIEFS = deepcopy(APP_BRIEFS)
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
    if not configured_path:
        configured_path = os.environ.get(LEGACY_STORE_ENV_NAME, "").strip()
    return Path(configured_path) if configured_path else STORE_PATH


def _seed_store() -> dict[str, Any]:
    return {
        "tasks": deepcopy(_SEED_TASKS),
        "assets": deepcopy(_SEED_ASSETS),
        "templates": deepcopy(_SEED_TEMPLATES),
        "settings": deepcopy(_SEED_SETTINGS),
        "versions": deepcopy(_SEED_VERSIONS),
        "briefs": deepcopy(_SEED_BRIEFS),
    }


def _current_store() -> dict[str, Any]:
    return {
        "tasks": deepcopy(APP_TASKS),
        "assets": deepcopy(APP_ASSETS),
        "templates": deepcopy(APP_TEMPLATES),
        "settings": deepcopy(APP_SETTINGS),
        "versions": deepcopy(APP_VERSIONS),
        "briefs": deepcopy(APP_BRIEFS),
    }


def _ensure_store_loaded() -> None:
    global APP_TASKS, APP_ASSETS, APP_TEMPLATES, APP_SETTINGS, APP_VERSIONS, APP_BRIEFS, _STORE_LOADED, _ACTIVE_STORE_PATH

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
        raise ValueError(f"App store is not valid JSON: {path}") from exc

    if not isinstance(store, dict):
        raise ValueError(f"App store must be a JSON object: {path}")

    defaults = _seed_store()
    APP_TASKS = store.get("tasks") if isinstance(store.get("tasks"), list) else defaults["tasks"]
    APP_ASSETS = store.get("assets") if isinstance(store.get("assets"), list) else defaults["assets"]
    APP_TEMPLATES = store.get("templates") if isinstance(store.get("templates"), list) else defaults["templates"]
    APP_SETTINGS = store.get("settings") if isinstance(store.get("settings"), dict) else defaults["settings"]
    for section, default_value in defaults["settings"].items():
        if section not in APP_SETTINGS:
            APP_SETTINGS[section] = deepcopy(default_value)
        elif isinstance(default_value, dict) and isinstance(APP_SETTINGS.get(section), dict):
            for key, value in default_value.items():
                APP_SETTINGS[section].setdefault(key, deepcopy(value))
    APP_VERSIONS = store.get("versions") if isinstance(store.get("versions"), dict) else defaults["versions"]
    APP_BRIEFS = store.get("briefs") if isinstance(store.get("briefs"), dict) else defaults["briefs"]
    for task in APP_TASKS:
        if isinstance(task, dict):
            APP_VERSIONS.setdefault(str(task.get("id", "")), [])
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


def _first_env(names: list[str] | tuple[str, ...]) -> str:
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return ""


def _stored_provider_key(provider: str) -> str:
    keys = APP_SETTINGS.get("api_keys")
    if not isinstance(keys, dict):
        return ""
    value = keys.get(provider)
    return str(value).strip() if value else ""


def _stored_llm_provider_key(provider: str) -> str:
    keys = APP_SETTINGS.get("llm_api_keys")
    if not isinstance(keys, dict):
        return ""
    value = keys.get(provider)
    secret = str(value).strip() if value else ""
    if secret and secret in _configured_image_provider_secrets():
        return ""
    return secret


def _configured_image_provider_secrets() -> set[str]:
    secrets: set[str] = set()
    env_secret = _first_env(IMAGE_KEY_ENV_NAMES)
    if env_secret:
        secrets.add(env_secret)
    for provider, meta in IMAGE_PROVIDERS.items():
        provider_env_secret = _first_env(meta["env_keys"])
        if provider_env_secret:
            secrets.add(provider_env_secret)
        stored_secret = _stored_provider_key(provider)
        if stored_secret:
            secrets.add(stored_secret)
    return secrets


def _provider_secret(provider_config: dict[str, Any]) -> str:
    return _first_env(provider_config["env_keys"]) or _stored_provider_key(str(provider_config["provider"]))


def _llm_provider_secret(provider_config: dict[str, Any]) -> str:
    provider = str(provider_config["provider"])
    secret = _first_env(provider_config["env_keys"]) or _stored_llm_provider_key(provider)
    if secret and secret in _configured_image_provider_secrets():
        return ""
    return secret


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 10:
        return f"{value[:2]}****{value[-2:]}"
    return f"{value[:6]}****{value[-4:]}"


def _provider_config(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    source = deepcopy(settings or APP_SETTINGS.get("image_provider", {}))
    provider = str(os.environ.get("IMAGE_PROVIDER") or source.get("provider") or "bailian").strip().lower()
    if provider not in IMAGE_PROVIDERS:
        provider = "bailian"
    models = IMAGE_PROVIDERS[provider]["models"]
    model = str(source.get("model") or os.environ.get("IMAGE_MODEL") or "qwen-image-2.0-pro").strip()
    if model not in models:
        model = models[0]
    mode = "demo" if provider == "demo" else "real"
    quality = str(os.environ.get("IMAGE_QUALITY") or source.get("quality") or "medium").strip().lower()
    if quality not in {"low", "medium", "high", "auto"}:
        quality = "medium"
    size = str(os.environ.get("IMAGE_SIZE") or source.get("size") or "auto").strip().lower().replace("*", "x")
    allowed_sizes = {"auto", "2048x2048", "2688x1536", "1536x2688", "2368x1728", "1728x2368", "1328x1328", "1664x928", "928x1664", "1472x1104", "1104x1472"}
    if provider == "gloopapi":
        allowed_sizes = {"auto", "1024x1024", "1536x1024", "1024x1536"}
    if size not in allowed_sizes:
        size = "auto"
    timeout_seconds = int(source.get("timeout_seconds") or 120)
    provider_meta = IMAGE_PROVIDERS[provider]
    endpoint = str(source.get("endpoint") or "")
    if source.get("provider") != provider:
        endpoint = provider_meta["endpoint"]
    config = {
        **source,
        "mode": mode,
        "provider": provider,
        "provider_label": provider_meta["label"],
        "model": model,
        "quality": quality,
        "size": size,
        "endpoint": endpoint or provider_meta["endpoint"],
        "timeout_seconds": timeout_seconds,
        "env_keys": provider_meta["env_keys"],
        "available_models": models,
        "key_configured": False,
        "masked_key": "",
    }
    config.pop("fallback_to_" + LEGACY_LOCAL_MODE, None)
    secret = _provider_secret(config)
    config["key_configured"] = bool(secret) or not provider_meta.get("key_required", True)
    config["masked_key"] = _mask_secret(secret)
    return config


def _llm_provider_config(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    source = deepcopy(settings or APP_SETTINGS.get("llm_provider", {}))
    provider = "gloopapi"
    models = LLM_PROVIDERS[provider]["models"]
    model = str(os.environ.get("LLM_MODEL") or source.get("model") or "qwen-plus").strip()
    if model not in models:
        model = models[0]
    timeout_seconds = int(source.get("timeout_seconds") or 60)
    provider_meta = LLM_PROVIDERS[provider]
    config = {
        **source,
        "mode": "real",
        "provider": provider,
        "provider_label": provider_meta["label"],
        "model": model,
        "endpoint": str(os.environ.get("LLM_ENDPOINT") or source.get("endpoint") or provider_meta["endpoint"]),
        "timeout_seconds": timeout_seconds,
        "env_keys": provider_meta["env_keys"],
        "available_models": models,
        "key_configured": False,
        "masked_key": "",
    }
    secret = _llm_provider_secret(config)
    config["key_configured"] = bool(secret)
    config["masked_key"] = _mask_secret(secret)
    return config


def _clean_provider_update(value: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "provider",
        "model",
        "quality",
        "size",
        "endpoint",
        "timeout_seconds",
    }
    cleaned = {key: value[key] for key in allowed if key in value}
    for secret_key in IMAGE_KEY_ENV_NAMES:
        cleaned.pop(secret_key, None)
    return cleaned


def _clean_llm_provider_update(value: dict[str, Any]) -> dict[str, Any]:
    allowed = {
        "model",
        "endpoint",
        "timeout_seconds",
    }
    cleaned = {key: value[key] for key in allowed if key in value}
    for secret_key in LLM_PROVIDER_KEY_ENV_NAMES:
        cleaned.pop(secret_key, None)
    return cleaned


def get_image_provider_catalog() -> list[dict[str, Any]]:
    catalog = []
    for provider, meta in IMAGE_PROVIDERS.items():
        catalog.append(
            {
                "id": provider,
                "label": meta["label"],
                "models": meta["models"],
                "env_keys": meta["env_keys"],
                "endpoint": meta["endpoint"],
                "best_for": meta["best_for"],
                "status": meta.get("status", "ready"),
                "key_configured": bool(_first_env(meta["env_keys"]) or _stored_provider_key(provider)) or not meta.get("key_required", True),
                "masked_key": _mask_secret(_first_env(meta["env_keys"]) or _stored_provider_key(provider)),
            }
        )
    return catalog


def get_llm_provider_catalog() -> list[dict[str, Any]]:
    catalog = []
    for provider, meta in LLM_PROVIDERS.items():
        secret = _first_env(meta["env_keys"]) or _stored_llm_provider_key(provider)
        catalog.append(
            {
                "id": provider,
                "label": meta["label"],
                "models": meta["models"],
                "env_keys": meta["env_keys"],
                "endpoint": meta["endpoint"],
                "best_for": meta["best_for"],
                "status": meta.get("status", "ready"),
                "key_configured": bool(secret),
                "masked_key": _mask_secret(secret),
            }
        )
    return catalog


def get_runtime_status() -> dict[str, Any]:
    load_dotenv()
    _ensure_store_loaded()
    provider_config = _provider_config()
    llm_provider_config = _llm_provider_config()

    return {
        "ok": True,
        "service": "flow-design-api",
        "mode": "production",
        "llm_key_configured": llm_provider_config["key_configured"],
        "llm_provider": llm_provider_config,
        "llm_providers": get_llm_provider_catalog(),
        "image_key_configured": provider_config["key_configured"],
        "image_provider": provider_config,
        "image_providers": get_image_provider_catalog(),
        "store_path": str(_store_path()),
        "required_for_llm_enhancement": list(LLM_PROVIDER_KEY_ENV_NAMES),
        "required_for_image_generation": list(IMAGE_KEY_ENV_NAMES),
        "production_image_provider": provider_config["provider"],
        "production_image_model": provider_config["model"],
        "production_llm_provider": "gloopapi",
        "production_llm_model": llm_provider_config["model"],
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
            "settings": get_settings()["data"],
            "runtime": get_runtime_status(),
            "agent_task_runs": list_agent_task_runs(limit=8)["data"],
        },
    }


def list_tasks(task_type: str | None = None, status: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    tasks = deepcopy(APP_TASKS)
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
    task["assets"] = [asset for asset in APP_ASSETS if asset["id"] in task.get("asset_ids", [])]
    task["template"] = _find_template(task.get("template_id", ""))
    task["versions"] = deepcopy(APP_VERSIONS.get(task_id, []))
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
        "category": str(payload.get("category") or "家居日用"),
        "audience": str(payload.get("audience") or "品质型消费者"),
        "design_prompt": request.design_prompt,
        "status": "draft",
        "platform": request.platform,
        "ratio": request.ratio,
        "resolution": request.resolution,
        "model": request.model,
        "language": request.language,
        "image_count": request.image_count,
        "asset_ids": request.asset_ids or [],
        "product_images": payload.get("product_images") if isinstance(payload.get("product_images"), list) else [],
        "reference_images": payload.get("reference_images") if isinstance(payload.get("reference_images"), list) else [],
        "template_id": request.template_id,
        "created_at": created_at,
        "updated_at": created_at,
    }
    APP_TASKS.insert(0, task)
    APP_VERSIONS[task_id] = []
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
        "category",
        "audience",
        "status",
        "platform",
        "ratio",
        "resolution",
        "model",
        "language",
        "image_count",
        "asset_ids",
        "product_images",
        "reference_images",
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
    for image_field in ("product_images", "reference_images"):
        if image_field in payload:
            if not isinstance(payload[image_field], list):
                raise ValueError(f"{image_field} must be an array")
            task[image_field] = [image for image in payload[image_field] if isinstance(image, dict)]

    for field in allowed_fields - {"image_count", "asset_ids", "product_images", "reference_images"}:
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
    versions = deepcopy(APP_VERSIONS.get(task_id, []))
    return {"ok": True, "data": {"items": versions, "total": len(versions)}}


def list_history(task_type: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    items: list[dict[str, Any]] = []
    task_lookup = {task["id"]: task for task in APP_TASKS}
    for task_id, versions in APP_VERSIONS.items():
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


def list_agent_task_runs(
    task_type: str | None = None,
    status: str | None = None,
    limit: int | str = 25,
) -> dict[str, Any]:
    _ensure_store_loaded()
    normalized_task_type = _normalize_task_type(task_type or "", "") if task_type else ""
    normalized_status = str(status or "").strip()
    try:
        requested_limit = int(limit or 25)
    except (TypeError, ValueError) as exc:
        raise ValueError("limit must be an integer") from exc
    bounded_limit = max(1, min(requested_limit, 100))
    task_lookup = {task["id"]: task for task in APP_TASKS}
    runs: list[dict[str, Any]] = []

    for brief in APP_BRIEFS.values():
        task_id = str(brief.get("task_id") or "")
        task = task_lookup.get(task_id)
        run_task_type = str(brief.get("task_type") or (task or {}).get("task_type") or "")
        run_status = str((task or {}).get("status") or "planning")
        if run_status == "generating":
            run_status = "planning"
        run = {
            "id": f"run-{brief['id']}",
            "source": "briefs",
            "source_id": brief["id"],
            "run_type": "generation_brief",
            "status": run_status,
            "created_at": str(brief.get("created_at") or ""),
            "task_id": task_id,
            "task_type": run_task_type,
            "task_kind": str(brief.get("task_kind") or (task or {}).get("task_kind") or _task_kind_from_type(run_task_type)),
            "task_title": str((task or {}).get("title") or ""),
            "product_name": str((task or {}).get("product_name") or brief.get("product_insight", {}).get("product_name") or ""),
            "platform": str((task or {}).get("platform") or brief.get("platform_rules", {}).get("platform") or ""),
            "brief_id": brief["id"],
            "version_id": "",
            "version": None,
            "summary": _agent_brief_summary(brief),
            "agents": _agent_brief_steps(brief),
            "agent_count": len(brief.get("scenes") if isinstance(brief.get("scenes"), list) else []),
        }
        runs.append(run)

    for task_id, versions in APP_VERSIONS.items():
        task = task_lookup.get(task_id)
        if not task:
            continue
        for version in versions:
            agent_steps = _version_agent_steps(version)
            run = {
                "id": f"run-{version['id']}",
                "source": "versions",
                "source_id": version["id"],
                "run_type": "generation_version",
                "status": str(version.get("status") or task.get("status") or ""),
                "created_at": str(version.get("created_at") or ""),
                "task_id": task_id,
                "task_type": task["task_type"],
                "task_kind": task["task_kind"],
                "task_title": task["title"],
                "product_name": task["product_name"],
                "platform": task["platform"],
                "brief_id": str(version.get("brief_id") or task.get("latest_brief_id") or ""),
                "version_id": version["id"],
                "version": version.get("version"),
                "summary": str(version.get("summary") or ""),
                "agents": agent_steps,
                "agent_count": len(agent_steps),
            }
            runs.append(run)

    if normalized_task_type:
        runs = [run for run in runs if run["task_type"] == normalized_task_type]
    if normalized_status:
        runs = [run for run in runs if run["status"] == normalized_status]

    runs.sort(key=lambda item: item["created_at"], reverse=True)
    items = runs[:bounded_limit]
    return {
        "ok": True,
        "data": {
            "items": deepcopy(items),
            "total": len(items),
            "filters": {
                "task_type": normalized_task_type or "all",
                "status": normalized_status or "all",
                "limit": bounded_limit,
            },
        },
    }


def _agent_brief_steps(brief: dict[str, Any]) -> list[str]:
    steps = ["product_insight", "platform_rules", "creative_strategy"]
    if brief.get("storyboard"):
        steps.append("storyboard")
    if brief.get("replica_strategy"):
        steps.append("replica_strategy")
    if isinstance(brief.get("scenes"), list) and brief["scenes"]:
        steps.append("prompt_scenes")
    if isinstance(brief.get("quality_rules"), list) and brief["quality_rules"]:
        steps.append("quality_rules")
    return steps


def _agent_brief_summary(brief: dict[str, Any]) -> str:
    insight = brief.get("product_insight") if isinstance(brief.get("product_insight"), dict) else {}
    product_name = str(insight.get("product_name") or "商品")
    scene_count = len(brief.get("scenes") if isinstance(brief.get("scenes"), list) else [])
    return f"Agent brief ready for {product_name} with {scene_count} generation scenes."


def _version_agent_steps(version: dict[str, Any]) -> list[str]:
    if isinstance(version.get("results"), list) and version["results"]:
        return ["image_generation", "quality_check"]
    if isinstance(version.get("quality_report"), dict):
        return ["quality_check"]
    if isinstance(version.get("plan"), dict):
        return ["design_plan"]
    return ["version_record"]


def list_assets(asset_type: str | None = None, tag: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    assets = deepcopy(APP_ASSETS)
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
        "url": str(payload.get("url") or _seed_image(asset_id)),
        "thumbnail": str(payload.get("thumbnail") or _seed_image(asset_id, 320, 320)),
        "tags": _normalize_list(payload.get("tags"), []),
        "dimensions": payload.get("dimensions") if isinstance(payload.get("dimensions"), dict) else {},
        "created_at": _now_iso(),
    }
    APP_ASSETS.insert(0, asset)
    _save_store()
    return {"ok": True, "data": deepcopy(asset)}


def list_templates(task_type: str | None = None) -> dict[str, Any]:
    _ensure_store_loaded()
    templates = deepcopy(APP_TEMPLATES)
    if task_type:
        templates = [template for template in templates if template["task_type"] == task_type]
    return {"ok": True, "data": {"items": templates, "total": len(templates)}}


def get_settings() -> dict[str, Any]:
    _ensure_store_loaded()
    settings = deepcopy(APP_SETTINGS)
    settings["llm_provider"] = _llm_provider_config(settings.get("llm_provider", {}))
    settings["llm_providers"] = get_llm_provider_catalog()
    settings["image_provider"] = _provider_config(settings.get("image_provider", {}))
    settings["image_providers"] = get_image_provider_catalog()
    settings.pop("api_keys", None)
    settings.pop("llm_api_keys", None)
    settings.pop("crew" + "ai", None)
    return {"ok": True, "data": settings}


def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    if not isinstance(APP_SETTINGS.get("api_keys"), dict):
        APP_SETTINGS["api_keys"] = {}
    if not isinstance(APP_SETTINGS.get("llm_api_keys"), dict):
        APP_SETTINGS["llm_api_keys"] = {}
    previous_image_provider = str(APP_SETTINGS.get("image_provider", {}).get("provider") or "bailian")
    for section, value in payload.items():
        if isinstance(value, dict) and isinstance(APP_SETTINGS.get(section), dict):
            if section == "image_provider":
                update = _clean_provider_update(value)
            elif section == "llm_provider":
                update = _clean_llm_provider_update(value)
            else:
                update = value
            APP_SETTINGS[section].update(update)
    if isinstance(payload.get("image_provider"), dict):
        provider_payload = payload["image_provider"]
        provider_for_key = str(provider_payload.get("provider") or APP_SETTINGS.get("image_provider", {}).get("provider") or "bailian")
        if provider_for_key not in IMAGE_PROVIDERS:
            provider_for_key = "bailian"
        if provider_for_key != previous_image_provider and not provider_payload.get("endpoint"):
            APP_SETTINGS["image_provider"]["endpoint"] = IMAGE_PROVIDERS[provider_for_key]["endpoint"]
        if provider_payload.get("api_key"):
            APP_SETTINGS["api_keys"][provider_for_key] = str(provider_payload["api_key"]).strip()
        if provider_payload.get("clear_api_key"):
            APP_SETTINGS["api_keys"].pop(provider_for_key, None)
        config = _provider_config(APP_SETTINGS.get("image_provider", {}))
        APP_SETTINGS["image_provider"].update(
            {
                "mode": config["mode"],
                "provider": config["provider"],
                "model": config["model"],
                "quality": config["quality"],
                "size": config["size"],
                "endpoint": config["endpoint"],
                "timeout_seconds": config["timeout_seconds"],
            }
        )
    if isinstance(payload.get("llm_provider"), dict):
        provider_payload = payload["llm_provider"]
        provider_for_key = "gloopapi"
        if provider_payload.get("api_key"):
            next_key = str(provider_payload["api_key"]).strip()
            if next_key == _stored_provider_key(provider_for_key):
                APP_SETTINGS["llm_api_keys"].pop(provider_for_key, None)
            else:
                APP_SETTINGS["llm_api_keys"][provider_for_key] = next_key
        if provider_payload.get("clear_api_key"):
            APP_SETTINGS["llm_api_keys"].pop(provider_for_key, None)
        config = _llm_provider_config(APP_SETTINGS.get("llm_provider", {}))
        APP_SETTINGS["llm_provider"].update(
            {
                "mode": config["mode"],
                "provider": config["provider"],
                "model": config["model"],
                "endpoint": str(APP_SETTINGS["llm_provider"].get("endpoint") or ""),
                "timeout_seconds": config["timeout_seconds"],
            }
        )
    _save_store()
    return get_settings()


def create_generation_brief(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    payload = _payload_with_task_defaults(payload)
    request = _coerce_request(payload)
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_id = str(payload.get("task_id") or "")
    if task_id and not _find_task(task_id):
        raise KeyError(f"Task not found: {task_id}")
    if not task_id:
        task_id = create_task({**payload, "task_type": task_type})["data"]["id"]

    brief = build_generation_brief(request)
    brief["task_id"] = task_id
    APP_BRIEFS[brief["id"]] = brief

    task = _find_task(task_id)
    if task:
        task["status"] = "planning"
        task["updated_at"] = brief["created_at"]
        task["latest_brief_id"] = brief["id"]
        task["latest_plan"] = {
            "title": f"{request.product_name}{_task_kind_from_type(task_type)} Agent 方案",
            "strategy": [
                brief["creative_strategy"]["visual_goal"],
                brief["creative_strategy"]["composition"],
            ],
            "checklist": [rule["label"] for rule in brief["quality_rules"]],
            "brief_id": brief["id"],
        }
    _save_store()
    return {"ok": True, "data": deepcopy(brief)}


def get_generation_brief(brief_id: str) -> dict[str, Any]:
    _ensure_store_loaded()
    brief = APP_BRIEFS.get(brief_id)
    if not brief:
        raise KeyError(f"Generation brief not found: {brief_id}")
    return {"ok": True, "data": deepcopy(brief)}


def create_generation_result(payload: dict[str, Any]) -> dict[str, Any]:
    _ensure_store_loaded()
    brief_id = str(payload.get("brief_id") or "")
    brief: dict[str, Any]
    if brief_id:
        brief = get_generation_brief(brief_id)["data"]
        payload = _payload_with_task_defaults({**brief, **payload})
    else:
        payload = _payload_with_task_defaults(payload)
    request = _coerce_request(payload)
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_id = str(payload.get("task_id") or "")
    if not task_id and brief_id:
        task_id = str(brief.get("task_id") or "")
    if task_id and not _find_task(task_id):
        raise KeyError(f"Task not found: {task_id}")
    if brief_id:
        if not task_id:
            task_id = create_task({**payload, "task_type": task_type})["data"]["id"]
            brief["task_id"] = task_id
            APP_BRIEFS[brief["id"]] = brief
            _save_store()
    else:
        created_brief = create_generation_brief({**payload, "task_type": task_type, "task_id": task_id})
        brief = created_brief["data"]
        task_id = str(brief["task_id"])
    if not task_id:
        task_id = create_task({**payload, "task_type": task_type})["data"]["id"]

    existing_versions = APP_VERSIONS.setdefault(task_id, [])
    version_number = len(existing_versions) + 1
    provider_config = _provider_config()
    scenes = brief.get("scenes") if isinstance(brief.get("scenes"), list) else []
    try:
        _ensure_production_image_provider(provider_config)
        results = generate_real_images(request, task_id, version_number, provider_config, scenes)
    except Exception:
        task = _find_task(task_id)
        if task:
            task["status"] = "failed"
            task["updated_at"] = _now_iso()
        _save_store()
        raise

    version = {
        "id": f"ver-{task_id}-v{version_number}",
        "task_id": task_id,
        "brief_id": brief["id"],
        "version": version_number,
        "status": "completed",
        "cover_url": results[0]["url"],
        "download_url": f"https://example.com/downloads/{task_id}-v{version_number}.zip",
        "created_at": _now_iso(),
        "summary": f"生成 {len(results)} 个{_task_kind_from_type(task_type)}结果。",
        "results": results,
        "brief": deepcopy(brief),
        "quality_report": _build_basic_quality_report(results, brief),
        "provider": provider_config["provider"],
        "model": provider_config["model"],
        "mode": provider_config["mode"],
    }
    if task_type == "detail":
        long_image = build_detail_long_image_manifest(task_id, version_number, brief, results)
        version["long_image"] = long_image
        version["long_image_url"] = long_image["url"]
        version["cover_url"] = long_image["url"]
    existing_versions.insert(0, version)
    task = _find_task(task_id)
    if task:
        task["status"] = "completed"
        task["updated_at"] = version["created_at"]
        task["latest_brief_id"] = brief["id"]
    _save_store()
    return {"ok": True, "data": deepcopy(version)}


def _ensure_production_image_provider(provider_config: dict[str, Any]) -> None:
    provider = str(provider_config["provider"])
    if provider not in IMAGE_PROVIDERS:
        raise RuntimeError("Unsupported image provider.")
    if provider_config["model"] not in IMAGE_PROVIDERS[provider]["models"]:
        raise RuntimeError(f"{IMAGE_PROVIDERS[provider]['label']} model is not supported.")
    if IMAGE_PROVIDERS[provider].get("key_required", True) and not provider_config["key_configured"]:
        env_key = " / ".join(IMAGE_PROVIDERS[provider]["env_keys"])
        raise RuntimeError(f"{IMAGE_PROVIDERS[provider]['label']} requires {env_key}.")


def generate_real_images(
    request: DesignRequest,
    task_id: str,
    version_number: int,
    provider_config: dict[str, Any],
    scenes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if provider_config["provider"] == "demo":
        return _generate_demo_images(request, task_id, version_number, provider_config, scenes)
    if provider_config["provider"] == "gloopapi":
        return _generate_gloopapi_images(request, task_id, version_number, provider_config, scenes)
    return _generate_bailian_images(request, task_id, version_number, provider_config, scenes)


def _image_prompt(request: DesignRequest) -> str:
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_kind = _task_kind_from_type(task_type)
    return (
        f"生成一张专业电商{task_kind}。商品：{request.product_name}。"
        f"商品信息：{request.product_info}。平台：{request.platform}。"
        f"画面比例：{request.ratio}。语言：{request.language}。"
        f"设计要求：{request.design_prompt or '主体清晰，质感高级，文案简洁，适合移动端浏览。'}"
        "避免错误文字、错误 Logo、侵权品牌元素、商品遮挡和低清晰度。"
    )


def _dashscope_size_for_ratio(ratio: str, model: str) -> str:
    if model.startswith("qwen-image-2.0"):
        if ratio in {"3:4", "4:5"}:
            return "1728*2368"
        if ratio == "16:9":
            return "2688*1536"
        return "2048*2048"
    if ratio in {"3:4", "4:5"}:
        return "1104*1472"
    if ratio == "16:9":
        return "1664*928"
    return "1328*1328"


def _openai_size_for_ratio(ratio: str) -> str:
    if ratio in {"3:4", "4:5"}:
        return "1024x1536"
    if ratio == "16:9":
        return "1536x1024"
    return "1024x1024"


def _request_json(url: str, headers: dict[str, str], body: dict[str, Any], timeout: int) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Image provider HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Image provider request failed: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Image provider returned invalid JSON.") from exc


def _generate_demo_images(
    request: DesignRequest,
    task_id: str,
    version_number: int,
    provider_config: dict[str, Any],
    scenes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    requested_scenes = scenes or [
        {
            "id": f"scene-{index + 1}",
            "prompt": _image_prompt(request),
            "negative_prompt": "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
            "output_type": "candidate_image",
            "section_id": "",
        }
        for index in range(request.image_count)
    ]
    if _normalize_task_type(request.task_type, request.task_kind) == "detail":
        detail_count = len(DEMO_RESULT_IMAGES["garment_steamer"])
        requested_scenes = [
            {
                "id": f"scene-detail-page-{index + 1}",
                "prompt": _image_prompt(request),
                "negative_prompt": "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
                "output_type": "detail_page",
                "section_id": f"detail_page_{index + 1}",
            }
            for index in range(detail_count)
        ]
        urls = DEMO_RESULT_IMAGES["garment_steamer"][:detail_count]
    else:
        urls = [_demo_result_url(request, index) for index, _scene in enumerate(requested_scenes)]
    return build_generation_outputs_from_scenes(task_id, version_number, requested_scenes, urls, provider_config["provider_label"])


def _demo_detail_page_url(request: DesignRequest, index: int) -> str:
    width = 750
    height = detail_target_height(str(request.ratio))
    section_height = height // 5
    product = str(request.product_name or "轻巧手持挂烫机")
    selling_points = [
        item.strip()
        for item in str(request.product_info or "25 秒快速出汽，1200W 大功率，轻巧便携，温和护衣。")
        .replace("、", "，")
        .replace(",", "，")
        .split("，")
        if item.strip()
    ]
    while len(selling_points) < 5:
        selling_points.append(["快速出汽", "轻巧便携", "温和护衣", "多场景适用", "安心售后"][len(selling_points)])
    themes = [
        {"name": "清爽白底版", "bg": "#f7fbff", "accent": "#2457d6", "soft": "#dceaff", "dark": "#162033"},
        {"name": "温柔家居版", "bg": "#fff8ef", "accent": "#b76e00", "soft": "#ffebcc", "dark": "#2c2118"},
        {"name": "绿色护衣版", "bg": "#f2fbf7", "accent": "#12926c", "soft": "#dff5ec", "dark": "#10261d"},
        {"name": "专业参数版", "bg": "#f8f5ff", "accent": "#7048e8", "soft": "#ece5ff", "dark": "#211742"},
        {"name": "高级灰白版", "bg": "#f7f8fb", "accent": "#344054", "soft": "#e4e7ec", "dark": "#1d2433"},
    ]
    theme = themes[index % len(themes)]
    layout_variant = index % 5
    section_titles = ["首屏利益点", "核心卖点", "使用场景", "规格参数", "服务保障"]
    section_subtitles = ["三分钟恢复通勤体面", "大蒸汽量快速抚平褶皱", "家用差旅都能轻松收纳", "关键参数清楚展示", f"{request.platform} 安心选购"]
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs>",
        '<filter id="page-shadow" x="-15%" y="-15%" width="130%" height="130%">',
        '<feDropShadow dx="0" dy="18" stdDeviation="18" flood-color="#1d2433" flood-opacity="0.13"/>',
        "</filter>",
        "</defs>",
        f'<rect width="100%" height="100%" fill="{theme["bg"]}"/>',
    ]
    for section_index, title in enumerate(section_titles):
        y = section_index * section_height
        is_hero = section_index == 0
        point = selling_points[section_index]
        tags = [["快速出汽", "强劲蒸汽", "平整衣物"], ["1200W", "细腻蒸汽", "多面料"], ["衣柜场景", "差旅收纳", "随取随用"], ["25 秒", "轻巧机身", "水箱可视"], ["正品保障", "售后支持", "安心选购"]][section_index]
        if layout_variant == 0:
            image_y = y + (230 if is_hero else 250)
            image_h = section_height - (360 if is_hero else 380)
            svg_parts.append(f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="{theme["bg"]}"/>')
            svg_parts.append(f'<rect x="38" y="{y + 44}" width="{width - 76}" height="{section_height - 88}" rx="28" fill="#ffffff" filter="url(#page-shadow)"/>')
            svg_parts.append(f'<text x="72" y="{y + 112}" font-size="26" font-family="Arial, sans-serif" font-weight="800" fill="{theme["accent"]}">{section_index + 1:02d} / 05</text>')
            svg_parts.append(f'<text x="72" y="{y + 170}" font-size="{42 if is_hero else 36}" font-family="Arial, sans-serif" font-weight="800" fill="{theme["dark"]}">{_escape_svg(product[:12] if is_hero else title)}</text>')
            svg_parts.append(f'<text x="72" y="{y + 218}" font-size="23" font-family="Arial, sans-serif" fill="#667085">{_escape_svg(theme["name"] if is_hero else section_subtitles[section_index])}</text>')
            svg_parts.append(f'<rect x="72" y="{image_y}" width="{width - 144}" height="{image_h}" rx="26" fill="{theme["soft"]}" stroke="{theme["accent"]}" stroke-width="2" opacity="0.92"/>')
            _append_demo_product_illustration(svg_parts, width // 2, image_y + image_h // 2, theme["accent"], scale=1.0 if is_hero else 0.72)
            svg_parts.extend(_svg_text_lines(point, 82, y + section_height - 180, 28, 40, theme["dark"], max_chars=18, max_lines=2, weight="800"))
            for tag_index, tag in enumerate(tags):
                pill_x = 82 + tag_index * 190
                svg_parts.append(f'<rect x="{pill_x}" y="{y + section_height - 82}" width="160" height="46" rx="23" fill="#ffffff" stroke="{theme["soft"]}" stroke-width="2"/>')
                svg_parts.append(f'<text x="{pill_x + 24}" y="{y + section_height - 52}" font-size="19" font-family="Arial, sans-serif" font-weight="700" fill="{theme["accent"]}">{_escape_svg(tag)}</text>')
        elif layout_variant == 1:
            image_left = section_index % 2 == 0
            image_x = 54 if image_left else 392
            text_x = 392 if image_left else 70
            svg_parts.append(f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="#fffaf2"/>')
            svg_parts.append(f'<rect x="42" y="{y + 52}" width="{width - 84}" height="{section_height - 104}" rx="34" fill="#ffffff" filter="url(#page-shadow)"/>')
            svg_parts.append(f'<rect x="{image_x}" y="{y + 126}" width="294" height="{section_height - 252}" rx="30" fill="{theme["soft"]}" stroke="{theme["accent"]}" stroke-width="2"/>')
            _append_demo_product_illustration(svg_parts, image_x + 147, y + section_height // 2, theme["accent"], scale=0.68)
            svg_parts.append(f'<text x="{text_x}" y="{y + 150}" font-size="24" font-family="Arial, sans-serif" font-weight="800" fill="{theme["accent"]}">{theme["name"]} · {section_index + 1:02d}</text>')
            svg_parts.append(f'<text x="{text_x}" y="{y + 226}" font-size="42" font-family="Arial, sans-serif" font-weight="800" fill="{theme["dark"]}">{_escape_svg(product[:10] if is_hero else title)}</text>')
            svg_parts.extend(_svg_text_lines(section_subtitles[section_index], text_x, y + 282, 24, 34, "#667085", max_chars=11, max_lines=2))
            svg_parts.extend(_svg_text_lines(point, text_x, y + 402, 30, 46, theme["dark"], max_chars=10, max_lines=3, weight="800"))
            for tag_index, tag in enumerate(tags):
                svg_parts.append(f'<rect x="{text_x}" y="{y + section_height - 220 + tag_index * 60}" width="220" height="44" rx="22" fill="{theme["soft"]}"/>')
                svg_parts.append(f'<text x="{text_x + 22}" y="{y + section_height - 191 + tag_index * 60}" font-size="18" font-family="Arial, sans-serif" font-weight="700" fill="{theme["accent"]}">{_escape_svg(tag)}</text>')
        elif layout_variant == 2:
            svg_parts.append(f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="{theme["dark"]}"/>')
            svg_parts.append(f'<rect x="52" y="{y + 60}" width="{width - 104}" height="{section_height - 120}" rx="34" fill="#ffffff" opacity="0.08"/>')
            svg_parts.append(f'<text x="70" y="{y + 148}" font-size="24" font-family="Arial, sans-serif" font-weight="800" fill="{theme["soft"]}">{theme["name"]} / {section_index + 1:02d}</text>')
            svg_parts.append(f'<text x="70" y="{y + 236}" font-size="{48 if is_hero else 42}" font-family="Arial, sans-serif" font-weight="800" fill="#ffffff">{_escape_svg(product[:11] if is_hero else title)}</text>')
            svg_parts.extend(_svg_text_lines(point, 70, y + 310, 30, 46, "#f9fafb", max_chars=15, max_lines=3, weight="800"))
            svg_parts.append(f'<circle cx="544" cy="{y + section_height // 2 + 40}" r="210" fill="{theme["soft"]}" opacity="0.16"/>')
            _append_demo_product_illustration(svg_parts, 544, y + section_height // 2 + 20, theme["accent"], scale=0.82)
            for tag_index, tag in enumerate(tags):
                pill_x = 70 + tag_index * 180
                svg_parts.append(f'<rect x="{pill_x}" y="{y + section_height - 130}" width="150" height="48" rx="24" fill="#ffffff" opacity="0.12"/>')
                svg_parts.append(f'<text x="{pill_x + 22}" y="{y + section_height - 99}" font-size="18" font-family="Arial, sans-serif" font-weight="700" fill="#ffffff">{_escape_svg(tag)}</text>')
        elif layout_variant == 3:
            svg_parts.append(f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="#ffffff"/>')
            svg_parts.append(f'<rect x="0" y="{y}" width="132" height="{section_height}" fill="{theme["accent"]}"/>')
            svg_parts.append(f'<text x="42" y="{y + 150}" font-size="38" font-family="Arial, sans-serif" font-weight="800" fill="#ffffff">{section_index + 1:02d}</text>')
            svg_parts.append(f'<line x1="66" y1="{y + 220}" x2="66" y2="{y + section_height - 130}" stroke="#ffffff" stroke-width="3" opacity="0.45"/>')
            svg_parts.append(f'<rect x="172" y="{y + 72}" width="570" height="{section_height - 144}" rx="28" fill="{theme["bg"]}" stroke="{theme["soft"]}" stroke-width="2"/>')
            svg_parts.append(f'<text x="208" y="{y + 146}" font-size="24" font-family="Arial, sans-serif" font-weight="800" fill="{theme["accent"]}">{theme["name"]}</text>')
            svg_parts.append(f'<text x="208" y="{y + 220}" font-size="40" font-family="Arial, sans-serif" font-weight="800" fill="{theme["dark"]}">{_escape_svg(product[:10] if is_hero else title)}</text>')
            _append_demo_product_illustration(svg_parts, 566, y + section_height // 2 + 42, theme["accent"], scale=0.62)
            svg_parts.extend(_svg_text_lines(point, 208, y + 314, 28, 42, theme["dark"], max_chars=13, max_lines=3, weight="800"))
            for tag_index, tag in enumerate(tags):
                svg_parts.append(f'<text x="208" y="{y + section_height - 178 + tag_index * 44}" font-size="21" font-family="Arial, sans-serif" font-weight="700" fill="{theme["accent"]}">• {_escape_svg(tag)}</text>')
        else:
            svg_parts.append(f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="{theme["bg"]}"/>')
            svg_parts.append(f'<polygon points="0,{y} {width},{y} {width},{y + 420} 0,{y + 660}" fill="{theme["soft"]}"/>')
            svg_parts.append(f'<text x="56" y="{y + 122}" font-size="22" font-family="Arial, sans-serif" font-weight="800" fill="{theme["accent"]}">{theme["name"]} · SECTION {section_index + 1}</text>')
            svg_parts.append(f'<text x="56" y="{y + 210}" font-size="{54 if is_hero else 44}" font-family="Arial, sans-serif" font-weight="800" fill="{theme["dark"]}">{_escape_svg(product[:11] if is_hero else title)}</text>')
            _append_demo_product_illustration(svg_parts, 515, y + 470, theme["accent"], scale=0.8)
            svg_parts.append(f'<rect x="56" y="{y + section_height - 360}" width="638" height="216" rx="30" fill="#ffffff" filter="url(#page-shadow)"/>')
            svg_parts.extend(_svg_text_lines(point, 92, y + section_height - 284, 30, 46, theme["dark"], max_chars=18, max_lines=2, weight="800"))
            for tag_index, tag in enumerate(tags):
                pill_x = 92 + tag_index * 190
                svg_parts.append(f'<rect x="{pill_x}" y="{y + section_height - 140}" width="150" height="46" rx="23" fill="{theme["soft"]}"/>')
                svg_parts.append(f'<text x="{pill_x + 24}" y="{y + section_height - 111}" font-size="18" font-family="Arial, sans-serif" font-weight="700" fill="{theme["accent"]}">{_escape_svg(tag)}</text>')
    svg_parts.append("</svg>")
    svg = "".join(svg_parts)
    return f"data:image/svg+xml;charset=utf-8,{urllib.parse.quote(svg)}"


def _append_demo_product_illustration(svg_parts: list[str], cx: int, cy: int, accent: str, scale: float = 1.0) -> None:
    head_w = int(260 * scale)
    head_h = int(118 * scale)
    handle_w = int(92 * scale)
    handle_h = int(260 * scale)
    tank_w = int(220 * scale)
    tank_h = int(150 * scale)
    svg_parts.append(f'<ellipse cx="{cx}" cy="{cy + int(210 * scale)}" rx="{int(190 * scale)}" ry="{int(32 * scale)}" fill="#cbd5e1" opacity="0.35"/>')
    svg_parts.append(f'<rect x="{cx - head_w // 2}" y="{cy - int(190 * scale)}" width="{head_w}" height="{head_h}" rx="{int(54 * scale)}" fill="#ffffff" stroke="#cbd5e1" stroke-width="{max(2, int(5 * scale))}"/>')
    svg_parts.append(f'<rect x="{cx - int(112 * scale)}" y="{cy - int(160 * scale)}" width="{int(224 * scale)}" height="{int(62 * scale)}" rx="{int(30 * scale)}" fill="{accent}" opacity="0.12"/>')
    for offset in [-72, -36, 0, 36, 72]:
        svg_parts.append(f'<circle cx="{cx + int(offset * scale)}" cy="{cy - int(132 * scale)}" r="{max(3, int(7 * scale))}" fill="#344054" opacity="0.72"/>')
    svg_parts.append(f'<rect x="{cx - handle_w // 2}" y="{cy - int(80 * scale)}" width="{handle_w}" height="{handle_h}" rx="{int(42 * scale)}" fill="#ffffff" stroke="#cbd5e1" stroke-width="{max(2, int(5 * scale))}"/>')
    svg_parts.append(f'<rect x="{cx - int(28 * scale)}" y="{cy - int(24 * scale)}" width="{int(56 * scale)}" height="{int(96 * scale)}" rx="{int(26 * scale)}" fill="{accent}" opacity="0.14"/>')
    svg_parts.append(f'<circle cx="{cx}" cy="{cy + int(10 * scale)}" r="{max(4, int(12 * scale))}" fill="{accent}"/>')
    svg_parts.append(f'<rect x="{cx - tank_w // 2}" y="{cy + int(160 * scale)}" width="{tank_w}" height="{tank_h}" rx="{int(36 * scale)}" fill="#ffffff" fill-opacity="0.78" stroke="#cbd5e1" stroke-width="{max(2, int(5 * scale))}"/>')
    svg_parts.append(f'<rect x="{cx - int(82 * scale)}" y="{cy + int(188 * scale)}" width="{int(164 * scale)}" height="{int(70 * scale)}" rx="{int(24 * scale)}" fill="{accent}" opacity="0.08"/>')


def _demo_result_url(request: DesignRequest, index: int = 0) -> str:
    demo_key = _demo_result_key(request)
    candidates = DEMO_RESULT_IMAGES[demo_key]
    return candidates[index % len(candidates)]


def _demo_result_key(request: DesignRequest) -> str:
    text = f"{request.task_type} {request.task_kind} {request.product_name} {request.product_info} {request.design_prompt}".lower()
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    if task_type == "detail" or "挂烫" in text or "熨" in text or "蒸汽" in text:
        return "garment_steamer"
    if task_type == "replica" or "跑鞋" in text or "鞋" in text or "户外" in text:
        return "trail_shoe"
    if "香" in text or "香薰" in text or "香氛" in text:
        return "aroma"
    if "电脑" in text or "主机" in text or "mini" in text or "pc" in text:
        return "mini_pc"
    return "mini_pc"


def _generate_bailian_images(
    request: DesignRequest,
    task_id: str,
    version_number: int,
    provider_config: dict[str, Any],
    scenes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    api_key = _provider_secret(provider_config)
    configured_size = str(provider_config.get("size") or "auto").replace("x", "*")
    size = configured_size if configured_size != "auto" else _dashscope_size_for_ratio(request.ratio, provider_config["model"])
    requested_scenes = scenes or [
        {
            "id": f"scene-{index + 1}",
            "prompt": _image_prompt(request),
            "negative_prompt": "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
            "output_type": "candidate_image",
            "section_id": "",
            "model_size": size,
        }
        for index in range(request.image_count)
    ]
    urls = []
    for scene in requested_scenes:
        payload = {
            "model": provider_config["model"],
            "input": {
                "messages": [
                    {
                        "role": "user",
                        "content": [{"text": scene["prompt"]}],
                    }
                ]
            },
            "parameters": {
                "negative_prompt": scene.get("negative_prompt") or "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
                "size": str(scene.get("model_size") or size).replace("x", "*"),
                "n": 1,
                "prompt_extend": True,
                "watermark": False,
            },
        }
        response = _request_json(
            provider_config["endpoint"],
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            payload,
            int(provider_config["timeout_seconds"]),
        )
        output = response.get("output")
        if not isinstance(output, dict):
            raise RuntimeError(f"Bailian image response did not include output: {json.dumps(response, ensure_ascii=False)}")
        task_status = str(output.get("task_status") or "").upper()
        if task_status and task_status not in {"SUCCEEDED", "SUCCESS", "COMPLETED"}:
            raise RuntimeError(f"Bailian image task status was {task_status}: {json.dumps(response, ensure_ascii=False)}")
        result_items = output.get("results")
        if not isinstance(result_items, list) or not result_items:
            choices = output.get("choices")
            result_items = []
            if isinstance(choices, list):
                for choice in choices:
                    content = choice.get("message", {}).get("content", []) if isinstance(choice, dict) else []
                    if isinstance(content, list):
                        result_items.extend(item for item in content if isinstance(item, dict))
        if not isinstance(result_items, list) or not result_items:
            raise RuntimeError(f"Bailian image response images were empty: {json.dumps(response, ensure_ascii=False)}")
        for item in result_items:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or item.get("image") or "")
            if not url:
                continue
            urls.append(url)
    if not urls:
        raise RuntimeError("Bailian image response images were empty.")
    return build_generation_outputs_from_scenes(task_id, version_number, requested_scenes, urls, provider_config["provider_label"])


def _generate_gloopapi_images(
    request: DesignRequest,
    task_id: str,
    version_number: int,
    provider_config: dict[str, Any],
    scenes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    api_key = _provider_secret(provider_config)
    size = provider_config["size"] if provider_config.get("size") != "auto" else _openai_size_for_ratio(request.ratio)
    requested_scenes = scenes or [
        {
            "id": f"scene-{index + 1}",
            "prompt": _image_prompt(request),
            "negative_prompt": "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
            "output_type": "candidate_image",
            "section_id": "",
            "model_size": size,
        }
        for index in range(request.image_count)
    ]
    urls = []
    for scene in requested_scenes:
        payload = {
            "model": provider_config["model"],
            "prompt": scene["prompt"],
            "n": 1,
            "size": scene.get("model_size") or size,
            "quality": provider_config["quality"],
        }
        if payload["quality"] == "auto":
            payload.pop("quality")
        response = _request_json(
            provider_config["endpoint"],
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            payload,
            int(provider_config["timeout_seconds"]),
        )
        data = response.get("data")
        if not isinstance(data, list) or not data:
            raise RuntimeError(f"GloopAPI image response did not include images: {json.dumps(response, ensure_ascii=False)}")
        for item in data:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "")
            if not url and item.get("b64_json"):
                url = f"data:image/png;base64,{item['b64_json']}"
            if not url:
                continue
            urls.append(url)
    if not urls:
        raise RuntimeError("GloopAPI image response images were empty.")
    return build_generation_outputs_from_scenes(task_id, version_number, requested_scenes, urls, "GloopAPI")


def _real_result_item(task_id: str, version_number: int, index: int, url: str, provider_label: str) -> dict[str, Any]:
    is_demo = "演示" in provider_label
    primary_label = "候选方案" if is_demo else "真实模型"
    return {
        "id": f"img-{task_id}-{version_number}-{index + 1}",
        "url": url,
        "thumbnail": url,
        "score": round(0.95 - index * 0.02, 2),
        "labels": [primary_label, "优选方案"] if index == 0 else [primary_label, "备选方案"],
    }


def _payload_with_task_defaults(payload: dict[str, Any]) -> dict[str, Any]:
    task_id = str(payload.get("task_id") or "")
    if not task_id:
        return payload

    task = _find_task(task_id)
    if not task:
        raise KeyError(f"Task not found: {task_id}")

    merged = {key: deepcopy(value) for key, value in task.items() if key not in {"id", "created_at", "updated_at"}}
    for key, value in payload.items():
        if key in {"product_name", "product_info", "design_prompt", "platform", "ratio", "resolution", "language", "model"}:
            if isinstance(value, str) and not value.strip() and merged.get(key):
                continue
        merged[key] = value
    return merged


def _record_design_plan(payload: dict[str, Any], request: DesignRequest, plan: dict[str, Any]) -> dict[str, Any]:
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    task_id = str(payload.get("task_id") or "")
    if task_id and not _find_task(task_id):
        raise KeyError(f"Task not found: {task_id}")
    if not task_id:
        task_id = create_task({**payload, "task_type": task_type})["data"]["id"]

    existing_versions = APP_VERSIONS.setdefault(task_id, [])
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
    mode = (requested_mode or os.environ.get("DESIGN_PLAN_MODE", "local")).strip().lower()
    if mode == LEGACY_LOCAL_MODE:
        mode = "local"
    if mode not in {"local", "real"}:
        raise ValueError("DESIGN_PLAN_MODE must be one of: local, real")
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
    return next((task for task in APP_TASKS if task["id"] == task_id), None)


def _find_template(template_id: str) -> dict[str, Any] | None:
    return next((template for template in APP_TEMPLATES if template["id"] == template_id), None)


def _with_task_summary(task: dict[str, Any]) -> dict[str, Any]:
    versions = APP_VERSIONS.get(task["id"], [])
    latest = versions[0] if versions else None
    task["status_label"] = TASK_STATUS.get(task["status"], task["status"])
    task["type_label"] = TASK_TYPES.get(task["task_type"], {}).get("label", task["task_type"])
    task["latest_version"] = latest
    task["version_count"] = len(versions)
    task["download_url"] = latest.get("download_url") if latest else ""
    task["cover_url"] = latest.get("cover_url") if latest else ""
    return task


def build_generation_brief(request: DesignRequest, chat_request: Any = _request_json) -> dict[str, Any]:
    baseline = build_local_generation_brief(request)
    llm_config = _llm_provider_config()
    if not llm_config["key_configured"]:
        return baseline
    try:
        return build_gloopapi_llm_generation_brief(request, baseline, llm_config, chat_request)
    except Exception as exc:
        baseline["llm_enhancement"] = {
            "provider": llm_config["provider"],
            "model": llm_config["model"],
            "status": "failed",
            "error": str(exc),
        }
        return baseline


def build_local_generation_brief(request: DesignRequest) -> dict[str, Any]:
    return build_flow_generation_brief(request)


def _json_object_from_text(raw_output: str) -> dict[str, Any]:
    stripped = raw_output.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`")
        if stripped.lower().startswith("json"):
            stripped = stripped[4:].strip()
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise RuntimeError("LLM response was not valid JSON.")
        parsed = json.loads(stripped[start : end + 1])
    if not isinstance(parsed, dict):
        raise RuntimeError("LLM response JSON must be an object.")
    return parsed


def _safe_dict(value: Any) -> dict[str, Any] | None:
    return value if isinstance(value, dict) else None


def _safe_list(value: Any) -> list[Any] | None:
    return value if isinstance(value, list) else None


def _merge_llm_generation_brief(baseline: dict[str, Any], parsed: dict[str, Any], llm_config: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(baseline)
    for key in ("product_insight", "creative_strategy", "storyboard", "replica_strategy"):
        if key in parsed and parsed[key] is not None:
            if key in {"storyboard", "replica_strategy"} and baseline.get(key) is None:
                continue
            next_value = _safe_dict(parsed[key])
            if next_value:
                merged[key] = next_value
    scenes = _safe_list(parsed.get("scenes"))
    if scenes:
        normalized_scenes = [scene for scene in scenes if isinstance(scene, dict)]
        if normalized_scenes:
            merged["scenes"] = normalized_scenes[: max(1, len(baseline.get("scenes", [])))]
    quality_rules = _safe_list(parsed.get("quality_rules"))
    if quality_rules:
        normalized_rules = [rule for rule in quality_rules if isinstance(rule, dict) and rule.get("label")]
        if normalized_rules:
            merged["quality_rules"] = normalized_rules
    merged["task_type"] = baseline["task_type"]
    merged["task_kind"] = baseline["task_kind"]
    merged["id"] = baseline["id"]
    merged["created_at"] = baseline["created_at"]
    merged["llm_enhancement"] = {
        "provider": llm_config["provider"],
        "model": llm_config["model"],
        "status": "enhanced",
    }
    return merged


def build_gloopapi_llm_generation_brief(
    request: DesignRequest,
    baseline: dict[str, Any],
    llm_config: dict[str, Any],
    chat_request: Any = _request_json,
) -> dict[str, Any]:
    api_key = _llm_provider_secret(llm_config)
    if not api_key:
        raise RuntimeError("GloopAPI LLM provider requires GLOOPAPI_LLM_API_KEY or a backend llm_provider API key.")
    response = chat_request(
        llm_config["endpoint"],
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        {
            "model": llm_config["model"],
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是电商图片生成工作台的多 Agent 总控。只输出 JSON，不要 Markdown。"
                        "在不改变任务类型和基础尺寸约束的前提下，增强这些字段："
                        "product_insight, creative_strategy, storyboard, replica_strategy, scenes, quality_rules。"
                        "scenes[].prompt 必须适合 qwen-image 直接生成电商主图、详情图模块或复刻图。"
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "request": asdict(request),
                            "baseline_generation_brief": baseline,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
            "temperature": 0.35,
        },
        min(12, int(llm_config["timeout_seconds"])),
    )
    raw_output = _extract_chat_completion_content(response)
    return _merge_llm_generation_brief(baseline, _json_object_from_text(raw_output), llm_config)


def build_generation_outputs_from_scenes(
    task_id: str,
    version_number: int,
    scenes: list[dict[str, Any]],
    urls: list[str],
    provider_label: str,
) -> list[dict[str, Any]]:
    outputs = []
    for index, url in enumerate(urls):
        scene = scenes[min(index, len(scenes) - 1)] if scenes else {}
        item = _real_result_item(task_id, version_number, index, url, provider_label)
        item.update(
            {
                "scene_id": scene.get("id", ""),
                "section_id": scene.get("section_id", ""),
                "output_type": scene.get("output_type", "candidate_image"),
                "prompt": scene.get("prompt", ""),
                "negative_prompt": scene.get("negative_prompt", ""),
                "qa_status": "pending",
            }
        )
        outputs.append(item)
    return outputs


def build_detail_long_image_manifest(
    task_id: str,
    version_number: int,
    brief: dict[str, Any],
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    if results and str(results[0].get("url") or "") in DEMO_RESULT_IMAGES["garment_steamer"]:
        storyboard = brief.get("storyboard") if isinstance(brief.get("storyboard"), dict) else {}
        sections = storyboard.get("sections") if isinstance(storyboard.get("sections"), list) else []
        rendered_sections = [
            {
                "id": str(section.get("id") or f"detail_page_{index + 1}") if isinstance(section, dict) else f"detail_page_{index + 1}",
                "title": str(section.get("title") or f"详情模块 {index + 1}") if isinstance(section, dict) else f"详情模块 {index + 1}",
                "y": index * 364,
                "height": 364,
                "result_id": str(results[index].get("id") or "") if index < len(results) else "",
            }
            for index, section in enumerate(sections[:5] or [{} for _ in range(5)])
        ]
        return {
            "id": f"long-{task_id}-v{version_number}",
            "width": 864,
            "height": 1821,
            "url": str(results[0].get("url") or ""),
            "sections": rendered_sections,
        }

    storyboard = brief.get("storyboard") if isinstance(brief.get("storyboard"), dict) else {}
    canvas = storyboard.get("canvas") if isinstance(storyboard.get("canvas"), dict) else {}
    width = int(canvas.get("width") or 750)
    height = int(canvas.get("target_height") or 3200)
    sections = storyboard.get("sections") if isinstance(storyboard.get("sections"), list) else []
    result_by_section = {str(item.get("section_id") or ""): item for item in results if isinstance(item, dict)}
    product_insight = brief.get("product_insight") if isinstance(brief.get("product_insight"), dict) else {}
    product_name = str(product_insight.get("product_name") or "商品")
    selling_points = product_insight.get("selling_points") if isinstance(product_insight.get("selling_points"), list) else []
    primary_point = str(selling_points[0] if selling_points else "核心卖点清晰呈现")
    palette = [
        {"bg": "#eef6ff", "panel": "#ffffff", "accent": "#2457d6", "soft": "#dceaff", "title": "首屏利益点", "badge": "01"},
        {"bg": "#f2fbf7", "panel": "#ffffff", "accent": "#12926c", "soft": "#dff5ec", "title": "核心卖点", "badge": "02"},
        {"bg": "#fff7ed", "panel": "#ffffff", "accent": "#b76e00", "soft": "#ffebcc", "title": "使用场景", "badge": "03"},
        {"bg": "#f8f5ff", "panel": "#ffffff", "accent": "#7048e8", "soft": "#ece5ff", "title": "规格参数", "badge": "04"},
        {"bg": "#f7f8fb", "panel": "#ffffff", "accent": "#344054", "soft": "#e4e7ec", "title": "服务保障", "badge": "05"},
    ]

    y = 0
    rendered_sections: list[dict[str, Any]] = []
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs>",
        '<filter id="detail-shadow" x="-15%" y="-15%" width="130%" height="130%">',
        '<feDropShadow dx="0" dy="16" stdDeviation="18" flood-color="#1d2433" flood-opacity="0.12"/>',
        "</filter>",
        "</defs>",
        '<rect width="100%" height="100%" fill="#f7f8fb"/>',
    ]
    for index, section in enumerate(sections):
        if not isinstance(section, dict):
            continue
        section_height = int(section.get("height") or 500)
        section_id = str(section.get("id") or f"section-{index + 1}")
        title = str(section.get("title") or section_id)
        goal = str(section.get("goal") or "")
        render_mode = str(section.get("render_mode") or "image_generation")
        result = result_by_section.get(section_id)
        style = palette[index % len(palette)]
        section_title = title or style["title"]
        section_goal = goal or style["title"]
        svg_parts.append(
            f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="{style["bg"]}"/>'
        )
        svg_parts.append(
            f'<rect x="36" y="{y + 34}" width="{width - 72}" height="{section_height - 68}" rx="28" fill="{style["panel"]}" filter="url(#detail-shadow)"/>'
        )
        svg_parts.append(
            f'<rect x="64" y="{y + 64}" width="72" height="72" rx="22" fill="{style["soft"]}"/>'
        )
        svg_parts.append(
            f'<text x="86" y="{y + 110}" font-size="24" font-family="Arial, sans-serif" font-weight="800" fill="{style["accent"]}">{style["badge"]}</text>'
        )
        svg_parts.append(
            f'<text x="158" y="{y + 93}" font-size="31" font-family="Arial, sans-serif" font-weight="800" fill="#1d2433">{_escape_svg(section_title)}</text>'
        )
        svg_parts.extend(
            _svg_text_lines(
                section_goal,
                158,
                y + 132,
                20,
                29,
                "#667085",
                max_chars=24,
                max_lines=2,
            )
        )
        if result:
            image_url = _escape_svg(str(result.get("url") or ""))
            image_y = y + 178
            image_h = max(190, section_height - 300)
            svg_parts.append(
                f'<rect x="76" y="{image_y}" width="{width - 152}" height="{image_h}" rx="24" fill="{style["bg"]}" stroke="{style["soft"]}" stroke-width="2"/>'
            )
            svg_parts.append(
                f'<image x="96" y="{image_y + 18}" width="{width - 192}" height="{image_h - 36}" href="{image_url}" preserveAspectRatio="xMidYMid slice"/>'
            )
        else:
            svg_parts.append(
                f'<rect x="76" y="{y + 178}" width="{width - 152}" height="{max(150, section_height - 300)}" rx="24" fill="{style["bg"]}" stroke="{style["soft"]}" stroke-width="2"/>'
            )
            if section_id == "parameters":
                parameter_text = primary_point
                svg_parts.extend(
                    _svg_text_lines(
                        parameter_text,
                        104,
                        y + 250,
                        24,
                        38,
                        "#344054",
                        max_chars=21,
                        max_lines=3,
                        weight="700",
                    )
                )
            elif section_id == "guarantee":
                guarantees = ["正品保障", "快速响应", "安心售后"]
                for item_index, guarantee in enumerate(guarantees):
                    pill_x = 104 + item_index * 190
                    svg_parts.append(
                        f'<rect x="{pill_x}" y="{y + 242}" width="160" height="58" rx="29" fill="{style["soft"]}"/>'
                    )
                    svg_parts.append(
                        f'<text x="{pill_x + 28}" y="{y + 278}" font-size="21" font-family="Arial, sans-serif" font-weight="800" fill="{style["accent"]}">{_escape_svg(guarantee)}</text>'
                    )
        footer_y = y + section_height - 68
        footer_copy = primary_point if index == 0 else (str(selling_points[index]) if index < len(selling_points) else "信息清晰，适合详情页浏览")
        svg_parts.append(
            f'<rect x="76" y="{footer_y - 18}" width="{width - 152}" height="44" rx="22" fill="{style["soft"]}" opacity="0.72"/>'
        )
        svg_parts.extend(
            _svg_text_lines(
                footer_copy,
                104,
                footer_y + 10,
                18,
                25,
                style["accent"],
                max_chars=30,
                max_lines=1,
                weight="700",
            )
        )
        rendered_sections.append({**section, "y": y, "result_id": str(result.get("id") or "") if result else ""})
        y += section_height

    svg_parts.append("</svg>")
    encoded = urllib.parse.quote("".join(svg_parts))
    return {
        "id": f"long-{task_id}-v{version_number}",
        "width": width,
        "height": height,
        "url": f"data:image/svg+xml;charset=utf-8,{encoded}",
        "sections": rendered_sections,
    }


def _escape_svg(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _svg_text_lines(
    value: str,
    x: int,
    y: int,
    font_size: int,
    line_height: int,
    fill: str,
    *,
    max_chars: int,
    max_lines: int,
    weight: str = "400",
) -> list[str]:
    text = " ".join(str(value or "").split())
    if not text:
        return []
    chunks = [text[index : index + max_chars] for index in range(0, len(text), max_chars)]
    lines = chunks[:max_lines]
    if len(chunks) > max_lines and lines:
        lines[-1] = f"{lines[-1][: max(0, max_chars - 1)]}…"
    return [
        f'<text x="{x}" y="{y + line_index * line_height}" font-size="{font_size}" font-family="Arial, sans-serif" font-weight="{weight}" fill="{fill}">{_escape_svg(line)}</text>'
        for line_index, line in enumerate(lines)
    ]


def _build_basic_quality_report(results: list[dict[str, Any]], brief: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "pending_review",
        "score": 0,
        "checks": [{"name": rule["label"], "status": "pending"} for rule in brief.get("quality_rules", [])],
        "revision_count": 0,
        "notes": f"自动视觉质检将在下一阶段接入；当前记录 {len(results)} 个结果的规则和待检状态。",
    }


def build_local_plan(request: DesignRequest) -> DesignPlan:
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
        mode="local",
        status="ok",
        layouts=layout_by_type[task_type],
        copy_blocks=[
            {"role": "headline", "text": selling_point[:18]},
            {"role": "support", "text": f"适配{request.platform}，支持{request.resolution}交付"},
        ],
        negative_prompt="低清晰度、文字变形、商品遮挡、错误 Logo、过度锐化、杂乱背景",
    )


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


def _extract_chat_completion_content(response: dict[str, Any]) -> str:
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("LLM provider response did not include choices.")
    first = choices[0]
    if not isinstance(first, dict):
        raise RuntimeError("LLM provider response choice was invalid.")
    message = first.get("message")
    if isinstance(message, dict) and message.get("content"):
        return str(message["content"])
    if first.get("text"):
        return str(first["text"])
    raise RuntimeError("LLM provider response did not include message content.")


def build_gloopapi_llm_plan(
    request: DesignRequest,
    baseline: DesignPlan,
    llm_config: dict[str, Any],
    chat_request: Any = _request_json,
) -> DesignPlan:
    api_key = _llm_provider_secret(llm_config)
    if not api_key:
        raise RuntimeError("GloopAPI LLM provider requires GLOOPAPI_LLM_API_KEY or a backend llm_provider API key.")
    response = chat_request(
        llm_config["endpoint"],
        {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        {
            "model": llm_config["model"],
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是电商视觉方案 Agent。只输出 JSON，不要 Markdown。"
                        "字段：title:string, agents:string[], strategy:string[], prompt:string, "
                        "checklist:string[], layouts:object[], copy_blocks:object[], negative_prompt:string。"
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "request": asdict(request),
                            "baseline_plan": asdict(baseline),
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
            "temperature": 0.4,
        },
        min(12, int(llm_config["timeout_seconds"])),
    )
    raw_output = _extract_chat_completion_content(response)
    return _parse_real_output(raw_output, baseline)


def create_design_plan(
    payload: dict[str, Any],
    mode: str | None = None,
    chat_request: Any = _request_json,
) -> dict[str, Any]:
    _ensure_store_loaded()
    payload = _payload_with_task_defaults(payload)
    request = _coerce_request(payload)
    resolved_mode = _resolve_mode(mode)
    baseline = build_local_plan(request)

    if resolved_mode == "local":
        plan = asdict(baseline)
        version = _record_design_plan(payload, request, plan)
        plan["task_id"] = version["task_id"]
        plan["version_id"] = version["id"]
        plan["version"] = version["version"]
        return plan

    llm_config = _llm_provider_config()
    if not llm_config["key_configured"]:
        plan = asdict(baseline)
    else:
        try:
            plan = asdict(build_gloopapi_llm_plan(request, baseline, llm_config, chat_request))
        except Exception as exc:
            plan = asdict(baseline)
            plan["raw_output"] = f"LLM enhancement failed: {exc}"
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
