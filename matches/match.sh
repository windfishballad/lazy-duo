#!/bin/bash
# match.sh SF|LC0 ROUNDS CONCURRENCY START SECONDS: who gives the moves; three versions: plain, helped by a plain partner, both helped.
# In all three both engines run, so that they get the same share of the computer.
# CUTECHESS, BOOK (epd), SYZYGY, and those of duo.sh must be set. Results in SF.pgn and LC0.pgn, read by score.py
F=$1; W=$(cd "$(dirname "$0")" && pwd); V='option.SF DuoMoves=true'; P='option.LC0 DuoPolicy=0.25'
[ $F = SF ] && ONE="$V" || ONE="$P"
exec nice "${CUTECHESS:?}" -event duo-$F \
 -engine name=$F-plain -engine name=$F-helped "$ONE" -engine name=$F-cross "$V" "$P" \
 -each cmd=$W/duo.sh proto=uci st=$5 timemargin=3000 restart=off "option.DuoFinal=$F" option.Threads=2 option.Hash=256 option.SyzygyPath="${SYZYGY:?}" \
 -openings file="${BOOK:?}" format=epd order=sequential start=$4 -repeat -games 2 -rounds $2 -concurrency $3 \
 -draw movenumber=35 movecount=6 score=8 -resign movecount=4 score=900 -tb "$SYZYGY" \
 -pgnout $W/$F.pgn fi -recover -ratinginterval 30
