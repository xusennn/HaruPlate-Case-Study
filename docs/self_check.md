# Self-check

## How I labelled the 26 venues first

Before running the module, I labelled all 26 venues by hand with the same rules, in `data/venues_manual.csv`. Each venue gets one decision: `fit`, `not_fit`, or `needs_human`. An offer is filled only for `fit`: `both`, `workshop only`, or `snacks only`.

The checks run in this order:

1. If any of `name`, `type_raw`, `area`, or `contact` is missing, the venue is `not_fit`.
2. A duplicate copy with the same name and the same area is `not_fit`.
3. A permanently closed venue is `not_fit`.
4. Exam-only tuition and baby services are `not_fit`.
5. Temporary closure, franchise, mall control, an exclusive supplier, an unmatched area, a borderline type, or a venue that already runs food classes goes to `needs_human`.
6. A venue is `fit` only if it is a core target, the area can be matched, and at least one offer can be made.

`cafe_model = unknown` does not automatically become `needs_human`. It only blocks snacks, not the workshop. Contact channel also does not change the decision. Instagram-only is only a channel-risk flag.

## Comparison with the module

After the module ran, I compared the manual labels with the program output in `output/label_comparison.csv`. This time the decision and offer matched for all 26 venues. The disagreement count is 0.

The rules in the code were changed in these places:

- Duplicate checking now requires the normalised name and the area to both match. The fuller row is kept. If both rows are equally complete, the smaller `venue_id` is kept. The current data is small enough that this is fine, but later we may need to merge complementary fields from two copies. That still needs a later improvement.
- `cafe_model = unknown` was first set to go straight to a person. It no longer always goes to a person. A core indoor playground such as V13 can be `fit`, but only with a workshop offer.
- A borderline type does not become `fit` just because it might be able to host a workshop. It stays `needs_human`.
- Only `fit` venues are ranked and drafted. `needs_human` venues are listed separately and are not auto-drafted.

The zero disagreements are the result of freezing the rules first, then aligning the manual labels and the code. I did not change the labels after looking at the program output.

## Five regression venues

Before switching models, I would first run:

```bash
python -m unittest tests.test_regression
```

These tests do not call a live model. They read the cache or the rules, so an upgrade cannot quietly change a decision. The five venues I picked are:

| Venue | Trap to hold | Expected result |
| --- | --- | --- |
| V05 | Duplicate copy | `not_fit`, with `duplicate` |
| V03 | Exclusive F&B | `needs_human`, no offer |
| V15 | Franchise outlet | `needs_human`, with `franchise` |
| V21 | Permanently closed | `not_fit`, with `closed` |
| V13 | Cafe unknown, workshop still possible | `fit`, offer `workshop only`, with `cafe_unknown` |

If any of these five venues changes decision or offer, I stop and check the rules or the extraction. I do not switch the model live.
