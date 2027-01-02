"""Local Web Runner helper boundary."""

import datetime
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .artifacts import _artifact_base_from_output
from .file_utils import _safe_name
from .namespace_utils import namespace_value as _namespace_value
from .text_utils import _brief_text


def _web_runner_now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def _web_runner_history_path(path=None):
    return Path(path) if path else Path(".veritas_web") / "runs.json"


def _web_runner_output_base(output):
    if not output:
        return None
    base = _artifact_base_from_output(Path(output))
    if not base.is_absolute():
        base = Path.cwd() / base
    return base


def _web_runner_run_id(input_path):
    seed = f"{time.time()}:{input_path}:{os.getpid()}"
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{hashlib.sha1(seed.encode('utf-8')).hexdigest()[:8]}"


def _web_runner_timestamp():
    return time.strftime("%Y%m%d-%H%M%S")


def _web_runner_input_parts(input_path):
    path = Path(str(input_path or "").strip()).expanduser()
    name = path.name or "audit_project"
    looks_like_file = path.is_file() or (not path.exists() and bool(path.suffix))
    project = path.stem if looks_like_file else name
    parent = path.parent if looks_like_file else path.parent
    return parent, _safe_name(project)


def web_runner_default_output_stem(input_path, timestamp=None):
    parent, project = _web_runner_input_parts(input_path)
    stamp = timestamp or _web_runner_timestamp()
    return str(parent / f"{project}_{stamp}" / "audit_report")


def web_runner_default_output_stem_from_namespace(namespace, input_path, timestamp=None):
    timestamp_func = _namespace_value(namespace, "_web_runner_timestamp", _web_runner_timestamp)
    return web_runner_default_output_stem(input_path, timestamp=timestamp or timestamp_func())


def _web_runner_safe_run(run):
    public = dict(run or {})
    public.pop("_process", None)
    public.pop("_cancel_requested", None)
    public.pop("_previous_artifacts", None)
    public.pop("_previous_outcomes", None)
    if "logs" in public:
        public["logs"] = list(public["logs"] or [])
    return public


def _web_runner_report_summary_from_payload(payload, report_type):
    if not isinstance(payload, dict):
        return {}
    report = payload.get("llm_report") if isinstance(payload.get("llm_report"), dict) else {}
    if not report:
        report = payload.get("report") if isinstance(payload.get("report"), dict) else {}
    source = report or payload
    summary = {
        "summary": _brief_text(source.get("summary", ""), 500),
        "risk_level": source.get("risk_level", ""),
        "report_type": payload.get("report_type") or source.get("report_type") or report_type,
    }
    failure = payload.get("failure") if isinstance(payload.get("failure"), dict) else {}
    if failure or summary["report_type"] == "failed":
        summary.update({
            "summary": _brief_text(failure.get("message") or summary.get("summary") or "审查失败，已生成失败诊断。", 500),
            "risk_level": summary.get("risk_level") or "failed",
            "report_type": "failed",
            "failure_capability": failure.get("capability", ""),
            "failure_error": failure.get("error_class", ""),
            "complete_report_generated": bool(payload.get("complete_report_generated")),
        })
    return summary


def _web_runner_capability_status(config, capability_name, errors):
    capability = getattr(config, capability_name)
    missing = [e for e in errors if e.get("capability") == capability.name]
    payload = {
        "name": capability.name,
        "ok": not missing,
        "missing": [e.get("field") for e in missing],
        "api_key_configured": bool(capability.api_key),
        "api_url_configured": bool(capability.api_url),
        "base_url_configured": bool(capability.base_url),
        "model_configured": bool(capability.model),
    }
    if capability.model:
        payload["model"] = capability.model
    return payload


def web_runner_config_status_from_namespace(namespace):
    """Return local configuration status without exposing secret values."""
    load_runtime_config = _namespace_value(namespace, "load_runtime_config")
    if not callable(load_runtime_config):
        raise RuntimeError("web runner config namespace is incomplete")
    config = load_runtime_config(verbose=False)
    errors = config.validation_errors()
    return {
        "ok": not errors,
        "errors": errors,
        "capabilities": {
            "text_llm": _web_runner_capability_status(config, "text_llm", errors),
            "mineru": _web_runner_capability_status(config, "mineru", errors),
            "image_semantic": _web_runner_capability_status(config, "image_semantic", errors),
            "reference_lookup": _web_runner_capability_status(config, "reference_lookup", errors),
            "image_detector": _web_runner_capability_status(config, "image_detector", errors),
        },
        "optional_dependencies": {
            "python_docx": bool(_namespace_value(namespace, "DOCX_SUPPORTED", False)),
            "openpyxl": bool(_namespace_value(namespace, "EXCEL_SUPPORTED", False)),
        },
        "repair_files": ["config.example.py", "config.py", "environment variables"],
    }


def web_runner_start_command_from_namespace(namespace, input_path, output=None, fresh=False):
    """Resolve a Web Runner input and build the isolated audit subprocess command."""
    path_cls = _namespace_value(namespace, "Path", Path)
    brief_text = _namespace_value(namespace, "_brief_text", _brief_text)
    resolve_input = _namespace_value(namespace, "resolve_web_runner_input_path")
    search_roots = _namespace_value(namespace, "_web_runner_common_search_roots")
    default_output = _namespace_value(namespace, "web_runner_default_output_stem", web_runner_default_output_stem)
    entrypoint = _namespace_value(namespace, "_report_action_entrypoint")
    sys_module = _namespace_value(namespace, "sys", sys)

    input_text = str(input_path or "").strip()
    if not input_text:
        return {
            "ok": False,
            "response": {"ok": False, "error": "input_path_required", "message": "请输入文件或目录路径。"},
            "status": 400,
        }
    if not callable(resolve_input) or not callable(search_roots):
        raise RuntimeError("web runner start namespace is incomplete")
    resolved = resolve_input(input_text, search_roots=search_roots())
    if not resolved.get("ok"):
        return {
            "ok": False,
            "response": resolved,
            "status": 409 if resolved.get("error") == "ambiguous_input_path" else 400,
        }

    resolved_input = str(path_cls(resolved.get("path")).expanduser())
    if not callable(entrypoint):
        raise RuntimeError("web runner entrypoint namespace is incomplete")
    command = [
        sys_module.executable,
        str(entrypoint()),
        resolved_input,
        "--json",
        "--no-open",
    ]
    output_text = str(output or "").strip()
    if not output_text:
        output_text = default_output(resolved_input) if callable(default_output) else web_runner_default_output_stem(resolved_input)
    if output_text:
        try:
            path_cls(output_text).expanduser().parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            return {
                "ok": False,
                "response": {"ok": False, "error": "output_prepare_failed", "message": f"{type(e).__name__}: {brief_text(str(e), 240)}"},
                "status": 500,
            }
        command.extend(["-o", output_text])
    if fresh:
        command.append("--fresh")

    return {
        "ok": True,
        "input_path": resolved_input,
        "output": output_text,
        "fresh": bool(fresh),
        "command": command,
    }


def pick_local_path(mode, dialog_runner=None):
    """Open a local native picker when available; never browse files over HTTP."""
    if mode not in {"input_file", "input_directory", "output_directory"}:
        return {"ok": False, "error": "unsupported_picker_mode"}
    try:
        if dialog_runner is not None:
            selected = dialog_runner(mode)
        else:
            import tkinter as tk
            from tkinter import filedialog

            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            if mode == "input_file":
                selected = filedialog.askopenfilename(title="选择审查文件")
            elif mode == "input_directory":
                selected = filedialog.askdirectory(title="选择审查目录", mustexist=True)
            else:
                selected = filedialog.askdirectory(title="选择输出目录", mustexist=False)
            root.destroy()
        if not selected:
            return {"ok": False, "error": "canceled", "mode": mode}
        return {"ok": True, "mode": mode, "path": str(Path(selected).expanduser())}
    except Exception as exc:
        return {"ok": False, "error": "picker_unavailable", "message": f"{type(exc).__name__}: {_brief_text(str(exc), 240)}", "mode": mode}


def dropped_local_path_from_uri_text(text):
    """Resolve the first file:// URI from a drag-and-drop text payload."""
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or not line.lower().startswith("file://"):
            continue
        parsed = urllib.parse.urlparse(line)
        if parsed.scheme.lower() != "file":
            continue
        path = urllib.request.url2pathname(urllib.parse.unquote(parsed.path or ""))
        if path:
            return path
    return ""


def web_runner_page_styles():
    """Return the static CSS used by the local Web Runner page."""
    return """:root {
  color-scheme:light;
  --bg:#f6f6f7; --panel:#fff; --surface-2:#fbfbfc;
  --line:rgba(0,0,0,.07); --shadow:0 1px 2px rgba(0,0,0,.08);
  --text:#1a1a1c; --muted:#686b73;
  --accent:#2563eb; --accent-strong:#1d4ed8; --accent-soft:#e9effd;
  --line-strong:rgba(0,0,0,.12); --hover:rgba(0,0,0,.04);
  --danger:#c2414b; --ok:#247a5a; --warn:#855109;
}
* { box-sizing:border-box; }
body { min-height:100vh; margin:0; background:var(--bg); color:var(--text); font-family:ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans SC",sans-serif; font-size:14px; letter-spacing:0; }
header { min-height:68px; display:flex; align-items:center; justify-content:space-between; padding:10px 24px; border-bottom:1px solid var(--line); background:var(--panel); }
h1 { font-size:18px; margin:0; font-weight:780; letter-spacing:-.015em; }
.brand-lockup { display:flex; align-items:center; gap:10px; }
.brand-mark { display:grid; width:32px; height:32px; place-items:center; border-radius:9px; background:var(--accent); color:#fff; font-size:15px; font-weight:700; }
.brand-subtitle { margin:1px 0 0; color:var(--muted); font-size:11px; }
main { display:grid; grid-template-columns:minmax(360px, 520px) minmax(420px, 1fr); gap:18px; padding:22px; max-width:1440px; margin:0 auto; }
.column { display:flex; flex-direction:column; gap:16px; min-width:0; }
section { background:var(--panel); border:1px solid var(--line); border-radius:13px; padding:17px; box-shadow:var(--shadow); }
h2 { font-size:14px; margin:0 0 12px; font-weight:760; letter-spacing:-.01em; }
label { display:block; color:var(--muted); font-size:12px; margin:10px 0 5px; }
input[type="text"] { width:100%; min-width:0; min-height:36px; border:1px solid var(--line-strong); border-radius:9px; padding:6px 10px; font:inherit; background:var(--surface-2); color:var(--text); }
input[type="text"]::placeholder { color:var(--muted); opacity:1; }
input:focus-visible, button:focus-visible, .linkbtn:focus-visible, #log:focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
input[type="text"]:focus-visible { background:var(--panel); }
.drop-zone { border:1px dashed var(--line-strong); border-radius:9px; padding:12px; background:var(--surface-2); transition:border-color .14s ease, background-color .14s ease; }
.drop-zone:focus-within, .drop-zone.dragover { border-color:var(--accent); background:var(--accent-soft); }
.drop-zone > label { margin-top:0; }
.drop-zone input[type="text"] { background:var(--panel); }
.drop-hint { min-height:18px; margin-top:6px; }
.path-row { display:grid; grid-template-columns:minmax(0,1fr) auto auto; gap:8px; align-items:stretch; }
.path-row.output { grid-template-columns:minmax(0,1fr) auto; margin-top:5px; }
.row { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
.actions { margin-top:12px; display:flex; gap:8px; }
button, .linkbtn { min-height:36px; border:1px solid var(--line-strong); border-radius:6px; background:var(--panel); color:var(--text); padding:7px 12px; font:inherit; font-weight:600; cursor:pointer; text-decoration:none; display:inline-flex; align-items:center; justify-content:center; transition:background-color .14s cubic-bezier(.2,0,0,1); }
button:hover:not(:disabled), .linkbtn:hover { background:var(--hover); }
button.primary { background:var(--accent); border-color:transparent; color:#fff; }
button.primary:hover:not(:disabled) { background:var(--accent-strong); }
button.danger { border-color:rgba(194,65,75,.34); color:var(--danger); }
button.danger:hover:not(:disabled) { background:#fff2f3; }
button:disabled { opacity:.55; cursor:not-allowed; }
.status { display:inline-flex; min-height:26px; align-items:center; padding:3px 9px; border-radius:999px; border:1px solid var(--line); background:rgba(255,255,255,.62); color:var(--muted); font-size:12px; }
.status.limited { color:var(--warn); border-color:#ebcf9d; background:#fff3d9; }
.status.running { color:var(--accent-strong); background:var(--accent-soft); }
.status.succeeded, .status.complete { color:var(--ok); border-color:rgba(36,122,90,.3); background:#effaf5; }
.status.failed, .status.canceled { color:var(--danger); border-color:rgba(194,65,75,.3); background:#fff2f3; }
.hero-strip { display:flex; align-items:center; gap:6px; margin:0 0 14px; padding:0; list-style:none; }
.step { display:flex; align-items:center; gap:5px; font-size:13px; font-weight:600; }
.step span { display:grid; place-items:center; flex:0 0 18px; height:18px; border-radius:4px; color:var(--accent-strong); background:var(--accent-soft); font-size:12px; }
.step + .step { flex:1; }
.step + .step::before { content:""; flex:1; border-top:1px solid var(--line-strong); }
.config-row { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:2px 8px; align-items:center; padding:6px 0; font-size:13px; overflow-wrap:anywhere; }
.config-row + .config-row { border-top:1px solid var(--line); }
.config-row .muted { grid-column:1 / -1; }
.config-row strong { font-size:12px; font-weight:600; color:var(--ok); }
.config-row strong.missing { color:var(--warn); }
#log { height:430px; overflow:auto; white-space:pre-wrap; word-break:break-word; background:#20263a; color:#f3f5ff; border:1px solid rgba(29,39,68,.26); border-radius:12px; padding:12px; font:12px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; box-shadow:inset 0 1px 0 rgba(255,255,255,.06); }
#log:empty { height:auto; border-color:var(--line); background:var(--surface-2); color:var(--muted); font-family:inherit; text-align:center; }
#log:empty::before { content:"暂无运行日志"; }
.log-updates { justify-content:flex-end; align-items:baseline; color:var(--accent-strong); font-variant-numeric:tabular-nums; }
#logLatestBtn { margin-top:10px; }
#logLatestBtn[hidden] { display:none; }
.run { border-top:1px solid var(--line); padding:12px 0; overflow-wrap:anywhere; }
.run:first-child { border-top:0; padding-top:0; }
.run:last-child { padding-bottom:0; }
.run-title { display:flex; justify-content:space-between; gap:6px; align-items:center; flex-wrap:wrap; }
.run-path { margin:6px 0; }
.run-path strong { color:var(--text); font-size:14px; }
.run-summary { line-height:1.5; }
.muted { color:var(--muted); font-size:12px; overflow-wrap:anywhere; }
.links { display:flex; align-items:center; gap:6px; flex-wrap:wrap; margin-top:8px; }
.links:empty { display:none; }
.check { display:flex; align-items:center; gap:7px; margin-top:10px; color:var(--text); }
.check input { accent-color:var(--accent); }
.current-card:not([hidden]), .report-cell { display:grid; grid-template-columns:auto minmax(0,1fr); gap:10px; align-items:baseline; line-height:1.5; }
.current-card { margin-bottom:8px; }
.current-card span, .report-cell span { color:var(--muted); font-size:12px; }
.current-card strong, .report-cell strong { font-size:13px; font-weight:500; overflow-wrap:anywhere; }
.current-actions { display:flex; gap:6px; flex-wrap:wrap; margin-top:8px; }
.current-actions:empty { display:none; }
.report-panel { border:1px solid var(--line); border-radius:9px; padding:11px; margin:0 0 10px; background:var(--surface-2); }
.report-panel.failed, .report-panel.canceled { background:#fff7f6; }
.report-panel.succeeded, .report-panel.complete { background:#f3faf6; }
.report-panel.limited { border-color:#ebcf9d; background:#fffbf2; }
.report-head { display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:8px; flex-wrap:wrap; overflow-wrap:anywhere; }
.report-head h3 { margin:0; font-size:14px; }
.report-cell + .report-cell { margin-top:4px; }
.report-summary { margin:8px 0 0; line-height:1.55; overflow-wrap:anywhere; }
.feedback { min-height:34px; border:1px solid var(--line); border-radius:9px; padding:8px; margin-bottom:10px; background:var(--surface-2); overflow-wrap:anywhere; }
.feedback.failed { border-color:rgba(194,65,75,.3); color:var(--danger); background:#fff2f3; }
.feedback.succeeded { border-color:rgba(36,122,90,.3); color:var(--ok); background:#effaf5; }
#formError { margin:10px 0 0; }
#formError:empty { display:none; }
@media (max-width:900px) {
  main { grid-template-columns:minmax(0,1fr); gap:16px; padding:12px; }
  .column { display:contents; }
  .column > section + section { order:1; }
  header { padding:10px 14px; }
  #log { height:320px; }
}
@media (max-width:560px) { .path-row { grid-template-columns:1fr 1fr; } .path-row input[type="text"] { grid-column:1 / -1; } .path-row.output { grid-template-columns:1fr; } .path-row.output input[type="text"] { grid-column:auto; } .actions > button { flex:1 1 0; } }
@media (prefers-reduced-motion:reduce) { *, *::before, *::after { scroll-behavior:auto !important; transition-duration:.01ms !important; animation-duration:.01ms !important; } }"""


def web_runner_page_body_markup():
    """Return the static body markup used by the local Web Runner page."""
    return """<body>
<header><div class="brand-lockup"><span class="brand-mark" aria-hidden="true">V</span><div><h1>Veritas Web Runner</h1><p class="brand-subtitle">Local paper workbench</p></div></div><span id="topStatus" class="status">local only</span></header>
<main>
  <div class="column">
    <section>
      <h2>审查任务</h2>
      <ol class="hero-strip" aria-label="审查流程">
        <li class="step"><span aria-hidden="true">1</span>选择输入</li>
        <li class="step"><span aria-hidden="true">2</span>开始审查</li>
        <li class="step"><span aria-hidden="true">3</span>查看报告</li>
      </ol>
      <div id="inputDropZone" class="drop-zone">
        <label for="inputPath">输入路径</label>
        <div class="path-row">
          <input id="inputPath" type="text" autocomplete="off" readonly placeholder="请选择文件或目录">
          <button id="pickFileBtn" type="button">选择文件</button>
          <button id="pickDirectoryBtn" type="button">选择目录</button>
        </div>
        <div id="dropHint" class="muted drop-hint">拖拽文件或目录到这里</div>
      </div>
      <label for="outputPath">输出路径</label>
      <div class="path-row output">
        <input id="outputPath" type="text" autocomplete="off" readonly placeholder="选择输入后自动生成">
        <button id="pickOutputBtn" type="button">选择输出目录</button>
      </div>
      <label class="check"><input id="fresh" type="checkbox"> 从头重跑</label>
      <div class="actions">
        <button id="startBtn" class="primary">开始审查</button>
        <button id="cancelBtn" class="danger" disabled>取消运行</button>
      </div>
      <div id="formError" class="feedback failed" role="alert"></div>
    </section>
    <section>
      <h2>配置状态</h2>
      <div id="config"><span class="muted">正在读取配置…</span></div>
    </section>
  </div>
  <div class="column">
    <section>
      <div class="row" style="justify-content:space-between;margin-bottom:10px"><h2 style="margin:0">当前运行</h2><span id="runStatus" class="status">待开始</span></div>
      <div id="currentRun" class="current-card" hidden><span>输入</span><strong></strong></div>
      <div id="currentOutput" class="current-card" hidden><span>输出</span><strong></strong></div>
      <div id="runFeedback" class="feedback" role="status">选择文件或目录，点击“开始审查”后在这里查看进度和报告。</div>
      <div id="reportPanel" class="report-panel" hidden>
        <div class="report-head"><h3>报告输出</h3><span id="reportState" class="status"><span id="reportType">待生成</span></span></div>
        <div class="report-cell"><span>风险级别</span><strong id="reportRisk">待生成</strong></div>
        <div class="report-cell"><span>输出目录</span><strong id="reportFolder">待生成</strong></div>
        <p id="reportSummary" class="report-summary">报告生成后会显示摘要和打开入口。</p>
        <div id="currentActions" class="current-actions"></div>
      </div>
      <div id="log" role="region" aria-label="运行日志"></div>
      <div class="row log-updates">
        <span id="logPending" role="status"></span>
        <button id="logLatestBtn" type="button" aria-controls="log" aria-describedby="logPending" hidden>回到最新</button>
      </div>
    </section>
    <section>
      <h2>最近运行</h2>
      <div id="runs"></div>
    </section>
  </div>
</main>
"""


def web_runner_page_head_markup(styles=None):
    """Return the document head markup for the local Web Runner page."""
    styles = web_runner_page_styles() if styles is None else styles
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Veritas Web Runner</title>
<style>
""" + styles + """
</style>
</head>
"""


def web_runner_page_script_markup(script):
    """Wrap JavaScript content in the Web Runner script/footer markup."""
    return "<script>\n" + str(script).strip("\n") + "\n</script>\n</body>\n</html>"


def web_runner_page_bootstrap_script():
    """Return event binding and initial refresh JavaScript for the Web Runner page."""
    return """$('startBtn').addEventListener('click', async () => {
  if (!$('outputPath').value && $('inputPath').value) {
    $('outputPath').value = defaultOutputStemForInput($('inputPath').value);
  }
  await startRunWithPayload(startPayloadFromForm());
});
$('pickFileBtn').addEventListener('click', () => chooseLocalPath('input_file'));
$('pickDirectoryBtn').addEventListener('click', () => chooseLocalPath('input_directory'));
$('pickOutputBtn').addEventListener('click', () => chooseLocalPath('output_directory'));
function clearPendingAtBottom() {
  if (!pendingLogLines) return;
  const log = $('log');
  if (!isLogAtBottom(log)) return;
  if (document.activeElement === $('logLatestBtn')) log.focus({preventScroll: true});
  setPendingLogLines(0);
}
$('log').addEventListener('scroll', clearPendingAtBottom);
window.addEventListener('resize', clearPendingAtBottom);
$('logLatestBtn').addEventListener('click', () => {
  const log = $('log');
  log.scrollTop = log.scrollHeight;
  clearPendingAtBottom();
});
$('cancelBtn').addEventListener('click', async () => {
  if (!activeRunId) return;
  const id = activeRunId;
  $('cancelBtn').disabled = true;
  try {
    await api(`/api/runs/${encodeURIComponent(id)}/cancel`, {method:'POST', body:'{}'});
    if (activeRunId === id && timer) {
      clearTimeout(timer);
      pollLogs();
    }
  } catch (e) {
    if (activeRunId !== id) return;
    $('cancelBtn').disabled = false;
    setFeedback(e.message || '取消请求失败，请重试。', 'failed');
  }
});
const dropZone = $('inputDropZone');
['dragenter', 'dragover'].forEach(name => dropZone.addEventListener(name, (event) => {
  if (!dragHasFiles(event)) return;
  event.preventDefault();
  event.stopPropagation();
  dropZone.classList.add('dragover');
}));
['dragleave', 'drop'].forEach(name => dropZone.addEventListener(name, (event) => {
  if (!dragHasFiles(event)) return;
  event.preventDefault();
  event.stopPropagation();
  dropZone.classList.remove('dragover');
  if (name === 'drop') applyDroppedPath(event.dataTransfer);
}));
['dragover', 'drop'].forEach(name => document.addEventListener(name, (event) => {
  if (!dragHasFiles(event)) return;
  event.preventDefault();
}));
refreshConfig();
renderCurrentRun(null);
refreshRuns();"""


def web_runner_page_path_script():
    """Return path/default-output and drag/drop parsing JavaScript for the page."""
    return """function escapeHtml(value) {
  return String(value || '').replace(/[&<>"']/g, (ch) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
}
function pathSeparator(path) {
  return String(path || '').includes('\\\\') ? '\\\\' : '/';
}
function trimPath(path) {
  return String(path || '').trim().replace(/[\\\\/]+$/, '');
}
function pathBaseName(path) {
  const cleaned = trimPath(path);
  const sep = pathSeparator(cleaned);
  return cleaned.split(sep).filter(Boolean).pop() || 'audit_project';
}
function pathParent(path) {
  const cleaned = trimPath(path);
  const sep = pathSeparator(cleaned);
  const parts = cleaned.split(sep);
  parts.pop();
  const parent = parts.join(sep);
  if (parent) return parent;
  return cleaned.startsWith(sep) ? sep : '.';
}
function joinPath(...parts) {
  const filtered = parts.map(p => String(p || '')).filter(Boolean);
  const sep = filtered.some(p => p.includes('\\\\')) ? '\\\\' : '/';
  const joined = filtered.join(sep);
  return sep === '\\\\' ? joined.replace(/\\\\{2,}/g, '\\\\') : joined.replace(/\\/{2,}/g, '/');
}
function stripExtension(name) {
  const dot = String(name || '').lastIndexOf('.');
  return dot > 0 ? name.slice(0, dot) : name;
}
function safeProjectName(name) {
  return String(name || 'audit_project').replace(/[<>:"/\\\\|?*\\x00-\\x1f]+/g, '_').replace(/[ .]+$/g, '') || 'audit_project';
}
function timestampForOutput(date = new Date()) {
  const pad = (value) => String(value).padStart(2, '0');
  return `${date.getFullYear()}${pad(date.getMonth() + 1)}${pad(date.getDate())}-${pad(date.getHours())}${pad(date.getMinutes())}${pad(date.getSeconds())}`;
}
function defaultOutputStemForInput(inputPath, kind = selectedInputKind, date = new Date()) {
  const cleaned = trimPath(inputPath);
  if (!cleaned) return '';
  const base = pathBaseName(cleaned);
  const project = safeProjectName(kind === 'directory' ? base : stripExtension(base));
  return joinPath(pathParent(cleaned), `${project}_${timestampForOutput(date)}`, 'audit_report');
}
function localPathFromFileUri(rawUri) {
  const uri = String(rawUri || '').trim();
  if (!uri.toLowerCase().startsWith('file://')) return '';
  try {
    const parsed = new URL(uri);
    if (parsed.protocol !== 'file:') return '';
    return decodeURIComponent(parsed.pathname || '').replace(/^\\/([A-Za-z]:\\/)/, '$1');
  } catch (_e) {
    return decodeURIComponent(uri.replace(/^file:\\/\\//i, ''));
  }
}
function droppedPathFromUriText(text) {
  const lines = String(text || '').split(/\\r?\\n/).map(line => line.trim()).filter(Boolean);
  for (const line of lines) {
    if (line.startsWith('#')) continue;
    const path = localPathFromFileUri(line);
    if (path) return path;
  }
  return '';
}
function droppedPathFromTransferText(dataTransfer) {
  if (!dataTransfer || !dataTransfer.getData) return '';
  for (const type of ['text/uri-list', 'text/plain']) {
    const path = droppedPathFromUriText(dataTransfer.getData(type));
    if (path) return path;
  }
  return '';
}"""


def web_runner_page_input_script():
    """Return input selection and local picker JavaScript for the page."""
    return """function setSelectedInputPath(path, kind = '') {
  $('formError').textContent = '';
  selectedInputKind = kind;
  $('inputPath').value = path;
  $('dropHint').textContent = path;
  $('outputPath').value = defaultOutputStemForInput(path, kind);
  $('outputPath').dataset.userSelected = '';
  $('inputPath').dispatchEvent(new Event('change', {bubbles: true}));
}
function droppedPathInfoFromDataTransfer(dataTransfer) {
  const uriPath = droppedPathFromTransferText(dataTransfer);
  if (uriPath) return {path: uriPath, kind: 'file'};
  const items = Array.from((dataTransfer && dataTransfer.items) || []);
  for (const item of items) {
    const entry = item.webkitGetAsEntry ? item.webkitGetAsEntry() : null;
    if (entry) {
      const entryPath = entry.fullPath && entry.fullPath !== '/' ? entry.fullPath.replace(/^\\//, '') : entry.name;
      if (entryPath) return {path: entryPath, kind: entry.isDirectory ? 'directory' : 'file'};
    }
  }
  const files = Array.from((dataTransfer && dataTransfer.files) || []);
  if (!files.length) return {path: '', kind: ''};
  const file = files[0];
  return {path: file.path || file.webkitRelativePath || file.name || '', kind: 'file'};
}
function droppedPathFromDataTransfer(dataTransfer) {
  return droppedPathInfoFromDataTransfer(dataTransfer).path;
}
function applyDroppedPath(dataTransfer) {
  const info = droppedPathInfoFromDataTransfer(dataTransfer);
  if (!info.path) return false;
  setSelectedInputPath(info.path, info.kind);
  return true;
}
function dragHasFiles(event) {
  const types = Array.from((event.dataTransfer && event.dataTransfer.types) || []);
  return types.includes('Files');
}
async function chooseLocalPath(mode) {
  try {
    const data = await api('/api/pick-path', {method:'POST', body: JSON.stringify({mode})});
    if (mode === 'input_file') setSelectedInputPath(data.path, 'file');
    if (mode === 'input_directory') setSelectedInputPath(data.path, 'directory');
    if (mode === 'output_directory') {
      $('formError').textContent = '';
      $('outputPath').value = joinPath(data.path, 'audit_report');
      $('outputPath').dataset.userSelected = 'true';
    }
  } catch (e) {
    if (e.error === 'canceled') return;
    $('formError').textContent = '无法打开路径选择器。' + (e.message || '请检查本地服务是否正在运行。');
  }
}"""


def web_runner_page_report_script():
    """Return report panel and run-list rendering JavaScript for the page."""
    return """function artifactLinks(run) {
  const arts = run.artifacts || {};
  return ['html','markdown','json','folder'].filter(k => arts[k]).map(k => `<a class="linkbtn" target="_blank" href="/artifact/${encodeURIComponent(run.id)}/${k}">${k}</a>`).join('');
}
function currentArtifactActions(run) {
  const links = artifactLinks(run);
  const retry = run && run.input_path && ['failed', 'canceled'].includes(run.status || '') ? '<button id="retryRunBtn" type="button">重试</button>' : '';
  return `${links}${retry}`;
}
function reportLabel(reportType, status) {
  if (!reportType && status === 'failed') return '审查失败';
  const value = reportType || status || '';
  const labels = {
    complete: '完整审查',
    limited: '范围受限审查',
    failed: '失败诊断',
    succeeded: '审查完成',
    running: '审查中',
    canceled: '已取消'
  };
  return labels[value] || value || '待生成';
}
function reportFolderForRun(run) {
  const arts = (run && run.artifacts) || {};
  if (arts.folder) return arts.folder;
  if (run && run.output) return pathParent(run.output);
  return '待生成';
}
function reportSummaryFallback(run) {
  const status = (run && run.status) || '';
  if (status === 'running') return '审查正在运行，日志会持续刷新。';
  if (status === 'succeeded') return '审查完成，报告入口已在下方列出。';
  if (status === 'failed') return (run && run.message) || '审查失败，请查看日志和失败诊断产物。';
  if (status === 'canceled') return (run && run.message) || '运行已取消，可在需要时重试。';
  return '报告生成后会显示摘要和打开入口。';
}
function safePanelClass(value) {
  const allowed = ['complete', 'limited', 'failed', 'succeeded', 'running', 'canceled'];
  return allowed.includes(value || '') ? value : '';
}
function reportStateForRun(run) {
  const summary = run.summary || {};
  const reportType = summary.report_type || run.report_type || '';
  const level = String(summary.risk_level || '').trim();
  return {
    label: reportLabel(reportType, run.status),
    className: safePanelClass(reportType) || safePanelClass(run.status),
    risk: level.toLowerCase() === 'failed' ? '' : level
  };
}
function unratedLabel(state) {
  if (state === 'failed' || state === 'canceled') return '暂无评分';
  if (state === 'running') return '待评估';
  return state ? '未标注' : '待生成';
}
function renderReportPanel(run) {
  const active = run || {};
  const summary = active.summary || {};
  const state = reportStateForRun(active);
  const actions = currentArtifactActions(active);
  $('reportPanel').hidden = !actions && !summary.report_type && !active.report_type &&
    (!active.status || active.status === 'running');
  $('reportPanel').className = `report-panel ${state.className}`;
  $('reportState').className = `status ${state.className}`;
  $('reportType').textContent = state.label;
  $('reportRisk').textContent = state.risk || unratedLabel(state.className);
  $('reportFolder').textContent = reportFolderForRun(active);
  const text = summary.summary || reportSummaryFallback(active);
  $('reportSummary').textContent = text;
  $('reportSummary').hidden = text === active.message;
  $('currentActions').innerHTML = actions;
  const retry = $('retryRunBtn');
  if (retry) retry.addEventListener('click', () => retryRun(active));
}
function renderCurrentRun(run) {
  const active = run || {};
  $('currentRun').hidden = !active.input_path;
  $('currentOutput').hidden = !active.output;
  $('currentRun').querySelector('strong').textContent = active.input_path || '';
  $('currentOutput').querySelector('strong').textContent = active.output || '';
  renderReportPanel(active);
  setFeedback(active.message || (active.status && reportLabel('', active.status)), active.status);
}
function renderRun(run) {
  const summary = run.summary || {};
  const state = reportStateForRun(run);
  const showStatus = ['running', 'failed', 'canceled'].includes(run.status) && run.status !== state.className;
  const status = showStatus ? `<span class="status ${run.status}">${reportLabel('', run.status)}</span>` : '';
  const input = run.input_path || '';
  const split = input.lastIndexOf(pathBaseName(input));
  const path = split < 0 ? escapeHtml(input) : `${escapeHtml(input.slice(0, split))}<strong>${escapeHtml(input.slice(split))}</strong>`;
  const summaryLine = summary.summary ? `<div class="muted run-summary">${escapeHtml(summary.summary)}</div>` : '';
  const risk = state.risk ? `<span class="status">风险 ${escapeHtml(state.risk)}</span>` : '';
  return `<div class="run">
    <div class="run-title">
      ${status}<span class="status ${state.className}">${escapeHtml(state.label)}</span>
      <time class="muted">${escapeHtml(run.started_at)}</time>
    </div>
    <div class="muted run-path">${path}</div>
    ${summaryLine}<div class="links">${risk}${artifactLinks(run)}</div>
  </div>`;
}"""


def web_runner_page_run_script():
    """Return run start, config refresh, and log polling JavaScript."""
    return """function isLogAtBottom(log) {
  return log.scrollHeight - log.clientHeight - log.scrollTop <= 1;
}
function setPendingLogLines(count) {
  if (pendingLogLines === count) return;
  pendingLogLines = count;
  $('logPending').textContent = count ? `新增 ${count} 行` : '';
  $('logLatestBtn').hidden = count === 0;
}
function resetRunLog() {
  const log = $('log');
  log.textContent = '';
  log.removeAttribute('tabindex');
  logOffset = 0;
  setPendingLogLines(0);
}
function watchRun(run) {
  clearTimeout(timer);
  activeRunId = run.id;
  resetRunLog();
  $('startBtn').disabled = true;
  $('cancelBtn').disabled = run.status !== 'running';
  renderCurrentRun(run);
  setStatus(reportLabel('', run.status), run.status);
  pollLogs();
}
function stopWatchingRun() {
  activeRunId = null;
  $('startBtn').disabled = false;
  $('cancelBtn').disabled = true;
  refreshRuns();
}
async function startRunWithPayload(payload) {
  if ($('startBtn').disabled) return;
  if (!payload.input_path) {
    $('formError').textContent = '请先选择要审查的文件或目录。';
    return;
  }
  $('formError').textContent = '';
  $('startBtn').disabled = true;
  try {
    const data = await api('/api/runs', {method:'POST', body: JSON.stringify(payload)});
    watchRun(data.run);
    refreshRuns();
  } catch (e) {
    if (e.error === 'busy' && e.active_run) {
      watchRun(e.active_run);
      return;
    }
    if (e.error === 'start_failed' && e.run) {
      resetRunLog();
      setStatus('启动失败', 'failed');
      renderCurrentRun(e.run);
      stopWatchingRun();
      return;
    }
    $('startBtn').disabled = false;
    $('formError').textContent = e.message || e.error || '无法启动审查，请检查本地服务。';
  }
}
function startPayloadFromForm() {
  const payload = {input_path: $('inputPath').value, fresh: $('fresh').checked};
  if ($('outputPath').dataset.userSelected === 'true' && $('outputPath').value) {
    payload.output = $('outputPath').value;
  }
  return payload;
}
function retryRun(run) {
  if (!run || !run.input_path) return;
  if (activeRunId) return;
  $('inputPath').value = run.input_path || '';
  $('outputPath').value = run.output || '';
  $('fresh').checked = !!run.fresh;
  startRunWithPayload({input_path: run.input_path, output: run.output, fresh: !!run.fresh});
}
async function refreshRuns() {
  const data = await api('/api/runs');
  $('runs').innerHTML = (data.runs || []).map(renderRun).join('') || '<div class="muted">暂无运行记录</div>';
  const active = (data.runs || []).find(r => r.status === 'running');
  if (active && !$('startBtn').disabled) watchRun(active);
}
function configRow(name, ok, label, missing = []) {
  const detail = missing.length ? `<span class="muted">缺少 ${escapeHtml(missing.join('、'))}</span>` : '';
  return `<div class="config-row"><span>${escapeHtml(name)}</span><strong class="${ok ? '' : 'missing'}">${label}</strong>${detail}</div>`;
}
async function refreshConfig() {
  const names = {text_llm:'文本审查', mineru:'MinerU', image_semantic:'图像语义', reference_lookup:'参考核验', image_detector:'图像检测'};
  try {
    const data = await api('/api/config');
    const rows = Object.entries(data.capabilities).map(([key, cap]) =>
      configRow(names[key] || key, cap.ok, cap.ok ? '配置正常' : '待配置', cap.missing));
    const deps = data.optional_dependencies;
    for (const [name, ok] of [['python-docx', deps.python_docx], ['openpyxl', deps.openpyxl]]) {
      rows.push(configRow(name, ok, ok ? '可用' : '缺失'));
    }
    $('config').innerHTML = rows.join('');
  } catch {
    $('config').innerHTML = '<div class="row"><span class="muted">无法读取配置</span><button type="button">重试</button></div>';
    $('config').querySelector('button').addEventListener('click', refreshConfig, {once:true});
  }
}
async function readRunLogs() {
  const id = activeRunId;
  const data = await api(`/api/runs/${encodeURIComponent(id)}/logs?offset=${logOffset}`);
  if (id !== activeRunId) return;
  if (data.lines && data.lines.length) {
    const log = $('log');
    if (!log.hasChildNodes()) log.tabIndex = 0;
    const atBottom = isLogAtBottom(log);
    if (data.dropped) log.append('较早的 ' + data.dropped + ' 行日志已超出保留范围。\\n');
    log.append(data.lines.join('\\n') + '\\n');
    if (atBottom) log.scrollTop = log.scrollHeight;
    setPendingLogLines(atBottom ? 0 : pendingLogLines + data.lines.length);
  }
  logOffset = data.offset;
}
async function pollLogs() {
  const id = activeRunId;
  if (!id) return;
  timer = null;
  try {
    await readRunLogs();
    if (id !== activeRunId) return;
    const runData = await api(`/api/runs/${encodeURIComponent(id)}`);
    if (id !== activeRunId) return;
    const run = runData.run;
    if (run.status !== 'running' && run.log_count > logOffset) {
      await readRunLogs();
      if (id !== activeRunId) return;
    }
    renderCurrentRun(run);
    setStatus(reportLabel('', run.status), run.status);
    if (run.status !== 'running') stopWatchingRun();
  } catch (e) {
    if (id !== activeRunId) return;
    if (e.error === 'not_found') {
      setStatus('任务不存在', 'failed');
      setFeedback('找不到当前任务，请重新开始审查。', 'failed');
      stopWatchingRun();
    } else {
      setStatus('正在重连', 'running');
    }
  } finally {
    if (id === activeRunId) timer = setTimeout(pollLogs, 1200);
  }
}"""


def web_runner_page_state_script():
    """Return shared state and status helpers for the page JavaScript."""
    return """const $ = (id) => document.getElementById(id);
let activeRunId = null;
let logOffset = 0;
let pendingLogLines = 0;
let timer = null;
let selectedInputKind = '';
const idleFeedback = $('runFeedback').textContent;
async function api(path, options={}) {
  const res = await fetch(path, {headers: {'Content-Type': 'application/json'}, ...options});
  const data = await res.json();
  if (!res.ok) throw data;
  return data;
}
function setStatus(text, cls='') {
  const el = $('runStatus');
  el.className = 'status ' + cls;
  el.textContent = text;
}
function setFeedback(text, cls='') {
  const el = $('runFeedback');
  if (!el) return;
  el.className = 'feedback ' + cls;
  const message = text || idleFeedback;
  if (el.textContent !== message) el.textContent = message;
}
"""


def render_web_runner_page():
    return web_runner_page_head_markup() + web_runner_page_body_markup() + web_runner_page_script_markup(
        web_runner_page_state_script() + """
""" + web_runner_page_path_script() + """
""" + web_runner_page_input_script() + """
""" + web_runner_page_report_script() + """
""" + web_runner_page_run_script() + """
""" + web_runner_page_bootstrap_script())


def web_runner_cors_headers():
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
    }


__all__ = [
    "_web_runner_now",
    "_web_runner_history_path",
    "_web_runner_output_base",
    "_web_runner_run_id",
    "_web_runner_timestamp",
    "_web_runner_input_parts",
    "web_runner_default_output_stem",
    "web_runner_default_output_stem_from_namespace",
    "_web_runner_safe_run",
    "_web_runner_report_summary_from_payload",
    "_web_runner_capability_status",
    "web_runner_config_status_from_namespace",
    "web_runner_start_command_from_namespace",
    "pick_local_path",
    "dropped_local_path_from_uri_text",
    "web_runner_page_styles",
    "web_runner_page_body_markup",
    "web_runner_page_head_markup",
    "web_runner_page_script_markup",
    "web_runner_page_bootstrap_script",
    "web_runner_page_path_script",
    "web_runner_page_input_script",
    "web_runner_page_report_script",
    "web_runner_page_run_script",
    "web_runner_page_state_script",
    "render_web_runner_page",
    "web_runner_cors_headers",
]
