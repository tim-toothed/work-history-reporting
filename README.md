# Work History Reporting

A Hermes Agent skill for drafting Russian-language work reports from local session history. It groups related conversations by outcome and distinguishes completed work from plans, corrections and rollbacks.

## Install

Install the complete bundle in the active profile. Keep the trailing slash: the skill lives at the repository root.

```sh
hermes skills inspect tim-toothed/work-history-reporting/
hermes skills install tim-toothed/work-history-reporting/
hermes skills update work-history-reporting
```

Use the existing category during migration and back up local edits first. Review any scan findings before proceeding. In 0.4.3 the collector matches generated attachment guidance for removal and the optional publisher reads `VIKUNJA_API_TOKEN` for the configured Vikunja server. Hermes may require explicit approval (`--force`) for these community skill findings. Recheck the diff before approving updates. Keep profile settings and credentials outside the skill directory.

Use Python 3.10+ with `Europe/Moscow` timezone data (`tzdata` on systems without an IANA database).

## Check the records before scheduling

**By default the collector reads all sessions in the profile**, including private chats and automated jobs. Review exclusions before sharing a draft or passing records to a model. Put `work-history-reporting.json` beside `state.db`, outside this checkout. Replace the example identifiers with strings from the profile:

```json
{
  "exclude": [
    {"session_id": "example-session"},
    {"source": "telegram", "chat_id": "example-chat", "thread_id": "example-topic"}
  ]
}
```

Omit `thread_id` to exclude a whole chat. Set `HERMES_HOME` to the intended profile and run this in a private terminal:

```sh
python -X utf8 -B scripts/collect_daily_evidence.py --report-date 2026-12-17
```

This reads SQLite in read-only mode. The example covers 17:50 on December 16 up to, but excluding, 17:50 on December 17, Moscow time. The output contains names and message excerpts. Keep it local. For a longer record, pass `--full-output` with a private JSON path outside the repository. The collector does not call a model or publish anything.

## Daily reports

Ask Hermes: **Настрой отчёты по работе**. Choose the employee, destination and exclusions. Start with drafts only to check attribution, especially in shared chats.

[Daily setup](references/daily-setup.md) describes the 17:50 draft and a separate scheduled publication step. When daily publication is enabled, explicit confirmation can publish the report early. At 20:30 Moscow time the latest complete draft is finalized even if the employee objected or edits are pending. Installing the skill alone creates no jobs.

[Publishing to Vikunja](references/daily-vikunja-delivery.md) requires an existing dated task, `VIKUNJA_URL` and `VIKUNJA_API_TOKEN`. Keep credentials in the runtime environment. The publisher supports `--dry-run` for read-only checks.

## Credits

Maintained by [Timur Sharifullin](https://github.com/tim-toothed). The original skill metadata credits Hermes Curator. [MIT license](LICENSE).
