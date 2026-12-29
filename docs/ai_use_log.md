# AI use log

## What I delegated, and what I decided myself

I set the business rules: minimum fields, duplicates, closure, target types, the boundary of `needs_human`, offer conditions, neighbourhood score weights, and the top 8 ranking method. These choices decide who gets contacted, so they cannot be left to a model in the moment.

I used AI to turn the appendix tables into CSV, write Python against the frozen rules, add tests and the README, investigate run errors, and draft the Chinese versions of these notes. Inside the program, the model only extracts `source_note` into fixed fields. It does not make the final decision.

## Main approach

The extraction prompt asks the model to return fixed JSON from the note only: closed status, decision maker, exclusive flag, cafe operator, note language, and short quotes from the source. Code then checks that the fields are valid. If a table field conflicts with the model result, the more conservative side is kept. For example, if the table already says the cafe is unknown, the model cannot change it to an in-house cafe.

Drafts are not left to free model writing. A template fills in facts already on that row and the Appendix C offer, then checks for extra numbers or promises.

## What I checked and changed

I first reviewed the 26 venue labels myself, then compared them with the module output. Later I tightened the duplicate rule, the unknown-cafe rule, borderline types, and the handling of V20, and ran the comparison again. I read every draft: a workshop-only draft must not mention snack prices, and a venue without email must not have a Subject line. The tests cover duplicates, exclusive supply, franchise, closure, and unknown cafe.

## One place where AI output was weak

When I first used a free model, some venues failed because of rate limits, and the program fell back to keyword rules too quickly. Retries were added later, but the free model was still unstable and not suitable as the main path for this submission. I switched to OpenAI `gpt-5.4-mini` and kept the cache, so the same extraction can be reviewed without a key. When I later checked the cache, I also found that some evidence quotes copied `Cafe model field` from the prompt, not from the note itself. That field does not affect the decision, but it shows the model can copy table fields from the prompt as well. Final judgement therefore still follows the code rules.
