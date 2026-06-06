import os
import tempfile
import unittest

from flow_orchestrator import (
    DesignRequest,
    build_detail_long_image_manifest,
    build_generation_brief,
    build_generation_outputs_from_scenes,
    build_gloopapi_llm_generation_brief,
    build_local_generation_brief,
    create_generation_brief,
    create_generation_result,
    create_design_plan,
    create_task,
    get_bootstrap,
    get_generation_brief,
    get_settings,
    list_agent_task_runs,
    update_settings,
)


class StoreIsolationMixin:
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._previous_store_path = os.environ.get("APP_STORE_PATH")
        os.environ["APP_STORE_PATH"] = os.path.join(self._tmpdir.name, "app_store.json")
        self._previous_env = {
            key: os.environ.get(key)
            for key in (
                "GLOOPAPI_API_KEY",
                "DASHSCOPE_API_KEY",
                "GLOOPAPI_LLM_API_KEY",
                "IMAGE_PROVIDER",
                "IMAGE_MODEL",
                "LLM_MODEL",
                "LLM_ENDPOINT",
            )
        }
        for key in self._previous_env:
            os.environ.pop(key, None)

    def tearDown(self):
        if self._previous_store_path is None:
            os.environ.pop("APP_STORE_PATH", None)
        else:
            os.environ["APP_STORE_PATH"] = self._previous_store_path
        for key, value in self._previous_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self._tmpdir.cleanup()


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
        self.assertEqual(brief["flow_type"], "hero_image_flow")
        self.assertEqual(len(brief["scenes"]), 4)
        self.assertTrue(all(scene["flow_type"] == "hero_image_flow" for scene in brief["scenes"]))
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
        self.assertEqual(brief["flow_type"], "detail_image_flow")
        self.assertEqual(brief["storyboard"]["canvas"]["width"], 750)
        self.assertEqual(brief["storyboard"]["canvas"]["target_height"], 6400)
        self.assertGreaterEqual(len(brief["storyboard"]["sections"]), 5)
        self.assertTrue(any(section["render_mode"] == "layout_render" for section in brief["storyboard"]["sections"]))
        self.assertTrue(any(scene["output_type"] == "detail_section" for scene in brief["scenes"]))
        self.assertTrue(all(scene["flow_type"] == "detail_image_flow" for scene in brief["scenes"]))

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
        self.assertEqual(brief["flow_type"], "replica_image_flow")
        self.assertIn("replica_strategy", brief)
        self.assertIn("risk_elements", brief["replica_strategy"])
        self.assertEqual(len(brief["scenes"]), 2)
        self.assertTrue(all(scene["flow_type"] == "replica_image_flow" for scene in brief["scenes"]))

    def test_detail_5000_ratio_uses_5000_canvas(self):
        request = DesignRequest(
            product_name="儿童书桌",
            product_info="可升降、护眼灯、分区收纳",
            task_type="detail",
            task_kind="详情图",
            platform="天猫",
            ratio="750:5000",
            image_count=5,
        )

        brief = build_generation_brief(request)

        self.assertEqual(brief["storyboard"]["canvas"]["width"], 750)
        self.assertEqual(brief["storyboard"]["canvas"]["target_height"], 10000)


class GenerationBriefPersistenceTests(StoreIsolationMixin, unittest.TestCase):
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

    def test_task_defaults_survive_empty_frontend_payload_fields(self):
        task = create_task(
            {
                "task_type": "hero",
                "task_kind": "主图",
                "product_name": "迷你电脑",
                "product_info": "AMD 处理器，24GB 内存，适合办公",
                "platform": "天猫",
                "ratio": "1:1",
                "image_count": 4,
            }
        )["data"]

        created = create_generation_brief(
            {
                "task_id": task["id"],
                "task_type": "hero",
                "task_kind": "主图",
                "product_name": "迷你电脑",
                "product_info": "",
                "platform": "天猫",
                "ratio": "1:1",
                "image_count": 4,
            }
        )

        self.assertTrue(created["ok"])
        self.assertIn("AMD 处理器", created["data"]["product_insight"]["selling_points"][0])


class AgentTaskRunTests(StoreIsolationMixin, unittest.TestCase):
    def test_list_agent_task_runs_includes_briefs_and_versions(self):
        created = create_generation_brief(
            {
                "task_type": "hero",
                "product_name": "便携咖啡机",
                "product_info": "一键萃取，适合办公室和露营",
                "platform": "天猫",
                "ratio": "1:1",
                "image_count": 2,
            }
        )
        brief = created["data"]

        response = list_agent_task_runs(limit=10)
        runs = response["data"]["items"]
        planning_run = next(item for item in runs if item["source_id"] == brief["id"])
        version_run = next(item for item in runs if item["source_id"] == "ver-hero-1001-v2")

        self.assertTrue(response["ok"])
        self.assertEqual(planning_run["run_type"], "generation_brief")
        self.assertEqual(planning_run["status"], "planning")
        self.assertEqual(planning_run["task_id"], brief["task_id"])
        self.assertEqual(planning_run["task_type"], "hero")
        self.assertEqual(planning_run["agent_count"], len(brief["scenes"]))
        self.assertEqual(planning_run["brief_id"], brief["id"])
        self.assertIn("product_insight", planning_run["agents"])
        self.assertEqual(version_run["run_type"], "generation_version")
        self.assertEqual(version_run["status"], "completed")

    def test_list_agent_task_runs_filters_limits_and_masks_secrets(self):
        secret = "sk-test-gloopapi-llm-secret"
        update_settings({"llm_provider": {"api_key": secret}})
        create_generation_brief(
            {
                "task_type": "detail",
                "product_name": "早教机",
                "product_info": "护眼屏幕、双语启蒙、故事机、可充电",
                "platform": "淘宝",
                "ratio": "750:3200",
                "image_count": 3,
            }
        )

        response = list_agent_task_runs(task_type="detail", limit=1)
        runs = response["data"]["items"]

        self.assertEqual(len(runs), 1)
        self.assertEqual(response["data"]["total"], 1)
        self.assertEqual(response["data"]["filters"], {"task_type": "detail", "status": "all", "limit": 1})
        self.assertEqual(runs[0]["task_type"], "detail")
        self.assertNotIn(secret, str(response))

    def test_bootstrap_includes_recent_agent_task_runs_without_secrets(self):
        secret = "sk-test-gloopapi-image-secret"
        update_settings({"image_provider": {"api_key": secret}})
        create_generation_brief(
            {
                "task_type": "hero",
                "product_name": "便携咖啡机",
                "product_info": "一键萃取，适合办公室和露营",
                "platform": "天猫",
                "ratio": "1:1",
                "image_count": 2,
            }
        )

        bootstrap = get_bootstrap()
        runs = bootstrap["data"]["agent_task_runs"]["items"]

        self.assertGreaterEqual(len(runs), 1)
        self.assertIn("run_type", runs[0])
        self.assertNotIn(secret, str(bootstrap))

    def test_list_agent_task_runs_rejects_invalid_limit(self):
        with self.assertRaisesRegex(ValueError, "limit must be an integer"):
            list_agent_task_runs(limit="many")


class LLMProviderSettingsTests(StoreIsolationMixin, unittest.TestCase):
    def test_llm_provider_does_not_reuse_image_gloopapi_key(self):
        image_secret = "sk-test-gloopapi-image-secret"

        update_settings({"llm_provider": {"clear_api_key": True}})
        update_settings({"image_provider": {"api_key": image_secret}})
        settings = get_settings()["data"]

        self.assertTrue(settings["image_provider"]["key_configured"])
        self.assertFalse(settings["llm_provider"]["key_configured"])
        self.assertEqual(settings["llm_provider"]["masked_key"], "")
        self.assertNotIn(image_secret, str(settings))

        updated = update_settings({"llm_provider": {"api_key": image_secret}})["data"]
        self.assertTrue(updated["image_provider"]["key_configured"])
        self.assertFalse(updated["llm_provider"]["key_configured"])
        self.assertEqual(updated["llm_provider"]["masked_key"], "")

    def test_gloopapi_llm_settings_store_key_backend_side_and_mask_responses(self):
        secret = "sk-test-gloopapi-llm-secret"

        updated = update_settings(
            {
                "llm_provider": {
                    "provider": "gloopapi",
                    "model": "qwen-plus",
                    "endpoint": "https://gloopapi.com/v1/chat/completions",
                    "api_key": secret,
                }
            }
        )
        settings = updated["data"]
        llm_provider = settings["llm_provider"]

        self.assertEqual(llm_provider["provider"], "gloopapi")
        self.assertEqual(llm_provider["model"], "qwen-plus")
        self.assertEqual(llm_provider["endpoint"], "https://gloopapi.com/v1/chat/completions")
        self.assertTrue(llm_provider["key_configured"])
        self.assertEqual(llm_provider["masked_key"], "sk-tes****cret")
        self.assertNotIn("api_keys", settings)
        self.assertNotIn(secret, str(get_settings()))
        self.assertNotIn(secret, str(get_bootstrap()))

    def test_gloopapi_llm_enhancement_uses_stubbed_chat_completions(self):
        secret = "sk-test-gloopapi-llm-secret"
        update_settings({"llm_provider": {"api_key": secret}})
        captured = {}

        def fake_request(url, headers, body, timeout):
            captured["url"] = url
            captured["headers"] = headers
            captured["body"] = body
            captured["timeout"] = timeout
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"title":"GloopAPI 强化方案","strategy":["LLM 卖点"],'
                                '"prompt":"LLM prompt","checklist":["LLM check"],'
                                '"negative_prompt":"LLM negative"}'
                            )
                        }
                    }
                ]
            }

        plan = create_design_plan(
            {
                "product_name": "便携咖啡机",
                "product_info": "一键萃取，适合办公室和露营",
                "task_type": "hero",
            },
            mode="real",
            chat_request=fake_request,
        )

        self.assertEqual(captured["url"], "https://gloopapi.com/v1/chat/completions")
        self.assertEqual(captured["headers"]["Authorization"], f"Bearer {secret}")
        self.assertEqual(captured["body"]["model"], "qwen-plus")
        self.assertEqual(plan["mode"], "real")
        self.assertEqual(plan["title"], "GloopAPI 强化方案")
        self.assertEqual(plan["strategy"], ["LLM 卖点"])
        self.assertNotIn(secret, str(plan))

    def test_gloopapi_llm_can_enhance_generation_brief_without_network(self):
        secret = "sk-test-gloopapi-llm-secret"
        update_settings({"llm_provider": {"api_key": secret}})
        request = DesignRequest(
            product_name="便携咖啡机",
            product_info="一键萃取，适合办公室和露营",
            task_type="hero",
            task_kind="主图",
            platform="天猫",
            image_count=2,
        )
        baseline = build_local_generation_brief(request)
        captured = {}

        def fake_request(url, headers, body, timeout):
            captured["url"] = url
            captured["headers"] = headers
            captured["body"] = body
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                '{"creative_strategy":{"style":"LLM 高级棚拍","visual_goal":"突出便携",'
                                '"composition":"商品居中，柔光，低噪背景","copy_hierarchy":[]},'
                                '"scenes":[{"id":"llm-scene-1","prompt":"LLM prompt 1","negative_prompt":"bad",'
                                '"output_type":"candidate_image","section_id":"","model_size":"1024x1024"}]}'
                            )
                        }
                    }
                ]
            }

        enhanced = build_gloopapi_llm_generation_brief(
            request,
            baseline,
            get_settings()["data"]["llm_provider"],
            chat_request=fake_request,
        )

        self.assertEqual(captured["url"], "https://gloopapi.com/v1/chat/completions")
        self.assertEqual(captured["headers"]["Authorization"], f"Bearer {secret}")
        self.assertEqual(captured["body"]["model"], "qwen-plus")
        self.assertEqual(enhanced["task_type"], "hero")
        self.assertEqual(enhanced["creative_strategy"]["style"], "LLM 高级棚拍")
        self.assertEqual(enhanced["scenes"][0]["prompt"], "LLM prompt 1")
        self.assertEqual(enhanced["llm_enhancement"]["status"], "enhanced")

    def test_generation_brief_falls_back_when_llm_times_out(self):
        update_settings({"llm_provider": {"api_key": "sk-test-gloopapi-llm-secret"}})
        request = DesignRequest(
            product_name="便携咖啡机",
            product_info="一键萃取，适合办公室和露营",
            task_type="hero",
            task_kind="主图",
            platform="天猫",
            image_count=2,
        )

        def timeout_request(url, headers, body, timeout):
            raise TimeoutError("timed out")

        brief = build_generation_brief(request, chat_request=timeout_request)

        self.assertEqual(brief["flow_type"], "hero_image_flow")
        self.assertEqual(brief["llm_enhancement"]["status"], "failed")
        self.assertIn("timed out", brief["llm_enhancement"]["error"])
        self.assertEqual(len(brief["scenes"]), 2)


class GenerationSceneOutputTests(unittest.TestCase):
    def test_build_outputs_preserves_scene_metadata(self):
        scenes = [
            {
                "id": "scene-hero-1",
                "prompt": "prompt a",
                "negative_prompt": "negative",
                "output_type": "candidate_image",
                "section_id": "",
            },
            {
                "id": "scene-hero-2",
                "prompt": "prompt b",
                "negative_prompt": "negative",
                "output_type": "candidate_image",
                "section_id": "",
            },
        ]
        urls = ["https://example.com/a.png", "https://example.com/b.png"]

        outputs = build_generation_outputs_from_scenes("task-1", 1, scenes, urls, "GloopAPI")

        self.assertEqual(outputs[0]["scene_id"], "scene-hero-1")
        self.assertEqual(outputs[0]["prompt"], "prompt a")
        self.assertEqual(outputs[0]["negative_prompt"], "negative")
        self.assertEqual(outputs[0]["output_type"], "candidate_image")
        self.assertEqual(outputs[0]["qa_status"], "pending")
        self.assertEqual(outputs[1]["url"], "https://example.com/b.png")


class DemoImageProviderTests(StoreIsolationMixin, unittest.TestCase):
    def test_demo_image_provider_is_available_without_key(self):
        settings = update_settings({"image_provider": {"provider": "demo", "model": "demo-gallery"}})["data"]

        demo_provider = next(item for item in settings["image_providers"] if item["id"] == "demo")

        self.assertEqual(settings["image_provider"]["provider"], "demo")
        self.assertEqual(settings["image_provider"]["model"], "demo-gallery")
        self.assertTrue(settings["image_provider"]["key_configured"])
        self.assertEqual(settings["image_provider"]["masked_key"], "")
        self.assertEqual(demo_provider["label"], "演示图片 Provider")
        self.assertTrue(demo_provider["key_configured"])

    def test_demo_image_provider_generates_version_without_network_key(self):
        update_settings({"image_provider": {"provider": "demo", "model": "demo-gallery"}})
        created = create_generation_brief(
            {
                "task_type": "hero",
                "product_name": "ACEMAGICIAN M1 迷你电脑",
                "product_info": "AMD 锐龙7 7735HS，24GB LPDDR5，512GB SSD，支持双屏 4K。",
                "platform": "天猫",
                "ratio": "1:1",
                "image_count": 3,
            }
        )

        version = create_generation_result({"brief_id": created["data"]["id"]})["data"]

        self.assertEqual(version["provider"], "demo")
        self.assertEqual(version["mode"], "demo")
        self.assertEqual(version["status"], "completed")
        self.assertEqual(len(version["results"]), 3)
        self.assertTrue(all(item["url"].startswith("/demo-results/") for item in version["results"]))
        self.assertEqual(
            [item["url"] for item in version["results"]],
            [
                "/demo-results/mini-pc-main.png",
                "/demo-results/mini-pc-main-2.png",
                "/demo-results/mini-pc-main-3.png",
            ],
        )
        self.assertNotIn("演示图", version["results"][0]["labels"])
        self.assertNotIn("演示图片 Provider", version["results"][0]["labels"])

    def test_demo_detail_task_uses_prepared_detail_image_for_long_image(self):
        update_settings({"image_provider": {"provider": "demo", "model": "demo-gallery"}})
        created = create_generation_brief(
            {
                "task_type": "detail",
                "product_name": "轻巧手持挂烫机",
                "product_info": "25 秒快速出汽，1200W 大功率，轻巧便携，温和护衣。",
                "platform": "京东",
                "ratio": "750:3200",
                "image_count": 3,
            }
        )

        version = create_generation_result({"brief_id": created["data"]["id"]})["data"]

        self.assertEqual(version["provider"], "demo")
        self.assertEqual(version["mode"], "demo")
        self.assertEqual(len(version["results"]), 5)
        self.assertEqual(len({item["url"] for item in version["results"]}), 5)
        self.assertEqual(
            [item["url"] for item in version["results"]],
            [
                "/demo-results/detail/garment-steamer-detail-1.png",
                "/demo-results/detail/garment-steamer-detail-2.png",
                "/demo-results/detail/garment-steamer-detail-3.png",
                "/demo-results/detail/garment-steamer-detail-4.png",
                "/demo-results/detail/garment-steamer-detail-5.png",
            ],
        )
        self.assertTrue(all("演示图" not in item["labels"] for item in version["results"]))
        self.assertEqual(version["long_image_url"], "/demo-results/detail/garment-steamer-detail-1.png")
        self.assertEqual(version["cover_url"], version["long_image_url"])
        self.assertEqual(version["long_image"]["width"], 864)
        self.assertEqual(version["long_image"]["height"], 1821)
        self.assertEqual(len(version["long_image"]["sections"]), 5)


class DetailLongImageTests(unittest.TestCase):
    def test_long_image_manifest_uses_storyboard_canvas(self):
        brief = {
            "id": "brief-1",
            "storyboard": {
                "canvas": {"width": 750, "target_height": 6400},
                "sections": [
                    {"id": "hero", "title": "首屏", "height": 760, "render_mode": "image_generation"},
                    {"id": "parameters", "title": "参数", "height": 520, "render_mode": "layout_render"},
                ],
            },
        }
        results = [{"section_id": "hero", "url": "https://example.com/hero.png"}]

        manifest = build_detail_long_image_manifest("task-detail", 1, brief, results)

        self.assertEqual(manifest["width"], 750)
        self.assertEqual(manifest["height"], 6400)
        self.assertEqual(len(manifest["sections"]), 2)
        self.assertTrue(manifest["url"].startswith("data:image/svg+xml"))
        self.assertIn("%E9%A6%96%E5%B1%8F", manifest["url"])


if __name__ == "__main__":
    unittest.main()
