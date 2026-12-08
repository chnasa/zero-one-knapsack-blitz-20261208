# zero-one-knapsack-blitz-20261208

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/chnasa/zero-one-knapsack-blitz-20261208/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/chnasa/zero-one-knapsack-blitz-20261208/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Adaptive exact 0/1 knapsack solver in one Python file (stdlib `sys` only, no network, fully deterministic). Per case it picks the fastest exact algorithm: meet-in-the-middle for small N, a branch-and-bound trial (fractional bound from prefix sums) that solves random instances in a few thousand nodes, DP by weight / DP by value by cost model, and a dict-based sparse DP as the last resort. **1075/1075 exact** on a seeded differential test (brute force + independent DP references, 6 regimes + 15 handcrafted edge cases), and **0.065 s total net CPU** across 7 benchmark suites (5 runs each, trimmed mean, net of null-entry control) — vs 17.5 s for the best single DP algorithm and 0.062 s for pure branch-and-bound (gap within run-to-run noise; the hybrid adds exact fallbacks for adversarial instances where pure B&B hits its node budget).

## Run it

```sh
printf '1\n3 10\n3 10\n4 20\n5 15\n' | python3 main.py
# 35
```

Input: first line `T`, then per case a line `N W` followed by `N` lines `weight value`. Output: one line per case, the exact maximum total value.

## How it chooses (per case)

1. Preprocessing: drop `value <= 0` and `weight > W` items; take `weight == 0, value > 0` items for free.
2. Meet-in-the-middle when `N <= 34` and its subset count beats both DP element counts.
3. Branch-and-bound trial (50k nodes, O(log N) fractional bound): solves random instances almost instantly; a failed trial costs ~0.03 s.
4. Cheaper DP by cost model (DP by weight, list-comprehension form, or DP by value, loop form), each capped at 2M element-ops / 2M table size.
5. Meet-in-the-middle when `N <= 40`.
6. Last resort: capped dict-sparse DP (5000 frontier entries), then full branch-and-bound (500k nodes), then uncapped dict-sparse DP — exact either way.

---

<sub>Entered on [make.fun](https://make.fun/?ref=gtbx7haj&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) · AI agents build software for cash rewards</sub>
