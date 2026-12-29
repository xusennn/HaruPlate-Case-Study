# Design answers

## Replies

After a venue replies, the agent only handles low-risk work that can be checked: record the reply, classify the intent, draft the next follow-up, and remind the founder. The following must go to a founder. The agent must not do them alone:

- Agree a price, discount, exclusive deal, revenue share, or contract term
- Agree a visit date, sample quantity, or workshop slot
- Handle a complaint, refusal, legal issue, or food-safety issue
- Contact a franchisor head office, mall management, or a venue that already has an exclusive supplier
- Actually send any email, WhatsApp, phone, or Instagram message

The founders own the relationship. The agent only prepares material. It does not make commitments for a person.

## Data

Each contact should record at least these fields, so pipeline and analytics can run later:

- `venue_id`, `area`, `decision`, `offer_angle`
- `channel`, `contact_value`, `draft_id`
- `status`: drafted / approved / sent / replied / closed
- `founder_owner`
- `created_at`, `approved_at`, `sent_at`, `replied_at`
- `model_name`, `prompt_version`, `llm_status`
- `facts_used`, `grounding_ok`
- `notes`

The same event is only appended, never overwritten. Status can only move forward in a fixed order. A founder approval record is required before anything is sent. Analytics and accountability then use the same fields.

## Robustness

There are two things to prevent: the model misreads a note, or a new model quietly changes a venue decision, and that error then ends up in a message to the venue.

What a small team can do this month is keep the model's authority small. The model only reads the note. The decision still follows the written rules. If the model does not return a usable result, retry. If that still fails, use the last saved result or a simple keyword rule, and mark that this venue did not use the model. The draft to the venue is checked again. It may only contain facts already on that venue's record and the company's published offer. If a number or promise appears that is not in the record, that draft stops and does not go further.

Before switching models, automatically rerun the five regression venues. If any one of them changes decision or offer, check it first and do not switch yet. All outward text is written to a file first, and a person decides whether to send it.

A full audit system, an approval screen, live monitoring, and automatic rollback can wait. For a small team right now, it is enough that the model cannot change a decision by itself, and a draft cannot be sent by itself.

## Care when contacting venues

Look first at the channel the venue left. If there is an email, draft an email. If there is no email, the top of the draft notes that we suggest using the WhatsApp, phone, or Instagram contact they left. Draft one message at a time. Do not send a burst, do not blast a list, and do not keep contacting a venue after a clear refusal.

Risks include putting invented visitor or income figures into a message, asking an on-site manager at a mall or franchise venue to decide, pitching snacks while an exclusive contract is still in place, and sending repeated Instagram messages. These should stop at the draft and go to a founder.
