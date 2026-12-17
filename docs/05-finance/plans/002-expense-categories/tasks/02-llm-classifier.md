# 002/02 — LLM classifier and backfill

## Goal
Debits no rule, trip or merchant memory covers get a category and labels from an LLM, and all past debits are classified once.

## Scope
- Setting `expense_classifier_model` (default `gpt-6-luna`) in `config.py`.
- `app/finance/classifier.py` layer 4: structured output (category from the fixed list, labels from the current list, confidence), soft rules in the prompt, up to 5 owner corrections for similar counterparties as examples.
- Sent fields: counterparty name, remittance, amount, currency, date, account name. No IBAN, no raw.
- Low confidence → `needs_review`; error or timeout → uncategorized + `needs_review`, retried next sync, never fails the sync.
- `python -m app.finance.classify_backfill` over all unclassified debits, batched.
- Content-free Langfuse tracing, like the other finance calls.
- Privacy page: transaction data to OpenAI for categorization; "Last updated" date.

## Acceptance criteria
- Given a debit no earlier layer covers, when classified with a stubbed LLM, then category, labels and source `ai` are stored. (test)
- Given an LLM answer with a label not in the list, when stored, then that label is dropped. (test)
- Given the request sent to the LLM, when inspected, then it holds no IBAN and no raw JSON. (test)
- Given owner corrections for similar counterparties, when the prompt is built, then at most 5 appear as examples. (test)
- Given the LLM raises, when sync runs, then the sync succeeds and the debit is uncategorized with `needs_review`. (test)
- Given the backfill run twice, when finished, then owner rows are untouched and no row is classified twice. (test)
- Given the owner's real data after backfill, when the owner skims one month, then most proposals look right; the owner notes the misses. (manual)
- Given Enable Banking's terms for restricted mode, when read, then they allow passing transaction data to a processor such as OpenAI. (manual)
- Given `/privacy`, when read, then it names categorization by OpenAI and the fields sent. (browser)

## Dependencies
002/01.

## Notes
- Implementation plan: [02-llm-classifier.plan.md](02-llm-classifier.plan.md)

## Verified

2026-12-10. Backend fast suite: 1273 passed. `ruff check` clean; `tsc` and `lint` clean.

- Stubbed LLM stores category, labels, source `ai`: `test_model_proposal_is_stored_as_ai`, `test_guess_becomes_ai_proposal`. Pass.
- Unknown label dropped: `test_labels_outside_the_list_are_dropped`. Pass.
- No IBAN, no raw in the request: `test_prompt_holds_no_iban_or_raw`. Pass.
- At most 5 examples: `test_at_most_five_similar_examples`. Pass.
- LLM raises → sync fine, uncategorized + `needs_review`: `test_model_error_leaves_row_for_review`, `test_classify_new_survives_model_error`. Pass.
- Backfill twice: `test_backfill_query_skips_owner_and_sorted_rows` (only `category_source IS NULL`, never owner rows, paged by id), `test_backfill_pages_until_empty`. Pass.
- `/privacy` (browser): the local app at `/privacy` names OpenAI categorization and the fields sent (counterparty, payment text, amount, currency, date, bank and account name; never the IBAN). Last updated 10 December 2026. Pass.
- Owner skims a month after backfill (manual): open. Needs the migration and backfill on prod, where the real data lives.
- Enable Banking restricted-mode terms (manual): open, waiting on the owner.

The prompt names the bank as well as the account name, because the soft rule "ING is mostly work" needs it.

PR: https://github.com/borbalita/folio/pull/140
