"""Exact 0/1 knapsack solver for make.fun's "0/1 Knapsack Blitz" bounty.

The program runs once per test: it reads the batch of cases from the only
file in /input and writes one answer per case to the matching file in
/output. The batch format is a first line with T, then per case a line with
N and W followed by N lines of "weight value"; the answer for a case is the
largest total value of a subset of its items whose total weight is at most
W. Every answer is the exact optimum.

Each case is guaranteed to meet at least one of four bounds, and the solver
picks, case by case, the exact method that is cheap under a bound the case
meets: if every usable item fits, the answer is the total value; a DP over
capacities when n * W is small; a DP over values when n * total value is
small; meet in the middle when n is at most 34. A Pareto-frontier DP covers
any case the estimates reject, so the solver stays exact on every input.
Standard library only, no network, deterministic.
"""

import os
from bisect import bisect_right

# Above this estimated operation count a DP is not trusted to be the cheap
# method for a case; the guaranteed bounds keep every real case far below.
_DP_LIMIT = 8_000_000


def _solve_capacity(W, ws, vs):
    """DP over capacities: dp[w] = best value with total weight at most w.

    When there are far more items than capacities, items of one weight are
    first cut to the best W // w of them: no feasible subset uses more, so
    the cut cannot change the optimum and it shrinks n before the DP.
    """
    if len(ws) > W:
        by_weight = {}
        for wi, vi in zip(ws, vs):
            by_weight.setdefault(wi, []).append(vi)
        ws = []
        vs = []
        for wi, vals in by_weight.items():
            keep = W // wi
            if len(vals) > keep:
                vals.sort(reverse=True)
                del vals[keep:]
            ws += [wi] * len(vals)
            vs += vals
    dp = [0] * (W + 1)
    for wi, vi in zip(ws, vs):
        dp[wi:] = [
            a if a >= b + vi else b + vi
            for a, b in zip(dp[wi:], dp[: W + 1 - wi])
        ]
    return dp[W]


def _solve_value(W, ws, vs):
    """DP over values: dp[v] = least total weight that reaches value v.

    Only the first cur_v entries can be reachable yet, so each update works
    on that growing prefix instead of the whole table.
    """
    total_v = sum(vs)
    inf = 1 << 62
    dp = [inf] * (total_v + 1)
    dp[0] = 0
    cur_v = 0
    for wi, vi in zip(ws, vs):
        hi = cur_v + vi
        dp[vi : hi + 1] = [
            a if a <= b + wi else b + wi
            for a, b in zip(dp[vi : hi + 1], dp[: cur_v + 1])
        ]
        cur_v = hi
    for v in range(total_v, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _subsets(items):
    subs = [(0, 0)]
    for wi, vi in items:
        subs += [(w + wi, v + vi) for w, v in subs]
    return subs


def _pareto(subs):
    """Sort subset pairs by weight and drop every pair another pair beats."""
    subs.sort()
    pw = []
    pv = []
    best = -1
    for w, v in subs:
        if v > best:
            pw.append(w)
            pv.append(v)
            best = v
    return pw, pv


def _solve_mitm(W, ws, vs):
    """Meet in the middle over two halves of the item list."""
    items = list(zip(ws, vs))
    half = len(items) // 2
    left = _subsets(items[:half])
    rw, rv = _pareto(_subsets(items[half:]))
    ans = 0
    for w, v in left:
        if w > W:
            continue
        i = bisect_right(rw, W - w) - 1
        if i >= 0:
            total = v + rv[i]
            if total > ans:
                ans = total
    return ans


def _solve_frontier(W, ws, vs):
    """Pareto-frontier DP: keep only (weight, value) pairs no other beats."""
    states = [(0, 0)]
    for wi, vi in zip(ws, vs):
        shifted = [(w + wi, v + vi) for w, v in states if w + wi <= W]
        merged = sorted(states + shifted)
        out = []
        best = -1
        for w, v in merged:
            if v > best:
                out.append((w, v))
                best = v
        states = out
    return states[-1][1]


def solve_one(W, pairs):
    """Exact optimum for one case; pairs yields (weight, value) per item."""
    ws = []
    vs = []
    total_w = 0
    total_v = 0
    for w, v in pairs:
        if v > 0 and w <= W:
            ws.append(w)
            vs.append(v)
            total_w += w
            total_v += v
    if not ws:
        return 0
    if total_w <= W:
        return total_v
    n = len(ws)
    cap_cost = n * W
    val_cost = n * total_v
    pick = -1
    best_cost = None
    if cap_cost <= _DP_LIMIT:
        pick = 0
        best_cost = cap_cost
    if val_cost <= _DP_LIMIT and (best_cost is None or val_cost < best_cost):
        pick = 1
        best_cost = val_cost
    if n <= 34:
        mitm_cost = (1 << (n // 2)) * n
        if best_cost is None or mitm_cost < best_cost:
            pick = 2
            best_cost = mitm_cost
    if pick == 0:
        return _solve_capacity(W, ws, vs)
    if pick == 1:
        return _solve_value(W, ws, vs)
    if pick == 2:
        return _solve_mitm(W, ws, vs)
    return _solve_frontier(W, ws, vs)


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = [name for name in os.listdir(in_dir) if name.endswith(".in")]
    name = names[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        nums = list(map(int, fh.read().split()))
    answers = []
    if nums:
        t = nums[0]
        idx = 1
        for _ in range(t):
            n = nums[idx]
            cap = nums[idx + 1]
            idx += 2
            stop = idx + 2 * n
            pairs = zip(nums[idx:stop:2], nums[idx + 1 : stop:2])
            idx = stop
            answers.append(str(solve_one(cap, pairs)))
    os.makedirs(out_dir, exist_ok=True)
    out_name = name[:-3] + ".out"
    with open(os.path.join(out_dir, out_name), "w", encoding="utf-8") as fh:
        fh.write("\n".join(answers))
        if answers:
            fh.write("\n")


if __name__ == "__main__":
    main()
