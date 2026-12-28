#!/usr/bin/env python3
"""report.py OUT.jsonl...: what the moves of each engine cost, by the judge of disagree.py. In points of expected score (100 = a win)."""
import json, sys, statistics as S
R = [json.loads(l) for f in sys.argv[1:] for l in open(f)]
print(len(R), 'positions')
print(f'{"SF":>8} {"lc0":>7} {"differ":>7} | {"SF better":>9} {"equal":>6} {"lc0 better":>10} | {"SF loses":>8} {"lc0 loses":>9}  (mean points, where they differ)')
for v in R[0]['lc0']:
    for d in R[0]['sf']:
        D = []
        for x in R:
            a, b = x['sf'][d], x['lc0'][v]
            if a != b and a in x['score'] and b in x['score']:
                best = max(s[0] for s in x['score'].values()); D.append((best - x['score'][a][0], best - x['score'][b][0]))
        if not D: continue
        n = len(D); w = [sum(a < b - .5 for a, b in D), sum(abs(a - b) <= .5 for a, b in D), sum(b < a - .5 for a, b in D)]
        e = 1.96 * S.pstdev([a - b for a, b in D]) / n ** .5
        print(f'depth {d:>2} {v:>7} {100 * n / len(R):6.0f}% | {100 * w[0] / n:8.0f}% {100 * w[1] / n:5.0f}% {100 * w[2] / n:9.0f}% | {S.mean(a for a, _ in D):8.2f} {S.mean(b for _, b in D):9.2f}  difference ±{e:.2f}')
