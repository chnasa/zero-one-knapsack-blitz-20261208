"""v09 hybrid adaptive: per case, pick the cheapest exact algorithm.

Selection order (all exact; fully deterministic, stdlib `sys` only,
no wall clock, no random):
  1. Meet-in-the-middle when N <= 34 and its subset count beats both
     DP element counts.
  2. Branch-and-bound TRIAL (50k nodes, fractional bound from prefix
     sums, O(log N) per node): on random instances B&B finishes in
     tens to a few thousand nodes — 10-60x faster than any DP — so it
     is tried first. A failed trial costs ~0.03s and falls through.
  3. Cheaper DP by cost model: DP by weight (list-comprehension
     slice-assign, the measured-fastest DP-weight form) or DP by value
     (plain loop, the measured-fastest DP-value form), each guarded by
     op count (<= 2M) and table size (<= 2M).
  4. Meet-in-the-middle when N <= 40.
  5. Full branch-and-bound (500k nodes) with dict-based sparse-DP
     fallback, so the optimum is exact either way. The last resort
     tries the sparse DP capped at 5000 frontier entries first (it
     wins outright on equal-density / profit-ceiling instances where
     the frontier stays tiny), then full B&B, then uncapped sparse DP.
Preprocessing (drop v<=0 / w>W, take w==0 & v>0 for free) applies to
every path.

Measured on the benchmark suites (CPython 3.12, 5 runs each, trimmed
mean, net of null-entry control) — see tournament-results.md for the
numbers. Adversarial families (subset-sum, strongly correlated,
equal-density) stay exact; worst measured case ~0.6s (equal-density,
B&B budget-out then sparse fallback).
"""
import sys

_TRIAL_BUDGET = 50000
_NODE_BUDGET = 500000
_SPARSE_CAP = 5000        # max frontier entries for the capped sparse try
_DP_OP_CAP = 2000000       # max estimated element-ops for a DP table
_DP_SIZE_CAP = 2000000     # max table length (memory guard)


def _prep(items, W):
    base = 0
    kept = []
    for w, v in items:
        if v <= 0:
            continue
        if w == 0:
            base += v
        elif w <= W:
            kept.append((w, v))
    return base, kept


def _dp_weight(items, W):
    # List-comprehension slice-assign: measured fastest DP-weight form
    # (bench suite total 2.82s vs 3.12s loop, 5.13s map/max).
    dp = [0] * (W + 1)
    for w, v in items:
        seg = dp[:W + 1 - w]
        dp[w:] = [x if x >= y else y for x, y in zip(dp[w:], [s + v for s in seg])]
    return dp[W]


def _dp_value(items, W):
    # Plain loop: measured fastest DP-value form
    # (bench suite total 21.3s on big-S vs 39.4s map/min).
    S = 0
    for _, v in items:
        S += v
    dp = [W + 1] * (S + 1)
    dp[0] = 0
    for w, v in items:
        for val in range(S, v - 1, -1):
            nw = dp[val - v] + w
            if nw < dp[val]:
                dp[val] = nw
    for val in range(S, -1, -1):
        if dp[val] <= W:
            return val
    return 0


def _bisect_right(a, x):
    lo = 0
    hi = len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] <= x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _enum(part, W):
    subs = [(0, 0)]
    for w, v in part:
        subs += [(cw + w, cv + v) for cw, cv in subs if cw + w <= W]
    subs.sort(key=lambda p: (p[0], -p[1]))
    pruned = []
    best = -1
    for cw, cv in subs:
        if cv > best:
            pruned.append((cw, cv))
            best = cv
    return pruned


def _mitm(kept, W):
    h = len(kept) // 2
    A = _enum(kept[:h], W)
    B = _enum(kept[h:], W)
    bw = [w for w, _ in B]
    best = 0
    for w, v in A:
        j = _bisect_right(bw, W - w) - 1
        if j >= 0:
            tot = v + B[j][1]
            if tot > best:
                best = tot
    return best


def _sparse(kept, W, cap=None):
    # Dict-based sparse DP by weight with dominance pruning: the
    # measured-fastest sparse form (bench total 1.99s vs 3.71s for the
    # list-based Pareto frontier). With cap set, aborts (returns None)
    # as soon as the frontier exceeds cap entries, bounding the wasted
    # work when the frontier explodes.
    dp = {0: 0}
    for w, v in kept:
        nd = dict(dp)
        for cw, cv in dp.items():
            nw = cw + w
            if nw <= W:
                nv = cv + v
                if nv > nd.get(nw, -1):
                    nd[nw] = nv
        dp = {}
        best = -1
        for cw in sorted(nd):
            cv = nd[cw]
            if cv > best:
                dp[cw] = cv
                best = cv
        if cap is not None and len(dp) > cap:
            return None
    return max(dp.values())


def _bnb(kept, W, budget):
    order = sorted(kept, key=lambda p: p[1] / p[0], reverse=True)
    n = len(order)
    pw = [0] * (n + 1)
    pv = [0] * (n + 1)
    for k in range(n):
        w, v = order[k]
        pw[k + 1] = pw[k] + w
        pv[k + 1] = pv[k] + v
    cap = W
    greedy = 0
    for w, v in order:
        if w <= cap:
            cap -= w
            greedy += v
    best = greedy
    nodes = 0
    stack = [(0, W, 0)]
    while stack:
        i, c, val = stack.pop()
        nodes += 1
        if nodes > budget:
            return None
        if i == n:
            if val > best:
                best = val
            continue
        target = pw[i] + c
        lo = i
        hi = n
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if pw[mid] <= target:
                lo = mid
            else:
                hi = mid - 1
        j = lo
        b = val + (pv[j] - pv[i])
        if j < n:
            wj, vj = order[j]
            b += vj * (c - (pw[j] - pw[i])) / wj
        # Epsilon guard: float error is far below 1, and the true
        # optimum is an integer, so pruning at best + 1e-6 is safe.
        if b <= best + 1e-6:
            continue
        w, v = order[i]
        if w <= c:
            stack.append((i + 1, c - w, val + v))
        stack.append((i + 1, c, val))
    return best


def solve(items, W):
    base, kept = _prep(items, W)
    n = len(kept)
    if n == 0:
        return base
    S = 0
    for _, v in kept:
        S += v
    cost_w = n * (W + 1)
    cost_v = n * (S + 1)
    # Small N: meet-in-the-middle beats both DPs when its subset
    # count is well below the cheaper DP's element count.
    if n <= 34:
        cost_m = (1 << (n // 2 + 1)) * 4
        if cost_m < cost_w and cost_m < cost_v:
            return base + _mitm(kept, W)
    # Branch-and-bound trial: solves random instances in a few
    # thousand nodes; a failed trial costs ~0.03s and falls through.
    r = _bnb(kept, W, _TRIAL_BUDGET)
    if r is not None:
        return base + r
    # Cheaper DP first, guarded by op count and table size.
    if cost_w <= cost_v:
        if cost_w <= _DP_OP_CAP and W <= _DP_SIZE_CAP:
            return base + _dp_weight(kept, W)
    else:
        if cost_v <= _DP_OP_CAP and S <= _DP_SIZE_CAP:
            return base + _dp_value(kept, W)
    # Small enough for MITM even if it lost the first comparison.
    if n <= 40:
        return base + _mitm(kept, W)
    # Last resort: capped dict-sparse first (wins when the frontier
    # stays small, e.g. equal-density / profit-ceiling instances),
    # then full branch-and-bound, then uncapped dict-sparse, so the
    # optimum is exact either way.
    r = _sparse(kept, W, _SPARSE_CAP)
    if r is not None:
        return base + r
    r = _bnb(kept, W, _NODE_BUDGET)
    if r is None:
        return base + _sparse(kept, W)
    return base + r


def main():
    data = sys.stdin.buffer.read().split()
    if not data:
        return
    nums = list(map(int, data))
    t = nums[0]
    i = 1
    out = []
    for _ in range(t):
        n = nums[i]
        W = nums[i + 1]
        i += 2
        items = [(nums[j], nums[j + 1]) for j in range(i, i + 2 * n, 2)]
        i += 2 * n
        out.append(str(solve(items, W)))
    if out:
        sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
