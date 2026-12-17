# 002/02 — implementation plan

## Files

- `app/config.py`: `expense_classifier_model = "gpt-6-luna"`.
- `app/finance/classifier.py`: layer 4.
  - `Debit` gains `remittance`, `currency` and `account` (bank and account name).
  - `Context` gains `labels` (the user's label names) and `corrections` (owner rows, newest first). Merchant memory is built from the same corrections.
  - `similar_examples`: owner corrections whose merchant key shares a word with the debit's, best overlap first, one per shop, at most 5.
  - `llm_prompt`: the user message. It holds counterparty, remittance, amount, currency, date and account, the allowed labels, and the examples. No IBAN, no raw.
  - `ExpenseGuess`: the structured output. It has a category from the fixed list, labels, and confidence `high` or `low`.
  - `from_guess`: drops labels not in the list, and sets `needs_review` when confidence is low.
  - `ask_model`: a PydanticAI agent named `expense_classifier`. Content-free Langfuse tracing comes from `Agent.instrument_all`.
  - `propose_with_model(debits, ctx, ask)`: a model or API error becomes `UNCATEGORIZED`.
- `app/database/expenses.py`: `_reclassify` sends the debits layers 1–3 left unmatched to `propose_with_model`. Also `backfill_query`, `classify_batch` and `backfill`, which page through the debits keyed by id.
- `app/finance/classify_backfill.py`: the CLI over the finance owner's debits.
- `PrivacyPage.tsx`: OpenAI receives the counterparty, text, amount, date and account to propose a category.

## Bank in the prompt

The task lists the account name. The prompt also prefixes the bank (`ING`, `N26`), because the soft rule "ING is mostly work" needs it. The bank name is not personal data.

## Criteria → tests

| Criterion | Test |
|---|---|
| stubbed LLM stores category, labels, source `ai` | `test_model_proposal_is_stored_as_ai` (database) and `test_guess_becomes_ai_proposal` |
| unknown label dropped | `test_labels_outside_the_list_are_dropped` |
| no IBAN or raw sent | `test_prompt_holds_no_iban_or_raw` |
| at most 5 examples | `test_at_most_five_similar_examples` |
| LLM raises → sync fine, uncategorized + review | `test_model_error_leaves_row_for_review`, `test_classify_new_survives_model_error` |
| backfill twice | `test_backfill_query_skips_owner_and_sorted_rows`, `test_backfill_pages_until_empty` |
