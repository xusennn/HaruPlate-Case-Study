# High-value family clusters

The brief does not define a high-value family cluster. I read it against the job in front of us: first find the neighbourhoods that are more worth a founder visit, then pick venues inside those neighbourhoods. A neighbourhood should rank higher if three things are true at the same time: household income is relatively high, there are more young families (their children are younger, which matches the target age, and I think young families are more willing to spend on children's education, entertainment, and snacks), and there are already quite a few venues that families go to (more venues mean nearby families are willing to spend in this area).

## How the score is calculated

`areas.csv` gives three numbers: household monthly income band, young-family density, and the number of listed family venues. Income is a band, not an exact amount, so I first turn the bands into comparable scores: `25,000+` is 5, `20,000+` is 4, down to `6,000-10,000` as 1. `8,000-12,000` sits between two bands, so I scored it 1.5.

The three numbers are not on the same scale. The highest income score is 5, the highest density is 9, and the highest venue count is 15. If I added them directly, venue count would outweigh the other two. So I first turn each item into "what share of the highest value in this table it is". For example, the highest young-family density is 9. Desa ParkCity is also 9, so that item is 1. TTDI is 7, so it is 7/9. Income and venue count are handled the same way. After that, all three items sit between 0 and 1 and can be compared together.

The weights are 40% income, 35% young-family density, and 25% existing family venues. Income comes first because snacks and parent-child activities are easier to place in a neighbourhood with steadier spending power. Density comes second because we are looking for families who will take children out again and again. Venue count comes third because nearby similar places show that the area already has family spending, but those places may also compete with us, so this weight is the lowest.

If a note shows that the neighbourhood data is not reliable enough, I lower the total score a little, rather than treating it as equal to complete data:

- Mont Kiara says the income band is an estimate. Bangsar says it includes old and new streets with mixed incomes. Cheras says the income range is wide. These three neighbourhoods have their total score reduced to 90%.
- Subang Jaya (SS15) says it is student-heavy and family density is unstable. Its total score is reduced to 85%.
- The USJ survey is from 2023. Its total score is reduced to 80%.

Neighbourhoods without this kind of note are not discounted.

## Current ranking

With the method above, the top five are:

1. Desa ParkCity
2. Bandar Utama
3. Mont Kiara
4. TTDI
5. Puchong

Desa ParkCity ranks first because the income band is high, young-family density is also in the highest band in the table, and the note says it is a newer township with many young families. Bandar Utama does not have the highest income, but density is high and there are many venues. Mont Kiara has decent income and venue counts, but the income figure is an estimate, so it was discounted and still stays in the top three.

Damansara Heights has the highest income, but young-family density is only 4 and listed venues are only 4. The note also says there are fewer families and many offices, so it does not enter the top five. Cheras has the lowest income band and ranks last.

The full scores are in `output/areas_ranked.csv`.

## How much the ranking changes with another set of weights

The brief asks whether the ranking moves if the weights change. I also calculated a version with income at 25%, young-family density at 50%, and venue count still at 25%. That version cares more about whether many young families actually live there.

The top five are still the same five neighbourhoods, and the top three stay in the same order. The change is in fourth and fifth place: Puchong moves up to fourth, and TTDI drops to fifth. Puchong's density is 9 and TTDI's is 7, so once density matters more, Puchong passes TTDI.

This means the top three neighbourhoods are fairly stable. Fourth and fifth depend on whether the company cares more about income or more about family density.

## Areas that do not match the table

V23 is in Sri Petaling, which is not in `areas.csv`. I did not invent a score for it, because an invented number would have no basis. This venue is marked as an unmatched area and left for a person to decide.

V16's Petaling Jaya (Section 17) is also missing from the table, but it is a franchisor head office, not a single venue we can partner with directly, so it still goes to a person.

## What is still missing if we actually use this ranking

This table is only enough for a rough sort. If we really need to decide which neighbourhoods to visit first, I would still want:

- Newer and more specific household income figures, and roughly how many children aged 0 to 10 live in each area, rather than very wide income bands
- A list of family venues that are still open in each area, rather than a count of all venues
- Data for places such as Sri Petaling that are not in the table
