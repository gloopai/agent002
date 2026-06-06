"""Local API server for the Vue ecommerce image generation product.

This intentionally uses only the Python standard library so the project can
run without FastAPI or framework dependencies.

Run:
    python3 api_server.py
"""

from __future__ import annotations

import json
import os
from json import JSONDecodeError
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qs, urlparse

from flow_orchestrator import (
    create_asset,
    create_design_plan,
    create_generation_brief,
    create_generation_result,
    create_task,
    get_bootstrap,
    get_generation_brief,
    get_runtime_status,
    get_settings,
    get_task,
    list_agent_task_runs,
    list_assets,
    list_history,
    list_task_versions,
    list_tasks,
    list_templates,
    load_dotenv,
    update_settings,
    update_task,
)


class Handler(BaseHTTPRequestHandler):
    server_version = "YingzaoFlowAPI/0.3"

    def _send_json(self, status: int, body: dict[str, Any]) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        payload = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def do_OPTIONS(self) -> None:
        self._send_json(204, {})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = {key: values[0] for key, values in parse_qs(parsed.query).items() if values}

        try:
            if path == "/api/health":
                self._send_json(200, get_runtime_status())
                return
            if path == "/api/bootstrap":
                self._send_json(200, get_bootstrap())
                return
            if path == "/api/tasks":
                self._send_json(200, list_tasks(task_type=query.get("task_type"), status=query.get("status")))
                return
            if path.startswith("/api/tasks/"):
                self._handle_task_get(path)
                return
            if path == "/api/history":
                self._send_json(200, list_history(task_type=query.get("task_type")))
                return
            if path == "/api/agent-task-runs":
                self._send_json(
                    200,
                    list_agent_task_runs(
                        task_type=query.get("task_type"),
                        status=query.get("status"),
                        limit=query.get("limit") or 25,
                    ),
                )
                return
            if path.startswith("/api/generation-briefs/"):
                brief_id = path.rsplit("/", 1)[-1]
                self._send_json(200, get_generation_brief(brief_id))
                return
            if path == "/api/assets":
                self._send_json(200, list_assets(asset_type=query.get("type"), tag=query.get("tag")))
                return
            if path == "/api/templates":
                self._send_json(200, list_templates(task_type=query.get("task_type")))
                return
            if path == "/api/settings":
                self._send_json(200, get_settings())
                return
            self._send_not_found()
        except KeyError as exc:
            self._send_json(404, {"ok": False, "error": {"code": "not_found", "message": str(exc)}})
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": {"code": "invalid_request", "message": str(exc)}})
        except Exception:
            self._send_json(500, {"ok": False, "error": {"code": "internal_error", "message": "Request failed."}})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        try:
            payload = self._read_json()
            if path == "/api/design-plan":
                self._send_json(200, create_design_plan(payload))
                return
            if path == "/api/generation-briefs":
                self._send_json(200, create_generation_brief(payload))
                return
            if path == "/api/generation-results":
                self._send_json(200, create_generation_result(payload))
                return
            if path == "/api/tasks":
                self._send_json(201, create_task(payload))
                return
            if path == "/api/assets":
                self._send_json(201, create_asset(payload))
                return
            self._send_not_found()
        except JSONDecodeError:
            self._send_json(
                400,
                {"ok": False, "error": {"code": "invalid_json", "message": "Request body must be valid JSON."}},
            )
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": {"code": "invalid_request", "message": str(exc)}})
        except KeyError as exc:
            self._send_json(404, {"ok": False, "error": {"code": "not_found", "message": str(exc)}})
        except RuntimeError as exc:
            message = str(exc)
            if "Image provider HTTP 429" in message:
                self._send_json(429, {"ok": False, "error": {"code": "provider_rate_limited", "message": message}})
                return
            self._send_json(503, {"ok": False, "error": {"code": "provider_unavailable", "message": message}})
        except Exception:
            self._send_json(
                500,
                {"ok": False, "error": {"code": "internal_error", "message": "Request failed."}},
            )

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        try:
            payload = self._read_json()
            if path == "/api/settings":
                self._send_json(200, update_settings(payload))
                return
            if path.startswith("/api/tasks/"):
                self._handle_task_patch(path, payload)
                return
            self._send_not_found()
        except JSONDecodeError:
            self._send_json(
                400,
                {"ok": False, "error": {"code": "invalid_json", "message": "Request body must be valid JSON."}},
            )
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": {"code": "invalid_request", "message": str(exc)}})
        except KeyError as exc:
            self._send_json(404, {"ok": False, "error": {"code": "not_found", "message": str(exc)}})
        except Exception:
            self._send_json(500, {"ok": False, "error": {"code": "internal_error", "message": "Request failed."}})

    def _handle_task_get(self, path: str) -> None:
        parts = path.split("/")
        if len(parts) == 4:
            self._send_json(200, get_task(parts[3]))
            return
        if len(parts) == 5 and parts[4] == "versions":
            self._send_json(200, list_task_versions(parts[3]))
            return
        self._send_not_found()

    def _handle_task_patch(self, path: str, payload: dict[str, Any]) -> None:
        parts = path.split("/")
        if len(parts) == 4:
            self._send_json(200, update_task(parts[3], payload))
            return
        self._send_not_found()

    def _send_not_found(self) -> None:
        self._send_json(404, {"ok": False, "error": {"code": "not_found", "message": "Not found"}})

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")


def main() -> None:
    load_dotenv()
    host = os.environ.get("API_HOST", "0.0.0.0")
    port = int(os.environ.get("API_PORT", "8090"))
    server = HTTPServer((host, port), Handler)
    print(f"API server listening on http://localhost:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
