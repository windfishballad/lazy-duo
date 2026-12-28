#!/usr/bin/env python3
"""score.py: result of each pairing of the two tournaments. The error comes from the pairs of games with the same opening."""
import re, sys, math, collections, os
W = os.path.dirname(os.path.abspath(__file__)); R = {'1-0': 1, '0-1': 0, '1/2-1/2': .5}
elo = lambda p: -400 * math.log10(1 / min(max(p, 1e-6), 1 - 1e-6) - 1)
for f in ('SF', 'LC0'):
    P, term, ply = collections.defaultdict(list), collections.Counter(), []
    if not os.path.exists(f'{W}/{f}.pgn'): continue
    for g in re.split(r'\n(?=\[Event )', open(f'{W}/{f}.pgn', errors='replace').read()):
        t = dict(re.findall(r'^\[(\w+) "(.*)"\]', g, re.M))
        if t.get('Result') not in R: continue
        w, b = t['White'].split('-')[1], t['Black'].split('-')[1]; term[t.get('TerminationDetails') or t.get('Termination')] += 1
        for a, o in (('helped', 'plain'), ('cross', 'plain'), ('cross', 'helped')):
            if {a, o} == {w, b}: P[a, o, t['FEN']].append(R[t['Result']] if w == a else 1 - R[t['Result']])
    print(f'{f} gives the moves; ends: {dict(term)}')
    for a, o in (('helped', 'plain'), ('cross', 'plain'), ('cross', 'helped')):
        x = [v for (i, j, _), v in P.items() if (i, j) == (a, o)]; s = [sum(v) / 2 for v in x if len(v) == 2]; g = [y for v in x for y in v]
        if len(s) < 2: continue
        m = sum(s) / len(s); e = 1.96 * (sum((y - m) ** 2 for y in s) / (len(s) - 1) / len(s)) ** .5
        print(f'  {a:>6} against {o:<6}: {len(g):4} games, +{g.count(1)} ={g.count(.5)} -{g.count(0)}, {100 * m:.1f}%, Elo {elo(m):+.0f} ({elo(m - e):+.0f} to {elo(m + e):+.0f})')
