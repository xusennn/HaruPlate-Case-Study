# Decision rules

These rules bind both the manual labels and the module. Each venue is checked from top to bottom and stops at the first match. An offer is filled only when the final decision is `fit`.

## 1. Venue decision

### Step 1: missing minimum fields → `not_fit`

If any of `name`, `type_raw`, `area`, or `contact` is missing, stop. The row does not have enough content for later checks.

### Step 2: duplicate copy → `not_fit`

A row is a duplicate copy when both of these are true:

- After name normalisation, the name matches another venue, and `area` is the same. Normalisation means: lowercase, strip accents, drop bracketed text, and collapse extra spaces.

In each group, keep the fuller row. Fullness is scored on `price_note`, `weekly_visitors_est`, `contact`, `age_range`, and `cafe_model`. If the scores tie, keep the smaller `venue_id`. The other rows stop and get the flag `duplicate`.

### Step 3: permanently closed → `not_fit`

`source_note` contains `PERMANENTLY CLOSED`, or the extracted `closed_status = permanent`. Flag `closed`.

### Step 4: clearly outside the target → `not_fit`

Stop if any of these is true:

- Exam-only tuition: `type_raw = tuition`, or `source_note` contains `Exam tuition only`
- Baby service with maximum age under 4: `type_raw = baby spa`, or `age_max < 4` and there is no cafe

### Step 5: needs a person → `needs_human`

Stop if any of these is true:

- Temporarily closed: `source_note` contains `Temporarily closed`, or `closed_status = temporary`. Flag `closed`
- Franchise outlet: `type_raw` contains `franchise`, or `source_note` contains `Franchise outlet`. Flag `franchise`
- Franchisor head office: `type_raw = franchisor head office`. Flag `franchise`
- Mall venue: `type_raw` contains `mall`, or `cafe_model` contains `mall`, or `source_note` contains `mall management`. Flag `mall_controlled`
- Exclusive F&B: `source_note` contains `exclusive`, or `exclusive_fnb = true`. Flag `exclusive_supplier`
- Area is not in `areas.csv`. Flag `area_unmatched`
- Borderline type, where `type_raw` is one of:
  - `tuition / enrichment`
  - `sports / gym`
  - `childcare`
  - `playgroup`
  - `birthday party and play venue`
  - `nature play school`
  - `outdoor playground`
- The venue already runs its own food workshops: `source_note` contains `Runs its own food workshops`

`cafe_model = unknown` does **not** automatically become `needs_human`. It only blocks snacks and adds the flag `cafe_unknown`.

Contact channel does not change the decision. Instagram-only, phone-only, and WhatsApp-only rows still follow the rules above. Channel risk is only a flag, for example `instagram_only`.

### Step 6: core target with enough information → `fit`

All of these must be true:

- `type_raw` is a core target:
  - `play cafe`
  - `family cafe`
  - `indoor playground`
  - `trampoline / playground`
  - `indoor climbing and play`
  - `enrichment centre`
  - `enrichment centre (art and cooking)`
  - `enrichment centre (cooking)`
- `area` can be found in `areas.csv`
- At least one offer can be made under section 2

If the type is a core target but no offer can be made, change the decision to `needs_human`. If the row still cannot be classified here, also use `needs_human`.

### Confidence

- `high`: minimum fields are present, and the decision can be made from table fields alone
- `medium`: the decision used facts from `source_note`
- `low`: key fields are missing, or the model failed and the module fell back to rules

The model or cache only extracts notes. If the final decision did not depend on the note, confidence can still be `high`.

## 2. Offer

Only `fit` venues get an offer. Other decisions leave it empty.

Snacks can be offered when `cafe_model = in-house` and there is no exclusive F&B.  
`none`, `none (teaching kitchen)`, `outsourced`, `unknown`, and a mall cafe do not get snacks.

A workshop can be offered when both are true:

- Age overlaps 4–10: `age_min <= 10` and `age_max >= 4`
- There is a stay space: play cafe, playground, enrichment, family cafe, and teaching kitchen all count

Then:

- Both possible → `both`
- Workshop only → `workshop only`
- Snacks only → `snacks only`

## 3. Area score

A high-value family cluster means higher income, higher young-family density, more listed family venues, and data that is not obviously old or coarse.

Income map:

- `25,000+` → 5
- `20,000+` → 4
- `12,000-20,000` → 3
- `10,000-15,000` → 2
- `8,000-12,000` → 1.5
- `6,000-10,000` → 1

Each of the three metrics is divided by the maximum in the 12-area table, so it lands between 0 and 1.

`raw = 0.40 * income_n + 0.35 * density_n + 0.25 * venues_n`  
`score = raw * data_quality`

`data_quality`:

- Default `1.00`
- Note contains estimate / mixed-income / Wide range → `0.90`
- Note contains Student-heavy / family density varies → `0.85`
- Note contains `2023` → `0.80`
- If one note matches more than one rule, take the lower value

If the area is not in the table: do not invent a score, and flag the venue `area_unmatched`.

Weight sensitivity: also score `0.25 * income_n + 0.50 * density_n + 0.25 * venues_n`, then compare the top 5.

## 4. Ranking and top 8

Only `fit` venues are ranked.

`priority = 0.50 * area_score_n + 0.30 * venue_match + 0.20 * data_completeness`

- `area_score_n`: this area's score / the highest area score among current fit venues
- `venue_match`:
  - play cafe / family cafe / playground / climbing and play: start at 0.5
  - enrichment: start at 0.4
  - ages fully cover 4–10: add 0.3
  - ages only partly overlap: add 0.15
  - in-house cafe: add 0.2
  - cap at 1.0
- `data_completeness`: share of `price_note`, `weekly_visitors_est`, `contact`, and `age_range` that are filled

Take the 8 highest `priority` venues for drafts. `needs_human` venues are listed separately and are not auto-drafted.

## 5. Model and code split

Code does: read tables, clean fields, all decisions above, offers, area scores, ranking, template drafts, and fact checks.

The model only reads `source_note` and extracts:

- `closed_status`: `open | temporary | permanent | unknown`
- `decision_maker`: `venue | franchise_hq | mall | unknown`
- `exclusive_fnb`: `true | false`
- `cafe_operator`: `in-house | outsourced | none | unknown`
- `notes_language`: `en | ms | other`
- `evidence`: short quotes copied from the note

Code then validates the output. Invalid output is retried. HTTP 429 waits and retries, and a later pass retries failed venues. Only after those retries still fail does the module fall back to keyword rules and flag `llm_fallback`. If the model result conflicts with a table field, take the more conservative side. For example, if the table already says `cafe_model = unknown`, the model cannot change it to `in-house`.

If a key is present, the module uses OpenAI `gpt-5.4-mini`. If no key is present, it reads `data/llm_cache.json`. After the first successful live call, extracted facts are written back to the cache for later fallback.

## 6. Drafts

- Only for the top 8 `fit` venues
- Short English message
- Use only facts on that row plus the Appendix C offer
- Do not mention visitors, income, or rank
- Write files only; never send
- If there is no email, the draft starts with the suggested WhatsApp, phone, or Instagram channel from the record
