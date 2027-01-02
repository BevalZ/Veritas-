"""Local report action service helpers."""

import json
import platform
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

from .followups import load_followup_history
from .namespace_utils import namespace_value as _namespace_value
from .report_action_panel import report_action_service_url
from .text_utils import _brief_text

__all__ = [
    "report_action_service_health",
    "_report_action_entrypoint",
    "ensure_report_action_service_from_namespace",
    "open_html_artifact",
    "report_action_api_response_from_namespace",
    "_read_json_request_body",
    "serve_report_actions_from_namespace",
]


def report_action_service_health(host="127.0.0.1", port=8765, timeout=0.5):
    """Return the local report action service health payload, or None when unavailable."""
    try:
        with urllib.request.urlopen(f"{report_action_service_url(host, port)}/health", timeout=timeout) as resp:
            if resp.status != 200:
                return None
            payload = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
            if payload.get("ok"):
                return payload
    except Exception:
        return None
    return None


def _report_action_entrypoint():
    candidate = Path(__file__).resolve().parents[1] / "paper_audit.py"
    if candidate.exists():
        return candidate
    return Path(sys.argv[0]).resolve()


def ensure_report_action_service_from_namespace(namespace, host="127.0.0.1", port=8765, log_path: Path = None, startup_timeout=2.0):
    """Start or reuse the localhost action service used by generated HTML reports."""
    health_func = _namespace_value(namespace, "report_action_service_health", report_action_service_health)
    service_url_func = _namespace_value(namespace, "report_action_service_url", report_action_service_url)
    entrypoint_func = _namespace_value(namespace, "_report_action_entrypoint", _report_action_entrypoint)
    subprocess_module = _namespace_value(namespace, "subprocess", subprocess)
    sys_module = _namespace_value(namespace, "sys", sys)

    existing = health_func(host=host, port=port, timeout=0.3)
    if existing:
        return {"ok": True, "status": "already_running", "url": service_url_func(host, port), "health": existing}

    command = [
        sys_module.executable,
        str(entrypoint_func()),
        "--serve-report-actions",
        "--report-actions-port",
        str(int(port)),
    ]
    popen_kwargs = {
        "stdin": subprocess_module.DEVNULL,
        "start_new_session": True,
    }
    if log_path:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        log_file = open(log_path, "a", encoding="utf-8")
        popen_kwargs["stdout"] = log_file
        popen_kwargs["stderr"] = subprocess_module.STDOUT
    else:
        log_file = None
        popen_kwargs["stdout"] = subprocess_module.DEVNULL
        popen_kwargs["stderr"] = subprocess_module.DEVNULL

    try:
        process = subprocess_module.Popen(command, **popen_kwargs)
    except Exception as e:
        if log_file:
            log_file.close()
        return {"ok": False, "status": "start_failed", "url": service_url_func(host, port), "error": f"{type(e).__name__}: {_brief_text(str(e), 240)}"}
    finally:
        if log_file:
            log_file.close()

    deadline = time.time() + float(startup_timeout)
    while time.time() < deadline:
        health = health_func(host=host, port=port, timeout=0.3)
        if health:
            return {"ok": True, "status": "started", "url": service_url_func(host, port), "pid": process.pid, "health": health}
        if process.poll() is not None:
            return {"ok": False, "status": "exited", "url": service_url_func(host, port), "pid": process.pid, "returncode": process.returncode}
        time.sleep(0.1)
    return {"ok": True, "status": "starting", "url": service_url_func(host, port), "pid": process.pid}


def open_html_artifact(html_path: Path):
    html_abs = str(Path(html_path).resolve())
    webbrowser.open(f"file:///{html_abs}" if platform.system() == "Windows" else f"file://{html_abs}")


def report_action_api_response_from_namespace(namespace, route, payload):
    """Return the shared response payload for local report action endpoints."""
    context = payload.get("context") or {}
    if route == "/followups":
        history = payload.get("history", False)
        if history is True:
            if "revision" in payload and not isinstance(payload["revision"], str):
                raise ValueError("无效的历史版本")
            load_history = _namespace_value(namespace, "load_followup_history", load_followup_history)
            return load_history(context, language=payload.get("language"), revision=payload.get("revision"))
        if history is not False or "revision" in payload:
            raise ValueError("无效的历史版本请求")

    normalize_language = _namespace_value(namespace, "normalize_followup_language")
    load_followups = _namespace_value(namespace, "load_existing_followups")
    generate_and_save = _namespace_value(namespace, "generate_and_save_followup_draft")
    if not callable(normalize_language) or not callable(load_followups) or not callable(generate_and_save):
        raise RuntimeError("report action API namespace is incomplete")

    language = normalize_language(payload.get("language"))
    if route == "/followups":
        return load_followups(context, language=language)
    kind = payload.get("kind")
    result = generate_and_save(
        kind,
        context,
        language=language,
        identity=payload.get("identity"),
        selected_issues=payload.get("selected_issues"),
        custom_concerns=payload.get("custom_concerns"),
        tone=payload.get("tone"),
        disclaimer_confirmed=bool(payload.get("disclaimer_confirmed")),
        timeout=_namespace_value(namespace, "LLM_TIMEOUT"),
        edited_draft=payload.get("edited_draft"),
    )
    return {
        "ok": True,
        "kind": result.get("kind"),
        "language": result.get("language"),
        "tone": result.get("tone"),
        "model": result.get("model"),
        "text": result.get("text"),
        "paths": result.get("paths"),
    }


def _read_json_request_body(handler, max_bytes=2_000_000):
    length = int(handler.headers.get("Content-Length", "0") or "0")
    if length > max_bytes:
        raise ValueError("request_too_large")
    body = handler.rfile.read(length).decode("utf-8", errors="replace")
    return json.loads(body or "{}")


def serve_report_actions_from_namespace(namespace, host="127.0.0.1", port=8765):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    print_func = _namespace_value(namespace, "print", print)
    api_response = _namespace_value(namespace, "_report_action_api_response")
    if not callable(api_response):
        api_response = lambda route, payload: report_action_api_response_from_namespace(namespace, route, payload)

    class Handler(BaseHTTPRequestHandler):
        server_version = "PaperAuditActions/1.0"

        def _send_json(self, payload, status=200):
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):
            self._send_json({"ok": True})

        def do_GET(self):
            if self.path.rstrip("/") == "/health":
                self._send_json({"ok": True, "model": _namespace_value(namespace, "LLM_MODEL", "")})
            else:
                self._send_json({"ok": False, "error": "not_found"}, 404)

        def do_POST(self):
            route = self.path.rstrip("/")
            if route not in {"/generate", "/followups"}:
                self._send_json({"ok": False, "error": "not_found"}, 404)
                return
            try:
                payload = _read_json_request_body(self)
                self._send_json(api_response(route, payload))
            except ValueError as e:
                status = 413 if str(e) == "request_too_large" else 400
                self._send_json({"ok": False, "error": str(e)}, status)
            except Exception as e:
                self._send_json({"ok": False, "error": f"{type(e).__name__}: {_brief_text(str(e), 300)}"}, 500)

        def log_message(self, fmt, *args):
            print_func(f"[report-actions] {self.address_string()} {fmt % args}")

    httpd = ThreadingHTTPServer((host, int(port)), Handler)
    print_func(f"🌐 报告动作服务已启动: http://{host}:{port}")
    print_func("   在HTML报告中点击“生成 PubPeer Comment”或“生成期刊 Letter”即可调用已配置的LLM。按 Ctrl+C 停止。")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print_func("\n⏹️ 报告动作服务已停止")
    finally:
        httpd.server_close()
    return 0
