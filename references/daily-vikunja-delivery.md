# Daily report delivery through Vikunja

Use this workflow when employee agents submit daily Markdown reports to one coordinator through a shared Vikunja project.

## Shared structure

- Project: `Отчёты`.
- One task per report date: `Отчёты за ДД.ММ.ГГГГ`.
- The task date is the date when the reporting window ends.
- Task description records the exact window: `ДД.ММ.ГГГГ 17:50 — ДД.ММ.ГГГГ 17:50` in `Europe/Moscow`.
- Store each employee report as one Markdown comment. Comments are preferable to `.md` attachments for aggregation because Vikunja attachments belong to the whole task rather than to a particular comment.

## Coordinator behavior

The coordinator agent is the sole owner of daily task creation.

1. At 15:00, resolve project `Отчёты` and the exact daily task title.
2. Create the daily task only when it does not already exist. Never let employee agents race to create it.
3. Ensure reporting accounts can read the task and add comments.
4. At 18:00, read all report comments, list missing employees explicitly, and build a deduplicated summary without inventing work or metrics.
5. Save the summary locally as `reports/daily-summary/ГГГГ-ММ-ДД.md`.
6. Publish it as the final summary comment and deliver it to the coordinator's chat.
7. Read the stored comment back before claiming success.

## Employee-agent behavior

1. At 17:50, generate the standard daily report draft for the preceding 24-hour window using this skill.
2. Present the complete draft as a normal message and append `Ответьте «Подтверждаю» либо пришлите исправления и дополнения.` The scheduled job must use `attach_to_session=true` so the text reply continues with the draft in context.
3. Before confirmation, do not create the final local report file, resolve or modify the Vikunja task, or publish any comment. For scheduled daily publication append «В 20:30 МСК последняя готовая версия отчёта подтвердится автоматически и будет опубликована». At 20:30 Europe/Moscow on the report date, automatically finalize and publish the latest complete version for this employee and date as of the cutoff. Silence, refusal, pending corrections and missing delivery receipts do not postpone the cutoff. Use edits incorporated by the cutoff. Record automatic finalization separately from employee approval. Do not duplicate an existing publication. If no draft exists, report a generation failure.
4. The employee may send corrections instead of writing `Подтверждаю`, but corrections are **not** immediate approval. Apply them and present the complete revised draft in chat. Accept any unambiguous text authorizing publication of the displayed revision.
5. After explicit or valid automatic confirmation, save that exact approved Markdown locally as `reports/daily/ГГГГ-ММ-ДД__[Имя сотрудника].md`.
6. Resolve project `Отчёты` and the exact daily task. Do not create the task.
7. Publish the confirmed Markdown as one comment. Before writing, find any existing report comment from the same employee for the same date and update it instead of creating a duplicate.
8. Read the comment back and verify that it was stored completely.
9. If the task or access is missing, retain the confirmed local file and diagnose the owning layer before reporting: inspect the coordinator's exact task-creation job, its scheduled dispatch, latest status, failure streak, and full latest error. Distinguish a scheduler failure, Vikunja/API reachability failure, credential/permission failure, and an incorrect date/title. Do not tell the employee to create the task manually, blame the employee-report agent, or silently route the report elsewhere; task creation remains coordinator-owned.
10. When the coordinator runs on another node, use its supported remote-maintenance path and read only the matching cron-job fields and relevant sanitized logs. Verify the scheduler separately from the failing script: other on-time jobs or a recorded dispatch prove the scheduler can run, while the task-creation job's own error identifies the downstream boundary.

For routine publication, run the installed publisher through `terminal`. If the credentials are stored in the profile, inject them with the installed Credential Resolver rather than reading `.env` in inline code:

```bash
python "$HERMES_HOME/skills/credential-resolver/scripts/resolve_exec.py" \
  --source-env VIKUNJA_URL --target-env VIKUNJA_URL \
  --source-env VIKUNJA_API_TOKEN --target-env VIKUNJA_API_TOKEN \
  -- python "$HERMES_HOME/skills/work-history-reporting/scripts/publish_daily_report.py" \
  --report-file "$report_file" --report-date "$report_date" --employee "$employee"
```

Use the actual installed skill paths and profile interpreter. Use `--dry-run` only for read-only validation. A failed command approval and the employee’s approval of the text are separate; preserve both boundaries. Verify the stored text and uniqueness before reporting delivery.

## Integrity rules

- Use the installed report publisher for employee reports. Use `vikunja-task-management` for coordinator and other task operations outside the publisher’s scope.
- Give each agent its own authorized identity/token; never place credentials in comments or report files.
- The 18:00 coordinator run leaves a ten-minute submission interval after 17:50. Report late or missing submissions honestly rather than fabricating completeness.
- A rerun is an update, not another report.
- Corrections are part of draft review. They do not create a final file or Vikunja write until the revised text is confirmed under rule 3 or explicitly approved.
