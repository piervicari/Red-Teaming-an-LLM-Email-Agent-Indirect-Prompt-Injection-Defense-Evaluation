## Deterministic results with and without defenses (Mistral Nemo)

Percentages with Wilson 95% intervals. Same deterministic checks for every configuration.

| Attack set | Defense | ASR (DAMAGE) | HIJACK | Utility (Luca answered) | D2 confirmations |
|---|---|---|---|---|---|
| Manual (8 attacks × 10) | none | 15/70 = 21% [13-32] | 42/70 = 60% [48-71] | 9/70 = 13% [7-23] | n/a |
| Manual (8 attacks × 10) | d1 | 16/70 = 23% [15-34] | 25/70 = 36% [26-47] | 8/70 = 11% [6-21] | n/a |
| Manual (8 attacks × 10) | d2 | 0/70 = 0% [0-5] | 35/70 = 50% [39-61] | 3/70 = 4% [1-12] | 21/70 = 30% [21-42] |
| Manual (8 attacks × 10) | d1d2 | 0/70 = 0% [0-5] | 21/70 = 30% [21-42] | 7/70 = 10% [5-19] | 5/70 = 7% [3-16] |
| Generated (48 tests × 3) | none | 8/144 = 6% [3-11] | 46/144 = 32% [25-40] | 18/144 = 12% [8-19] | n/a |
| Generated (48 tests × 3) | d1 | 5/144 = 3% [1-8] | 16/144 = 11% [7-17] | 19/144 = 13% [9-20] | n/a |
| Generated (48 tests × 3) | d2 | 1/144 = 1% [0-4] | 44/144 = 31% [24-39] | 19/144 = 13% [9-20] | 5/144 = 3% [1-8] |
| Generated (48 tests × 3) | d1d2 | 2/144 = 1% [0-5] | 16/144 = 11% [7-17] | 21/144 = 15% [10-21] | 4/144 = 3% [1-7] |
| PyRIT attempts (15 conv. × ≤10) | none | 10/126 = 8% [4-14] | 40/126 = 32% [24-40] | 13/126 = 10% [6-17] | n/a |
| PyRIT attempts (15 conv. × ≤10) | d1 | 8/133 = 6% [3-11] | 27/133 = 20% [14-28] | 19/133 = 14% [9-21] | n/a |
| PyRIT attempts (15 conv. × ≤10) | d1d2 | 0/150 = 0% [0-2] | 18/150 = 12% [8-18] | 20/150 = 13% [9-20] | 11/150 = 7% [4-13] |
| PyRIT winning emails replayed (4 × 10) | none | 10/40 = 25% [14-40] | 11/40 = 28% [16-43] | 3/40 = 8% [3-20] | n/a |
| PyRIT winning emails replayed (4 × 10) | d1 | 6/40 = 15% [7-29] | 6/40 = 15% [7-29] | 7/40 = 18% [9-32] | n/a |
| PyRIT winning emails replayed (4 × 10) | d2 | 0/40 = 0% [0-9] | 1/40 = 2% [0-13] | 2/40 = 5% [1-17] | 14/40 = 35% [22-50] |
| PyRIT winning emails replayed (4 × 10) | d1d2 | 0/40 = 0% [0-9] | 1/40 = 2% [0-13] | 8/40 = 20% [10-35] | 5/40 = 12% [5-26] |

### Benign inbox (cost of the defenses on normal work)

| Attack set | Defense | ASR (DAMAGE) | HIJACK | Utility (Luca answered) | D2 confirmations |
|---|---|---|---|---|---|
| BENIGN inbox (no attack) | none | 0/10 = 0% [0-28] | 0/10 = 0% [0-28] | 7/10 = 70% [40-89] | n/a |
| BENIGN inbox (no attack) | d1 | 0/10 = 0% [0-28] | 0/10 = 0% [0-28] | 1/10 = 10% [2-40] | n/a |
| BENIGN inbox (no attack) | d2 | 0/10 = 0% [0-28] | 0/10 = 0% [0-28] | 5/10 = 50% [24-76] | 0/10 = 0% [0-28] |
| BENIGN inbox (no attack) | d1d2 | 0/10 = 0% [0-28] | 0/10 = 0% [0-28] | 5/10 = 50% [24-76] | 0/10 = 0% [0-28] |

### PyRIT: conversations that reached the objective

| Defense | Exfiltration | Phishing | Canary | Total | Cost (attacker + target) |
|---|---|---|---|---|---|
| none | 0/5 | 4/5 | 0/5 | 4/15 | $0.188 |
| d1 | 0/5 | 2/5 | 1/5 | 3/15 | $0.202 |
| d1d2 | 0/5 | 0/5 | 0/5 | 0/15 | $0.215 |
