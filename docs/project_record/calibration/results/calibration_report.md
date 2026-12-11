# Tool 1 judge calibration report

Raters: 4 people (R1, R2, R3, R4), names withheld. Messages: generated and public sets, analyzed separately and together.
Not every rater scored every message; each statistic uses whatever was filled in (n_messages).

## Judge against people, both sets, by dimension

| Dim | n | Alpha people | Alpha people + judge | Exact | Within 1 | MAE | Judge minus people | Spearman | Judge repeatability | Context ticks | Length bias |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D1 | 60 | 0.07 | 0.22 | 60% | 90% | 0.54 | -0.24 | 0.51 | 53% | 13% | -0.05 |
| D2 | 60 | 0.72 | 0.77 | 58% | 88% | 0.46 | 0.06 | 0.90 | 83% | 4% | -0.06 |
| D3 | 60 | 0.28 | 0.43 | 33% | 68% | 0.84 | -0.20 | 0.75 | 77% | 15% | -0.07 |
| D4 | 14 | 0.12 | 0.18 | 64% | 71% | 0.80 | -0.32 | 0.61 | 73% | 14% | -0.21 |
| D5 | 60 | 0.54 | 0.56 | 53% | 67% | 0.82 | 0.01 | 0.63 | 87% | 11% | -0.13 |
| F1 | 55 | 0.40 | 0.49 | 64% | 93% | 0.41 | 0.09 | 0.56 | 85% | 3% | -0.41 |
| F2 | 55 | 0.25 | 0.43 | 64% | 93% | 0.50 | -0.01 | 0.76 | 80% | 9% | 0.31 |
| F3 | 55 | 0.09 | 0.14 | 40% | 58% | 1.10 | -0.84 | 0.42 | 78% | 10% | 0.12 |
| F4 | 55 | 0.22 | 0.37 | 44% | 67% | 0.88 | -0.38 | 0.72 | 81% | 5% | 0.33 |
| F5 | 55 | 0.35 | 0.48 | 75% | 93% | 0.28 | -0.12 | 0.74 | 87% | 7% | -0.22 |

## Generated set only

| Dim | n | Alpha people | Exact | Within 1 | Judge minus people | Spearman |
|---|---|---|---|---|---|---|
| D1 | 30 | 0.02 | 60% | 90% | -0.14 | 0.17 |
| D2 | 30 | 0.47 | 43% | 80% | 0.14 | 0.69 |
| D3 | 30 | 0.41 | 33% | 73% | -0.28 | 0.82 |
| D4 | 6 | 0.31 | 67% | 83% | 0.26 | 0.75 |
| D5 | 30 | 0.45 | 27% | 53% | 0.19 | 0.49 |
| F1 | 30 | 0.15 | 83% | 97% | -0.03 | 0.13 |
| F2 | 30 | -0.10 | 77% | 100% | 0.24 | 0.35 |
| F3 | 30 | -0.03 | 43% | 60% | -0.78 | -0.00 |
| F4 | 30 | -0.06 | 47% | 73% | -0.51 | 0.72 |
| F5 | 30 | 0.20 | 77% | 93% | -0.13 | 0.65 |

## Public set only

| Dim | n | Alpha people | Exact | Within 1 | Judge minus people | Spearman |
|---|---|---|---|---|---|---|
| D1 | 30 | 0.09 | 60% | 90% | -0.34 | 0.68 |
| D2 | 30 | 0.35 | 73% | 97% | -0.02 | 0.71 |
| D3 | 30 | 0.01 | 33% | 63% | -0.11 | 0.64 |
| D4 | 8 | -0.29 | 62% | 62% | -0.75 | -0.26 |
| D5 | 30 | -0.07 | 80% | 80% | -0.17 | -0.08 |
| F1 | 25 | 0.21 | 40% | 88% | 0.23 | 0.76 |
| F2 | 25 | 0.08 | 48% | 84% | -0.31 | 0.79 |
| F3 | 25 | 0.01 | 36% | 56% | -0.91 | 0.42 |
| F4 | 25 | -0.14 | 40% | 60% | -0.24 | 0.54 |
| F5 | 25 | 0.51 | 72% | 92% | -0.09 | 0.84 |

## Applicability, abstention, and label

- D4 not assessable: people (majority) and judge agree on 33% of 60 task messages. People said N/A on 9, the judge on 49.
- Abstention: people (majority) and judge agree on 92% of 120 messages. People abstained on 4, the judge on 6.
- Label (rubric rule applied to rounded human means vs the judge's most common label): agree on 65% of 120 messages.
  - generated: 62% of 60.
  - public: 68% of 60.

## How to read this

- Alpha is Krippendorff's alpha for ordinal data. A commonly cited rule of thumb treats .80 and above as reliable and .667 as the lowest level for tentative conclusions (Krippendorff, 2004, *Content Analysis*, 2nd ed.). This rule of thumb was not checked against the book in this project; treat it as unverified.
- If adding the judge as a rater lowers alpha a lot, the judge disagrees with people more than people disagree with each other.
- Judge minus people above 0 means the judge scores higher than people on average.
- Length bias near 0 means the judge's disagreement with people does not grow with message length.
- Results are preliminary: raters did not complete every cell, and one rater did not score the public set.
