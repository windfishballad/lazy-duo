# Lazy duo

Stockfish and lc0 search the same position at the same time, and each one reads the other's table to help some of its own decisions. As in lazy SMP, nobody asks, waits or shares out the work: each search lives its own life. The processor and the graphics card work together without the usual turns.

Normal chess and [reset mobility](https://wiki.chessdom.org/R-Mobility), on Linux, both engines on the same computer and run by the same user.

| Folder | Content |
|---|---|
| `duo.py` | the launcher: one UCI engine made of both |
| `stockfish`, `lc0` | the engines, branch `lazy-duo` of each fork. Both are on top of the reset mobility versions, `rMob` (mobFish) and `mobLa` |
| `matches` | match, scores, tuning |
| `study` | when the engines disagree, who does a much deeper Stockfish agree with? |

## What each one takes from the other

- **lc0 from Stockfish.** In a position with few visits, part of the policy (`DuoPolicy`) goes to the best move in Stockfish's hash table, if its depth is at least `DuoPolicyDepth`. lc0 reads that table where it is, in Stockfish's own memory. Only `lc0 dag-preview` can do it.
- **Stockfish from lc0.** The favourite moves of lc0 are tried just after the hash move, and the first one is reduced less, if they have enough visits for the depth (`DuoMoves`, `DuoVisits`, `DuoSlope`, `DuoOrder`, `DuoReduction`, `DuoReduction2`; see `stockfish/src/engine.cpp`). lc0 writes them, with its values and visits, in a small shared table. Most positions are missing there, and a filter small enough for the processor's caches says so without a read of the memory.

Reads can be racy, and entries are checked with their key. lc0 exchanges a whole batch at once, while the network runs and without locking its tree. No score of one engine enters the values of the other. All the hints are off by default. The common format is in `duo.h` (`duo_tables.h` in lc0). Both engines need the same version of it. With reset mobility they also agree on the accrual and on the komi, which are part of the key of a position.

## Results

0.5 s a move, 2 threads for Stockfish, lc0 with the BT6 net on an RTX 5090, unbalanced openings. In all versions both engines run, so the partner costs the same in each. Elo with 95 % margins, 260 games each.

| Who gives the moves | Helped against plain | Both helped against plain |
|---|---|---|
| lc0 (`DuoPolicy` 0.25) | **+77** (+59 to +96) | +65 (+45 to +85) |
| Stockfish (first rule: 200 visits) | +20 (0 to +40) | +3 (-16 to +22) |

The rule for Stockfish was then replaced by the present one, whose settings were tuned with SPSA. Against plain Stockfish, at 0.6 s, with the same unbalanced openings: +3 Elo (-10 to +16) after 1,400 games. So lc0 clearly gains, and Stockfish not yet: no gain can be seen.

## Use

    git clone --recurse-submodules --shallow-submodules https://github.com/windfishballad/lazy-duo
    cd lazy-duo/stockfish/src && make -j build
    cd ../../lc0 && meson setup build --buildtype=release && ninja -C build

    python3 duo.py --sf stockfish/src/stockfish --lc0 "lc0/build/lc0 dag-preview --weights=NET"

- `DuoFinal`: `SF` or `LC0`, who gives the move. This engine also manages the clock, in its own way; the other one searches until it stops.
- `Threads` and `Hash` are for Stockfish. For one engine only: `SF NAME` or `LC0 NAME`.
- `MultiPV`: to see the lines of both engines. One line is always of Stockfish, whose search stays the same, and all the others are of lc0, for which it is only a display. The first line is of the engine which gives the move. With `DuoFinal` SF and `MultiPV` 4: line 1 is of Stockfish, lines 2 to 4 are the best three of lc0. With `DuoFinal` LC0: lines 1 to 3 are of lc0, line 4 is of Stockfish.
- For reset mobility: `RmobPath`, the folders of the [tablebases](https://github.com/windfishballad/rmobTB), and `RmobProbeLimit`, for both engines. The tablebases alone don't change what is played, each `go` command says it: `go ... rmob` for the best reset mobility, `go ... komi 3.75` for a komi. The launcher tells both engines. With a plain `go` both play normal chess, and Stockfish then searches exactly like the official one.
- To turn the hints on: `LC0 DuoPolicy` 0.25, and `SF DuoMoves` true.

The engines are under the GPL version 3, and so is this project.
