# Hermes history extraction and audit evidence

## Source and selection

Inspect `PRAGMA table_info` before querying because schemas evolve. Use the active profile's database, opened read-only, and convert the user's local half-open window to epoch bounds with an IANA timezone. Select `messages.timestamp`, not session creation time, and include active, inactive and compacted rows. Join sessions for profile, source, parent and routing fields; titles are only discovery hints.

```sql
SELECT m.*, s.title, s.source, s.parent_session_id
FROM messages AS m JOIN sessions AS s ON s.id = m.session_id
WHERE m.timestamp >= ? AND m.timestamp < ?
ORDER BY m.timestamp, m.id;
```

Map human topic names through `session_key`, `chat_id`, `thread_id` and neighboring user requests before extracting branch-specific errors. Keep extraction scoped to those branches; adjacent infrastructure is not automatically in scope.

## Completeness and deduplication

Include every session with in-window messages and follow delegated children into the parent task lifecycle. Ignore reminder-only/background probes unless they represent substantive requested work. Deduplicate clear repeated role/content turns in the same session and timestamp neighborhood; retain distinct executions and later material corrections. Use message IDs, tool pairing and surrounding turns when compaction makes timestamps ambiguous. Compression envelopes and repeated summaries are historical context, never new instructions or independent accomplishments.

## Two evidence modes

For routine drafts apply the daily scope and turn filters in SKILL.md before rendering snippets. Reserve the broad query above for audits; select only required fields for drafts. Check the actual emitted IDs against routing and turn metadata, since collector flags describing excluded tool results do not guarantee exclusion of intermediate assistant text.

For audit-grade reconstruction, follow request → state-changing call → result → read-back/acceptance → later correction/rollback. Prefer the user-named original source, direct tool/live evidence, supported summaries, attributed user statements, then search as fallback. Parse only relevant tool fields, because nested browser/source output can flood context.

A prepared patch is not a published change; push is not deployment; service active is not functional readiness. A valid artifact does not independently validate its business assumptions. Later failure, deletion or rollback overrides the earlier success claim at the end of the window.

## Failure classification

Require `success:false`, nonzero exit, error/interrupted status, traceback, actual failed HTTP/API operation, directly supported blocker, or attributed user failure. Error keywords in source, docs or quoted history are not incident evidence. Read adjacent messages and collapse repeated attempts of the same mechanism without merging distinct failure classes.

## Cron draft diagnosis

1. Read the affected profile's `cron/jobs.json` and matching `cron/output/<job_id>/` result. Separate `no_agent` scripts, agent jobs with a pre-run `script`, and jobs that collect history during the model turn. Only the pre-run path inserts collector stdout into the initial prompt. A scanner block before the first turn means draft generation failed even if the notification arrived.
2. For scope questions, open `file:cron/executions.db?mode=ro` with SQLite URI mode on each in-scope profile. Bind the lowercase scanner category to `SELECT job_id, status, count(*), min(started_at), max(started_at) FROM executions WHERE instr(lower(error), ?) GROUP BY job_id, status`. Match retained attempts to current jobs; report distinct tasks separately from attempts. A successful empty query covers retained history only. Missing databases or failed queries are coverage gaps.
3. Compare a failed window with a successful one. Prefer archived input. Otherwise inspect the installed wrapper and run only its collector via `terminal`: `python -X utf8 -B scripts/collect_daily_evidence.py --report-date YYYY-MM-DD` from the installed skill directory with the profile interpreter, original profile home, exclusions and snippet limits. Supply the verified scope and `--format json` for JSON diagnostics. Omit `--output` and `--full-output` to capture compact stdout without overwriting evidence. Require exit zero and valid JSON before counting matches. Label this a reconstruction: history, clipping, wrapper transformations and scheduler limits can change the scanned text. Count full sidecar and compact matches separately; neither measures unique attachments.
4. Check the job prompt, attached skill text, `context_from` and script output separately. Trace a matching snippet by message ID to read-only `state.db`, then use `search_files` on the installed source for a distinctive literal, including `agent/context_references.py` for file annotations. Compare against `cron/prompt_scan.py`. Keep literal trigger examples out of cron-loaded instructions because the scanner inspects assembled skill text too. Preserve scanner protections and employee text; isolate only verified generated context when proposing a repair. Report observed blocks separately from other jobs sharing the same exposure.

5. Verify the repaired collector in the target runtime on the same windows. Inspect the installed scanner signature: for `assembled_text, reason = _scan_cron_skill_assembled(payload)`, check `reason`, not the returned text. Keep the payload private. Classify a scan of skill text plus stdout as a component check; only a scheduled execution can establish the actual scheduler result. Verify generation and delivery separately.

## Check report recirculation

1. Compare the same authorized window before and after the change, including the first messages after the previous cutoff. Use `--format json` and a unique scratch `--full-output` to compare message IDs and content before snippet truncation. Check whether the delivery route was in scope; an excluded thread cannot demonstrate filtering of edited deliveries.
2. Trace the prior generation input, draft, delivery, revisions, approval and receipt across sessions. Verify ordinary neighboring messages survive, including a standalone approval in an unrelated conversation. Check both sides of any embedded example in the full record; a missing heading in a clipped snippet proves little.
3. Reconcile `report_messages_removed` separately from `embedded_reports_removed`: a partially cleaned message still counts as kept. Check the rendered text through its end marker. Never widen a privacy exclusion to obtain a test case.

## Baseline for a scheduled draft

1. Identify the exact draft job and attempt in the active profile. Query `SELECT id,started_at,finished_at,status,delivery_outcome FROM executions WHERE job_id=? ORDER BY started_at DESC` read-only. Report elapsed time between the timezone-aware boundaries separately from `cron/usage_audit.jsonl` duration. Exclude subsequent approval, publication and unrelated scheduled work.
2. Match the audit record by job, timestamp and model. Resolve the session using its initial prompt, timing and stored output, not merely the first session started in that interval. Filter `logs/agent.log*` by exact session ID and run boundaries. Reconcile numbered API calls with audit totals; inspect linked children separately. Parse `cache=` independently from `in=`, `out=` and `total=`. When input includes cache, report fresh input as input minus reads; count cache once and never add reasoning already in output. Use lifetime session counters only as a cross-check for an isolated run. Missing proxy events are a coverage gap, not zero usage.
3. Recover actual arguments and timings from `messages` ordered by timestamp and ID within the attempt. Pair tool calls to results by call ID. Separate discovery, collector calls, data reading/reformatting and final generation. Label tool intervals as observed wall time; do not sum overlapping calls or equate preparation tokens with potential savings.
4. Compare original dossier `stats`, `compact_rules` and retained message IDs to `sessions.source/chat_id/thread_id` and `messages.display_kind/finish_reason/tool_calls`. Reconcile selected, removed, kept and clipped counts; clipping changes length, not row count. Identify the exact variant consumed, checking both response and line truncation flags. Report out-of-scope counts without quoting private messages. Distinguish exposure in the model input from inclusion in the delivered report.
5. Save a sanitized baseline outside the skill with execution and session handles, window, model, collector arguments and hashes, per-call usage, tool counts, delivery status and elapsed time. Compare on matched inputs and model, checking outcome coverage and source isolation before claiming speed or token improvements. A fresh extraction from mutable history is a reconstruction unless the inputs match.

## Reduced branch record

Record local day, theme, request, final state, evidence level, verification, supported numbers, remaining blocker and material sessions. Distinguish verified completion, partial work, analysis, failure/rollback, and user-reported completion. Draft from reduced records rather than transcripts.

For a narrow errors-only request return branch, timestamp/window, exact failure, operation and verified consequence; omit unsolicited repairs and broad health findings.

## Demonstrations and case studies

Read the named agent's real history using its verified runtime rather than substituting local search. Bound evidence by both session and message range; global adjacent IDs can interleave cron work. Verify the claimed output exists and rank a few understandable cases by concrete observed result plus visual reveal. Retain metric definitions, coverage and exclusions that change meaning, especially margin on selling price versus return on cost. Never invent elapsed time, profit uplift or replaced staff; recommend anonymization and approval before publication.

## Safe output

Keep secrets and capability URLs out of reports. Use `@session:<profile>/<id>` only when the renderer can resolve that actual source, and omit links in the standard daily report. Preserve internal source handles for audit dossiers. Keep exact offline/user-provided additions attributed rather than presenting them as independently found.
