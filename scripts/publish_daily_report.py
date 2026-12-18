#!/usr/bin/env python3
"""Idempotently publish one employee daily report to Vikunja."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_TITLE = "Отчёты"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-file", type=Path, required=True)
    parser.add_argument("--report-date", required=True, help="YYYY-MM-DD")
    parser.add_argument("--employee", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser.parse_args()


class Vikunja:
    def __init__(self, base_url: str, token: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        self.timeout = timeout

    def request(self, method: str, path: str, payload: dict | None = None):
        data = None
        headers = dict(self.headers)
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Vikunja HTTP {exc.code} for {method} {path.split('?')[0]}") from None
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Vikunja request failed for {method} {path.split('?')[0]}: {exc.reason}") from None
        return json.loads(raw) if raw else None

    def paged(self, path: str) -> list[dict]:
        separator = "&" if "?" in path else "?"
        result: list[dict] = []
        for page in range(1, 101):
            batch = self.request("GET", f"{path}{separator}per_page=100&page={page}")
            if not isinstance(batch, list):
                raise RuntimeError(f"Expected list from {path.split('?')[0]}")
            result.extend(batch)
            if len(batch) < 100:
                return result
        raise RuntimeError(f"Pagination limit exceeded for {path.split('?')[0]}")


def exact_one(items: list[dict], field: str, value: str, kind: str) -> dict:
    matches = [item for item in items if item.get(field) == value]
    if len(matches) != 1:
        raise RuntimeError(f"Expected exactly one {kind} named {value!r}; found {len(matches)}")
    return matches[0]


def main() -> int:
    args = parse_args()
    try:
        report_date = dt.date.fromisoformat(args.report_date)
    except ValueError as exc:
        raise SystemExit(f"Invalid --report-date: {exc}")

    report_file = args.report_file.expanduser().resolve()
    if not report_file.is_file():
        raise SystemExit(f"Report file not found: {report_file}")
    report_bytes = report_file.read_bytes()
    try:
        report_text = report_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise SystemExit("Report file must be UTF-8") from None

    display_date = report_date.strftime("%d.%m.%Y")
    title_marker = f"# Отчёт за {display_date}"
    employee_marker = f"Сотрудник: {args.employee}"
    if title_marker not in report_text or employee_marker not in report_text:
        raise SystemExit("Report markers do not match --report-date/--employee")

    base_url = os.environ.get("VIKUNJA_URL")
    token = os.environ.get("VIKUNJA_API_TOKEN")
    missing = [name for name, value in (("VIKUNJA_URL", base_url), ("VIKUNJA_API_TOKEN", token)) if not value]
    if missing:
        raise SystemExit("Missing environment variables: " + ", ".join(missing))

    api = Vikunja(base_url, token, args.timeout)
    projects = api.paged("/api/v1/projects")
    project = exact_one(projects, "title", PROJECT_TITLE, "project")
    task_title = f"Отчёты за {display_date}"
    query = urllib.parse.quote(task_title)
    tasks = api.paged(f"/api/v1/projects/{project['id']}/tasks?s={query}")
    task = exact_one(tasks, "title", task_title, "task")
    comments = api.paged(f"/api/v1/tasks/{task['id']}/comments")
    matches = [
        comment
        for comment in comments
        if title_marker in str(comment.get("comment") or "")
        and employee_marker in str(comment.get("comment") or "")
    ]
    if len(matches) > 1:
        raise RuntimeError(f"Duplicate employee report comments found: {[item.get('id') for item in matches]}")

    existing = matches[0] if matches else None
    action = "update" if existing else "create"
    if args.dry_run:
        result = {
            "dry_run": True,
            "action": action,
            "project_id": project.get("id"),
            "task_id": task.get("id"),
            "existing_comment_id": existing.get("id") if existing else None,
            "existing_matches_local": (str(existing.get("comment") or "").encode("utf-8") == report_bytes) if existing else None,
            "duplicate_count": len(matches),
            "local_bytes": len(report_bytes),
        }
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        return 0

    if existing:
        stored = api.request(
            "POST",
            f"/api/v1/tasks/{task['id']}/comments/{existing['id']}",
            {"comment": report_text},
        )
    else:
        stored = api.request("PUT", f"/api/v1/tasks/{task['id']}/comments", {"comment": report_text})
    comment_id = stored.get("id") if isinstance(stored, dict) else None
    if not comment_id:
        raise RuntimeError("Vikunja write response did not contain a comment ID")

    read_back = api.request("GET", f"/api/v1/tasks/{task['id']}/comments/{comment_id}")
    remote_bytes = str(read_back.get("comment") or "").encode("utf-8")
    comments_after = api.paged(f"/api/v1/tasks/{task['id']}/comments")
    matching_ids = [
        comment.get("id")
        for comment in comments_after
        if title_marker in str(comment.get("comment") or "")
        and employee_marker in str(comment.get("comment") or "")
    ]
    verified = remote_bytes == report_bytes and matching_ids == [comment_id]
    result = {
        "dry_run": False,
        "action": action,
        "project_id": project.get("id"),
        "task_id": task.get("id"),
        "comment_id": comment_id,
        "strict_bytes_equal": remote_bytes == report_bytes,
        "matching_comment_ids": matching_ids,
        "verified": verified,
    }
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0 if verified else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, separators=(",", ":")), file=sys.stderr)
        raise SystemExit(1)
