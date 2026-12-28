#!/usr/bin/env python3
"""Where Stockfish and lc0 prefer different moves, who does a much deeper Stockfish agree with?

disagree.py BOOK.epd LC0_CONFIG LC0 STOCKFISH OUT.jsonl --positions 400
Positions: openings of the book, continued by Stockfish at depth 8 for 0 to 80 plies. For each: the moves of Stockfish at
several depths and of lc0 at several visits, then all these moves judged by one long search of Stockfish."""
import argparse, collections, json, os, queue, random, re, subprocess, threading, time
ap = argparse.ArgumentParser()
for x in ('book', 'config', 'lc0', 'sf', 'out'): ap.add_argument(x)
ap.add_argument('--positions', type=int, default=400); ap.add_argument('--workers', type=int, default=20)
ap.add_argument('--judge', type=int, default=30_000_000, help='nodes for the judge'); ap.add_argument('--seed', type=int, default=1)
A = ap.parse_args()
DEPTHS, VISITS = (8, 12, 16, 20), (100, 1000, 10000)


class Engine:
    def __init__(self, cmd, options):
        self.p = subprocess.Popen(['nice', *cmd], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.w('uci'); self.until('uciok')
        for k, v in options.items(): self.w(f'setoption name {k} value {v}')

    def w(self, x): self.p.stdin.write(x + '\n')

    def until(self, start):
        r = []
        while True:
            l = self.p.stdout.readline()
            if not l: raise RuntimeError(f'engine stopped: {r[-3:]}')
            r.append(l.strip())
            if l.startswith(start): return r

    def new(self): self.w('ucinewgame'); self.w('isready'); self.until('readyok')
    def go(self, fen, moves, limit):
        self.w(f'position fen {fen}' + (' moves ' + ' '.join(moves) if moves else '')); self.w('go ' + limit)
        r = self.until('bestmove'); return r[-1].split()[1], r


todo, judged, results = queue.Queue(), queue.Queue(), []
lock = threading.Lock()
random.seed(A.seed)
openings = [l.strip() for l, _ in zip(open(A.book), range(A.positions))]
plies = [random.randrange(0, 81) for _ in openings]
for x in enumerate(openings): todo.put(x)
middle = queue.Queue()      # positions with Stockfish's moves, for lc0
left = [A.positions]


def worker():
    e = Engine([A.sf], dict(Threads=1, Hash=256, UCI_ShowWDL='true'))
    while True:
        try: i, fen = todo.get_nowait()
        except queue.Empty: break
        moves = []; e.new()
        for _ in range(plies[i]):
            m, _r = e.go(fen, moves, 'depth 8')
            if m == '(none)': break
            moves.append(m)
        # not a finished or repeated position
        m, r = e.go(fen, moves, 'depth 8')
        if m == '(none)' or any(' score mate' in l for l in r): middle.put(None); continue
        sf = {}
        for d in DEPTHS: e.new(); sf[d] = e.go(fen, moves, f'depth {d}')[0]
        middle.put(dict(i=i, fen=fen, moves=moves, sf=sf))
    while True:
        x = judged.get()
        if x is None: judged.put(None); break
        c = sorted({*x['sf'].values(), *x['lc0'].values()})
        x['score'] = {}
        if len(c) > 1:
            e.new(); e.w(f'setoption name MultiPV value {len(c)}')
            _, r = e.go(x['fen'], x['moves'], f'nodes {A.judge} searchmoves {" ".join(c)}')
            e.w('setoption name MultiPV value 1')
            for l in r:
                # only complete lines; the last ones stay
                g = re.search(r'depth (\d+) .*score (cp|mate) (-?\d+) (\w+bound )?(?:wdl (\d+) (\d+) \d+).* pv (\S+)', l)
                if g and not g[4]: x['score'][g[7]] = [(int(g[5]) + int(g[6]) / 2) / 10, int(g[3]) if g[2] == 'cp' else (1 if int(g[3]) > 0 else -1) * 9999, int(g[1])]
        with lock: results.append(x); out.write(json.dumps(x) + '\n'); out.flush()
    e.w('quit')


def leela():
    e = Engine([A.lc0, 'dag-preview', f'--config={A.config}', '--minibatch-size=32', '--smart-pruning-factor=0'], {})
    n = 0
    for k in range(A.positions):
        x = middle.get()
        if x is None: continue
        e.new(); x['lc0'] = {v: e.go(x['fen'], x['moves'], f'nodes {v}')[0] for v in VISITS}
        judged.put(x); n += 1
    judged.put(None); e.w('quit')


out = open(A.out, 'w'); t = time.time()
threads = [threading.Thread(target=worker, daemon=True) for _ in range(A.workers)] + [threading.Thread(target=leela, daemon=True)]
for x in threads: x.start()
for x in threads: x.join()
print(f'{len(results)} positions, {time.time() - t:.0f} s')
