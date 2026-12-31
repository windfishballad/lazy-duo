#!/usr/bin/env python3
"""One UCI engine made of Stockfish and lc0, which search the same position and read each other's tables.

DuoFinal says who gives the move. This engine also manages the time, the other one searches until it stops.
Options with the prefix "SF " or "LC0 " are for one of them, Threads and Hash are for Stockfish."""

import argparse
import os
import queue
import shlex
import subprocess
import sys
import threading


class Engine:
    def __init__(self, tag, command, events):
        self.tag = tag
        self.process = subprocess.Popen(shlex.split(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        text=True, bufsize=1)
        self.searching = False
        threading.Thread(target=self._read, args=(events,), daemon=True).start()

    def _read(self, events):
        for line in self.process.stdout:
            events.put((self.tag, line.rstrip("\n")))
        events.put((self.tag, None))

    def send(self, line):
        try:
            self.process.stdin.write(line + "\n")
            self.process.stdin.flush()
        except BrokenPipeError:
            pass  # The end of its output is an event.


def out(line):
    print(line, flush=True)


class Duo:
    OWN = {"DuoFinal": "option name DuoFinal type combo default SF var SF var LC0",
           "MultiPV": "option name MultiPV type spin default 1 min 1 max 256"}
    SHARED = {"syzygypath": "syzygypath", "uci_chess960": "uci_chess960",
              "move overhead": "moveoverheadms", "rmobpath": "rmobpath",
              "rmobprobelimit": "rmobprobelimit"}  # Sent to both: names for Stockfish and for lc0.

    def __init__(self, args):
        self.events = queue.Queue()
        self.name = str(os.getpid())
        self.sf = Engine("SF", args.sf, self.events)
        self.lc0 = Engine("LC0", args.lc0, self.events)
        self.engines = {"SF": self.sf, "LC0": self.lc0}
        self.linked = not args.unlinked
        self.final = "SF"
        self.lines = 1  # MultiPV: one line of Stockfish, all the others of lc0.
        self.names = {"SF": {}, "LC0": {}}  # Lower case to real names.
        self.warm = False
        self.position = None  # the last one
        self.pending = []  # Commands for after the search which is ending.
        self.stop_early = False
        self.moves = {}
        threading.Thread(target=self._read_commands, daemon=True).start()

    def _read_commands(self):
        for line in sys.stdin:
            self.events.put(("GUI", line.strip()))
        self.events.put(("GUI", "quit"))

    # Waits for an answer of one engine, gives the other lines to @other.
    def wait(self, engine, start, other=lambda line: None):
        later = []
        while True:
            tag, line = self.events.get()
            if tag != engine.tag:
                later.append((tag, line))
                if line is None and tag != "GUI":
                    raise SystemExit(f"{tag} stopped")
                continue
            if line is None:
                raise SystemExit(f"{tag} stopped")
            if line.startswith(start):
                break
            other(line)
        for event in later:
            self.events.put(event)
        return line

    def both(self, line):
        for engine in self.engines.values():
            engine.send(line)

    def uci(self):
        def option(tag):
            def add(line):
                if not line.startswith("option name "):
                    return
                name = line[len("option name "):].split(" type ")[0]
                self.names[tag][name.lower()] = name
                if name in ("DuoName", "UCI_Chess960", "MultiPV"):
                    return
                if tag == "SF" and name in ("Threads", "Hash", "Ponder", "SyzygyPath", "Move Overhead", "RmobPath",
                                             "RmobProbeLimit"):
                    out(line)
                else:
                    out(line.replace("option name ", f"option name {tag} ", 1))
            return add
        self.both("uci")
        for tag, engine in self.engines.items():
            self.wait(engine, "uciok", option(tag))
        out("id name Stockfish + lc0")
        out("id author the Stockfish and lc0 developers")
        for line in self.OWN.values():
            out(line)
        out("option name UCI_Chess960 type check default false")
        if self.linked:
            self.both(f"setoption name DuoName value {self.name}")
        out("uciok")

    def setoption(self, line):
        name, _, value = line[len("setoption name "):].partition(" value ")
        if name == "DuoFinal":
            self.final = value
            return
        if name.lower() == "multipv":
            # Stockfish would search less deeply, lc0 only shows more of what it has.
            self.lines = max(1, int(value))
            self.lc0.send(f"setoption name MultiPV value {max(1, self.lines - 1)}")
            return
        tag, _, rest = name.partition(" ")
        if tag in self.engines and rest:
            self.engines[tag].send(f"setoption name {rest} value {value}" if value else f"setoption name {rest}")
            return
        self.sf.send(line)
        name = self.names["LC0"].get(self.SHARED.get(name.lower()))
        if name:
            self.lc0.send(f"setoption name {name} value {value}")

    def isready(self):
        # The first search of lc0 loads the net and creates its table.
        if not self.warm:
            self.warm = True
            self.lc0.send("position startpos")
            self.lc0.send("go nodes 1")
            self.wait(self.lc0, "bestmove")
            if self.position:
                self.lc0.send(self.position)
        self.both("isready")
        for engine in self.engines.values():
            self.wait(engine, "readyok")
        out("readyok")

    def busy(self):
        return self.sf.searching or self.lc0.searching

    def command(self, line):
        word = line.split(" ")[0]
        if word == "quit":
            return False
        if word == "stop":
            if any(waiting.split(" ")[0] == "go" for waiting in self.pending):
                self.stop_early = True      # for the search which has not started yet: the helper still ends the one before
            else:
                self.engines[self.final].send("stop")
        elif word == "ponderhit":
            self.engines[self.final].send("ponderhit")
        elif word == "isready" and self.busy():
            out("readyok")
        elif self.busy():
            self.pending.append(line)
        elif word == "uci":
            self.uci()
        elif word == "isready":
            self.isready()
        elif word == "setoption":
            self.setoption(line)
        elif word == "go":
            if not self.warm:
                self.isready()
            self.moves = {}
            self.sf.searching = self.lc0.searching = True
            # The helper only gets the moves to search, and rmob or the komi (without them it is normal chess): the rest
            # is about the time.
            words = line.split()
            only = words[words.index("searchmoves"):] if "searchmoves" in words else []
            if "komi" in words and "komi" not in only:
                only = words[words.index("komi"):][:2] + only
            if "rmob" in words:
                only = ["rmob"] + only
            for tag, engine in self.engines.items():
                engine.send(line if tag == self.final else " ".join(["go", "infinite"] + only))
            if self.stop_early:
                self.stop_early = False
                self.engines[self.final].send("stop")
        elif line:
            if word == "position":
                self.position = line
            self.both(line)
        return True

    # The number of the line among those of both. The first one is of the engine which gives the move.
    def number(self, tag, line):
        words = line.split()
        end = words.index("pv")
        own = int(words[words.index("multipv", 0, end) + 1]) if "multipv" in words[:end] else 1
        if tag == "SF":
            number = 1 if self.final == "SF" else self.lines
        else:
            number = own + (self.final == "SF")
        if "multipv" in words[:end]:
            words[words.index("multipv") + 1] = str(number)
        else:
            words[end:end] = ["multipv", str(number)]
        return " ".join(words)

    def answer(self, engine, line):
        if line is None:
            raise SystemExit(f"{engine.tag} stopped")
        if not line.startswith("bestmove"):
            if self.lines > 1 and line.startswith("info ") and " pv " in line and not line.startswith("info string"):
                # Not after the move was given: a program could take it for the next position.
                if self.engines[self.final].searching:
                    out(self.number(engine.tag, line))
            elif engine.tag == self.final and not line.startswith("info string"):
                out(line)
            elif line.startswith("info string"):
                out(line)
            elif line.startswith("info ") and " pv " in line:
                out(f"info string {engine.tag} {line[5:]}")
            return
        engine.searching = False
        self.moves[engine.tag] = line
        if engine.tag == self.final:
            for other in self.engines.values():
                if other.searching:
                    other.send("stop")
            out(line)
        else:
            out(f"info string {engine.tag} {line}")

    def run(self):
        running = True
        while running:
            tag, line = self.events.get()
            if tag == "GUI":
                running = self.command(line)
            else:
                self.answer(self.engines[tag], line)
                while running and self.pending and not self.busy():
                    running = self.command(self.pending.pop(0))

    def close(self):
        self.both("stop")
        self.both("quit")
        for engine in self.engines.values():
            try:
                engine.process.wait(10)
            except subprocess.TimeoutExpired:
                engine.process.kill()
        for side in ("sf", "lc0"):
            try:
                os.unlink(f"/dev/shm/duo-{self.name}.{side}")
            except FileNotFoundError:
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sf", required=True, help="command of Stockfish")
    parser.add_argument("--lc0", required=True, help="command of lc0")
    parser.add_argument("--unlinked", action="store_true", help="both search, but don't read each other's tables")
    duo = Duo(parser.parse_args())
    try:
        duo.run()
    finally:
        duo.close()


if __name__ == "__main__":
    main()
