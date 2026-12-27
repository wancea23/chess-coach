"""Local Stockfish: full Chess.com-style Game Review (10-class move ratings, accuracy, game rating,
opening book, deep plain-Romanian facts, Retry check, MultiPV analysis, and Play-from-here)."""
import atexit
import glob
import math
import os
import re
import shutil
import sys
import threading

import chess
import chess.engine

import facts as F

MATE = 10000

# Backwards-compatible aliases + full Chess.com 10-class map
CLASS_ORDER = (
    "brilliant",
    "great",
    "best",
    "excellent",
    "good",
    "book",
    "inaccuracy",
    "mistake",
    "miss",
    "blunder",
)

KIND_RO = {
    "brilliant": "Genială",
    "great": "Mutare cheie",
    "best": "Cea mai bună",
    "excellent": "Foarte bună",
    "good": "Bună",
    "book": "Teorie",
    "inaccuracy": "Imprecizie",
    "mistake": "Greșeală",
    "miss": "Ocazie ratată",
    "blunder": "Gafă",
}

KIND_GLYPH = {
    "brilliant": "!!",
    "great": "!",
    "best": "★",
    "excellent": "✓",
    "good": "✓",
    "book": "📖",
    "inaccuracy": "?!",
    "mistake": "?",
    "miss": "✕",
    "blunder": "??",
}

# Compact opening book (prefix of UCI moves -> (ECO, Opening Name))
OPENING_BOOK = {
    ("e2e4",): ("B00", "King's Pawn Opening"),
    ("d2d4",): ("A40", "Queen's Pawn Opening"),
    ("c2c4",): ("A10", "English Opening"),
    ("g1f3",): ("A04", "Réti Opening"),
    ("e2e3",): ("A00", "Van't Kruijs Opening"),
    ("e2e4", "e7e5"): ("C20", "King's Pawn Game"),
    ("e2e4", "e7e5", "g1f3"): ("C40", "King's Knight Opening"),
    ("e2e4", "e7e5", "g1f3", "b8c6"): ("C44", "King's Pawn Game"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4"): ("C50", "Italian Game"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5"): ("C50", "Italian Game: Giuoco Piano"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "c2c3"): ("C53", "Italian Game: Giuoco Piano"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5", "d2d3"): ("C50", "Italian Game: Giuoco Pianissimo"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"): ("C55", "Italian Game: Two Knights Defense"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "f3g5"): ("C57", "Italian Game: Knight Attack"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "f3g5", "d7d5"): ("C57", "Italian Game: Knight Attack"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6", "d2d3"): ("C55", "Italian Game: Modern Bishop's Opening"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"): ("C60", "Ruy Lopez"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6"): ("C70", "Ruy Lopez: Morphy Defense"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6"): ("C65", "Ruy Lopez: Berlin Defense"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4"): ("C45", "Scotch Game"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4", "e5d4"): ("C45", "Scotch Game"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "b1c3"): ("C46", "Three Knights Opening"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "b1c3", "g8f6"): ("C47", "Four Knights Game"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "b1c3", "f8c5"): ("C46", "Three Knights Opening"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "c2c3"): ("C44", "Ponziani Opening"),
    ("e2e4", "e7e5", "g1f3", "b8c6", "c2c3", "g8f6"): ("C44", "Ponziani Opening: Jaenisch Counterattack"),
    ("e2e4", "e7e5", "b1c3"): ("C25", "Vienna Game"),
    ("e2e4", "e7e5", "b1c3", "b8c6"): ("C25", "Vienna Game"),
    ("e2e4", "e7e5", "b1c3", "b8c6", "g1f3"): ("C46", "Three Knights Opening"),
    ("e2e4", "e7e5", "f1c4"): ("C23", "Bishop's Opening"),
    ("e2e4", "e7e5", "f2f4"): ("C30", "King's Gambit"),
    ("e2e4", "e7e5", "g1f3", "g8f6"): ("C42", "Petrov's Defense"),
    ("e2e4", "e7e5", "g1f3", "d7d6"): ("C41", "Philidor Defense"),
    ("e2e4", "c7c5"): ("B20", "Sicilian Defense"),
    ("e2e4", "c7c5", "g1f3"): ("B27", "Sicilian Defense"),
    ("e2e4", "c7c5", "g1f3", "d7d6"): ("B50", "Sicilian Defense"),
    ("e2e4", "c7c5", "g1f3", "b8c6"): ("B30", "Sicilian Defense: Old Sicilian"),
    ("e2e4", "c7c5", "g1f3", "e7e6"): ("B40", "Sicilian Defense: French Variation"),
    ("e2e4", "c7c5", "b1c3"): ("B23", "Sicilian Defense: Closed"),
    ("e2e4", "e7e6"): ("C00", "French Defense"),
    ("e2e4", "e7e6", "d2d4"): ("C00", "French Defense"),
    ("e2e4", "e7e6", "d2d4", "d7d5"): ("C00", "French Defense"),
    ("e2e4", "e7e6", "g1f3"): ("C00", "French Defense: Knight Variation"),
    ("e2e4", "c7c6"): ("B10", "Caro-Kann Defense"),
    ("e2e4", "c7c6", "d2d4"): ("B12", "Caro-Kann Defense"),
    ("e2e4", "c7c6", "d2d4", "d7d5"): ("B12", "Caro-Kann Defense"),
    ("e2e4", "c7c6", "d2d4", "d7d5", "b1c3"): ("B15", "Caro-Kann Defense"),
    ("e2e4", "c7c6", "d2d4", "d7d5", "e4e5"): ("B12", "Caro-Kann Defense: Advance Variation"),
    ("e2e4", "d7d5"): ("B01", "Scandinavian Defense"),
    ("e2e4", "d7d5", "e4d5"): ("B01", "Scandinavian Defense"),
    ("e2e4", "d7d5", "e4d5", "d8d5"): ("B01", "Scandinavian Defense: Mieses-Kotroc"),
    ("e2e4", "d7d6"): ("B07", "Pirc Defense"),
    ("e2e4", "g7g6"): ("B06", "Modern Defense"),
    ("d2d4", "d7d5"): ("D00", "Queen's Pawn Game"),
    ("d2d4", "d7d5", "c2c4"): ("D06", "Queen's Gambit"),
    ("d2d4", "d7d5", "c2c4", "e7e6"): ("D30", "Queen's Gambit Declined"),
    ("d2d4", "d7d5", "c2c4", "c7c6"): ("D10", "Slav Defense"),
    ("d2d4", "d7d5", "c2c4", "d5c4"): ("D20", "Queen's Gambit Accepted"),
    ("d2d4", "d7d5", "c1f4"): ("D00", "London System"),
    ("d2d4", "d7d5", "g1f3", "g8f6", "c1f4"): ("D02", "London System"),
    ("d2d4", "g8f6"): ("A45", "Indian Defense"),
    ("d2d4", "g8f6", "c2c4", "g7g6"): ("E60", "King's Indian Defense"),
    ("d2d4", "g8f6", "c1f4"): ("A45", "London System"),
    ("d2d4", "e7e6"): ("A40", "Horwitz Defense"),
    ("d2d4", "e7e6", "e2e4"): ("C00", "French Defense"),
}


def find_stockfish():
    p = os.environ.get("STOCKFISH_PATH")
    if p and os.path.isfile(p):
        return p
    hits = glob.glob(os.path.expandvars(r"%LOCALAPPDATA%\stockfish\**\stockfish*.exe"), recursive=True)
    if hits:
        return sorted(hits)[0]
    w = shutil.which("stockfish")
    if w:
        return w
    for cand in ("/usr/games/stockfish", "/usr/bin/stockfish", "/usr/local/bin/stockfish"):
        if os.path.isfile(cand):
            return cand
    raise RuntimeError("Stockfish nu a fost găsit: pune-l în %LOCALAPPDATA%\\stockfish sau setează STOCKFISH_PATH.")


class Engine:
    """One shared Stockfish process; a lock serialises calls so chat/play interleave cleanly with game analysis."""

    def __init__(self):
        self._eng = None
        self._name = None
        self._closed = False
        self._lock = threading.Lock()
        self._skill = 20
        self._cache = {}

    def is_closed(self):
        return self._closed

    def reopen(self):
        with self._lock:
            self._closed = False

    def _kill_eng(self, eng, force=False):
        if eng is None:
            return
        try:
            if not force:
                if eng.timeout is None or eng.timeout > 2.0:
                    eng.timeout = 2.0
                eng.quit()
        except Exception:
            force = True
        if force:
            try:
                transport = getattr(eng, "transport", None)
                loop = getattr(getattr(eng, "protocol", None), "loop", None)
                if transport is not None and transport.get_returncode() is None and loop is not None and not loop.is_closed():
                    loop.call_soon_threadsafe(transport.kill)
            except Exception:
                pass
        try:
            eng.close()
        except Exception:
            pass

    @staticmethod
    def _stockfish_opts():
        threads = int(os.environ.get("STOCKFISH_THREADS") or max(1, min(4, (os.cpu_count() or 2) - 2)))
        hash_mb = int(os.environ.get("STOCKFISH_HASH") or 64)
        return threads, hash_mb

    def _start(self):
        kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
        eng = chess.engine.SimpleEngine.popen_uci(find_stockfish(), **kw)
        try:
            threads, hash_mb = self._stockfish_opts()
            eng.configure({"Threads": threads, "Hash": hash_mb})
            self._skill = 20
            self._name = (eng.id or {}).get("name") or "Stockfish"
        except Exception:
            self._kill_eng(eng)
            raise
        self._eng = eng

    def info(self):
        with self._lock:
            if self._closed:
                raise RuntimeError("Motorul Stockfish este oprit.")
            if self._eng is None:
                self._start()
            threads, hash_mb = self._stockfish_opts()
            return {"name": self._name or "Stockfish", "threads": threads, "hash_mb": hash_mb}

    def _ensure_skill(self, skill):
        if self._eng is None:
            return
        if skill != self._skill:
            try:
                self._eng.configure({"Skill Level": int(skill)})
                self._skill = int(skill)
            except Exception:
                pass

    def analyse(self, board, depth=14, time=None, multipv=1):
        if not board.is_valid():
            raise ValueError("Poziție ilegală.")
        ck = (board.fen(), int(depth), int(multipv))
        with self._lock:
            if not self._closed and self._eng is not None and ck in self._cache:
                return [dict(x) for x in self._cache[ck]]
            for attempt in (1, 2):
                if self._closed:
                    raise RuntimeError("Motorul Stockfish este oprit.")
                try:
                    if self._eng is None:
                        self._start()
                    self._ensure_skill(20)
                    infos = self._eng.analyse(board, chess.engine.Limit(depth=depth, time=time), multipv=multipv)
                    if not infos:
                        raise chess.engine.EngineError("Răspuns gol de la Stockfish.")
                    res = [norm(i) for i in infos]
                    self._cache[ck] = res
                    if len(self._cache) > 256:
                        self._cache.pop(next(iter(self._cache)))
                    return [dict(x) for x in res]
                except (chess.engine.EngineTerminatedError, chess.engine.EngineError, OSError):
                    self.close_unlocked()
                    if self._closed:
                        raise RuntimeError("Motorul Stockfish este oprit.")
                    if attempt == 2:
                        raise

    def play_move(self, board, skill=20, depth=12, time=0.45):
        if not board.is_valid():
            raise ValueError("Poziție ilegală.")
        with self._lock:
            for attempt in (1, 2):
                if self._closed:
                    raise RuntimeError("Motorul Stockfish este oprit.")
                try:
                    if self._eng is None:
                        self._start()
                    sk = max(0, min(20, int(skill)))
                    self._ensure_skill(sk)
                    lim = chess.engine.Limit(depth=min(depth, 5 + sk // 2), time=time)
                    res = self._eng.play(board, lim)
                    self._ensure_skill(20)
                    return res.move
                except (chess.engine.EngineTerminatedError, chess.engine.EngineError, OSError):
                    self.close_unlocked()
                    if self._closed:
                        raise RuntimeError("Motorul Stockfish este oprit.")
                    if attempt == 2:
                        raise

    def close_unlocked(self):
        eng, self._eng = self._eng, None
        self._skill = 20
        self._cache.clear()
        self._kill_eng(eng)

    def close(self):
        with self._lock:
            self.close_unlocked()

    def shutdown(self):
        self._closed = True
        if self._lock.acquire(timeout=2.0):
            try:
                self.close_unlocked()
            finally:
                self._lock.release()
        else:
            eng, self._eng = self._eng, None
            self._kill_eng(eng, force=True)


ENGINE = Engine()
atexit.register(ENGINE.shutdown)


def norm(info):
    s = info.get("score")
    w = s.white() if s else chess.engine.Cp(0)
    return {"cp": w.score(mate_score=MATE), "mate": w.mate(), "pv": info.get("pv", [])}


def terminal_eval(board):
    if board.is_checkmate():
        return {"cp": -MATE if board.turn == chess.WHITE else MATE, "mate": 0, "pv": []}
    return {"cp": 0, "mate": None, "pv": []}


def pov(cp, player):
    return cp if player == chess.WHITE else -cp


def win_chance(cp):
    """Lichess/Chess.com expected-points mapping: centipawns -> [-1, 1]."""
    x = max(-500.0, min(500.0, -0.00368208 * cp))
    return 2 / (1 + math.exp(x)) - 1


def win_prob(cp):
    """Centipawns -> expected score in [0, 100]."""
    return 50.0 + 50.0 * win_chance(cp)


def move_accuracy(wp_before, wp_after):
    """Chess.com/Lichess CAPS-style per-move accuracy in [0, 100]."""
    loss = max(0.0, wp_before - wp_after)
    if loss <= 0.15:
        return 100.0
    acc = 103.1668 * math.exp(-0.04354 * loss) - 3.1669
    return max(0.0, min(100.0, acc))


def fmt_eval(cp, mate, player):
    if mate is not None:
        if mate == 0:
            return f"mat pe tablă, câștigă {'jucătorul' if pov(cp, player) > 0 else 'adversarul'}"
        m = pov(mate, player)
        return f"mat în {abs(m)} pentru {'jucător' if m > 0 else 'adversar'}"
    v = pov(cp, player) / 100
    return f"{v:+.1f}"


def fmt_short(cp, mate, player):
    if mate is not None:
        if mate == 0:
            return "1-0" if cp > 0 else "0-1"
        m = pov(mate, player)
        return f"M{m}" if m > 0 else f"-M{-m}"
    return f"{pov(cp, player) / 100:+.1f}"


def fmt_white_bar(cp, mate):
    """Eval bar label from White POV (Chess.com style: 0.0, 1.4, M3)."""
    if mate is not None:
        if mate == 0:
            return "1-0" if cp > 0 else "0-1"
        return f"M{abs(mate)}"
    return f"{abs(cp) / 100:.1f}"


def detect_opening(moves, headers=None):
    """Return (book_plies_count, eco_code, opening_name)."""
    uci_seq = tuple(m.uci() for m in moves[:16])
    book_plies = 0
    eco = (headers or {}).get("ECO", "") if headers else ""
    name = (headers or {}).get("Opening", "") if headers else ""
    if not name and headers:
        ecourl = headers.get("ECOUrl", "") or ""
        if "/openings/" in ecourl:
            slug = ecourl.split("/openings/", 1)[1].split("?")[0].strip("/")
            # Strip trailing move tokens like -3...Nf6-4.Ng5
            slug = re.sub(r"-\d+\.{1,3}.*$", "", slug)
            name = slug.replace("-", " ").strip()
    for n in range(1, len(uci_seq) + 1):
        hit = OPENING_BOOK.get(uci_seq[:n])
        if hit:
            book_plies = n
            if not eco:
                eco = hit[0]
            if not name:
                name = hit[1]
    return book_plies, eco, name or "Deschidere standard"


# ---------- full game pass ----------

def evaluate_game(game, depth, progress=None):
    """Per position (0 = start, k = after k plies): white-POV eval, best move, second-best eval, pv."""
    nodes = list(game.mainline())
    pgn_evals = [n.eval() for n in nodes]
    board = game.board()
    total = len(nodes) + 1
    out = []
    eval_slice = pgn_evals[:-1] if len(pgn_evals) > 1 else pgn_evals
    if nodes and all(e is not None for e in eval_slice):
        out.append({"cp": 20, "mate": None, "best": None, "second": None, "pv": []})
        for n, e in zip(nodes, pgn_evals):
            board.push(n.move)
            if board.is_game_over():
                t = terminal_eval(board)
                out.append({"cp": t["cp"], "mate": t["mate"], "best": None, "second": None, "pv": []})
            elif e is not None:
                w = e.white()
                out.append({"cp": w.score(mate_score=MATE), "mate": w.mate(), "best": None, "second": None, "pv": []})
            else:
                out.append({"cp": out[-1]["cp"], "mate": None, "best": None, "second": None, "pv": []})
        return out, "lichess"
    for k in range(total):
        if ENGINE.is_closed():
            raise RuntimeError("Analiza a fost oprită.")
        if board.is_game_over():
            t = terminal_eval(board)
            out.append({"cp": t["cp"], "mate": t["mate"], "best": None, "second": None, "pv": []})
        else:
            infos = ENGINE.analyse(board, depth=depth, time=0.55, multipv=2)
            top = infos[0]
            out.append({
                "cp": top["cp"],
                "mate": top["mate"],
                "best": top["pv"][0] if top["pv"] else None,
                "second": infos[1]["cp"] if len(infos) > 1 else None,
                "pv": top["pv"][:8],
            })
        if progress:
            progress(0.75 * (k + 1) / total, f"Stockfish analizează: mutarea {k + 1}/{total}")
        if k < len(nodes):
            board.push(nodes[k].move)
    return out, f"Stockfish d{depth}"


# ---------- 10-class Chess.com move classifier ----------

def _is_real_sacrifice(board, mv):
    """True if moving a non-pawn leaves a piece capturable with negative immediate SEE (sacrifice)."""
    p = board.piece_at(mv.from_square)
    if p is None or p.piece_type in (chess.PAWN, chess.KING):
        return False
    if board.is_capture(mv) and F.see_move(board, mv) >= 0:
        return False
    after = board.copy(stack=False)
    after.push(mv)
    # Track the same piece across its move, including a hanging piece
    # that merely changed squares without escaping the attack.
    hanging = {d["camp"] for d in F.pieces_in_danger(board, board.turn)}
    for danger in F.pieces_in_danger(after, board.turn):
        square = danger["camp"]
        origin = chess.square_name(mv.from_square) if square == chess.square_name(mv.to_square) else square
        if origin not in hanging and danger["valoare_pierduta"] >= 2:
            return True
    return False


def classify_ply(board, mv, e0, e1, prev_move, prev_drop, is_book):
    """Classify a single move into one of Chess.com's 10 Game Review categories."""
    mover = board.turn
    before_cp = pov(e0["cp"], mover)
    after_cp = pov(e1["cp"], mover)
    wp_before = win_prob(before_cp)
    wp_after = win_prob(after_cp)
    wp_loss = max(0.0, wp_before - wp_after)  # 0..100 scale (0.05 win_chance = 2.5 wp)
    drop = win_chance(before_cp) - win_chance(after_cp)  # -2..+2 scale

    best_mv = e0.get("best")
    is_best = best_mv == mv
    second_cp = pov(e0["second"], mover) if e0.get("second") is not None else None
    gap = (win_chance(before_cp) - win_chance(second_cp)) if second_cp is not None else 0.0
    recapture = prev_move is not None and board.is_capture(mv) and mv.to_square == prev_move.to_square

    mate_before = e0["mate"] is not None and pov(e0["mate"], mover) > 0
    mate_after = e1["mate"] is not None and pov(e1["mate"], mover) > 0

    if is_book and wp_loss <= 6.0:
        return "book", wp_loss, drop

    # Brilliant: top / near-top move, real sacrifice, not already crushing, not losing
    if wp_loss <= 1.5 and after_cp >= -50 and before_cp < 500 and not recapture and _is_real_sacrifice(board, mv):
        return "brilliant", wp_loss, drop

    # Great: only good move (big gap to 2nd best) that saves or swings the game
    if (is_best or wp_loss <= 1.0) and second_cp is not None and gap >= 0.22 and win_chance(before_cp) < 0.90 and not recapture:
        return "great", wp_loss, drop

    # Best: engine top choice or virtually zero loss
    if is_best or wp_loss <= 0.6:
        return "best", wp_loss, drop

    # Blunder: massive expected-points drop or missing forced mate into losing/equal
    if drop >= 0.25 or wp_loss >= 15.0 or (mate_before and not mate_after and after_cp < 200):
        # Distinguish Miss vs Blunder: if opponent JUST blundered or we had a forced mate/winning tactic and kept a playable position (didn't hang our own stuff into losing)
        if (mate_before and after_cp >= 0) or (prev_drop >= 0.20 and after_cp >= -50 and before_cp >= 150):
            return "miss", wp_loss, drop
        return "blunder", wp_loss, drop

    # Miss: missed punishing a fresh opponent blunder or missed a clear winning tactic while staying roughly equal
    if (prev_drop >= 0.20 and drop >= 0.14 and after_cp >= -80) or (mate_before and not mate_after):
        return "miss", wp_loss, drop

    # Mistake
    if drop >= 0.14 or wp_loss >= 8.5 or (before_cp - after_cp >= 150 and abs(before_cp) < 500):
        return "mistake", wp_loss, drop

    # Inaccuracy
    if drop >= 0.07 or wp_loss >= 4.5:
        return "inaccuracy", wp_loss, drop

    # Excellent vs Good
    if wp_loss <= 2.0:
        return "excellent", wp_loss, drop
    return "good", wp_loss, drop


def _best_reply_threat_sentence(board, mv, after, mover, after_best_mv, allowed):
    if after_best_mv is not None and after_best_mv in after.legal_moves:
        rf = F.detect_fork_after(after, after_best_mv)
        if rf:
            threat = F.format_fork_threat(after, after_best_mv, rf)
            return f"{threat[0].upper()}{threat[1:]}."
        if after.is_capture(after_best_mv):
            gain = F.see_move(after, after_best_mv)
            equal_recapture = (
                after_best_mv.to_square == mv.to_square
                and board.is_capture(mv)
                and F._captured_value(board, mv) >= gain
            )
            if gain > 0 and not equal_recapture:
                reply_ro = F.move_to_ro(after, after_best_mv, short=True)
                return f"{F.SIDE_ART[not mover]} poate răspunde cu «{reply_ro}», câștigând material."
            if equal_recapture:
                return None
    if allowed:
        threat = allowed[0]
        return f"{threat[0].upper()}{threat[1:]}."
    return None


def _instant_coach_comment(board, mv, cls, best_mv, best_ro, e0, e1, actual_follow, mover, player=None):
    """Keep actual play separate from tactical possibilities and engine suggestions."""
    own = player is None or mover == player
    who = "Tu" if own else F.SIDE_ART[mover]
    facts = F.move_facts(board, mv, mover)
    ro = F.move_to_ro(board, mv, short=True).split(" (șah")[0]
    if board.is_castling(mv):
        action = f"{'ai făcut' if own else 'a făcut'} {ro}"
    elif board.is_capture(mv):
        piece, _, victim = ro.partition(" ia ")
        action = f"{'ai luat' if own else 'a luat'} {victim} cu {piece.lower()}"
    else:
        action = f"{'ai mutat' if own else 'a mutat'} {ro.lower()}"
    sentences = [f"{who} {action}."]
    after = board.copy(stack=False)
    after.push(mv)
    if after.is_checkmate():
        return f"{sentences[0]} Șah-mat!"
    if after.is_check():
        sentences[0] = f"{who} {action} și {'ai dat' if own else 'a dat'} șah."

    error = cls in ("inaccuracy", "mistake", "miss", "blunder")
    raw_after_best = e1["pv"][0] if (isinstance(e1, dict) and e1.get("pv")) else None
    after_best_mv = raw_after_best if (raw_after_best and raw_after_best in after.legal_moves) else None
    fork = facts["furculita_creata"]
    allowed = facts["furculite_permise_adversarului"]
    if fork:
        sentences.append(f"{fork[0].upper()}{fork[1:]}.")
    reply_fork = actual_follow.get("furculita_la_raspuns")
    if reply_fork:
        sentences.append(f"În partidă, {reply_fork}.")
    elif facts["mat_imediat_pentru_adversar"]:
        sentences.append(f"{F.SIDE_ART[not mover]} poate da mat imediat.")
    elif error:
        threat_sent = _best_reply_threat_sentence(board, mv, after, mover, after_best_mv, allowed)
        if threat_sent:
            sentences.append(threat_sent)

    # actual_follow is relative to the reviewed player, even on opponent plies.
    losses = actual_follow.get("piese_pierdute_de_jucator_in_partida" if own
                               else "piese_capturate_de_jucator_in_partida", [])
    major = next((item for name in ("regina", "tura") for item in losses if item.startswith(name)), None)
    if major:
        verb = "ai pierdut" if own else f"{who.lower()} a pierdut"
        when = "Apoi" if reply_fork else "În partidă"
        sentences.append(f"{when}, {verb} {major}.")
    elif fork:
        wins = actual_follow.get("piese_capturate_de_jucator_in_partida" if own
                                 else "piese_pierdute_de_jucator_in_partida", [])
        taken = next((piece for piece in wins if piece in fork and piece.startswith(("regina", "tura"))), None)
        if taken:
            sentences.append(f"În partidă, {'ai luat' if own else who.lower() + ' a luat'} {taken}.")
    if len(sentences) == 1:
        dangers = facts["piese_noi_in_pericol_pentru_cine_a_mutat"]
        if error and dangers:
            sentences.append(f"{F.SIDE_ART[not mover]} poate lua {dangers[0]['piesa']}.")
        elif error and facts["aparare_pierduta"]:
            reason = facts["aparare_pierduta"][0]
            sentences.append(f"{reason[0].upper()}{reason[1:]}.")
        elif not error:
            sentences.append({
                "book": "Este o mutare cunoscută în această deschidere.",
                "brilliant": "Sacrificiul de material păstrează o poziție bună.",
                "great": "O mutare cheie. Celelalte variante sunt mult mai slabe.",
                "best": "Este cea mai bună mutare din poziție.",
                "excellent": "O mutare foarte bună, aproape de prima alegere a motorului.",
                "good": "O mutare bună.",
            }[cls])
    if error and best_ro and best_mv != mv:
        sentences.append(f"O alegere mai bună era „{best_ro}”.")
    return " ".join(sentences)


def _phase_rating(accs):
    """Map average phase accuracy to a Chess.com-style badge."""
    if not accs:
        return "none"
    avg = sum(accs) / len(accs)
    if avg >= 88:
        return "best"
    if avg >= 76:
        return "excellent"
    if avg >= 62:
        return "good"
    if avg >= 45:
        return "inaccuracy"
    return "blunder"


def _estimate_game_rating(acc, opp_rating=None, my_rating=None):
    """Chess.com-style estimated performance rating (rounded to nearest 50, 100..3000)."""
    base = my_rating or opp_rating or 600
    # Blend accuracy curve with opponent/player level (like Chess.com's Game Rating)
    acc_elo = 100 + (acc / 100.0) ** 1.65 * 2200
    est = 0.65 * acc_elo + 0.35 * base
    est = max(100, min(3000, est))
    return int(round(est / 50.0) * 50)


# ---------- critical moments (backwards-compatible + Chess.com Key Moments) ----------

def find_moments(game, evals, player, max_errors=6, max_great=2):
    board = game.board()
    cands = []
    prev_move = None
    for k, node in enumerate(game.mainline()):
        mv = node.move
        if board.turn == player and k + 1 < len(evals):
            e0, e1 = evals[k], evals[k + 1]
            before, after = pov(e0["cp"], player), pov(e1["cp"], player)
            drop = win_chance(before) - win_chance(after)
            is_best = e0.get("best") == mv
            kind = None
            if not is_best:
                if drop >= 0.3:
                    kind = "blunder"
                elif drop >= 0.2:
                    kind = "mistake"
                elif drop >= 0.1:
                    kind = "inaccuracy"
                mate_before = e0["mate"] is not None and pov(e0["mate"], player) > 0
                mate_after = e1["mate"] is not None and pov(e1["mate"], player) > 0
                if mate_before and not mate_after and kind in (None, "inaccuracy"):
                    kind = "mistake"
                if before - after >= 150 and abs(before) < 500 and kind in (None, "inaccuracy"):
                    kind = "mistake"
            elif e0.get("second") is not None and win_chance(before) < 0.9:
                gap = win_chance(before) - win_chance(pov(e0["second"], player))
                recapture = prev_move is not None and board.is_capture(mv) and mv.to_square == prev_move.to_square
                if gap >= 0.25 and not recapture:
                    kind, drop = "great", gap
            if kind:
                cands.append({"k": k, "kind": kind, "drop": drop})
        prev_move = mv
        board.push(mv)
    errors = sorted([c for c in cands if c["kind"] in ("blunder", "mistake")], key=lambda c: -c["drop"])[:max_errors]
    if len(errors) < 5:
        errors += sorted([c for c in cands if c["kind"] == "inaccuracy"], key=lambda c: -c["drop"])[:5 - len(errors)]
    great = sorted([c for c in cands if c["kind"] == "great"], key=lambda c: -c["drop"])[:max_great]
    return sorted(errors + great, key=lambda c: c["k"])


def deep_ply_bundle(game_moves, start_board, k, cls, evals, player, depth):
    """Build deep engine continuation + verified plain-Romanian facts for ANY ply `k`."""
    board = start_board.copy(stack=False)
    for mv in game_moves[:k]:
        board.push(mv)
    played = game_moves[k]
    mover = board.turn
    infos = ENGINE.analyse(board, depth=depth + 3, time=1.2, multipv=2)
    best_pv = F.trim_pv(board, infos[0]["pv"], min_plies=6, max_plies=10)
    alt_pv = F.trim_pv(board, infos[1]["pv"], min_plies=6, max_plies=10) if len(infos) > 1 else []

    after = board.copy(stack=False)
    after.push(played)
    reply = [] if after.is_game_over() else ENGINE.analyse(after, depth=depth + 3, time=1.2)[0]["pv"]
    played_pv = F.trim_pv(board, [played] + reply, min_plies=6, max_plies=10)
    played_line, played_steps = F.line_facts(board, played_pv, player)
    alt_line, alt_steps = F.line_facts(board, alt_pv, player)
    best_line, best_steps = F.line_facts(board, best_pv, player)
    actual_follow = F.actual_game_follow(board, game_moves[k:], player, max_plies=2 if cls == "book" else 6)

    best_mv = best_pv[0] if best_pv else None
    alt_mv = alt_pv[0] if alt_pv else None
    e0, e1 = evals[k], evals[k + 1]

    sheet = {
        "cine_a_mutat": F.SIDE[mover],
        "jucatorul_analizat_joaca_cu": F.SIDE[player],
        "mutarea_nr": f"{board.fullmove_number}{'.' if mover == chess.WHITE else '...'}",
        "tip_moment": KIND_RO.get(cls, cls),
        "mutarea_jucata_san": board.san(played),
        "evaluari_din_perspectiva": F.SIDE[player],
        "mutarea_jucata_romana": F.move_to_ro(board, played),
        "evaluare_inainte": fmt_eval(e0["cp"], e0["mate"], player),
        "evaluare_dupa_mutarea_jucata": fmt_eval(e1["cp"], e1["mate"], player),
        "evaluare_cu_cea_mai_buna_mutare": fmt_eval(infos[0]["cp"], infos[0]["mate"], player),
        "ce_s_a_intamplat_in_partida_reala": actual_follow,
        "refutarea_sau_continuarea_engine": played_line,
        "pozitia_inainte": F.position_facts(board, player),
        "ce_schimba_mutarea_jucata": F.move_facts(board, played, mover),
    }
    sheet["mutarea_buna_romana"] = F.move_to_ro(board, best_mv) if best_mv else None
    sheet["mutarea_buna_san"] = board.san(best_mv) if best_mv else None
    sheet["continuarea_dupa_mutarea_buna"] = best_line
    if alt_mv:
        sheet["a_doua_varianta"] = F.move_to_ro(board, alt_mv)
        sheet["varianta_alternativa"] = alt_line
        sheet["evaluare_cu_a_doua_mutare"] = fmt_eval(infos[1]["cp"], infos[1]["mate"], player)
    if best_mv and best_mv != played:
        sheet["ce_face_mutarea_buna"] = F.move_facts(board, best_mv, mover)

    key_sqs = {played.to_square}
    if best_mv:
        key_sqs.add(best_mv.to_square)
    if len(played_pv) > 1:
        key_sqs.add(played_pv[1].to_square)
    sheet["campuri_cheie"] = [F.square_report(board, s) for s in sorted(key_sqs)]

    return {
        "k": k,
        "kind": cls,
        "label": KIND_RO.get(cls, cls),
        "glyph": KIND_GLYPH.get(cls, ""),
        "move_label": f"{sheet['mutarea_nr']} {sheet['mutarea_jucata_san']}",
        "move_ro": F.move_to_ro(board, played, short=True),
        "played_san": sheet["mutarea_jucata_san"],
        "best_san": board.san(best_mv) if best_mv else None,
        "best_ro": F.move_to_ro(board, best_mv, short=True) if best_mv else None,
        "best_uci": best_mv.uci() if best_mv else None,
        "fen": board.fen(),
        "eval_before": fmt_short(e0["cp"], e0["mate"], mover),
        "eval_after": fmt_short(e1["cp"], e1["mate"], mover),
        "arrows": {
            "played": [chess.square_name(played.from_square), chess.square_name(played.to_square)],
            "best": [chess.square_name(best_mv.from_square), chess.square_name(best_mv.to_square)]
            if best_mv and best_mv != played else None,
        },
        "played_steps": played_steps,
        "best_steps": best_steps,
        "alt_steps": alt_steps,
        "facts": sheet,
    }


def deep_moment(game_moves, start_board, cand, evals, player, depth):
    return deep_ply_bundle(game_moves, start_board, cand["k"], cand["kind"], evals, player, depth)


def analyse(game, player, depth=14, progress=None, cached_evals=None):
    if cached_evals:
        evals, eval_source = cached_evals
    else:
        evals, eval_source = evaluate_game(game, depth, progress)

    moves = [n.move for n in game.mainline()]
    start = game.board()
    headers = dict(game.headers)
    book_plies, eco, opening_name = detect_opening(moves, headers)

    # Classify EVERY ply (both White and Black), compute accuracy & summary table
    board = start.copy(stack=False)
    plies = []
    counts = {
        "white": {c: 0 for c in CLASS_ORDER},
        "black": {c: 0 for c in CLASS_ORDER},
    }
    accs = {"white": [], "black": []}
    phase_accs = {
        "white": {"opening": [], "middlegame": [], "endgame": []},
        "black": {"opening": [], "middlegame": [], "endgame": []},
    }
    prev_move = None
    prev_drop = 0.0
    total_plies = len(moves)

    for k, mv in enumerate(moves):
        mover = board.turn
        side_key = "white" if mover == chess.WHITE else "black"
        e0, e1 = evals[k], evals[k + 1]
        is_book = k < book_plies
        cls, wp_loss, drop = classify_ply(board, mv, e0, e1, prev_move, prev_drop, is_book)
        counts[side_key][cls] += 1

        before_cp = pov(e0["cp"], mover)
        after_cp = pov(e1["cp"], mover)
        m_acc = 100.0 if is_book else move_accuracy(win_prob(before_cp), win_prob(after_cp))
        accs[side_key].append(m_acc)

        # Rough phase bucketing (Opening <= ply 16, Endgame <= 14 total non-pawn material or last 25%)
        mat = F.material(board)
        non_pawn_mat = sum(F.VAL[p.piece_type] for p in board.piece_map().values() if p.piece_type != chess.PAWN)
        if k < max(12, book_plies):
            phase = "opening"
        elif non_pawn_mat <= 24 or (total_plies > 24 and k >= int(total_plies * 0.72)):
            phase = "endgame"
        else:
            phase = "middlegame"
        phase_accs[side_key][phase].append(m_acc)

        best_mv = e0.get("best")
        best_san = board.san(best_mv) if best_mv and best_mv in board.legal_moves else None
        best_ro = F.move_to_ro(board, best_mv, short=True) if best_mv and best_mv in board.legal_moves else None
        best_uci = best_mv.uci() if best_mv and best_mv in board.legal_moves else None

        san = board.san(mv)
        ro = F.move_to_ro(board, mv, short=True)
        fen_before = board.fen()
        actual_follow = F.actual_game_follow(board, moves[k:], player, max_plies=2 if is_book else 4)
        coach_short = _instant_coach_comment(board, mv, cls, best_mv, best_ro, e0, e1, actual_follow, mover, player)

        # Quick lightweight preview steps from first pass PV (refined for key moments below)
        pv_moves = e0.get("pv") or []
        quick_best_steps = F.line_to_ro_steps(board, pv_moves[:6]) if pv_moves else []

        board.push(mv)
        fen_after = board.fen()
        plies.append({
            "k": k,
            "san": san,
            "uci": mv.uci(),
            "ro": ro,
            "from_sq": chess.square_name(mv.from_square),
            "to_sq": chess.square_name(mv.to_square),
            "color": side_key,
            "move_no": (k // 2) + 1,
            "fen_before": fen_before,
            "fen": fen_after,
            "cls": cls,
            "label": KIND_RO[cls],
            "glyph": KIND_GLYPH[cls],
            "tag": KIND_GLYPH[cls] if cls in ("blunder", "mistake", "inaccuracy", "great", "brilliant", "miss") else None,
            "eval_white": fmt_white_bar(e1["cp"], e1["mate"]),
            "eval_white_signed": fmt_short(e1["cp"], e1["mate"], chess.WHITE),
            "eval_player": fmt_short(e1["cp"], e1["mate"], player),
            "cp_white": max(-1000, min(1000, e1["cp"])),
            "mate_white": e1["mate"],
            "best_uci": best_uci,
            "best_san": best_san,
            "best_ro": best_ro,
            "captured": F.captured_pieces(board),
            "coach_short": coach_short,
            "quick_best_steps": quick_best_steps,
            "drop": round(drop, 3),
            "is_key": False,
            "moment_idx": None,
        })
        prev_move = mv
        prev_drop = drop

    # Select key moments (for player + biggest opponent blunders so Review walks through the key turns)
    cands = find_moments(game, evals, player, max_errors=6, max_great=2)
    # Also ensure any brilliant/miss by player is included if space allows
    cand_ks = {c["k"] for c in cands}
    for p in plies:
        if p["color"] == ("white" if player == chess.WHITE else "black") and p["cls"] in ("brilliant", "miss"):
            if p["k"] not in cand_ks and len(cands) < 10:
                cands.append({"k": p["k"], "kind": p["cls"], "drop": p["drop"]})
                cand_ks.add(p["k"])
    cands.sort(key=lambda c: c["k"])

    moments = []
    for i, c in enumerate(cands):
        if ENGINE.is_closed():
            raise RuntimeError("Analiza a fost oprită.")
        if progress:
            progress(0.75 + 0.25 * i / max(1, len(cands)), f"Pregătesc explicațiile: momentul {i + 1}/{len(cands)}")
        k = c["k"]
        p = plies[k]
        m = deep_ply_bundle(moves, start, k, p["cls"], evals, player, depth)
        moments.append(m)
        p.update(is_key=True, moment_idx=i, played_steps=m["played_steps"],
                 best_steps=m["best_steps"], alt_steps=m["alt_steps"])
        if m["best_uci"] and m["best_uci"] != p["best_uci"]:
            for field in ("best_san", "best_ro", "best_uci"):
                p[field] = m[field]
            before = chess.Board(p["fen_before"])
            follow = F.actual_game_follow(before, moves[k:], player, max_plies=2 if p["cls"] == "book" else 4)
            p["coach_short"] = _instant_coach_comment(
                before, moves[k], p["cls"], chess.Move.from_uci(p["best_uci"]), p["best_ro"],
                evals[k], evals[k + 1], follow, before.turn, player,
            )

    def _avg_acc(arr):
        if not arr:
            return 100.0
        # Slight harmonic blend to penalize big blunders realistically like Chess.com
        mean = sum(arr) / len(arr)
        low_vals = sorted(arr)[:max(1, len(arr) // 3)]
        low_mean = sum(low_vals) / len(low_vals)
        return round(max(0.0, min(100.0, 0.72 * mean + 0.28 * low_mean)), 1)

    w_acc = _avg_acc(accs["white"])
    b_acc = _avg_acc(accs["black"])
    try:
        w_elo = int(headers.get("WhiteElo") or 0) or None
    except ValueError:
        w_elo = None
    try:
        b_elo = int(headers.get("BlackElo") or 0) or None
    except ValueError:
        b_elo = None

    summary = {
        "accuracy": {"white": w_acc, "black": b_acc},
        "game_rating": {
            "white": _estimate_game_rating(w_acc, b_elo, w_elo),
            "black": _estimate_game_rating(b_acc, w_elo, b_elo),
        },
        "counts": counts,
        "phases": {
            "white": {ph: _phase_rating(v) for ph, v in phase_accs["white"].items()},
            "black": {ph: _phase_rating(v) for ph, v in phase_accs["black"].items()},
        },
        "opening": {"eco": eco, "name": opening_name, "book_plies": book_plies},
    }

    curve = [max(-1000, min(1000, pov(e["cp"], player))) for e in evals]
    white_curve = [max(-1000, min(1000, e["cp"])) for e in evals]
    labels = [fmt_short(e["cp"], e["mate"], player) for e in evals]
    white_labels = [fmt_short(e["cp"], e["mate"], chess.WHITE) for e in evals]

    return {
        "start_fen": start.fen(),
        "start_eval": {"cp_white": evals[0]["cp"], "mate_white": evals[0]["mate"],
                       "eval_white": fmt_white_bar(evals[0]["cp"], evals[0]["mate"])},
        "start_captured": F.captured_pieces(start),
        "plies": plies,
        "eval_curve": curve,
        "white_curve": white_curve,
        "eval_labels": labels,
        "white_labels": white_labels,
        "moments": moments,
        "summary": summary,
        "eval_source": eval_source,
        "_moves_uci": [m.uci() for m in moves],
    }, (evals, eval_source)


# ---------- Live Analysis, Retry, Continue Line, Play From Here ----------

def eval_position_multipv(board, depth=14, multipv=3):
    """Return top `multipv` lines for any position, with plain-Romanian descriptions."""
    if board.is_game_over():
        t = terminal_eval(board)
        return {
            "cp_white": t["cp"],
            "mate_white": t["mate"],
            "eval_white": fmt_white_bar(t["cp"], t["mate"]),
            "eval_white_signed": fmt_short(t["cp"], t["mate"], chess.WHITE),
            "lines": [],
        }
    infos = ENGINE.analyse(board, depth=depth, time=0.7, multipv=multipv)
    lines = []
    for info in infos:
        pv = info.get("pv") or []
        if not pv:
            continue
        steps = F.line_to_ro_steps(board, pv[:8])
        lines.append({
            "eval": fmt_short(info["cp"], info["mate"], chess.WHITE),
            "cp_white": info["cp"],
            "mate_white": info["mate"],
            "first_san": steps[0]["san"] if steps else "",
            "first_ro": steps[0]["short_ro"] if steps else "",
            "first_uci": steps[0]["uci"] if steps else "",
            "steps": steps,
        })
    top = infos[0]
    return {
        "cp_white": max(-1000, min(1000, top["cp"])),
        "mate_white": top["mate"],
        "eval_white": fmt_white_bar(top["cp"], top["mate"]),
        "eval_white_signed": fmt_short(top["cp"], top["mate"], chess.WHITE),
        "lines": lines,
    }


def continue_from(board, plies=8, depth=14):
    """Compute a clean multi-ply best continuation from `board`, narrated in plain Romanian."""
    if board.is_game_over():
        return []
    infos = ENGINE.analyse(board, depth=depth, time=1.0, multipv=1)
    pv = (infos[0].get("pv") or [])[:plies]
    steps = F.line_to_ro_steps(board, pv)
    # If engine PV was short, extend step-by-step up to `plies`
    b = board.copy(stack=False)
    for s in steps:
        b.push(chess.Move.from_uci(s["uci"]))
    while len(steps) < plies and not b.is_game_over():
        more = ENGINE.analyse(b, depth=max(10, depth - 2), time=0.35, multipv=1)
        mpv = more[0].get("pv") or []
        if not mpv:
            break
        ext = F.line_to_ro_steps(b, mpv[: plies - len(steps)])
        if not ext:
            break
        for s in ext:
            b.push(chess.Move.from_uci(s["uci"]))
        steps.extend(ext)
    return steps


def evaluate_retry(board, uci, best_uci=None, depth=14):
    """Chess.com Retry check: grade a user's attempted move from a mistake position."""
    mv = chess.Move.from_uci(uci)
    if mv not in board.legal_moves:
        if len(uci) == 4:
            mv = chess.Move.from_uci(uci + "q")
        if mv not in board.legal_moves:
            raise ValueError("Mutare ilegală.")
    mover = board.turn
    top = ENGINE.analyse(board, depth=depth, time=0.7, multipv=2)
    best_mv = chess.Move.from_uci(best_uci) if best_uci and chess.Move.from_uci(best_uci) in board.legal_moves else (top[0]["pv"][0] if top[0]["pv"] else None)
    before_cp = pov(top[0]["cp"], mover)

    after = board.copy(stack=False)
    ro = F.move_to_ro(board, mv, short=True)
    san = board.san(mv)
    after.push(mv)
    if after.is_game_over():
        res = terminal_eval(after)
    else:
        res = ENGINE.analyse(after, depth=depth, time=0.6, multipv=1)[0]
    after_cp = pov(res["cp"], mover)
    wp_loss = max(0.0, win_prob(before_cp) - win_prob(after_cp))
    passed = (mv == best_mv) or wp_loss <= 3.5

    if mv == best_mv:
        status, cls = "best", "best"
        msg = f"Bravo! {ro} este exact cea mai bună mutare."
    elif passed:
        status, cls = "good", "excellent"
        best_ro = F.move_to_ro(board, best_mv, short=True) if best_mv else ""
        msg = f"Foarte bine! {ro} funcționează excelent (alegerea nr. 1 era {best_ro})."
    else:
        status, cls = "retry", "mistake"
        mf = F.move_facts(board, mv, mover)
        if mf["piese_noi_in_pericol_pentru_cine_a_mutat"]:
            d = mf["piese_noi_in_pericol_pentru_cine_a_mutat"][0]
            why = f" Lasă {d['piesa']} în pericol."
        elif mf["furculite_permise_adversarului"]:
            t = mf["furculite_permise_adversarului"][0]
            why = f" {t[0].upper()}{t[1:]}."
        else:
            why = " Există o continuare mai bună."
        msg = f"Nu chiar! {ro} nu rezolvă problema.{why} Încearcă din nou sau cere un indiciu."

    hint_sq = chess.square_name(best_mv.from_square) if best_mv else None
    hint_piece = F.NAME[board.piece_at(best_mv.from_square).piece_type] if best_mv and board.piece_at(best_mv.from_square) else None
    return {
        "passed": passed,
        "status": status,
        "cls": cls,
        "san": san,
        "ro": ro,
        "fen": after.fen(),
        "captured": F.captured_pieces(after),
        "cp_white": res["cp"],
        "mate_white": res["mate"],
        "eval_white": fmt_white_bar(res["cp"], res["mate"]),
        "message": msg,
        "hint_sq": hint_sq,
        "hint_text": f"Indiciu: încearcă să muți {hint_piece} de pe {hint_sq}." if hint_sq and hint_piece else "",
        "best_uci": best_mv.uci() if best_mv else None,
        "best_ro": F.move_to_ro(board, best_mv, short=True) if best_mv else None,
    }


def _live_practice_comment(board, mv, cls, best_mv, best_ro, mover, player=None, after_best_mv=None):
    """Plain-Romanian live coaching comment for a move in Joacă de aici or Explorează liber."""
    own = player is None or mover == player
    who = "Tu" if own else F.SIDE_ART[mover]
    facts = F.move_facts(board, mv, mover)
    ro = F.move_to_ro(board, mv, short=True).split(" (șah")[0]
    if board.is_castling(mv):
        action = f"{'ai făcut' if own else 'a făcut'} {ro}"
    elif board.is_capture(mv):
        piece, _, victim = ro.partition(" ia ")
        action = f"{'ai luat' if own else 'a luat'} {victim} cu {piece.lower()}"
    else:
        action = f"{'ai mutat' if own else 'a mutat'} {ro.lower()}"
    sentences = [f"{who} {action}."]
    after = board.copy(stack=False)
    after.push(mv)
    if after.is_checkmate():
        return f"{sentences[0]} Șah-mat!"
    if after.is_check():
        sentences[0] = f"{who} {action} și {'ai dat' if own else 'a dat'} șah."

    error = cls in ("inaccuracy", "mistake", "miss", "blunder")
    fork = facts["furculita_creata"]
    allowed = facts["furculite_permise_adversarului"]
    if fork:
        sentences.append(f"{fork[0].upper()}{fork[1:]}.")
    if facts["mat_imediat_pentru_adversar"]:
        sentences.append(f"{F.SIDE_ART[not mover]} poate da mat imediat.")
    elif error:
        threat_sent = _best_reply_threat_sentence(board, mv, after, mover, after_best_mv, allowed)
        if threat_sent:
            sentences.append(threat_sent)
    if len(sentences) == 1:
        dangers = facts["piese_noi_in_pericol_pentru_cine_a_mutat"]
        if error and dangers:
            sentences.append(f"{F.SIDE_ART[not mover]} poate lua {dangers[0]['piesa']}.")
        elif error and facts["aparare_pierduta"]:
            reason = facts["aparare_pierduta"][0]
            sentences.append(f"{reason[0].upper()}{reason[1:]}.")
        elif not error:
            if own:
                sentences.append({
                    "book": "Este o mutare cunoscută în această deschidere.",
                    "brilliant": "Sacrificiu excelent, păstrezi inițiativa!",
                    "great": "Singura mutare puternică din poziție!",
                    "best": "Exact cea mai bună mutare!",
                    "excellent": "Foarte bună mutare, aproape identică cu alegerea motorului.",
                    "good": "Mutare solidă, poziția rămâne echilibrată.",
                }[cls])
            else:
                sentences.append({
                    "book": "Mutare standard în această deschidere.",
                    "brilliant": "Sacrificiu puternic de material.",
                    "great": "Singura mutare cheie din poziție.",
                    "best": "Este cea mai bună mutare pentru această parte.",
                    "excellent": "Mutare foarte bună, aproape de prima alegere a motorului.",
                    "good": "Mutare solidă, echilibrată.",
                }[cls])
    if error and best_ro and best_mv is not None and best_mv != mv:
        bf = F.move_facts(board, best_mv, mover)
        extra = ""
        if bf["furculita_creata"]:
            extra = f" ({bf['furculita_creata']})"
        elif board.is_capture(best_mv) and F.see_move(board, best_mv) > 0:
            extra = " (câștigă material)"
        elif bf["da_sah"] and "(șah" not in best_ro:
            extra = " (dă șah)"
        who_better = f"Mai bine era" if own else f"Mai bine pentru {F.SIDE[mover]} era"
        sentences.append(f"{who_better} «{best_ro}»{extra}.")
    return " ".join(sentences)


def live_move_bundle(board, uci, player, depth=12, cls_override=None):
    """Build deep engine facts + continuations for any single live move `(board, uci)`."""
    mv = chess.Move.from_uci(uci)
    if mv not in board.legal_moves:
        if len(uci) == 4:
            mv = chess.Move.from_uci(uci + "q")
        if mv not in board.legal_moves:
            raise ValueError("Mutare ilegală.")
    mover = board.turn
    infos = ENGINE.analyse(board, depth=depth, time=0.6, multipv=2)
    raw_best = infos[0]["pv"][0] if infos and infos[0].get("pv") else None
    best_mv = raw_best if (raw_best and raw_best in board.legal_moves) else None
    best_pv = F.trim_pv(board, infos[0]["pv"], min_plies=4, max_plies=8) if best_mv else []
    raw_alt = infos[1]["pv"][0] if len(infos) > 1 and infos[1].get("pv") else None
    alt_mv = raw_alt if (raw_alt and raw_alt in board.legal_moves) else None
    alt_pv = F.trim_pv(board, infos[1]["pv"], min_plies=4, max_plies=8) if alt_mv else []

    after = board.copy(stack=False)
    after.push(mv)
    e1 = terminal_eval(after) if after.is_game_over() else ENGINE.analyse(after, depth=depth, time=0.6, multipv=1)[0]
    reply = e1.get("pv") or []
    played_pv = F.trim_pv(board, [mv] + reply, min_plies=4, max_plies=8)
    played_line, played_steps = F.line_facts(board, played_pv, player)
    best_line, best_steps = F.line_facts(board, best_pv, player)
    alt_line, alt_steps = F.line_facts(board, alt_pv, player)

    e0 = {
        "cp": infos[0]["cp"],
        "mate": infos[0]["mate"],
        "best": best_mv,
        "second": infos[1]["cp"] if len(infos) > 1 else None,
        "pv": infos[0].get("pv") or [],
    }
    if cls_override in KIND_RO:
        cls = cls_override
    else:
        cls, _, _ = classify_ply(board, mv, e0, e1, None, 0.0, False)

    sheet = {
        "cine_a_mutat": F.SIDE[mover],
        "jucatorul_analizat_joaca_cu": F.SIDE[player],
        "mutarea_nr": f"{board.fullmove_number}{'.' if mover == chess.WHITE else '...'}",
        "tip_moment": KIND_RO.get(cls, cls),
        "mutarea_jucata_san": board.san(mv),
        "evaluari_din_perspectiva": F.SIDE[player],
        "mutarea_jucata_romana": F.move_to_ro(board, mv),
        "evaluare_inainte": fmt_eval(e0["cp"], e0["mate"], player),
        "evaluare_dupa_mutarea_jucata": fmt_eval(e1["cp"], e1["mate"], player),
        "evaluare_cu_cea_mai_buna_mutare": fmt_eval(infos[0]["cp"], infos[0]["mate"], player),
        "ce_s_a_intamplat_in_partida_reala": {
            "mutarea_jucata": F.move_to_ro(board, mv),
            "pasi_in_romana": played_line["pasi_in_romana"][:4],
            "piese_pierdute_de_jucator_in_partida": [],
            "piese_capturate_de_jucator_in_partida": [],
        },
        "refutarea_sau_continuarea_engine": played_line,
        "pozitia_inainte": F.position_facts(board, player),
        "ce_schimba_mutarea_jucata": F.move_facts(board, mv, mover),
        "mutarea_buna_romana": F.move_to_ro(board, best_mv) if best_mv else None,
        "mutarea_buna_san": board.san(best_mv) if best_mv else None,
        "continuarea_dupa_mutarea_buna": best_line,
    }
    if alt_mv:
        sheet["a_doua_varianta"] = F.move_to_ro(board, alt_mv)
        sheet["varianta_alternativa"] = alt_line
        sheet["evaluare_cu_a_doua_mutare"] = fmt_eval(infos[1]["cp"], infos[1]["mate"], player)
    if best_mv and best_mv != mv:
        sheet["ce_face_mutarea_buna"] = F.move_facts(board, best_mv, mover)

    key_sqs = {mv.to_square}
    if best_mv:
        key_sqs.add(best_mv.to_square)
    if len(played_pv) > 1:
        key_sqs.add(played_pv[1].to_square)
    sheet["campuri_cheie"] = [F.square_report(board, s) for s in sorted(key_sqs)]
    return {
        "cls": cls,
        "facts": sheet,
        "played_steps": played_steps,
        "best_steps": best_steps,
        "alt_steps": alt_steps,
    }


def _parse_legal_move(board, uci):
    mv = chess.Move.from_uci(uci)
    if mv not in board.legal_moves and len(uci) == 4:
        mv = chess.Move.from_uci(uci + "q")
    if mv not in board.legal_moves:
        raise ValueError("Mutare ilegală.")
    return mv


def _evaluate_single_move(board, uci, player, depth=12, after_multipv=1):
    """Grade one move on `board` for live play or free what-if sandbox."""
    mv = _parse_legal_move(board, uci)
    mover = board.turn
    who = F.SIDE_ART[mover]
    ro = F.move_to_ro(board, mv, short=True)
    san = board.san(mv)

    top_before = ENGINE.analyse(board, depth=min(depth, 12), time=0.55, multipv=2)
    raw_best = top_before[0]["pv"][0] if top_before and top_before[0].get("pv") else None
    best_mv = raw_best if (raw_best and raw_best in board.legal_moves) else None
    e0 = {
        "cp": top_before[0]["cp"],
        "mate": top_before[0]["mate"],
        "best": best_mv,
        "second": top_before[1]["cp"] if len(top_before) > 1 else None,
        "pv": top_before[0].get("pv") or [],
    }
    best_ro = F.move_to_ro(board, best_mv, short=True) if best_mv else None
    best_steps = F.line_to_ro_steps(board, (top_before[0].get("pv") or [])[:4]) if best_mv else []

    after = board.copy(stack=False)
    after.push(mv)
    step = {"uci": mv.uci(), "san": san, "ro": f"{who}: {ro}", "short_ro": ro, "fen": after.fen()}

    top_after = (
        [terminal_eval(after)]
        if after.is_game_over()
        else ENGINE.analyse(after, depth=min(depth, 12), time=0.45 if after_multipv > 1 else 0.35, multipv=after_multipv)
    )
    e1 = top_after[0]
    cls, wp_loss, _drop = classify_ply(board, mv, e0, e1, prev_move=None, prev_drop=0.0, is_book=False)
    move_acc = round(move_accuracy(win_prob(pov(e0["cp"], mover)), win_prob(pov(e1["cp"], mover))), 1)
    raw_after_best = e1["pv"][0] if e1.get("pv") else None
    after_best_mv = raw_after_best if (raw_after_best and raw_after_best in after.legal_moves) else None
    review = {
        "cls": cls,
        "label": KIND_RO[cls],
        "glyph": KIND_GLYPH[cls],
        "is_error": cls in ("inaccuracy", "mistake", "miss", "blunder"),
        "uci": mv.uci(),
        "san": san,
        "ro": ro,
        "from_sq": chess.square_name(mv.from_square),
        "to_sq": chess.square_name(mv.to_square),
        "fen_before": board.fen(),
        "fen_after_user": after.fen(),
        "mover": "white" if mover == chess.WHITE else "black",
        "is_player_move": mover == player,
        "best_uci": best_mv.uci() if best_mv else None,
        "best_ro": best_ro,
        "best_from": chess.square_name(best_mv.from_square) if best_mv else None,
        "best_to": chess.square_name(best_mv.to_square) if best_mv else None,
        "best_steps": best_steps,
        "eval_before": fmt_short(e0["cp"], e0["mate"], chess.WHITE),
        "eval_after": fmt_short(e1["cp"], e1["mate"], chess.WHITE),
        "cp_before_white": max(-1000, min(1000, e0["cp"])),
        "cp_after_white": max(-1000, min(1000, e1["cp"])),
        "wp_loss": round(wp_loss, 1),
        "accuracy": move_acc,
        "comment": _live_practice_comment(board, mv, cls, best_mv, best_ro, mover, player, after_best_mv=after_best_mv),
    }
    return after, step, review, top_after


def _game_status(board):
    if board.is_checkmate():
        return "checkmate"
    if board.is_stalemate():
        return "stalemate"
    if board.is_game_over():
        return "draw"
    return "ongoing"


def grade_explore_move(board, uci, player, depth=12):
    """Apply and grade a single free-sandbox move (player or opponent) and find the best response."""
    after, step, review, top_after = _evaluate_single_move(board, uci, player, depth=depth, after_multipv=2)
    e1 = top_after[0]
    raw_next = e1["pv"][0] if e1.get("pv") else None
    next_mv = raw_next if (raw_next and raw_next in after.legal_moves) else None
    next_best = None
    if next_mv is not None:
        next_best = {
            "uci": next_mv.uci(),
            "san": after.san(next_mv),
            "ro": F.move_to_ro(after, next_mv, short=True),
            "from_sq": chess.square_name(next_mv.from_square),
            "to_sq": chess.square_name(next_mv.to_square),
            "for_side": "white" if after.turn == chess.WHITE else "black",
            "for_player": after.turn == player,
            "eval_white": fmt_short(e1["cp"], e1["mate"], chess.WHITE),
            "steps": F.line_to_ro_steps(after, (e1.get("pv") or [])[:4]),
        }
    review["next_best"] = next_best
    top_replies = []
    for info in top_after[:2]:
        pv = info.get("pv") or []
        if not pv or pv[0] not in after.legal_moves:
            continue
        cand = pv[0]
        top_replies.append({
            "uci": cand.uci(),
            "san": after.san(cand),
            "ro": F.move_to_ro(after, cand, short=True),
            "from_sq": chess.square_name(cand.from_square),
            "to_sq": chess.square_name(cand.to_square),
            "eval_white": fmt_short(info["cp"], info["mate"], chess.WHITE),
        })
    return {
        "fen": after.fen(),
        "move_step": step,
        "review": review,
        "next_best": next_best,
        "top_replies": top_replies,
        "captured": F.captured_pieces(after),
        "eval_white": fmt_white_bar(e1["cp"], e1["mate"]),
        "eval_white_signed": fmt_short(e1["cp"], e1["mate"], chess.WHITE),
        "cp_white": max(-1000, min(1000, e1["cp"])),
        "mate_white": e1["mate"],
        "status": _game_status(after),
        "turn": "white" if after.turn == chess.WHITE else "black",
        "check": after.is_check(),
    }


def play_vs_engine(board, user_uci=None, skill=10, depth=12, reply_uci=None):
    """Play one turn from `board`: grade optional user move live, then let Stockfish reply at `skill` (0..20)."""
    b = board.copy(stack=False)
    user_step = None
    user_review = None
    if user_uci:
        b, user_step, user_review, _ = _evaluate_single_move(board, user_uci, board.turn, depth=depth, after_multipv=1)

    engine_step = None
    if not b.is_game_over():
        reply = None
        if reply_uci:
            try:
                forced = chess.Move.from_uci(reply_uci)
                if forced not in b.legal_moves and len(reply_uci) == 4:
                    forced = chess.Move.from_uci(reply_uci + "q")
                if forced in b.legal_moves:
                    reply = forced
            except ValueError:
                reply = None
        if reply is None:
            reply = ENGINE.play_move(b, skill=skill, depth=depth, time=0.38)
        if reply and reply in b.legal_moves:
            who = F.SIDE_ART[b.turn]
            ro = F.move_to_ro(b, reply, short=True)
            san = b.san(reply)
            b.push(reply)
            engine_step = {"uci": reply.uci(), "san": san, "ro": f"{who}: {ro}", "short_ro": ro, "fen": b.fen()}

    ev = eval_position_multipv(b, depth=min(depth, 10), multipv=1)
    return {
        "fen": b.fen(),
        "user_step": user_step,
        "user_review": user_review,
        "engine_step": engine_step,
        "captured": F.captured_pieces(b),
        "eval_white": ev["eval_white"],
        "eval_white_signed": ev["eval_white_signed"],
        "cp_white": ev["cp_white"],
        "mate_white": ev["mate_white"],
        "best_hint": ev["lines"][0] if ev["lines"] else None,
        "status": _game_status(b),
        "turn": "white" if b.turn == chess.WHITE else "black",
        "check": b.is_check(),
    }
