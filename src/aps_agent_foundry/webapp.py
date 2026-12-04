"""Loopback planner. Each tab holds its own imported snapshot and comparison plans."""

from __future__ import annotations

import argparse
import asyncio
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from aps_agent_foundry.connectors.cable_files import (
    MAX_UPLOAD_BYTES,
    load_cable_input,
    template_bytes,
)
from aps_agent_foundry.schemas import CableScenario, CableSnapshot
from aps_agent_foundry.services.cable_run import load_selected_snapshot
from aps_agent_foundry.solver.ortools_aps import solve_cable_schedule

_ASSETS = Path(__file__).parent / "static"
_STATIC = {
    "/": ("planner.html", "text/html; charset=utf-8"),
    "/planner.css": ("planner.css", "text/css; charset=utf-8"),
    "/planner.js": ("planner.js", "text/javascript; charset=utf-8"),
}
_JSON_LIMIT = 16 * 1024 * 1024


class PlannerHandler(BaseHTTPRequestHandler):
    def _reply(self, body: bytes, mime: str, status: int = 200, download: str = "") -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; "
            "style-src 'self' 'unsafe-inline'; connect-src 'self'; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: Any, status: int = 200) -> None:
        self._reply(
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            status,
        )

    def _local_host(self) -> bool:
        port = self.server.server_port
        valid = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            valid |= {"127.0.0.1", "localhost"}
        return self.headers.get("Host", "").lower() in valid

    def do_GET(self) -> None:
        if not self._local_host():
            self._json({"error": "请通过本机地址访问。"}, 403)
            return
        path = urlsplit(self.path).path
        if path in _STATIC:
            filename, mime = _STATIC[path]
            self._reply((_ASSETS / filename).read_bytes(), mime)
        elif path == "/api/default":
            try:
                self._json(load_selected_snapshot().model_dump(mode="json"))
            except (ValueError, OSError) as exc:
                self._json({"error": str(exc)}, 422)
        elif path in {"/api/template.xlsx", "/api/template.zip"}:
            fmt = path.rsplit(".", 1)[1]
            mime = (
                "application/zip"
                if fmt == "zip"
                else ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            )
            self._reply(template_bytes(fmt), mime, download=f"cable-input.{fmt}")
        else:
            self._json({"error": "找不到所请求的页面。"}, 404)

    def do_POST(self) -> None:
        origin = self.headers.get("Origin")
        if not self._local_host() or (origin and origin != f"http://{self.headers['Host']}"):
            self._json({"error": "仅接收本地工作台发起的请求。"}, 403)
            return
        endpoint = urlsplit(self.path)
        if endpoint.path not in {"/api/import", "/api/solve", "/api/translate"}:
            self._json({"error": "未知操作。"}, 404)
            return
        is_import = endpoint.path == "/api/import"
        expected_type = "application/octet-stream" if is_import else "application/json"
        if self.headers.get_content_type() != expected_type:
            self._json({"error": "请求数据类型不正确。"}, 415)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            limit = MAX_UPLOAD_BYTES if is_import else _JSON_LIMIT
            if not 0 < size <= limit:
                self._json({"error": f"文件或请求为空，或超过 {limit // 1024} KB。"}, 413)
                return
            raw = self.rfile.read(size)
            if is_import:
                fmt = parse_qs(endpoint.query).get("format", [""])[0]
                if fmt not in {"xlsx", "zip"}:
                    raise ValueError("请导入 .xlsx 工作簿或 .zip 格式的 CSV 模板包。")
                result = load_cable_input(raw, f"upload.{fmt}")
            else:
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    raise ValueError("请求应为对象。")
                snapshot = CableSnapshot.model_validate(data.get("snapshot"))
                if endpoint.path == "/api/solve":
                    scenario = CableScenario.model_validate(data.get("scenario", {}))
                    result = solve_cable_schedule(snapshot, scenario)
                else:
                    from aps_agent_foundry.agents.cable_agent import translate_request

                    note = data.get("note")
                    if data.get("consent") is not True or not isinstance(note, str):
                        raise ValueError("请填写指令并确认发送范围。")
                    if not 0 < len(note.strip()) <= 1000:
                        raise ValueError("指令长度应为 1–1000 个字符。")
                    try:
                        result = asyncio.run(translate_request(snapshot, note))
                    except ValueError:
                        raise
                    except Exception:
                        self._json({"error": "模型解析失败，请检查模型配置或使用手动条件。"}, 502)
                        return
            self._json(result.model_dump(mode="json"))
        except (ValueError, KeyError) as exc:
            self._json({"error": str(exc)}, 422)


def main() -> None:
    parser = argparse.ArgumentParser(description="机器人线缆本地试排工作台")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), PlannerHandler) as server:
        print(f"本地排产工作台 http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
