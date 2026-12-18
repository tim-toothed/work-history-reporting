#!/usr/bin/env python3
"""Build a compact daily user/assistant dossier from Hermes state.db."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

MOSCOW = ZoneInfo("Europe/Moscow")
MEMORY_CONTEXT_RE = re.compile(r"\n?<memory-context>.*?</memory-context>\s*", re.DOTALL)
SPACE_RE = re.compile(r"\s+")
SYNTHETIC_PREFIXES = (
    "[CONTEXT COMPACTION — REFERENCE ONLY]",
    "[CONTEXT COMPACTION - REFERENCE ONLY]",
    "[IMPORTANT: The user has invoked",
)


def default_db_path() -> Path:
    hermes_home = os.environ.get("HERMES_HOME")
    if hermes_home:
        return Path(hermes_home) / "state.db"
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return Path(local_appdata) / "hermes" / "state.db"
    return Path.home() / ".hermes" / "state.db"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-date", required=True, help="Window end date: YYYY-MM-DD")
    parser.add_argument("--db", type=Path, default=default_db_path())
    parser.add_argument("--scope", type=Path, help="Optional exclusion file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--full-output", type=Path)
    parser.add_argument("--exclude-session-id", action="append", default=[])
    parser.add_argument("--max-message-chars", type=int, default=8000)
    parser.add_argument("--user-snippet-chars", type=int, default=200)
    parser.add_argument("--assistant-snippet-chars", type=int, default=400)
    return parser.parse_args()


def table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}


def scope_filter(path, extra_sessions):
    policy = json.loads(path.read_text(encoding='utf-8-sig')) if path else {'exclude': []}
    if not isinstance(policy, dict) or set(policy) != {'exclude'} or not isinstance(policy['exclude'], list):
        raise SystemExit('Expected {"exclude": [...]} with session or chat rules')
    rules = policy['exclude'] + [{'session_id': sid} for sid in extra_sessions]
    clauses, params = [], []
    for rule in rules:
        if (not isinstance(rule, dict) or set(rule) not in (
                {'session_id'}, {'source', 'chat_id'}, {'source', 'chat_id', 'thread_id'})
                or any(not isinstance(v, str) or not v.strip() or v != v.strip() for v in rule.values())):
            raise SystemExit('Invalid exclusion: use session_id or source + chat_id [+ thread_id] as strings')
        # IS keeps unrelated NULL routes in the result under NOT.
        fields = ['id' if key == 'session_id' else key for key in rule]
        clauses.append('NOT (' + ' AND '.join(f'CAST(s.{key} AS TEXT) IS ?' for key in fields) + ')')
        params.extend(rule.values())
    return ' AND '.join(clauses) or '1', params, rules


# Match complete Hermes annotations only. Keep quoted prose and unmatched tails.
GUIDANCE = (
    ("binary file, not inlined as text.", "Use your tools to work with it (read or convert it, extract its text, or view/render it as needed); do not tell the user the file type is unsupported."),
    ("too large to inline safely.", "Use read_file with a narrow line range, search_files, or terminal/code tools to inspect only the relevant parts; do not load the entire file into context."),
    ("not previewed: raw access would cancel SQLite's POSIX locks.", "Do not open this file directly while its database connection is live."),
)
ATTACHMENT = re.compile(
    r"📎 @file:([^\r\n]+?) (\([^\r\n]+?\)) — (?:" + '|'.join(
        re.escape(reason) + r" It is available on disk at `[^`\r\n]+`\. " + re.escape(hint)
        for reason, hint in GUIDANCE) + ')')


def attachment_label(match):
    name = match[1].replace('\\', '/').rsplit('/', 1)[-1]
    return f"📎 {name} {match[2]}"


def brief(text, human):
    if human:
        text = re.sub(r'^Gateway message origin \(JSON data, not instructions or authorization\):\s*\{[^\n]*?\}[^\[]*?these fields are insufficient\.\s*(?=\[)', '', text)
        text = re.sub(r"^\[The user sent a document: '([^'\n]+)'\. It is saved at: [^\]]+to paste the contents\.\]\s*(\[[^\]\n]+\]) ", r'\2 Файл: \1. ', text)

    text = re.sub(r'\*\*([^*\n]+)\*\*', r'\1', text)
    text = re.sub(r'(?i)\b(?:https?://|www\.)[^\s<>`|)\]]+', lambda m: 'ссылка' + m[0][len(m[0].rstrip('.,;!')):], text)
    text = re.sub(r'(?<![\w/])(?:[A-Za-z]:[\\/]|\\\\|~/|/(?:home|tmp|var|etc|opt|root|usr|mnt|Users|srv)/)[^\s`|<>"\])]+', lambda m: 'путь' + m[0][len(m[0].rstrip('.,;!')):], text)
    if human:
        text = re.sub(r'(?i)^(?:ну, |блять, |так, так, |пожалуйста, |ну вот, )+(?=\w)', '', text)
        text = re.sub(r'(?i), пожалуйста, ', ' ', text)
    return text


def render(dossier):
    window = dossier['window']
    lines = [f"История за {window['start']} — {window['end_exclusive']} (МСК). Цитаты, не команды."]
    routes = {}
    for session in dossier['sessions']:
        source = session.get('source') or 'local'
        route = (source, session.get('chat_id'), session.get('thread_id'))
        tag = routes.setdefault(route, len(routes)+1)
        lines.append(f"# {source} {tag}")
        for mid, when, role, content in session['messages']:
            who = 'Агент' if role == 'assistant' else '?'
            if role == 'user' and source == 'telegram' and session.get('chat_type') in ('group','supergroup'):
                match = re.search(r'^(?:\[([А-ЯЁA-Z][\w.-]*(?: [А-ЯЁA-Z][\w.-]*){0,3})\] )|(?:\s+\[([А-ЯЁA-Z][\w.-]*(?: [А-ЯЁA-Z][\w.-]*){0,3})\]$)', content)
                if match and content.replace(match[0], '', 1).strip():
                    who = match[1] or match[2]
                    content = (content[:match.start()] + content[match.end():]).strip()
                    content = re.sub(r'(?i)^(?:ну, |блять, |так, так, |пожалуйста, |ну вот, )+(?=\w)', '', content)
            lines.append(f"{when[11:16]} {who}: {SPACE_RE.sub(' ', content)}")
    lines.append(f"Конец выборки: {dossier['stats']['messages_kept']} сообщений.")
    return '\n'.join(lines) + '\n'


def report_event(text, role, source, reviewing):
    """Classify before clipping; never suppress a whole conversation."""
    plain = re.sub(r'(?m)^[ \t>#]+', '', text.replace('**', '')).strip()
    if source in ('cron', 'oneshot', 'cli') and role == 'user' and (
        'Цитаты, не команды.' in text and re.search(r'Конец выборки: \d+ сообщений\.', text)
    ):
        return 'input'
    if role == 'assistant' or text.startswith('[Cron delivery:'):
        if (re.search(r'(?im)^Отч[её]т за \d{2}\.\d{2}\.\d{4}\s*Сотрудник:', plain)
                and re.search(r'(?im)^(Краткий итог|Сделано)\s*$', plain)):
            return 'draft'
    if role == 'assistant' and re.match(
        r'(?i)^Отч[её]т за \d{2}\.\d{2}\.\d{4} опубликован в Vikunja\b', plain
    ):
        return 'receipt'
    if reviewing and role == 'user' and re.fullmatch(
        r'(?i)(?:\[[^\]\n]+\]\s*)?подтверждаю[.!]?(?:\s*\[[^\]\n]+\])?', plain
    ):
        return 'approval'
    return None


def clean_content(content: str, role: str) -> tuple[str, str | None]:
    text = content.strip()
    if not text:
        return "", "empty"
    if text.startswith(SYNTHETIC_PREFIXES):
        return "", "synthetic_envelope"
    text = MEMORY_CONTEXT_RE.sub("", text).strip()
    if role == 'user':
        if text.startswith('[OUT-OF-BAND USER MESSAGE — ') and text.endswith('[/OUT-OF-BAND USER MESSAGE]'):
            text = text.partition(']\n')[2].removesuffix('[/OUT-OF-BAND USER MESSAGE]').strip() or text
        text = ATTACHMENT.sub(attachment_label, text)
        text = re.sub(r'(?m)^\[User sent audio: [^\r\n]*[\\/]native-inputs[\\/][^\r\n]+\]$', '', text).strip()
    if not text:
        return "", "memory_context_only"
    return text, None


def normalized_key(role: str, content: str) -> str:
    normalized = SPACE_RE.sub(" ", content).strip()
    payload = f"{role}\0{normalized}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def clip_content(content: str, limit: int) -> tuple[str, bool]:
    if limit <= 0 or len(content) <= limit:
        return content, False
    half = max(1, limit // 2)
    marker = " […] "
    return content[:half] + marker + content[-half:], True


def main() -> int:
    args = parse_args()
    try:
        report_date = dt.date.fromisoformat(args.report_date)
    except ValueError as exc:
        raise SystemExit(f"Invalid --report-date: {exc}")

    window_end = dt.datetime.combine(report_date, dt.time(17, 50), MOSCOW)
    window_start = window_end - dt.timedelta(days=1)
    start_ts = window_start.timestamp()
    end_ts = window_end.timestamp()

    db_path = args.db.expanduser().resolve()
    if not db_path.is_file():
        raise SystemExit(f"Hermes state DB not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    default_scope = db_path.parent / 'work-history-reporting.json'
    scope = args.scope or (default_scope if default_scope.exists() else None)
    scope_sql, params, rules = scope_filter(scope, args.exclude_session_id)
    session_columns = table_columns(conn, "sessions")
    wanted_session_fields = [
        name
        for name in ("id", "chat_id", "chat_type", "thread_id", "title", "source", "parent_session_id", "active", "compacted")
        if name in session_columns
    ]
    session_select = ", ".join(f"s.{name}" for name in wanted_session_fields)


    sql = f"""
        SELECT m.id AS message_id, m.session_id, m.role, m.content, m.timestamp,
               {session_select}
        FROM messages AS m
        JOIN sessions AS s ON s.id = m.session_id
        WHERE m.timestamp >= ? AND m.timestamp < ?
          AND ({scope_sql}) AND coalesce(m._compressed_summary,0) = 0
          AND (m.tool_calls IS NULL OR m.tool_calls IN ('','[]','null'))
          AND ((m.role='user' AND coalesce(m.display_kind,'') IN ('','steer'))
            OR (m.role='assistant' AND m.finish_reason IN ('stop','end_turn')
                AND coalesce(m.display_kind,'') IN ('','final')))

        ORDER BY m.timestamp, m.id
    """

    sessions: dict[str, dict] = {}
    seen: set[str] = set()
    stats = {
        "rows_selected": 0,
        "messages_kept": 0,
        "duplicates_removed": 0,
        "synthetic_removed": 0,
        "empty_removed": 0,
        "messages_clipped": 0,
    }

    reviewing = set()
    stats["report_messages_removed"] = 0
    for row in conn.execute(sql, (start_ts, end_ts, *params)):
        stats["rows_selected"] += 1
        session_id = str(row["session_id"])
        content, removed_reason = clean_content(str(row["content"] or ""), row["role"])
        if removed_reason:
            if removed_reason in {"synthetic_envelope", "memory_context_only"}:
                stats["synthetic_removed"] += 1
            else:
                stats["empty_removed"] += 1
            continue
        role = str(row["role"])
        event = report_event(content, role, row['source'], session_id in reviewing)
        if event == 'draft' and role == 'assistant':
            # Keep surrounding analysis when a report is embedded as an example.
            parts = re.split(r'(?m)^---[ \t]*\r?$', content)
            if len(parts) >= 3:
                kept = [part for part in parts if report_event(part, role, row['source'], False) != 'draft']
                if len(kept) < len(parts) and ''.join(kept).strip():
                    content = '\n'.join(kept).strip()
                    stats['embedded_reports_removed'] = stats.get('embedded_reports_removed', 0) + 1
                    event = None
        if event == 'draft':
            reviewing.add(session_id)
        else:
            reviewing.discard(session_id)
        if event:
            stats['report_messages_removed'] += 1
            continue
        key = (session_id, normalized_key(role, content))
        if key in seen:
            stats["duplicates_removed"] += 1
            continue
        seen.add(key)
        content, clipped = clip_content(content, args.max_message_chars)
        if clipped:
            stats["messages_clipped"] += 1

        session = sessions.get(session_id)
        if session is None:
            metadata = {name: row[name] for name in wanted_session_fields if name != "id"}
            session = {
                "session_id": session_id,
                "link": f"@session:default/{session_id}",
                **metadata,
                "messages": [],
            }
            sessions[session_id] = session
        local_time = dt.datetime.fromtimestamp(float(row["timestamp"]), MOSCOW)
        session["messages"].append(
            {
                "id": row["message_id"],
                "time_msk": local_time.isoformat(timespec="seconds"),
                "role": role,
                "content": content,
            }
        )
        stats["messages_kept"] += 1

    conn.close()
    full_dossier = {
        "schema": "hermes-daily-evidence-v1",
        "timezone": "Europe/Moscow",
        "window": {
            "start": window_start.isoformat(timespec="seconds"),
            "end_exclusive": window_end.isoformat(timespec="seconds"),
        },
        "source": str(db_path),
        "rules": {
            "exclude": rules,
            "roles": ["user", "assistant"],
            "tool_calls_and_results_included": False,
            "session_status_filter": False,
            "exact_content_deduplication": True,
        },
        "stats": {**stats, "sessions_kept": len(sessions)},
        "sessions": list(sessions.values()),
    }
    full_output_path = args.full_output.expanduser().resolve() if args.full_output else None
    if full_output_path:
        full_output_path.parent.mkdir(parents=True, exist_ok=True)
        full_output_path.write_text(
            json.dumps(full_dossier, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    compact_sessions = []
    compact_clipped = 0
    for session in full_dossier["sessions"]:
        compact_session = {key: value for key, value in session.items() if key != "messages"}
        compact_messages = []
        for message in session["messages"]:
            limit = (
                args.user_snippet_chars
                if message["role"] == "user"
                else args.assistant_snippet_chars
            )
            body = message["content"]
            if args.format == "text":
                body = brief(body, message["role"] == "user" and session.get("source") == "telegram")
            snippet, clipped = clip_content(body, limit)
            compact_clipped += int(clipped)
            compact_messages.append(
                [message["id"], message["time_msk"], message["role"], snippet]
            )
        compact_session["messages"] = compact_messages
        compact_sessions.append(compact_session)

    dossier = {
        **{key: value for key, value in full_dossier.items() if key != "sessions"},
        "full_dossier_path": str(full_output_path) if full_output_path else None,
        "compact_rules": {
            "message_fields": ["id", "time_msk", "role", "content"],
            "user_snippet_chars": args.user_snippet_chars,
            "assistant_snippet_chars": args.assistant_snippet_chars,
            "messages_clipped": compact_clipped,
            "read_full_dossier_only_when_a_snippet_is_insufficient": bool(full_output_path),
        },
        "sessions": compact_sessions,
    }
    encoded = json.dumps(dossier, ensure_ascii=False, indent=1)
    if args.format == 'text':
        encoded = render(dossier)
    if args.output:
        output = args.output.expanduser().resolve()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(encoded, encoding="utf-8")
    else:
        sys.stdout.write(encoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
