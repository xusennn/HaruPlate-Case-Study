# HaruPlate venue partnership module

This is a thin screening module for the Klang Valley venue list. It reads the venue and area tables, decides `fit` / `not_fit` / `needs_human`, ranks fit venues, and drafts first messages for the top 8. It never sends anything.

## Run

From the project root:

```bash
python -m venue_agent
```

Put the key in the project-root `.env` file:

```bash
OPENAI_API_KEY=your_key_here
OPENAI_MODEL=gpt-5.4-mini
```

If `OPENAI_API_KEY` is set in `.env` or the environment, the module calls OpenAI. The default model is `gpt-5.4-mini`. Otherwise it uses `data/llm_cache.json`. After a successful live run, extracted facts are written back to that cache. Cache hits require the current `source_note` hash to match. Do not submit the real `.env` file.

`run_summary.json` reports the requested mode and the actual mode. If OpenAI fails and the cache is used, `llm_mode` is `openai_failed_used_cache`, not `openai`.

Force one path:

```bash
python -m venue_agent --llm cache
python -m venue_agent --llm openai
```

Run the regression tests:

```bash
python -m unittest tests.test_regression
```

## Outputs

The latest run products are included in `output/`. Reviewers can read them directly, or rebuild them with `python -m venue_agent --llm cache`.

- `output/venues_scored.csv`: decision, reason, confidence, cleaned fields, flags, offer, rank
- `output/areas_ranked.csv`: neighbourhood scores and the weight-sensitivity ranks
- `output/needs_human.csv`: venues that should not be auto-contacted
- `output/drafts/`: top 8 draft emails
- `output/label_comparison.csv`: manual labels versus module output
- `output/run_summary.json`: counts and top 8 ids
- `data/llm_cache.json`: written after a successful live OpenAI run. Required for a no-key rerun.

## Design choices

- Rules make the decision. The model only reads `source_note` into structured facts.
- Invalid model output is validated and retried. HTTP 429 waits and retries, then a later pass retries the failed venues. Keyword rules and `llm_fallback` are used only after those retries still fail.
- `cafe_model = unknown` blocks snacks. It does not automatically block a workshop.
- Borderline types such as gyms, playgroups, and tuition/enrichment mixes go to `needs_human`.
- Duplicate copies, closed venues, franchise or mall control, exclusive suppliers, and unmatched areas are flagged.

The frozen rules are in `docs/decision_rules.md`.

## Written deliverables

- `docs/self_check.md`: manual labels, comparison with the module, and the five regression venues
- `docs/cluster_notes.md`: high-value family cluster definition, score, ranking, and weight check
- `docs/design_answers.md`: replies, logging, robustness, and contact care
- `docs/assumptions_memo.md`: brief gaps, ranked by damage
- `docs/ai_use_log.md`: what was delegated to AI, what was checked, and one weak model output
- `docs/decision_rules.md`: the frozen decision, offer, cluster, and ranking rules

## What this module cannot do

- It does not send email, WhatsApp, or Instagram messages.
- It does not invent missing cafe operators, areas, or commercial terms.
- It does not decide franchise or mall partnerships.
- It does not treat the invented neighbourhood numbers as real statistics.

## Least certain findings

- Whether an exclusive F&B contract should also block a workshop conversation.
- Whether V13 should stay `fit` while the cafe operator is unknown.
- Whether borderline venues that can host a workshop should ever be auto-contacted.
