# Quantitative analysis of Hermes message corpora

Use this for counts, vocabulary statistics, phrase frequency, or linguistic analysis over a user's complete Hermes history.

## Corpus selection

- Read the active profile's `state.db` in SQLite read-only mode.
- Join `messages` to `sessions`; select `messages.role = 'user'` and identify the person using the session's real `source` and `user_id` fields. In group chats, verify sender prefixes before assuming every `user` row belongs to the same person.
- Include active and compacted rows initially, then remove synthetic history envelopes rather than filtering on `active = 1`.
- Exclude `[CONTEXT COMPACTION — REFERENCE ONLY]`, preserved-task-list notices, generated summaries, transcription-failure notices, and other system-generated rows stored with the `user` role.
- For `[Replying to: "..."]` wrappers, remove the automatically injected quoted context and retain only the user's new text. Otherwise quoted assistant text contaminates word counts.
- Deduplicate by `(session_id, normalized_content)` after stripping wrappers and sender labels. Report how many compaction envelopes, synthetic rows, and exact duplicates were removed.

## Metrics

Always state both numerator and denominator. For word-frequency work, useful outputs are:

- physical matching `user` rows in the database;
- eligible rows after removing synthetic envelopes but before deduplication;
- deduplicated message count;
- exact first/last message timestamps covered by the database;
- total token/word count under the script's tokenizer;
- total matches;
- messages containing at least one match and their percentage;
- matches per 1,000 words;
- reciprocal frequency (`one match per N words`);
- grouped roots/categories and top exact forms.

Never label the deduplicated count as simply «all messages». Deduplication by normalized content is deliberately conservative for compaction copies but can collapse genuinely repeated short messages such as «да» or «ОК». Present physical, eligible, and deduplicated counts together, and describe the deduplicated value as the analyzed corpus rather than the lifetime total. A database whose earliest timestamp is recent is not a complete lifetime history; make the coverage gap prominent before interpreting a surprisingly low count.

State the lexicon boundary explicitly: for example, strict Russian obscenity roots versus broader vulgar or insulting language. Results from different boundaries are not directly comparable. Do not hide recognizable subfamilies inside an umbrella label when the user is likely to inspect them: report `ебан-/ёбан-` and `ебуч-/ёбуч-` separately from the remaining `еб-` family while also providing the combined total. Likewise distinguish exact-form counts from root-family counts.

## Classifier validation

Before reporting:

1. Print the most frequent matched forms and inspect them for obvious false positives.
2. Add positive and negative assertion cases for every broad stem rule.
3. Prefer anchored, prefix-aware patterns over unrestricted substring matching. Russian `-еб-` matching, for example, must not classify `себе` or `себя`; `манд-` must not classify `мандат`; `хуе-` must not classify `страхует`.
4. Re-run syntax checks, classifier assertions, and the full corpus after every pattern correction.
5. Keep the reusable script as an artifact so the result can be reproduced against a later database snapshot.

Do not expose raw messages in the report unless the user explicitly asks for examples; aggregate forms are usually sufficient and safer.