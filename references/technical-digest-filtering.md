# Technical Digest Filtering

Use this reduction pass after reconstructing complete task lifecycles from session history.

## Inclusion test

Keep a branch only if its final state is one of:

- code, configuration, infrastructure, or data behavior changed and verified;
- a defect was fixed or an operational path stabilized;
- obsolete runtime paths, artifacts, or integrations were removed;
- investigation proved an approach unsafe, unsupported, ineffective, or architecturally wrong, and the approach was explicitly rejected or rolled back.

Exclude discussion, plans, queued work, reminders, task creation, unexercised local proposals, and diagnoses whose required fix was not performed unless the diagnosis itself conclusively closed an engineering decision.

## Final-state reduction

Reduce duplicate parent, subagent, cron, review, and verification threads to one lifecycle:

```text
request → mutation → verification → later correction/rollback → final state
```

Never stop at the first success claim. Examples:

- A patch passed tests, then was replaced by a database trigger: report the trigger and say the patch path was discarded.
- A full configuration redesign was implemented locally, then rolled back to a narrow integration: report the rollback and surviving narrow state, not the deleted redesign as delivered.
- A scheduled migration discovered there was no supported mutation path and exited without changes: report the approach as conclusively rejected, not as a failed deployment or completed migration.
- A component was installed but still awaited restart or platform acceptance: do not call it active.

## Concision pass

For an executive engineering digest:

1. Assign the evidence-bearing outcome to the local day when it happened.
2. Merge related fixes into a durable theme, such as memory migration, gateway startup, browser runtime, or credential routing.
3. Keep 3–6 bullets per day.
4. Lead with the resulting system state; mention the discarded alternative only when it explains an important decision.
5. Strip financial data, commit/job/task/session IDs, response codes, package inventories, detailed smoke traces, temporary paths, and retry narration unless explicitly requested.
6. Preserve meaningful boundaries such as local-only, published, deployed, active after restart, partially accepted, rolled back, and production untouched.

## Wording patterns

Prefer:

- “Стабилизирован …; устаревший маршрут удалён.”
- “Внедрён …; тяжёлый вариант через … отменён.”
- “Локально подготовлен и проверен …; production не менялся.”
- “Подход доказанно отброшен: штатного безопасного пути нет, мутаций не было.”

Avoid:

- “Работали над …” without an outcome.
- “Планируется/нужно/следующий шаг …” in a completed-work list.
- Detailed test choreography when a short evidence boundary is sufficient.
