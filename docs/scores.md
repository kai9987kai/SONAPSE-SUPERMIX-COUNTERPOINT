# All methods and seeds

Percentages are means across the five seeds, using canonical tokens. Each of familiar, interleaved and reset contains 288 pairs. OOD combines the latter two. A success requires both answers. Unknown uses 288 separate single questions. GRU agreement compares individual terminal predictions on the 1,152 answerable OOD histories per seed. Agreement can include shared errors.

| Program | Bytes | OOD | GRU agreement | Familiar | Interleaved | Reset | Unknown |
|---|---:|---:|---:|---:|---:|---:|---:|
| all_edges | 242 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 100.00% |
| gru | 4102 | 40.62% | 100.00% | 84.24% | 46.60% | 34.65% | 75.90% |
| int8 | 1054 | 40.38% | 98.99% | 83.96% | 46.46% | 34.31% | 75.76% |
| ngram | 1341 | 0.00% | 22.40% | 0.00% | 0.00% | 0.00% | 66.67% |
| plain | 242 | 32.74% | 33.12% | 39.24% | 35.76% | 29.72% | 100.00% |
| plain_4 | 112 | 9.24% | 28.63% | 17.01% | 5.56% | 12.92% | 68.96% |
| plain_6 | 164 | 21.56% | 34.46% | 29.93% | 23.06% | 20.07% | 68.47% |
| predictive | 242 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 100.00% |
| predictive_4 | 112 | 50.35% | 68.87% | 63.89% | 50.69% | 50.00% | 20.49% |
| predictive_6 | 164 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 48.26% |
| reactive | 10 | 0.00% | 41.41% | 0.00% | 0.00% | 0.00% | 66.67% |
| reference | 242 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 100.00% |
| rule | — | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 100.00% |
| shuffled | 1341 | 0.00% | 9.88% | 0.00% | 0.00% | 0.00% | 100.00% |
| synthesis | 242 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 100.00% |
| targeted | 242 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 100.00% |
| targeted_4 | 112 | 50.35% | 68.87% | 63.89% | 50.69% | 50.00% | 20.49% |
| targeted_6 | 164 | 100.00% | 55.40% | 100.00% | 100.00% | 100.00% | 48.26% |
| teacher_all_edges | 242 | 58.54% | 66.77% | 84.65% | 58.82% | 58.26% | 100.00% |
| teacher_plain | 242 | 20.31% | 41.11% | 31.53% | 21.39% | 19.24% | 100.00% |
| teacher_predictive | 242 | 60.97% | 67.74% | 86.18% | 61.25% | 60.69% | 100.00% |
| teacher_targeted | 242 | 58.54% | 66.77% | 84.65% | 58.82% | 58.26% | 100.00% |
| teacher_uniform | 242 | 22.64% | 47.88% | 33.06% | 23.82% | 21.46% | 100.00% |
| uniform | 242 | 33.47% | 41.08% | 42.29% | 37.43% | 29.51% | 100.00% |
| uniform_4 | 112 | 25.14% | 41.02% | 32.22% | 21.11% | 29.17% | 44.17% |
| uniform_6 | 164 | 30.52% | 40.31% | 39.17% | 28.26% | 32.78% | 64.86% |
| window4 | — | 0.00% | 9.88% | 0.00% | 0.00% | 0.00% | 100.00% |

## Correct OOD pairs out of 576

| Program | 11 | 29 | 47 | 71 | 101 |
|---|---:|---:|---:|---:|---:|
| all_edges | 576 | 576 | 576 | 576 | 576 |
| gru | 221 | 141 | 201 | 332 | 275 |
| int8 | 223 | 141 | 196 | 331 | 272 |
| ngram | 0 | 0 | 0 | 0 | 0 |
| plain | 153 | 258 | 188 | 191 | 153 |
| plain_4 | 0 | 0 | 199 | 67 | 0 |
| plain_6 | 66 | 114 | 250 | 104 | 87 |
| predictive | 576 | 576 | 576 | 576 | 576 |
| predictive_4 | 290 | 290 | 290 | 290 | 290 |
| predictive_6 | 576 | 576 | 576 | 576 | 576 |
| reactive | 0 | 0 | 0 | 0 | 0 |
| reference | 576 | 576 | 576 | 576 | 576 |
| rule | 576 | 576 | 576 | 576 | 576 |
| shuffled | 0 | 0 | 0 | 0 | 0 |
| synthesis | 576 | 576 | 576 | 576 | 576 |
| targeted | 576 | 576 | 576 | 576 | 576 |
| targeted_4 | 290 | 290 | 290 | 290 | 290 |
| targeted_6 | 576 | 576 | 576 | 576 | 576 |
| teacher_all_edges | 240 | 290 | 290 | 576 | 290 |
| teacher_plain | 87 | 114 | 114 | 191 | 79 |
| teacher_predictive | 310 | 290 | 290 | 576 | 290 |
| teacher_targeted | 240 | 290 | 290 | 576 | 290 |
| teacher_uniform | 87 | 114 | 149 | 223 | 79 |
| uniform | 153 | 188 | 223 | 223 | 177 |
| uniform_4 | 151 | 210 | 230 | 0 | 133 |
| uniform_6 | 74 | 191 | 195 | 122 | 297 |
| window4 | 0 | 0 | 0 | 0 | 0 |

The teacher_ prefix denotes a table fitted from frozen GRU answers. Unprefixed replay tables use oracle labels. The suffixes _4 and _6 denote merged row counts. Dashes indicate code-only controls. Sizes are serialized bytes only. See [all denominators](cells.csv) for every view, decoder alias, seed, full trace and abstention count.
