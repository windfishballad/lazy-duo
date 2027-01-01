# Lazy duo

Stockfish and lc0 search the same position at the same time, and each one reads the other's table to help some of its own decisions. As in lazy SMP, nobody asks, waits or shares out the work: each search lives its own life, one on most of the CPU, the other on a small share of the CPU and the graphics card.

In matches at fishtest's VVLTC conditions, lc0 gains about **100 Elo** from it and Stockfish about **25**. Plain Stockfish was **87 Elo** ahead of plain lc0; it is **5 Elo** ahead of lc0 with Stockfish's help. See [Results](#results).

It plays normal chess and [reset mobility](https://wiki.chessdom.org/R-Mobility), on Linux, with both engines on the same computer and run by the same user.

Reset mobility was invented by Aloril of the TCEC, the Top Chess Engine Championship: see [R-Mobility](https://wiki.chessdom.org/R-Mobility) on the TCEC wiki. The generated tablebases can be browsed and downloaded at [rmob.ai](https://rmob.ai).

| Folder | Content |
|---|---|
| `duo.py` | the launcher: one UCI engine made of both |
| `stockfish`, `lc0` | the engines, branch `lazy-duo` of [mobFish](https://github.com/windfishballad/mobFish) and [mobLa](https://github.com/windfishballad/mobLa), the versions for reset mobility |
| `matches` | scripts of the first matches and of the tuning |
| `study` | when the engines disagree, who does a much deeper Stockfish agree with? |

## What each engine takes from the other

One engine gives the move and manages the clock. The other one is its helper and searches until it is stopped. The helper can also be helped in return.

**lc0 from Stockfish: a move.** lc0 looks up its positions in Stockfish's hash table. If the best move there comes from depth 13 or more, it gets up to 26.6 % of the policy, and the other moves share the rest. This part shrinks as lc0 makes visits of its own. It is halved after 1,300 visits for a move of depth 16, and after about 1.45 times as many for each ply more. The value of Stockfish is not used.

**Stockfish from lc0: moves and a value.** lc0 writes its value, its visits and its four most visited moves in a small shared table.
- *Moves:* they are tried right after the hash move, before the captures. They are reduced and pruned like any other move.
- *Value:* it replaces the static evaluation, or the hash value which would correct it, where the search decides what to prune and where the quiescence search stands pat. A single visit is enough. The static evaluation itself and the hash table stay untouched.

No score of one engine is ever stored in the tree or in the hash table of the other as its own result.

**How they read each other.** lc0 reads the hash table where it is, in Stockfish's own memory, a whole batch at a time and without locking its tree. Most positions of Stockfish are missing in lc0's table, and a filter small enough for the processor's caches says so without a read of the memory. Reads can be racy, so entries are checked with their key. The common format is in `duo.h` (`duo_tables.h` in lc0), and both engines need the same version of it. Only `lc0 dag-preview` can take part.

**A side benefit: lc0's tree can be browsed.** The shared table holds the value, the visits and the main moves of lc0's positions while it searches. So another program can read it too, and let a user walk through the tree live, without slowing lc0 down with questions. This is how the tree browser of the Leela kibitzer at [tcec-chess.com/blue](https://tcec-chess.com/blue) works. The table must be large enough to keep the tree (`LC0 DuoHash`, in MB; the default is 64).

## Results

### Who played

| Name | Gives the move | Its helper | Is the helper helped too? |
|---|---|---|---|
| **plain** | Stockfish or lc0 | none, it plays alone | |
| **one way** | Stockfish or lc0 | the other engine | no |
| **both ways** | Stockfish or lc0 | the other engine | yes |

### Each engine with help, against itself

4,500 games a match, Elo of the first side with 95 % margins.

| Match | Won | Drawn | Lost | Elo |
|---|---:|---:|---:|---:|
| **lc0** one way – plain | 1,774 | 2,185 | 541 | **+97.7 ± 4.2** |
| **lc0** both ways – plain | 1,824 | 2,185 | 491 | **+106.1 ± 4.1** |
| **lc0** both ways – one way | 1,212 | 2,231 | 1,057 | **+12.0 ± 4.0** |
| **Stockfish** one way – plain | 1,247 | 2,144 | 1,109 | **+10.7 ± 3.9** |
| **Stockfish** both ways – plain | 1,343 | 2,131 | 1,026 | **+24.5 ± 4.1** |
| **Stockfish** both ways – one way | 1,254 | 2,082 | 1,164 | **+6.9 ± 3.9** |

Helping the helper is worth it for both. The matches against the plain engine were played on the same openings, which gives a second measure of this, independent of the direct matches: +8.4 ± 5.4 for lc0 and +13.9 ± 5.5 for Stockfish.

### Stockfish against lc0

All on the same 2,250 openings, 4,500 games a match, Elo of Stockfish's side. The duos have help both ways.

| Match | Won | Drawn | Lost | Elo |
|---|---:|---:|---:|---:|
| plain Stockfish – plain lc0 | 1,696 | 2,210 | 594 | **+86.8 ± 4.3** |
| Stockfish duo – lc0 duo | 1,346 | 2,176 | 978 | **+28.5 ± 4.1** |
| plain Stockfish – lc0 duo | 1,192 | 2,181 | 1,127 | **+5.0 ± 4.2** |

- When both have help, lc0 catches up 58.4 ± 5.7 of the 86.8 Elo.
- When only lc0 has it, it catches up 81.8 ± 5.8 Elo.

### Conditions

| | |
|---|---|
| Time | 60 s + 0.6 s a move at fishtest's reference speed; adapted to the measured speed of each server (31 s to 46 s) |
| Stockfish | 8 threads, 512 MB of hash |
| lc0 | BT6 net (8-bit) on an RTX 5090 or RTX PRO 6000, 2 search threads |
| Speed of lc0 | limited to 1 node for every 2,070 of Stockfish, the ratio of the two engines in TCEC season 30 |
| Openings | `UHO_Lichess_4852_v1`, each played with both colours |
| End of a game | draw after move 34 if both are within 0.20 for 8 moves; no resignation, no tablebases |
| Margins | 95 %, from the pairs of games with the same opening |

What to keep in mind:

- **A duo has more hardware than a plain engine.** It has the CPU threads of Stockfish as well as the graphics card and the small CPU share of lc0, and its opponent only one of the two. These numbers say what the second engine adds, not what is the best use of the same money.
- They hold for this ratio of speeds. With a faster card or fewer threads, the help of each engine is worth something else.
- The unbalanced openings make differences larger than they would be from the starting position.
- A bug of the helped lc0 (a hint could lead to an illegal move being output) was fixed during the first six matches. The 8 games which it had decided were played again. Games of before and after the fix show no difference (−1.0 ± 4.1 Elo), so the others were kept.

## Earlier work

Putting Leela and an alpha-beta engine together is not new. What differs is who is in charge and what goes from one to the other.

| Project | How the two searches work together |
|---|---|
| [Scorpio](https://github.com/kmcrage/Scorpio), [Komodo](https://chessprogramming.org/Komodo)'s MCTS mode | alpha-beta runs inside the tree search, to judge its positions |
| [LeelaFish](https://github.com/killerducky/lc0/tree/leelafish) (2019) | lc0 sends positions of its tree to Stockfish and raises the policy of the moves of its main line |
| [lc0-stockfish-hybrid](https://github.com/benblack769/lc0-stockfish-hybrid) | lc0 doesn't select moves which Stockfish finds bad |
| [Hans Ekbrand's lc0](https://github.com/hans-ekbrand/lc0/wiki/Leela-taking-advantage-of-a-helper-engine) | helper engines search the root and positions of lc0's tree, and their main lines are added to the tree |
| [ShashChess](https://github.com/amchess/ShashChess) | alpha-beta threads and tree search threads of one engine share its hash table, without a Leela net |
| [MetalFish](https://github.com/NripeshN/MetalFish) (2026) | alpha-beta and a tree search with a Leela net run side by side; the tree search orders the first moves of the other, and an arbiter chooses between their two moves. The tree search can also read the hash table (off by default) |

In lazy duo, two complete engines search on their own, and the hints go both ways, at any depth of the search. As far as we know, it is the first to do this. The idea was described in the chat of TCEC in [December 2024](https://logs.zonian.dev/channelid/180854563/2024/12/28) (windfishballad, from 00:51 UTC): the two searches "run independently of each other", the hash move of alpha-beta gets a minimum policy in the tree search, and the visits of the tree search order the moves of alpha-beta.

## Use

    git clone --recurse-submodules --shallow-submodules https://github.com/windfishballad/lazy-duo
    cd lazy-duo/stockfish/src && make -j build
    cd ../../lc0 && meson setup build --buildtype=release && ninja -C build
    cd ..

    python3 duo.py --sf stockfish/src/mobFish --lc0 "lc0/build/mobLa dag-preview --weights=NET"

The two programs are called `mobFish` and `mobLa`, because they can also play for [reset mobility](https://github.com/windfishballad/rmobTB). In normal chess they are Stockfish and lc0.

`DuoFinal` says who gives the move: `SF` or `LC0`. `Threads` and `Hash` are for Stockfish. Any other option of one engine has its name in front: `SF NAME` or `LC0 NAME`.

**All the help is off by default.** The settings of the matches:

| Help for lc0 | | Help for Stockfish | |
|---|---|---|---|
| `LC0 DuoPolicy` | 0.266 | `SF DuoMoves` | true |
| `LC0 DuoPolicyDepth` | 13 | `SF DuoOrder` | 4 |
| `LC0 DuoPolicyVisits` | 1300 | `SF DuoMinDepth` | 1 |
| `LC0 DuoPolicySlope` | 0.535 | `SF DuoVisits` | -3000 |
| | | `SF DuoSlope` | 0 |
| | | `SF DuoReduction` | 0 |
| | | `SF DuoReduction2` | 0 |
| | | `SF DuoEval` | 2 |
| | | `SF DuoEvalVisits` | -3000 |
| | | `SF DuoEvalSlope` | 0 |

Set both columns for help both ways, or only the column of the engine which gives the move for one way.

**`MultiPV`** shows the lines of both. The first line is of the engine which gives the move. One line is always of Stockfish, whose search stays the same, and all the others are of lc0, for which it is only a display. With `MultiPV` 4 and `DuoFinal` SF, line 1 is of Stockfish and lines 2 to 4 are the best three of lc0. With `DuoFinal` LC0, lines 1 to 3 are of lc0 and line 4 is of Stockfish.

**Reset mobility:** `RmobPath` (the folders of the [tablebases](https://github.com/windfishballad/rmobTB)) and `RmobProbeLimit` go to both engines. The tablebases alone don't change what is played, each `go` command says it: `go ... rmob` for the best reset mobility, `go ... komi 3.75` for a komi. With a plain `go`, both play normal chess. `ucinewgame rmob` or `ucinewgame komi 3.75` can announce it at the start of a game. The results above are for normal chess only.

## License

The engines are under the GPL version 3, and so is this project.
