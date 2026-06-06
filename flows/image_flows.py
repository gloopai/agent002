"""Business flows for ecommerce image generation briefs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def normalize_task_type(task_type: str, task_kind: str = "") -> str:
    normalized = (task_type or "").strip().lower()
    if normalized in {"hero", "detail", "replica"}:
        return normalized
    kind = (task_kind or "").strip()
    if kind in {"主图", "主图任务"}:
        return "hero"
    if kind in {"详情", "详情图", "详情图任务"}:
        return "detail"
    if kind in {"复刻", "复刻任务"}:
        return "replica"
    return "hero"


def task_kind_from_type(task_type: str) -> str:
    return {"hero": "主图", "detail": "详情图", "replica": "复刻"}.get(task_type, "主图")


def openai_size_for_ratio(ratio: str) -> str:
    if ratio in {"3:4", "4:5", "750:3200", "750:5000"}:
        return "1024x1536"
    if ratio == "16:9":
        return "1536x1024"
    return "1024x1024"


def split_selling_points(product_info: str) -> list[str]:
    normalized = product_info.replace("、", "\n").replace("，", "\n").replace(",", "\n")
    points = [item.strip(" -•\t") for item in normalized.splitlines() if item.strip(" -•\t")]
    return points[:6] or ["商品主体清晰", "卖点突出"]


def detail_target_height(ratio: str) -> int:
    if ratio == "750:5000":
        return 10000
    if ratio == "750:3200":
        return 6400
    return 6400


class BaseImageFlow:
    flow_type = "base_image_flow"
    task_type = "hero"

    def __init__(self, request: Any):
        self.request = request
        self.task_type = normalize_task_type(str(request.task_type), str(request.task_kind))
        self.task_kind = task_kind_from_type(self.task_type)

    def build_brief(self) -> dict[str, Any]:
        product_insight = self.build_product_insight()
        platform_rules = self.build_platform_rules()
        creative_strategy = self.build_creative_strategy(product_insight)
        storyboard = self.build_storyboard(product_insight, platform_rules)
        replica_strategy = self.build_replica_strategy()
        scenes = self.build_scenes(product_insight, platform_rules, creative_strategy, storyboard, replica_strategy)
        return {
            "id": f"brief-{uuid4().hex[:12]}",
            "flow_type": self.flow_type,
            "task_type": self.task_type,
            "task_kind": self.task_kind,
            "product_insight": product_insight,
            "platform_rules": platform_rules,
            "creative_strategy": creative_strategy,
            "storyboard": storyboard,
            "replica_strategy": replica_strategy,
            "scenes": scenes,
            "quality_rules": self.build_quality_rules(),
            "llm_enhancement": {"provider": "local", "model": "rules", "status": "not_configured"},
            "created_at": _now_iso(),
        }

    def build_product_insight(self) -> dict[str, Any]:
        points = split_selling_points(str(self.request.product_info))
        return {
            "product_name": self.request.product_name,
            "category": "电商商品",
            "selling_points": points,
            "target_audience": "平台目标消费者",
            "visual_subject": f"{self.request.product_name}主体完整展示，突出{points[0]}",
            "risk_notes": ["不要生成错误品牌 logo", "不要虚构不可验证功能", "不要遮挡商品主体"],
        }

    def build_platform_rules(self) -> dict[str, Any]:
        return {
            "platform": self.request.platform,
            "hero_constraints": {"subject_ratio": "55%-75%", "copy_density": "low", "safe_area": "center 80%"},
            "detail_constraints": {
                "width": 750,
                "target_height": detail_target_height(str(self.request.ratio)),
                "recommended_sections": ["首屏", "卖点", "场景", "参数", "保障"],
            },
            "forbidden": ["错误 logo", "乱码文字", "过度夸张功效", "不可验证承诺"],
            "task_type": self.task_type,
        }

    def build_creative_strategy(self, product_insight: dict[str, Any]) -> dict[str, Any]:
        primary_point = product_insight["selling_points"][0]
        return {
            "style": self.request.design_prompt or "干净高级",
            "visual_goal": f"{self.task_kind}突出{primary_point}",
            "composition": "商品主体清晰，留出文案安全区，背景低噪声，柔和商业光影",
            "copy_hierarchy": [
                {"role": "headline", "text": primary_point[:12], "max_chars": 12},
                {"role": "support", "text": self.request.platform, "max_chars": 8},
            ],
        }

    def build_storyboard(self, product_insight: dict[str, Any], platform_rules: dict[str, Any]) -> dict[str, Any] | None:
        return None

    def build_replica_strategy(self) -> dict[str, Any] | None:
        return None

    def build_quality_rules(self) -> list[dict[str, str]]:
        common = [
            {"id": "subject_integrity", "label": "商品主体完整"},
            {"id": "readable_copy", "label": "文字可读且不乱码"},
            {"id": "platform_safe", "label": "符合平台基础规则"},
        ]
        return common

    def build_scenes(
        self,
        product_insight: dict[str, Any],
        platform_rules: dict[str, Any],
        creative_strategy: dict[str, Any],
        storyboard: dict[str, Any] | None,
        replica_strategy: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        return [
            self.scene_item(
                index,
                "candidate_image",
                "",
                0,
                product_insight,
                platform_rules,
                creative_strategy,
                f"版本 {index + 1}",
                replica_strategy,
            )
            for index in range(int(self.request.image_count))
        ]

    def scene_item(
        self,
        index: int,
        output_type: str,
        section_id: str,
        height: int,
        product_insight: dict[str, Any],
        platform_rules: dict[str, Any],
        creative_strategy: dict[str, Any],
        goal: str,
        replica_strategy: dict[str, Any] | None,
    ) -> dict[str, Any]:
        variant_styles = ["白底高级", "场景氛围", "强主体光影", "极简无字", "高转化标签", "柔和商业棚拍"]
        variant = variant_styles[index % len(variant_styles)]
        replica_note = ""
        if replica_strategy:
            change_items = "、".join(replica_strategy["rewrite_strategy"]["change"])
            replica_note = f"低相似复刻策略：改变{change_items}，规避品牌 logo 和受保护版式细节。"
        prompt = (
            f"专业电商{self.task_kind}，商品：{self.request.product_name}。"
            f"视觉主体：{product_insight['visual_subject']}。"
            f"目标：{goal}。风格：{creative_strategy['style']}，{variant}。"
            f"平台：{platform_rules['platform']}。构图：{creative_strategy['composition']}。"
            f"{replica_note}"
            "画面干净，商品完整，商业摄影质感，避免乱码和错误 logo。"
        )
        return {
            "id": f"scene-{self.task_type}-{index + 1}",
            "flow_type": self.flow_type,
            "section_id": section_id,
            "output_type": output_type,
            "render_mode": "image_generation",
            "width": 750 if self.task_type == "detail" else 1024,
            "height": height,
            "model_size": "1024x1536" if self.task_type == "detail" else openai_size_for_ratio(str(self.request.ratio)),
            "prompt": prompt,
            "negative_prompt": "低清晰度、乱码文字、错误 logo、商品遮挡、畸形主体、过度杂乱背景",
            "status": "pending",
        }


class HeroImageFlow(BaseImageFlow):
    flow_type = "hero_image_flow"
    task_type = "hero"

    def __init__(self, request: Any):
        super().__init__(request)
        self.task_type = "hero"
        self.task_kind = task_kind_from_type(self.task_type)

    def build_quality_rules(self) -> list[dict[str, str]]:
        return super().build_quality_rules() + [{"id": "thumbnail_readability", "label": "缩略图可识别"}]


class DetailImageFlow(BaseImageFlow):
    flow_type = "detail_image_flow"
    task_type = "detail"

    def __init__(self, request: Any):
        super().__init__(request)
        self.task_type = "detail"
        self.task_kind = task_kind_from_type(self.task_type)

    def build_storyboard(self, product_insight: dict[str, Any], platform_rules: dict[str, Any]) -> dict[str, Any]:
        target_height = platform_rules["detail_constraints"]["target_height"]
        base_section_height = target_height // 5
        sections = [
            {
                "id": "hero",
                "title": "首屏利益点",
                "height": base_section_height,
                "render_mode": "image_generation",
                "goal": "第一屏说明购买理由",
                "copy_blocks": [{"role": "headline", "text": product_insight["selling_points"][0][:16]}],
            },
            {
                "id": "selling_point_1",
                "title": "核心卖点",
                "height": base_section_height,
                "render_mode": "image_generation",
                "goal": f"解释{product_insight['selling_points'][0]}",
                "copy_blocks": [{"role": "headline", "text": product_insight["selling_points"][0][:16]}],
            },
            {
                "id": "scenario",
                "title": "使用场景",
                "height": base_section_height,
                "render_mode": "image_generation",
                "goal": "展示真实使用场景",
                "copy_blocks": [{"role": "headline", "text": "真实场景体验"}],
            },
            {
                "id": "parameters",
                "title": "规格参数",
                "height": base_section_height,
                "render_mode": "layout_render",
                "goal": "准确展示规格参数",
                "copy_blocks": [{"role": "table", "text": str(self.request.product_info)[:80]}],
            },
            {
                "id": "guarantee",
                "title": "服务保障",
                "height": target_height - base_section_height * 4,
                "render_mode": "layout_render",
                "goal": "降低购买顾虑",
                "copy_blocks": [{"role": "headline", "text": f"{self.request.platform}安心选购"}],
            },
        ]
        return {"canvas": {"width": 750, "target_height": target_height}, "sections": sections}

    def build_scenes(
        self,
        product_insight: dict[str, Any],
        platform_rules: dict[str, Any],
        creative_strategy: dict[str, Any],
        storyboard: dict[str, Any] | None,
        replica_strategy: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        scenes = []
        for index, section in enumerate((storyboard or {}).get("sections", [])):
            scenes.append(
                self.scene_item(
                    index,
                    "detail_section",
                    section["id"],
                    section["height"],
                    product_insight,
                    platform_rules,
                    creative_strategy,
                    section["goal"],
                    replica_strategy,
                )
            )
        return scenes

    def build_quality_rules(self) -> list[dict[str, str]]:
        return super().build_quality_rules() + [
            {"id": "storyboard_complete", "label": "详情模块完整"},
            {"id": "long_image_size", "label": "长图尺寸正确"},
        ]


class ReplicaImageFlow(BaseImageFlow):
    flow_type = "replica_image_flow"
    task_type = "replica"

    def __init__(self, request: Any):
        super().__init__(request)
        self.task_type = "replica"
        self.task_kind = task_kind_from_type(self.task_type)

    def build_replica_strategy(self) -> dict[str, Any]:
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
            "request_note": self.request.design_prompt or "降低相似度并保留电商转化结构",
        }

    def build_quality_rules(self) -> list[dict[str, str]]:
        return super().build_quality_rules() + [{"id": "similarity_risk", "label": "相似度风险可控"}]


def flow_for_request(request: Any) -> BaseImageFlow:
    task_type = normalize_task_type(str(request.task_type), str(request.task_kind))
    if task_type == "detail":
        return DetailImageFlow(request)
    if task_type == "replica":
        return ReplicaImageFlow(request)
    return HeroImageFlow(request)


def build_local_generation_brief(request: Any) -> dict[str, Any]:
    return flow_for_request(request).build_brief()
