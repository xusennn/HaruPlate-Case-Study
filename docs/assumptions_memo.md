# Assumptions memo

Ranked by how much damage they could cause, highest first.

1. **Does an exclusive F&B contract also block a workshop?**  
   I assumed the exclusive contract blocks snacks first, and the whole venue goes to a founder with no automatic offer. If a workshop can still be discussed, we would currently skip a venue that could still partner. I would ask: does the exclusive deal only restrict counter food, or does it also block events?

2. **If the cafe is unknown, can a core venue still be approached for a workshop first?**  
   I assumed yes. That is why V13 is `fit` with a workshop-only offer. If the company wants the cafe confirmed before any contact, this venue should not enter the draft list automatically. I would ask: when the cafe is unknown, are founders still willing to discuss a workshop first?

3. **Should borderline types be contacted automatically?**  
   I assumed gyms, playgroups, mixed tuition/enrichment venues, birthday-party venues, nature schools, and outdoor playgrounds go to `needs_human` first. If some of these are actually target customers, we would miss them now. I would ask: which borderline types can go straight to `fit`?

4. **What counts as a high-value family cluster?**  
   I assumed it means higher income, higher young-family density, more existing family venues, and a lower score when the data is older or coarser. If the company cares more about visit cost or existing partnerships, this ranking would be off. I would ask: for the first visits, does family density or income matter more?

5. **Areas outside the table.**  
   I assumed a venue whose area is not in `areas.csv` gets no invented score and goes to a person. That is why V23 did not enter the automatic draft list. I would ask: should Sri Petaling be added to the neighbourhood table?

6. **The V20 junk row.**  
   I assumed the test row in the appendix should stay, and that it is `not_fit` because minimum fields are missing. I would ask: should a live list drop test rows before they are read in?
