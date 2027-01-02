"""Follow-up draft context and prompt helpers."""

import datetime
import json
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .file_utils import _json_load
from .followup_storage import IDENTITY_FILE, LOG_FILE, locked_followups, publish_followups, saved_bytes
from .namespace_utils import namespace_value as _namespace_value
from .text_utils import _brief_text

_BACKUP_STAMP = "%Y%m%d-%H%M%S-%f"
_BACKUP_NAME = re.compile(
    r"(pubpeer_comment|journal_letter)\.(zh|en)\.([0-9]{8}-[0-9]{6}-[0-9]{6})\.[a-z0-9_]{8}\.md"
)
HISTORY_SOURCE_LABELS = {"disk": "磁盘原稿", "web": "网页修改稿", "both": "磁盘和网页", "archive": "来源未知"}


def normalize_followup_language(language):
    value = str(language or "zh").strip().lower()
    if value in {"en", "english"}:
        return "en"
    if value in {"zh", "cn", "chinese", "中文"}:
        return "zh"
    return "zh"


def normalize_followup_tone(tone):
    value = str(tone or "conservative").strip().lower()
    if value in {"standard", "标准"}:
        return "standard"
    if value in {"firm", "strong", "强硬"}:
        return "firm"
    return "conservative"


def _followup_language_instruction(language):
    language = normalize_followup_language(language)
    if language == "en":
        return (
            "Write the entire draft in English. "
            "Use the phrase 'Based on my reading and understanding of this article' or a close equivalent."
        )
    return (
        "请使用简体中文撰写全文。"
        "请明确写出“基于对这篇文章的阅读和理解，我注意到以下问题”或语义等价表述。"
    )


def _followup_tone_instruction(tone):
    tone = normalize_followup_tone(tone)
    if tone == "firm":
        return (
            "Use a firm but still evidence-limited tone. Be direct about concerns, "
            "but do not state fraud, misconduct, or intent as fact."
        )
    if tone == "standard":
        return (
            "Use a clear standard academic tone. List concerns and requested clarifications, "
            "while avoiding conclusions beyond the evidence."
        )
    return (
        "Use a conservative tone. Phrase concerns as questions or requests for clarification "
        "and avoid accusatory wording."
    )


def _split_author_text(value):
    if isinstance(value, list):
        return [str(author).strip() for author in value if str(author or "").strip()]
    text = str(value or "")
    return [part.strip() for part in re.split(r";|,|\band\b|，|；", text) if part.strip()]


def normalize_article_identity(identity=None, fallback=None):
    identity = identity if isinstance(identity, dict) else {}
    fallback = fallback if isinstance(fallback, dict) else {}

    def value(key, limit):
        raw = identity.get(key)
        if raw is None or str(raw).strip() == "":
            raw = fallback.get(key, "")
        return _brief_text(str(raw or "").strip(), limit)

    authors = identity.get("authors")
    if authors is None or authors == "":
        authors = fallback.get("authors", [])
    return {
        "title": value("title", 300),
        "journal": value("journal", 220),
        "authors": [_brief_text(author, 120) for author in _split_author_text(authors)][:12],
        "doi": value("doi", 120),
        "year": value("year", 20),
    }


def _normalize_followup_issues(issues):
    normalized = []
    source_items = issues if isinstance(issues, list) else []
    for idx, issue in enumerate(source_items[:20], 1):
        if not isinstance(issue, dict):
            continue
        normalized.append({
            "id": str(issue.get("id") or f"issue-{idx}"),
            "source": str(issue.get("source") or "audit"),
            "category": _brief_text(issue.get("category", ""), 120),
            "item": _brief_text(issue.get("item", ""), 180),
            "verdict": _brief_text(issue.get("verdict", ""), 80),
            "evidence": _brief_text(issue.get("evidence", ""), 900),
            "reason": _brief_text(issue.get("reason", ""), 900),
        })
    return normalized


def _normalize_custom_concerns(concerns):
    if isinstance(concerns, str):
        concerns = [line.strip() for line in concerns.splitlines() if line.strip()]
    normalized = []
    for idx, concern in enumerate((concerns or [])[:10], 1):
        if isinstance(concern, dict):
            text = str(concern.get("text") or concern.get("reason") or "").strip()
        else:
            text = str(concern or "").strip()
        if not text:
            continue
        normalized.append({
            "id": f"user-{idx}",
            "source": "user_added",
            "category": "自定义关注点",
            "severity": "manual",
            "text": _brief_text(text, 900),
        })
    return normalized


def build_followup_generation_context(
    context,
    identity=None,
    selected_issues=None,
    custom_concerns=None,
    tone="conservative",
):
    context = context if isinstance(context, dict) else {}
    artifact_type = context.get("artifact_type") or context.get("report_type") or "complete"
    if artifact_type == "failed":
        raise ValueError("failed_report_followup_blocked")
    fallback_identity = context.get("paper_identity") or {}
    issues = selected_issues if selected_issues is not None else context.get("top_issues")
    prepared = dict(context)
    prepared["artifact_type"] = artifact_type
    prepared["limited_reasons"] = context.get("limited_reasons") or []
    prepared["paper_identity"] = normalize_article_identity(identity, fallback=fallback_identity)
    prepared["selected_issues"] = _normalize_followup_issues(issues)
    prepared["custom_concerns"] = _normalize_custom_concerns(custom_concerns)
    prepared["tone"] = normalize_followup_tone(tone)
    prepared["confirmed_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    return prepared


def build_followup_prompt(kind, context, language="zh", tone=None):
    context = context if isinstance(context, dict) else {}
    language = normalize_followup_language(language)
    tone = normalize_followup_tone(tone or context.get("tone"))
    kind_labels = {
        "pubpeer_comment": "PubPeer comment",
        "journal_letter": "letter to the journal editor",
    }
    if kind not in kind_labels:
        raise ValueError(f"unsupported action kind: {kind}")
    context_text = json.dumps(context, ensure_ascii=False, indent=2)
    identity_instruction = (
        "Use the article identity fields in the Audit context JSON when available: paper_identity.title, "
        "paper_identity.journal, and paper_identity.authors. Match the article title, journal name, and author "
        "information accurately; do not invent missing title, journal, DOI, or author details. "
        "If an identity field is missing, say it is not available in the audit context instead of guessing. "
        + _followup_language_instruction(language)
    )
    scope_instruction = ""
    if context.get("artifact_type") == "limited":
        scope_instruction = (
            "The audit context is marked limited. Include a brief scope limitation statement and avoid implying a complete review. "
        )
    evidence_instruction = (
        "Use selected_issues as the primary evidence list. Treat custom_concerns entries with source=user_added as user-added concerns, "
        "not automated findings. "
    )
    if kind == "pubpeer_comment":
        task = (
            "Draft a concise PubPeer comment based strictly on the audit context. "
            f"{identity_instruction} {_followup_tone_instruction(tone)} {scope_instruction}{evidence_instruction}"
            "Be neutral, evidence-based, and non-defamatory. "
            "Do not claim fraud or misconduct as fact. Ask clear questions and cite only the evidence in context. "
            "Include a short title, an article identification sentence, and 3-6 numbered concerns if warranted."
        )
    else:
        task = (
            "Draft a formal letter to the journal editor based strictly on the audit context. "
            f"{identity_instruction} {_followup_tone_instruction(tone)} {scope_instruction}{evidence_instruction}"
            "Keep a professional, cautious tone. "
            "Do not assert fraud or misconduct as fact. Request editorial assessment and list reproducible concerns. "
            "Include subject, salutation, concise background, article identification, bullet concerns, requested actions, and closing."
        )
    return [
        {
            "role": "system",
            "content": (
                "You are an academic integrity writing assistant. You produce careful drafts grounded only in provided evidence. "
                "You avoid exaggeration, legal conclusions, personal accusations, and unsupported claims."
            ),
        },
        {
            "role": "user",
            "content": f"{task}\n\nAudit context JSON:\n{context_text}",
        },
    ]


def _followup_output_dir(context, *, create=True):
    context = context if isinstance(context, dict) else {}
    raw = context.get("followups_dir")
    if not raw:
        artifact_paths = context.get("artifact_paths") if isinstance(context.get("artifact_paths"), dict) else {}
        raw = artifact_paths.get("html") or artifact_paths.get("markdown") or context.get("paper") or "."
        raw = str(Path(raw).parent / "followups")
    path = Path(str(raw)).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    if create:
        path.mkdir(parents=True, exist_ok=True)
    return path


def _followup_draft_filename(kind, language):
    language = normalize_followup_language(language)
    if kind == "pubpeer_comment":
        return f"pubpeer_comment.{language}.md"
    if kind == "journal_letter":
        return f"journal_letter.{language}.md"
    raise ValueError(f"unsupported action kind: {kind}")


def load_existing_followups(context, language="zh"):
    language = normalize_followup_language(language)
    output_dir = _followup_output_dir(context)
    drafts = {}
    with locked_followups(output_dir, reading=True):
        for kind in ("pubpeer_comment", "journal_letter"):
            path = output_dir / _followup_draft_filename(kind, language)
            if path.exists():
                drafts[kind] = {"path": str(path), "text": path.read_text(encoding="utf-8")}
        identity_path = output_dir / IDENTITY_FILE
        identity = _json_load(identity_path, {}) if identity_path.exists() else {}
    return {
        "ok": True,
        "language": language,
        "followups_dir": str(output_dir),
        "identity": identity if isinstance(identity, dict) else {},
        "drafts": drafts,
    }


def _is_history_entry(path, *, directory=False):
    """Exclude links, Windows reparse points and non-regular files."""
    try:
        info = path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    if directory:
        return stat.S_ISDIR(info.st_mode)
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


@contextmanager
def _locked_history(directory):
    if not _is_history_entry(directory, directory=True):
        yield None
        return
    with locked_followups(directory, reading=True):
        history = directory / "history"
        yield history if _is_history_entry(history, directory=True) else None


def _history_sources(log_path, language):
    """The log can label a backup, but never determines which files we open."""
    try:
        records = json.loads(log_path.read_bytes()) if _is_history_entry(log_path) else []
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(records, list):
        return {}
    sources = {}
    for record in records:
        if not isinstance(record, dict) or record.get("language") != language:
            continue
        disk, web = record.get("previous_draft_path"), record.get("edited_draft_path")
        if isinstance(disk, str):
            sources[disk] = "disk"
        if isinstance(web, str):
            sources[web] = "both" if web == disk else "web"
    return sources


def _history_version(name, language):
    match = _BACKUP_NAME.fullmatch(name) if isinstance(name, str) else None
    if not match or match[2] != language:
        return None
    try:
        saved = datetime.datetime.strptime(match[3], _BACKUP_STAMP)
    except ValueError:
        return None
    return {"id": name, "kind": match[1], "saved_at": saved.isoformat(timespec="microseconds")}


def load_followup_history(context, language="zh", *, revision=None):
    """List local backups without reading their bodies, or preview one by filename."""
    context = context if isinstance(context, dict) else {}
    if (context.get("artifact_type") or context.get("report_type")) == "failed":
        raise ValueError("failed_report_followup_blocked")
    if not context.get("followups_dir"):
        raise ValueError("缺少本次审查的草稿目录")
    language = normalize_followup_language(language)
    directory = _followup_output_dir(context, create=False)
    result = {"ok": True, "language": language}
    versions = []
    with _locked_history(directory) as history:
        if revision is not None:
            version = _history_version(revision, language)
            if not history or not version or not _is_history_entry(history / revision):
                raise ValueError("未找到这个历史版本，请刷新列表后重试。")
            path = history / revision
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("这份备份无法按 UTF-8 读取，请检查原文件。") from exc
            return {**result, **version, "text": text, "path": str(path)}
        if history:
            sources = _history_sources(directory / LOG_FILE, language)
            for path in history.iterdir():
                version = _history_version(path.name, language)
                if version and _is_history_entry(path):
                    versions.append({**version, "source": sources.get(str(path), "archive")})
    versions.sort(key=lambda v: (v["saved_at"], v["id"]), reverse=True)
    return {**result, "versions": versions}


def _metadata_for_save(directory):
    identity_path = directory / IDENTITY_FILE
    log_path = directory / LOG_FILE
    identity_bytes = saved_bytes(identity_path)
    log_bytes = saved_bytes(log_path)
    try:
        identity = json.loads(identity_bytes) if identity_bytes is not None else {}
    except ValueError as exc:
        raise OSError(f"文章身份文件损坏，已停止保存。请检查 {identity_path}") from exc
    if not isinstance(identity, dict):
        raise OSError(f"文章身份格式错误，已停止保存。请检查 {identity_path}")
    try:
        records = json.loads(log_bytes) if log_bytes is not None else []
    except ValueError as exc:
        raise OSError(f"生成日志损坏，已停止保存。请检查 {log_path}") from exc
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise OSError(f"生成日志格式错误，已停止保存。请检查 {log_path}")
    return identity_bytes, log_bytes, records


def _backup_draft(path, original):
    """Make the exact bytes the reviewer last saved durable before replacing the draft."""
    history = path.parent / "history"
    previous = None
    try:
        history.mkdir(exist_ok=True)
        stamp = datetime.datetime.now().strftime(_BACKUP_STAMP)
        with tempfile.NamedTemporaryFile(
            dir=history, prefix=f"{path.stem}.{stamp}.", suffix=".md", delete=False,
        ) as backup:
            previous = Path(backup.name)
            backup.write(original)
            backup.flush()
            os.fsync(backup.fileno())
    except OSError as exc:
        if previous is not None:
            previous.unlink(missing_ok=True)
        raise OSError(f"草稿备份失败，已保留原稿。请检查目录 {history}") from exc
    return previous


def save_followup_artifacts(kind, context, language, text, model="", *, edited_draft=None):
    output_dir = _followup_output_dir(context)
    with locked_followups(output_dir):
        return _save_followup_artifacts(output_dir, kind, context, language, text, model, edited_draft)


def _save_followup_artifacts(output_dir, kind, context, language, text, model, edited_draft):
    language = normalize_followup_language(language)
    identity_path = output_dir / IDENTITY_FILE
    draft_path = output_dir / _followup_draft_filename(kind, language)
    log_path = output_dir / LOG_FILE
    identity_payload = {
        **(context.get("paper_identity") if isinstance(context.get("paper_identity"), dict) else {}),
        "source": "html_confirmed",
        "confirmed_at": context.get("confirmed_at") or datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "language": language,
    }
    old_identity, log_bytes, existing_log = _metadata_for_save(output_dir)
    original = saved_bytes(draft_path)
    content = str(text or "").encode("utf-8")
    revision = {}
    if original is not None and original != content:
        revision["previous_draft_path"] = str(_backup_draft(draft_path, original))
    if edited_draft is not None:
        edited = edited_draft.encode("utf-8")
        if edited != content:
            revision["edited_draft_path"] = (
                revision["previous_draft_path"] if edited == original else str(_backup_draft(draft_path, edited))
            )
    existing_log.append({
        **revision,
        "created_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "kind": kind,
        "language": language,
        "tone": context.get("tone"),
        "model": model,
        "draft_path": str(draft_path),
        "identity_path": str(identity_path),
        "selected_issue_count": len(context.get("selected_issues") or []),
        "custom_concern_count": len(context.get("custom_concerns") or []),
        "artifact_type": context.get("artifact_type"),
    })
    publish_followups(draft_path, original, content, {
        identity_path: (old_identity, identity_payload),
        log_path: (log_bytes, existing_log),
    })
    return {
        **revision,
        "followups_dir": str(output_dir),
        "identity_path": str(identity_path),
        "draft_path": str(draft_path),
        "log_path": str(log_path),
    }


def save_followup_artifacts_from_namespace(namespace, kind, context, language, text, *, edited_draft=None):
    return save_followup_artifacts(
        kind,
        context,
        language,
        text,
        model=_namespace_value(namespace, "LLM_MODEL", ""),
        edited_draft=edited_draft,
    )


def generate_followup_draft_from_namespace(namespace, kind, context, language="zh", tone=None, timeout=None):
    messages = build_followup_prompt(kind, context, language=language, tone=tone)
    caller = _namespace_value(namespace, "call_llm_messages")
    if not callable(caller):
        raise RuntimeError("call_llm_messages未配置")
    return caller(messages, temperature=0.15, timeout=timeout, max_tokens=2200)


def generate_followup_draft(kind, context, language="zh", tone=None, timeout=None):
    return generate_followup_draft_from_namespace(globals(), kind, context, language=language, tone=tone, timeout=timeout)


def generate_and_save_followup_draft_from_namespace(
    namespace,
    kind,
    context,
    language="zh",
    identity=None,
    selected_issues=None,
    custom_concerns=None,
    tone="conservative",
    disclaimer_confirmed=False,
    timeout=None,
    edited_draft=None,
):
    if not disclaimer_confirmed:
        raise ValueError("manual_review_confirmation_required")
    if edited_draft is not None and not isinstance(edited_draft, str):
        raise ValueError("invalid_edited_draft")
    language = normalize_followup_language(language)
    prepared_context = build_followup_generation_context(
        context,
        identity=identity,
        selected_issues=selected_issues,
        custom_concerns=custom_concerns,
        tone=tone,
    )
    # Fail before a paid call if recovery or metadata validation is already blocked.
    # Release the lock during generation and reload metadata under the save lock.
    _followup_draft_filename(kind, language)
    directory = _followup_output_dir(prepared_context)
    with locked_followups(directory):
        _metadata_for_save(directory)
    generator = _namespace_value(namespace, "generate_followup_draft", generate_followup_draft)
    text = generator(kind, prepared_context, language=language, tone=prepared_context.get("tone"), timeout=timeout)
    # Browser edits are local recovery material. Keep them out of the model context.
    paths = save_followup_artifacts_from_namespace(
        namespace, kind, prepared_context, language, text, edited_draft=edited_draft,
    )
    return {
        "ok": True,
        "kind": kind,
        "language": language,
        "tone": prepared_context.get("tone"),
        "model": _namespace_value(namespace, "LLM_MODEL", ""),
        "text": text,
        "paths": paths,
        "context": prepared_context,
    }


def generate_and_save_followup_draft(
    kind,
    context,
    language="zh",
    identity=None,
    selected_issues=None,
    custom_concerns=None,
    tone="conservative",
    disclaimer_confirmed=False,
    timeout=None,
    edited_draft=None,
):
    return generate_and_save_followup_draft_from_namespace(
        globals(),
        kind,
        context,
        language=language,
        identity=identity,
        selected_issues=selected_issues,
        custom_concerns=custom_concerns,
        tone=tone,
        disclaimer_confirmed=disclaimer_confirmed,
        timeout=timeout,
        edited_draft=edited_draft,
    )


__all__ = [
    "HISTORY_SOURCE_LABELS",
    "normalize_followup_language",
    "normalize_followup_tone",
    "_followup_language_instruction",
    "_followup_tone_instruction",
    "_split_author_text",
    "normalize_article_identity",
    "_normalize_followup_issues",
    "_normalize_custom_concerns",
    "build_followup_generation_context",
    "build_followup_prompt",
    "_followup_output_dir",
    "_followup_draft_filename",
    "load_existing_followups",
    "load_followup_history",
    "save_followup_artifacts",
    "save_followup_artifacts_from_namespace",
    "generate_followup_draft",
    "generate_followup_draft_from_namespace",
    "generate_and_save_followup_draft",
    "generate_and_save_followup_draft_from_namespace",
]
