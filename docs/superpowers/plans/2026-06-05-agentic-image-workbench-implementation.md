# Agentic Image Workbench Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first production-quality slice of the ecommerce image workbench: Agent-generated briefs, a four-step task editor, detail-image storyboard handling, and generation results that are traceable through prompt, QA, and version history.

**Architecture:** Keep the current Vue + Python standard-library API shape for this iteration, but introduce clear boundaries inside `crewai_orchestrator.py` for briefs, scenes, QA reports, and detail storyboard assembly. The frontend keeps `App.vue` for now, but adds structured UI sections that map to the new brief/result fields; component splitting is deferred until the data contract stabilizes.

**Tech Stack:** Vue 3, Vite, Python 3 standard library, CrewAI optional adapter, GloopAPI OpenAI-compatible Images API, local JSON store.

---

## Scope

This plan implements the first surgical development pass after the product and quality reviews:

- Agent brief as the central artifact before image generation.
- Main-image generation using distinct prompt scenes.
- Detail-image storyboard output and a basic long-image delivery representation.
- Four-step task editor: input, Agent plan, generate/QA, version/download.
- History visibility for prompt/brief/QA metadata.
- Backend tests through deterministic local planning functions.

This plan does not implement:

- Multi-user auth.
- Real object storage.
- Billing.
- Full visual similarity algorithm for replica tasks.
- Full component split of `src/App.vue`.

## Working Rules

- Preserve the already configured GloopAPI production model path.
- Do not reintroduce local generated image fallback for production generation failures.
- Keep API keys backend-only and masked in API responses.
- Keep custom fake select controls; do not use native `<select>`.
- Commit after each task if running this plan in implementation mode.

## Parallelization

Recommended subagent split:

- **Backend Agent A:** Data models, brief/scenes, QA structures.
- **Backend Agent B:** API routes, result persistence, history normalization.
- **Frontend Agent C:** Four-step editor and Agent cards.
- **Frontend Agent D:** Detail storyboard/result UI and history detail UI.
- **Review Agent:** Runs build/tests, checks contracts and regressions after each merge.

Shared files require coordination:

- `crewai_orchestrator.py`
- `api_server.py`
- `src/App.vue`
- `src/styles.css`
- `docs/API.md`

Only one subagent should edit a shared file at a time, or changes should be staged in narrow patches with review between them.

## File Structure

Planned files:

- Modify `crewai_orchestrator.py`: add brief, scene, QA, storyboard, and local deterministic Agent pipeline helpers.
- Modify `api_server.py`: add API routes for generation brief and route result requests through brief IDs.
- Modify `src/App.vue`: add four-step editor state, Agent cards, storyboard view, QA/result metadata.
- Modify `src/styles.css`: layout for workflow steps, Agent cards, storyboard, QA badges, version detail.
- Modify `docs/API.md`: document new API contracts.
- Create `tests/test_orchestrator_brief.py`: backend unit tests for brief, scenes, storyboard, and QA shaping.
- Create `tests/test_api_contract.py`: lightweight tests for API handlers if route functions are extractable; otherwise defer to curl smoke commands.

If creating Python tests would require new dependencies, use `unittest` from the Python standard library.

---

### Task 1: Backend Brief Data Contract

**Files:**
- Modify: `crewai_orchestrator.py`
- Create: `tests/test_orchestrator_brief.py`

- [ ] **Step 1: Add failing tests for brief shape**

Create `tests/test_orchestrator_brief.py`:

```python
import unittest

from crewai_orchestrator import build_generation_brief, DesignRequest


class GenerationBriefTests(unittest.TestCase):
    def test_hero_brief_contains_distinct_scenes(self):
        request = DesignRequest(
            product_name="便携咖啡机",
            product_info="一键萃取，适合办公室和露营",
            task_type="hero",
            task_kind="主图",
            platform="天猫",
            ratio="1:1",
            image_count=4,
            design_prompt="白底高级，突出金属质感",
        )

        brief = build_generation_brief(request)

        self.assertEqual(brief["task_type"], "hero")
        self.assertEqual(len(brief["scenes"]), 4)
        prompts = [scene["prompt"] for scene in brief["scenes"]]
        self.assertEqual(len(set(prompts)), 4)
        self.assertIn("product_insight", brief)
        self.assertIn("platform_rules", brief)
        self.assertIn("quality_rules", brief)

    def test_detail_brief_contains_storyboard_sections(self):
        request = DesignRequest(
            product_name="早教机",
            product_info="护眼屏幕、双语启蒙、故事机、可充电",
            task_type="detail",
            task_kind="详情图",
            platform="淘宝",
            ratio="750:3200",
            image_count=5,
            design_prompt="五段式详情页",
        )

        brief = build_generation_brief(request)

        self.assertEqual(brief["task_type"], "detail")
        self.assertEqual(brief["storyboard"]["canvas"]["width"], 750)
        self.assertEqual(brief["storyboard"]["canvas"]["target_height"], 3200)
        self.assertGreaterEqual(len(brief["storyboard"]["sections"]), 5)
        self.assertTrue(any(section["render_mode"] == "layout_render" for section in brief["storyboard"]["sections"]))
        self.assertTrue(any(scene["output_type"] == "detail_section" for scene in brief["scenes"]))

    def test_replica_brief_contains_risk_strategy(self):
        request = DesignRequest(
            product_name="吹风机",
            product_info="高速马达、低噪音、负离子护发",
            task_type="replica",
            task_kind="复刻",
            platform="京东",
            ratio="1:1",
            image_count=2,
            design_prompt="保留构图，降低相似度",
        )

        brief = build_generation_brief(request)

        self.assertEqual(brief["task_type"], "replica")
        self.assertIn("replica_strategy", brief)
        self.assertIn("risk_elements", brief["replica_strategy"])
        self.assertEqual(len(brief["scenes"]), 2)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
```

Expected: failure because `build_generation_brief` does not exist.

- [ ] **Step 3: Implement `build_generation_brief`**

In `crewai_orchestrator.py`, add a deterministic local implementation near `build_local_plan`:

```python
def build_generation_brief(request: DesignRequest) -> dict[str, Any]:
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    product_insight = _build_product_insight(request)
    platform_rules = _build_platform_rules(request, task_type)
    creative_strategy = _build_creative_strategy(request, task_type, product_insight)
    storyboard = _build_detail_storyboard(request, product_insight, platform_rules) if task_type == "detail" else None
    replica_strategy = _build_replica_strategy(request) if task_type == "replica" else None
    scenes = _build_generation_scenes(request, product_insight, platform_rules, creative_strategy, storyboard, replica_strategy)
    return {
        "id": f"brief-{uuid4().hex[:12]}",
        "task_type": task_type,
        "task_kind": _task_kind_from_type(task_type),
        "product_insight": product_insight,
        "platform_rules": platform_rules,
        "creative_strategy": creative_strategy,
        "storyboard": storyboard,
        "replica_strategy": replica_strategy,
        "scenes": scenes,
        "quality_rules": _build_quality_rules(task_type),
        "created_at": _now_iso(),
    }
```

Add helper functions with deterministic outputs:

```python
def _split_selling_points(product_info: str) -> list[str]:
    normalized = product_info.replace("、", "\n").replace("，", "\n").replace(",", "\n")
    points = [item.strip(" -•\t") for item in normalized.splitlines() if item.strip(" -•\t")]
    return points[:6] or ["商品主体清晰", "卖点突出"]


def _build_product_insight(request: DesignRequest) -> dict[str, Any]:
    points = _split_selling_points(request.product_info)
    return {
        "product_name": request.product_name,
        "category": "电商商品",
        "selling_points": points,
        "target_audience": "平台目标消费者",
        "visual_subject": f"{request.product_name}主体完整展示，突出{points[0]}",
        "risk_notes": ["不要生成错误品牌 logo", "不要虚构不可验证功能", "不要遮挡商品主体"],
    }


def _build_platform_rules(request: DesignRequest, task_type: str) -> dict[str, Any]:
    detail_height = _detail_target_height(request.ratio)
    return {
        "platform": request.platform,
        "hero_constraints": {"subject_ratio": "55%-75%", "copy_density": "low", "safe_area": "center 80%"},
        "detail_constraints": {"width": 750, "target_height": detail_height, "recommended_sections": ["首屏", "卖点", "场景", "参数", "保障"]},
        "forbidden": ["错误 logo", "乱码文字", "过度夸张功效", "不可验证承诺"],
        "task_type": task_type,
    }


def _build_creative_strategy(request: DesignRequest, task_type: str, product_insight: dict[str, Any]) -> dict[str, Any]:
    primary_point = product_insight["selling_points"][0]
    return {
        "style": request.design_prompt or "干净高级",
        "visual_goal": f"{_task_kind_from_type(task_type)}突出{primary_point}",
        "composition": "商品主体清晰，留出文案安全区，背景低噪声，柔和商业光影",
        "copy_hierarchy": [
            {"role": "headline", "text": primary_point[:12], "max_chars": 12},
            {"role": "support", "text": request.platform, "max_chars": 8},
        ],
    }
```

Add detail, replica, scene, and QA helpers:

```python
def _detail_target_height(ratio: str) -> int:
    if ratio == "750:5000":
        return 5000
    if ratio == "750:3200":
        return 3200
    return 3200


def _build_detail_storyboard(request: DesignRequest, product_insight: dict[str, Any], platform_rules: dict[str, Any]) -> dict[str, Any]:
    target_height = platform_rules["detail_constraints"]["target_height"]
    sections = [
        {"id": "hero", "title": "首屏利益点", "height": 760, "render_mode": "image_generation", "goal": "第一屏说明购买理由"},
        {"id": "selling_point_1", "title": "核心卖点", "height": 640, "render_mode": "image_generation", "goal": f"解释{product_insight['selling_points'][0]}"},
        {"id": "scenario", "title": "使用场景", "height": 640, "render_mode": "image_generation", "goal": "展示真实使用场景"},
        {"id": "parameters", "title": "规格参数", "height": 520, "render_mode": "layout_render", "goal": "准确展示规格参数"},
        {"id": "guarantee", "title": "服务保障", "height": max(420, target_height - 2560), "render_mode": "layout_render", "goal": "降低购买顾虑"},
    ]
    return {"canvas": {"width": 750, "target_height": target_height}, "sections": sections}


def _build_replica_strategy(request: DesignRequest) -> dict[str, Any]:
    return {
        "reference_analysis": {
            "composition": "学习参考图的主体占比、留白节奏和光影方向",
            "lighting": "保留商业柔光方向，但改变背景和装饰",
            "layout_rhythm": "保留大结构，不复制独特元素",
        },
        "risk_elements": ["品牌 logo", "人物肖像", "独特装饰图案", "受保护版式细节"],
        "rewrite_strategy": {
            "keep": ["构图节奏", "光影方向", "主体占比"],
            "change": ["文案", "配色", "背景道具", "装饰元素"],
            "similarity_target": "低相似安全版",
        },
    }


def _build_quality_rules(task_type: str) -> list[dict[str, str]]:
    common = [
        {"id": "subject_integrity", "label": "商品主体完整"},
        {"id": "readable_copy", "label": "文字可读且不乱码"},
        {"id": "platform_safe", "label": "符合平台基础规则"},
    ]
    if task_type == "detail":
        return common + [{"id": "storyboard_complete", "label": "详情模块完整"}, {"id": "long_image_size", "label": "长图尺寸正确"}]
    if task_type == "replica":
        return common + [{"id": "similarity_risk", "label": "相似度风险可控"}]
    return common + [{"id": "thumbnail_readability", "label": "缩略图可识别"}]
```

Implement `_build_generation_scenes`:

```python
def _build_generation_scenes(
    request: DesignRequest,
    product_insight: dict[str, Any],
    platform_rules: dict[str, Any],
    creative_strategy: dict[str, Any],
    storyboard: dict[str, Any] | None,
    replica_strategy: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    task_type = _normalize_task_type(request.task_type, request.task_kind)
    if task_type == "detail" and storyboard:
        scenes = []
        for index, section in enumerate(storyboard["sections"]):
            if section["render_mode"] != "image_generation":
                continue
            scenes.append(_scene_item(request, task_type, index, "detail_section", section["id"], section["height"], product_insight, creative_strategy, section["goal"]))
        return scenes
    return [
        _scene_item(request, task_type, index, "candidate_image", "", 0, product_insight, creative_strategy, f"版本 {index + 1}")
        for index in range(request.image_count)
    ]


def _scene_item(
    request: DesignRequest,
    task_type: str,
    index: int,
    output_type: str,
    section_id: str,
    height: int,
    product_insight: dict[str, Any],
    creative_strategy: dict[str, Any],
    goal: str,
) -> dict[str, Any]:
    variant_styles = ["白底高级", "场景氛围", "强主体光影", "极简无字", "高转化标签", "柔和商业棚拍"]
    variant = variant_styles[index % len(variant_styles)]
    prompt = (
        f"专业电商{_task_kind_from_type(task_type)}，商品：{request.product_name}。"
        f"视觉主体：{product_insight['visual_subject']}。"
        f"目标：{goal}。风格：{creative_strategy['style']}，{variant}。"
        f"平台：{request.platform}。构图：{creative_strategy['composition']}。"
        "画面干净，商品完整，商业摄影质感，避免乱码和错误 logo。"
    )
    return {
        "id": f"scene-{task_type}-{index + 1}",
        "section_id": section_id,
        "output_type": output_type,
        "render_mode": "image_generation",
        "width": 750 if task_type == "detail" else 1024,
        "height": height,
        "model_size": _openai_size_for_ratio(request.ratio),
        "prompt": prompt,
        "negative_prompt": "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
        "status": "pending",
    }
```

- [ ] **Step 4: Run tests and verify pass**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add crewai_orchestrator.py tests/test_orchestrator_brief.py
git commit -m "feat: add generation brief contract"
```

---

### Task 2: Brief Persistence and API Routes

**Files:**
- Modify: `crewai_orchestrator.py`
- Modify: `api_server.py`
- Modify: `docs/API.md`

- [ ] **Step 1: Add failing tests for persisted brief lifecycle**

Append to `tests/test_orchestrator_brief.py`:

```python
from crewai_orchestrator import create_generation_brief, get_generation_brief


class GenerationBriefPersistenceTests(unittest.TestCase):
    def test_create_and_get_generation_brief(self):
        payload = {
            "task_type": "hero",
            "task_kind": "主图",
            "product_name": "便携咖啡机",
            "product_info": "一键萃取，适合办公室和露营",
            "platform": "天猫",
            "ratio": "1:1",
            "image_count": 4,
        }

        created = create_generation_brief(payload)
        brief_id = created["data"]["id"]
        fetched = get_generation_brief(brief_id)

        self.assertTrue(created["ok"])
        self.assertEqual(fetched["data"]["id"], brief_id)
        self.assertEqual(fetched["data"]["task_type"], "hero")
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
```

Expected: failure because `create_generation_brief` and `get_generation_brief` do not exist.

- [ ] **Step 3: Add store section for briefs**

In `crewai_orchestrator.py`, add `APP_BRIEFS: dict[str, dict[str, Any]] = {}` near `APP_VERSIONS`.

Update `_seed_store()` and `_current_store()` to include:

```python
"briefs": deepcopy(_SEED_BRIEFS),
```

and:

```python
"briefs": deepcopy(APP_BRIEFS),
```

Update `_ensure_store_loaded()` globals and load logic:

```python
global APP_TASKS, APP_ASSETS, APP_TEMPLATES, APP_SETTINGS, APP_VERSIONS, APP_BRIEFS, _STORE_LOADED, _ACTIVE_STORE_PATH
APP_BRIEFS = store.get("briefs") if isinstance(store.get("briefs"), dict) else defaults["briefs"]
```

- [ ] **Step 4: Add brief service functions**

Add:

```python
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
            "strategy": [brief["creative_strategy"]["visual_goal"], brief["creative_strategy"]["composition"]],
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
```

- [ ] **Step 5: Add routes to `api_server.py`**

Import the functions:

```python
create_generation_brief,
get_generation_brief,
```

In `do_GET`, add:

```python
if path.startswith("/api/generation-briefs/"):
    brief_id = path.rsplit("/", 1)[-1]
    return self._send_json(get_generation_brief(brief_id))
```

In `do_POST`, add:

```python
if path == "/api/generation-briefs":
    return self._send_json(create_generation_brief(payload))
```

- [ ] **Step 6: Document routes**

In `docs/API.md`, add a section:

```markdown
## 生成 Agent Brief

`POST /api/generation-briefs` 会运行本地 Agent baseline 或 CrewAI 规划，返回 `GenerationBrief`。后续 `/api/generation-results` 可以用 `brief_id` 消费该 brief，避免重新临时拼 prompt。
```

- [ ] **Step 7: Run tests and smoke route**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
python3 -m py_compile api_server.py crewai_orchestrator.py
```

If API is running, smoke:

```bash
curl -sS http://localhost:8090/api/generation-briefs \
  -H 'Content-Type: application/json' \
  -d '{"task_type":"hero","product_name":"便携咖啡机","product_info":"一键萃取","platform":"天猫","ratio":"1:1","image_count":2}'
```

Expected: JSON contains `ok: true`, `data.id`, and `data.scenes`.

- [ ] **Step 8: Commit**

```bash
git add crewai_orchestrator.py api_server.py docs/API.md tests/test_orchestrator_brief.py
git commit -m "feat: persist generation briefs"
```

---

### Task 3: Generation Results Consume Brief Scenes

**Files:**
- Modify: `crewai_orchestrator.py`
- Modify: `docs/API.md`

- [ ] **Step 1: Add tests for result payload shape without real model call**

Append tests using a fake provider function by extracting scene preparation first:

```python
from crewai_orchestrator import build_generation_outputs_from_scenes


class GenerationSceneOutputTests(unittest.TestCase):
    def test_build_outputs_preserves_scene_metadata(self):
        scenes = [
            {"id": "scene-hero-1", "prompt": "prompt a", "negative_prompt": "negative", "output_type": "candidate_image", "section_id": ""},
            {"id": "scene-hero-2", "prompt": "prompt b", "negative_prompt": "negative", "output_type": "candidate_image", "section_id": ""},
        ]
        urls = ["https://example.com/a.png", "https://example.com/b.png"]

        outputs = build_generation_outputs_from_scenes("task-1", 1, scenes, urls, "GloopAPI")

        self.assertEqual(outputs[0]["scene_id"], "scene-hero-1")
        self.assertEqual(outputs[0]["prompt"], "prompt a")
        self.assertEqual(outputs[1]["url"], "https://example.com/b.png")
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
```

Expected: failure because helper does not exist.

- [ ] **Step 3: Implement result helper**

Add:

```python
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
```

- [ ] **Step 4: Update image generation to use scenes**

Change `create_generation_result` to:

- Accept optional `brief_id`.
- If no `brief_id`, create a brief internally for backward compatibility.
- Pass `brief["scenes"]` to image generation.
- Save `brief_id`, `brief`, and `quality_report` on version.

Target version shape:

```python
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
    "quality_report": _build_basic_quality_report(results, brief),
    "provider": provider_config["provider"],
    "model": provider_config["model"],
    "mode": "real",
}
```

Add `_build_basic_quality_report`:

```python
def _build_basic_quality_report(results: list[dict[str, Any]], brief: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "pending_review",
        "score": 0,
        "checks": [{"name": rule["label"], "status": "pending"} for rule in brief.get("quality_rules", [])],
        "revision_count": 0,
        "notes": "自动视觉质检将在下一阶段接入；当前记录规则和待检状态。",
    }
```

- [ ] **Step 5: Update `_generate_gloopapi_images` signature**

Change it to accept scenes:

```python
def _generate_gloopapi_images(request, task_id, version_number, provider_config, scenes):
```

Generate one request per scene for prompt diversity:

```python
for scene in scenes:
    payload = {
        "model": provider_config["model"],
        "prompt": scene["prompt"],
        "n": 1,
        "size": scene.get("model_size") or size,
        "quality": provider_config["quality"],
    }
```

Convert returned URLs using `build_generation_outputs_from_scenes`.

- [ ] **Step 6: Run tests**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
python3 -m py_compile api_server.py crewai_orchestrator.py
```

Expected: pass.

- [ ] **Step 7: Commit**

```bash
git add crewai_orchestrator.py docs/API.md tests/test_orchestrator_brief.py
git commit -m "feat: generate images from brief scenes"
```

---

### Task 4: Detail Storyboard and Long Image Representation

**Files:**
- Modify: `crewai_orchestrator.py`
- Modify: `docs/API.md`

- [ ] **Step 1: Add tests for long image metadata**

Append:

```python
from crewai_orchestrator import build_detail_long_image_manifest


class DetailLongImageTests(unittest.TestCase):
    def test_long_image_manifest_uses_storyboard_canvas(self):
        brief = {
            "id": "brief-1",
            "storyboard": {
                "canvas": {"width": 750, "target_height": 3200},
                "sections": [
                    {"id": "hero", "title": "首屏", "height": 760, "render_mode": "image_generation"},
                    {"id": "parameters", "title": "参数", "height": 520, "render_mode": "layout_render"},
                ],
            },
        }
        results = [{"section_id": "hero", "url": "https://example.com/hero.png"}]

        manifest = build_detail_long_image_manifest("task-detail", 1, brief, results)

        self.assertEqual(manifest["width"], 750)
        self.assertEqual(manifest["height"], 3200)
        self.assertEqual(len(manifest["sections"]), 2)
        self.assertTrue(manifest["url"].startswith("data:image/svg+xml"))
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
```

Expected: failure because manifest helper does not exist.

- [ ] **Step 3: Implement SVG manifest helper**

Use a zero-dependency SVG data URL for MVP long image representation:

```python
def build_detail_long_image_manifest(task_id: str, version_number: int, brief: dict[str, Any], results: list[dict[str, Any]]) -> dict[str, Any]:
    storyboard = brief.get("storyboard") or {}
    canvas = storyboard.get("canvas") or {"width": 750, "target_height": 3200}
    width = int(canvas.get("width") or 750)
    height = int(canvas.get("target_height") or 3200)
    sections = storyboard.get("sections") if isinstance(storyboard.get("sections"), list) else []
    result_by_section = {item.get("section_id"): item for item in results}
    y = 0
    rendered_sections = []
    svg_parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    svg_parts.append('<rect width="100%" height="100%" fill="#f7f8fb"/>')
    for section in sections:
        section_height = int(section.get("height") or 500)
        section_id = str(section.get("id") or "")
        result = result_by_section.get(section_id)
        fill = "#ffffff" if section.get("render_mode") == "layout_render" else "#eef2ff"
        svg_parts.append(f'<rect x="0" y="{y}" width="{width}" height="{section_height}" fill="{fill}" stroke="#d8def8"/>')
        svg_parts.append(f'<text x="40" y="{y + 64}" font-size="32" font-family="Arial, sans-serif" fill="#1d2433">{_escape_svg(str(section.get("title") or section_id))}</text>')
        svg_parts.append(f'<text x="40" y="{y + 112}" font-size="20" font-family="Arial, sans-serif" fill="#69758c">{_escape_svg(str(section.get("goal") or ""))}</text>')
        if result:
            svg_parts.append(f'<text x="40" y="{y + 156}" font-size="18" font-family="Arial, sans-serif" fill="#5468ff">Generated section: {_escape_svg(result.get("id", ""))}</text>')
        rendered_sections.append({**section, "y": y, "result_id": result.get("id", "") if result else ""})
        y += section_height
    svg_parts.append("</svg>")
    svg = "".join(svg_parts)
    encoded = urllib.parse.quote(svg)
    return {
        "id": f"long-{task_id}-v{version_number}",
        "width": width,
        "height": height,
        "url": f"data:image/svg+xml;charset=utf-8,{encoded}",
        "sections": rendered_sections,
    }


def _escape_svg(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
```

Add `import urllib.parse` at the top.

- [ ] **Step 4: Attach long image to detail versions**

In `create_generation_result`, if `task_type == "detail"`:

```python
long_image = build_detail_long_image_manifest(task_id, version_number, brief, results)
version["long_image"] = long_image
version["long_image_url"] = long_image["url"]
version["cover_url"] = long_image["url"]
```

- [ ] **Step 5: Run tests**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
python3 -m py_compile api_server.py crewai_orchestrator.py
```

Expected: pass.

- [ ] **Step 6: Commit**

```bash
git add crewai_orchestrator.py docs/API.md tests/test_orchestrator_brief.py
git commit -m "feat: add detail long image manifest"
```

---

### Task 5: Frontend Four-Step Editor

**Files:**
- Modify: `src/App.vue`
- Modify: `src/styles.css`

- [ ] **Step 1: Add editor step state**

In `src/App.vue`, add:

```js
const editorSteps = [
  { key: "input", label: "输入信息" },
  { key: "brief", label: "Agent 方案" },
  { key: "generate", label: "生成质检" },
  { key: "versions", label: "版本下载" },
];
const activeEditorStep = ref("input");
```

Update `editTask`, `createTask`, and `setView` to reset `activeEditorStep.value = "input"`.

- [ ] **Step 2: Add helper status functions**

Add:

```js
function stepStatus(task, step) {
  if (!task) return "locked";
  if (step === "input") return "ready";
  if (step === "brief") return task.planReady ? "done" : "ready";
  if (step === "generate") return task.planReady ? (task.status === "completed" ? "done" : "ready") : "locked";
  if (step === "versions") return task.resultCount > 0 ? "done" : "locked";
  return "locked";
}

function setEditorStep(step) {
  if (!editingTask.value) return;
  if (stepStatus(editingTask.value, step) === "locked") return;
  activeEditorStep.value = step;
}
```

- [ ] **Step 3: Render step navigation**

Inside the editor page before `form-grid`, add:

```vue
<div class="workflow-steps">
  <button
    v-for="step in editorSteps"
    :key="step.key"
    type="button"
    :data-status="stepStatus(editingTask, step.key)"
    :class="{ active: activeEditorStep === step.key }"
    @click="setEditorStep(step.key)"
  >
    <span>{{ step.label }}</span>
  </button>
</div>
```

- [ ] **Step 4: Gate editor sections**

Wrap existing form/upload/config/toolbar in:

```vue
<template v-if="activeEditorStep === 'input'">
  ...
</template>
```

Wrap plan card in:

```vue
<template v-if="activeEditorStep === 'brief'">
  ...
</template>
```

Wrap result grid in:

```vue
<template v-if="activeEditorStep === 'generate'">
  ...
</template>
```

Wrap version history in:

```vue
<template v-if="activeEditorStep === 'versions'">
  ...
</template>
```

- [ ] **Step 5: Advance steps after actions**

After `generatePlan` success:

```js
activeEditorStep.value = "brief";
```

After `confirmGenerate` success:

```js
activeEditorStep.value = "generate";
```

- [ ] **Step 6: Add CSS**

In `src/styles.css`, add:

```css
.workflow-steps {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 16px;
}

.workflow-steps button {
  height: 42px;
  border: 1px solid #d8def8;
  background: #fff;
  color: #667085;
  border-radius: 8px;
  font-weight: 700;
}

.workflow-steps button.active {
  border-color: #5468ff;
  color: #243bff;
  background: #eef2ff;
}

.workflow-steps button[data-status="locked"] {
  opacity: 0.45;
  cursor: not-allowed;
}

.workflow-steps button[data-status="done"] {
  border-color: #2fad74;
  color: #14784e;
}
```

- [ ] **Step 7: Verify frontend**

Run:

```bash
npm run build
rg -n "<select|</select>|<option" src/App.vue src/styles.css
```

Expected: Vite build passes; `rg` returns no matches.

- [ ] **Step 8: Commit**

```bash
git add src/App.vue src/styles.css
git commit -m "feat: add four-step task editor"
```

---

### Task 6: Frontend Agent Brief Cards and Storyboard UI

**Files:**
- Modify: `src/App.vue`
- Modify: `src/styles.css`

- [ ] **Step 1: Normalize brief API response**

Add:

```js
const currentBrief = ref(null);

function normalizePlanFromBrief(brief) {
  if (!brief) return null;
  return {
    title: `${brief.product_insight?.product_name ?? "商品"}${typeConfig[apiTypeMap[brief.task_type] ?? "main"].label} Agent 方案`,
    strategy: [
      brief.creative_strategy?.visual_goal,
      brief.creative_strategy?.composition,
      ...(brief.storyboard ? [`详情图 ${brief.storyboard.sections.length} 个模块，目标高度 ${brief.storyboard.canvas.target_height}px`] : []),
      ...(brief.replica_strategy ? ["已生成低相似复刻策略和风险规避规则"] : []),
    ].filter(Boolean),
    checklist: (brief.quality_rules ?? []).map((rule) => rule.label),
    brief_id: brief.id,
  };
}
```

- [ ] **Step 2: Use `/api/generation-briefs` in `generatePlan`**

Change:

```js
currentPlan.value = await postApi("/api/design-plan", taskPayload(editingTask.value));
```

to:

```js
currentBrief.value = await postApi("/api/generation-briefs", taskPayload(editingTask.value));
currentPlan.value = normalizePlanFromBrief(currentBrief.value);
```

Fallback can call `/api/design-plan` only if `/api/generation-briefs` fails with 404 during migration.

- [ ] **Step 3: Pass brief ID to generation**

In `taskPayload`, include:

```js
brief_id: currentBrief.value?.id ?? currentPlan.value?.brief_id ?? "",
```

- [ ] **Step 4: Add Agent card UI**

In the `brief` step, render:

```vue
<div v-if="currentBrief" class="agent-card-grid">
  <article class="agent-card">
    <span>商品洞察</span>
    <b>{{ currentBrief.product_insight.visual_subject }}</b>
    <p>{{ currentBrief.product_insight.selling_points.join(" / ") }}</p>
  </article>
  <article class="agent-card">
    <span>平台规则</span>
    <b>{{ currentBrief.platform_rules.platform }}</b>
    <p>{{ currentBrief.platform_rules.forbidden.join(" / ") }}</p>
  </article>
  <article class="agent-card">
    <span>视觉策略</span>
    <b>{{ currentBrief.creative_strategy.visual_goal }}</b>
    <p>{{ currentBrief.creative_strategy.composition }}</p>
  </article>
  <article v-if="currentBrief.replica_strategy" class="agent-card warning">
    <span>复刻风险</span>
    <b>低相似安全策略</b>
    <p>{{ currentBrief.replica_strategy.risk_elements.join(" / ") }}</p>
  </article>
</div>
```

- [ ] **Step 5: Add detail storyboard UI**

For `currentBrief.storyboard`, render:

```vue
<div v-if="currentBrief?.storyboard" class="storyboard-panel">
  <div class="storyboard-head">
    <b>详情图 Storyboard</b>
    <span>{{ currentBrief.storyboard.canvas.width }} × {{ currentBrief.storyboard.canvas.target_height }}</span>
  </div>
  <div class="storyboard-list">
    <article v-for="section in currentBrief.storyboard.sections" :key="section.id">
      <b>{{ section.title }}</b>
      <span>{{ section.height }}px · {{ section.render_mode === "layout_render" ? "程序排版" : "图片生成" }}</span>
      <p>{{ section.goal }}</p>
    </article>
  </div>
</div>
```

- [ ] **Step 6: Add CSS**

Add:

```css
.agent-card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.agent-card {
  border: 1px solid #e0e5f5;
  background: #fff;
  border-radius: 8px;
  padding: 14px;
}

.agent-card span {
  display: block;
  color: #667085;
  font-size: 12px;
  margin-bottom: 6px;
}

.agent-card.warning {
  border-color: #ffd6a0;
  background: #fffaf2;
}

.storyboard-panel {
  margin-top: 14px;
  border: 1px solid #d8def8;
  border-radius: 8px;
  overflow: hidden;
}

.storyboard-head,
.storyboard-list article {
  display: grid;
  gap: 6px;
  padding: 12px 14px;
  border-bottom: 1px solid #edf0fb;
}

.storyboard-head {
  grid-template-columns: 1fr auto;
  background: #f7f8ff;
}
```

- [ ] **Step 7: Verify**

Run:

```bash
npm run build
rg -n "<select|</select>|<option" src/App.vue src/styles.css
```

Expected: pass and no native select.

- [ ] **Step 8: Commit**

```bash
git add src/App.vue src/styles.css
git commit -m "feat: show agent briefs and detail storyboard"
```

---

### Task 7: Results, QA, and History Detail UI

**Files:**
- Modify: `src/App.vue`
- Modify: `src/styles.css`

- [ ] **Step 1: Normalize QA and long image fields**

In `normalizeTask`, include:

```js
qualityReport: latest?.quality_report ?? apiTask.qualityReport ?? null,
longImage: latest?.long_image ?? apiTask.longImage ?? null,
longImageUrl: latest?.long_image_url ?? apiTask.longImageUrl ?? "",
briefId: latest?.brief_id ?? apiTask.latest_brief_id ?? "",
```

In `confirmGenerate`, set:

```js
task.qualityReport = versionPayload?.quality_report ?? null;
task.longImage = versionPayload?.long_image ?? null;
task.longImageUrl = versionPayload?.long_image_url ?? "";
task.briefId = versionPayload?.brief_id ?? task.briefId;
```

- [ ] **Step 2: Add QA badge helpers**

Add:

```js
function qaLabel(report) {
  if (!report) return "待质检";
  return { passed: "通过", failed: "未通过", pending_review: "待复核" }[report.status] ?? report.status;
}

function qaTone(report) {
  if (!report) return "pending";
  if (report.status === "passed") return "ok";
  if (report.status === "failed") return "danger";
  return "warning";
}
```

- [ ] **Step 3: Render QA status in result step**

In generate/result step:

```vue
<div class="qa-summary" :data-tone="qaTone(editingTask.qualityReport)">
  <b>质检状态：{{ qaLabel(editingTask.qualityReport) }}</b>
  <p>{{ editingTask.qualityReport?.notes || "生成后会记录 Agent 质检规则和复核状态。" }}</p>
</div>
```

- [ ] **Step 4: Render detail long image**

Before candidate grid:

```vue
<article v-if="editingTask.longImageUrl" class="long-image-preview">
  <img :src="editingTask.longImageUrl" :alt="`${editingTask.product}详情长图`" />
  <div>
    <b>详情长图</b>
    <span>{{ editingTask.longImage?.width }} × {{ editingTask.longImage?.height }}</span>
  </div>
</article>
```

- [ ] **Step 5: Show prompt summary per result**

In result cards:

```vue
<small v-if="item.prompt">{{ item.prompt.slice(0, 42) }}...</small>
```

Update `resultItems` to include `prompt`, `qaStatus`, `sceneId`.

- [ ] **Step 6: Add CSS**

```css
.qa-summary {
  border: 1px solid #e0e5f5;
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 12px;
  background: #fff;
}

.qa-summary[data-tone="ok"] {
  border-color: #b7ebcf;
  background: #f2fff8;
}

.qa-summary[data-tone="warning"] {
  border-color: #ffe0a3;
  background: #fffaf0;
}

.qa-summary[data-tone="danger"] {
  border-color: #ffc2c2;
  background: #fff5f5;
}

.long-image-preview {
  border: 1px solid #d8def8;
  border-radius: 8px;
  overflow: hidden;
  background: #fff;
}

.long-image-preview img {
  width: 100%;
  max-height: 520px;
  object-fit: contain;
  background: #f7f8fb;
}
```

- [ ] **Step 7: Verify**

Run:

```bash
npm run build
```

Expected: pass.

- [ ] **Step 8: Commit**

```bash
git add src/App.vue src/styles.css
git commit -m "feat: surface QA and version result metadata"
```

---

### Task 8: Homepage and Settings Product Polish

**Files:**
- Modify: `src/App.vue`
- Modify: `src/styles.css`

- [ ] **Step 1: Add recent task list on home**

Add computed:

```js
const recentTasks = computed(() => tasks.slice(0, 5));
```

Render on home:

```vue
<article class="panel">
  <div class="panel-head"><h2>最近任务</h2></div>
  <div class="recent-list">
    <button v-for="task in recentTasks" :key="task.id" type="button" @click="editTask(task)">
      <b>{{ task.title }}</b>
      <span>{{ statusText(task.status) }} · {{ task.updatedAt }}</span>
    </button>
  </div>
</article>
```

- [ ] **Step 2: Add system readiness cards**

Render on home:

```vue
<article class="panel span-3">
  <div class="panel-head"><h2>系统状态</h2></div>
  <div class="readiness-grid">
    <div><span>后端 API</span><b>{{ hasApiBase() ? "已配置" : "未配置" }}</b></div>
    <div><span>图片模型</span><b>{{ imageKeyConfigured ? "已就绪" : "待配置" }}</b></div>
    <div><span>Agent 方案</span><b>{{ account.mode }}</b></div>
  </div>
</article>
```

- [ ] **Step 3: Add settings diagnostics**

In settings, add:

```vue
<div class="settings-list">
  <div><span>生成 API</span><b>{{ selectedProvider.endpoint }}</b></div>
  <div><span>图片模型</span><b>{{ modelSettings.model }}</b></div>
  <div><span>Key 状态</span><b>{{ imageKeyConfigured ? "已识别" : "未配置" }}</b></div>
  <div><span>失败处理</span><b>直接返回上游错误，不使用本地图片回退</b></div>
</div>
```

- [ ] **Step 4: Add CSS**

```css
.recent-list {
  display: grid;
  gap: 8px;
}

.recent-list button,
.readiness-grid div {
  border: 1px solid #e0e5f5;
  background: #fff;
  border-radius: 8px;
  padding: 12px;
  text-align: left;
}

.readiness-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}
```

- [ ] **Step 5: Verify**

Run:

```bash
npm run build
```

Expected: pass.

- [ ] **Step 6: Commit**

```bash
git add src/App.vue src/styles.css
git commit -m "feat: improve homepage and diagnostics"
```

---

### Task 9: Documentation and Final Verification

**Files:**
- Modify: `docs/API.md`
- Modify: `docs/ARCHITECTURE.md`
- Modify: `docs/ROADMAP.md`
- Modify: `README.md`

- [ ] **Step 1: Update API docs**

Document:

- `POST /api/generation-briefs`
- `GET /api/generation-briefs/:id`
- `brief_id` accepted by `/api/generation-results`
- detail versions can return `long_image` and `long_image_url`
- result items include `prompt`, `negative_prompt`, `scene_id`, `qa_status`

- [ ] **Step 2: Update architecture docs**

Add the brief-driven architecture:

```text
Task
→ GenerationBrief
→ GenerationScene[]
→ GloopAPI generation
→ QualityReport
→ Version
```

- [ ] **Step 3: Update README**

Add a concise note:

```markdown
The first production workflow uses Agent-generated briefs before image generation. Detail tasks are planned as storyboards so long-image generation can be assembled from modules instead of asking an image model for one oversized page.
```

- [ ] **Step 4: Full verification**

Run:

```bash
python3 -m unittest tests/test_orchestrator_brief.py
python3 -m py_compile api_server.py crewai_orchestrator.py
npm run build
rg -n "<select|</select>|<option" src/App.vue src/styles.css
```

Expected:

- Python tests pass.
- Python compile passes.
- Vite build passes.
- Native select scan has no matches.

- [ ] **Step 5: API smoke if server is running**

Run:

```bash
curl -sS --max-time 3 http://localhost:8090/api/health
curl -sS --max-time 3 http://localhost:8090/api/generation-briefs \
  -H 'Content-Type: application/json' \
  -d '{"task_type":"detail","product_name":"早教机","product_info":"护眼屏幕、双语启蒙、故事机、可充电","platform":"淘宝","ratio":"750:3200","image_count":5}'
```

Expected:

- Health shows production mode and GloopAPI provider.
- Brief response contains `storyboard.canvas.target_height = 3200`.

- [ ] **Step 6: Commit**

```bash
git add README.md docs/API.md docs/ARCHITECTURE.md docs/ROADMAP.md
git commit -m "docs: document brief-driven generation workflow"
```

---

## Review Checklist

Before declaring implementation complete:

- [ ] `/api/generation-results` can still work without `brief_id` by creating one internally.
- [ ] `/api/generation-results` uses scene prompts, not the old one-size prompt.
- [ ] Detail task with `750:3200` creates storyboard metadata and long image representation.
- [ ] Frontend shows four workflow steps and blocks invalid steps.
- [ ] Agent brief cards are visible after generating a plan.
- [ ] Result cards expose QA state and prompt summary.
- [ ] History remains usable for completed tasks.
- [ ] Settings still masks API keys.
- [ ] No native `<select>` exists.
- [ ] No local image fallback is used when GloopAPI fails.

## Execution Choice

Recommended execution mode: **Subagent-Driven**.

Reason: backend contract work and frontend UI work can run in parallel after Task 1 establishes the brief shape. Use one subagent for backend brief/results, one for frontend workflow UI, and keep a review pass after each task.
