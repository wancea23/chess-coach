"""Builds the fact sheet for a 'why?' chat question: position facts, engine top moves, and every move the question mentions."""
import re

import chess

import engine as E
import facts as F

SAN_RE = re.compile(r"(?<![A-Za-z0-9])(?:\d+\s*\.+\s*)?(O-O-O|O-O|0-0-0|0-0|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h]x[a-h][1-8](?:=?[QRBN])?|[a-h][1-8](?:=?[QRBN])?)[+#!?]*(?![A-Za-z0-9])")
LOWER_SAN_RE = re.compile(r"(?<![A-Za-z0-9])([kqrbn][a-h]?[1-8]?x?[a-h][1-8]|o-o-o|o-o|[a-h]x[a-h][1-8]=?[qrbn]|[a-h][18]=?[qrbn])[+#!?]*(?![A-Za-z0-9])")
SQ_RE = re.compile(r"(?<![A-Za-z0-9])([a-h][1-8])(?![A-Za-z0-9=])")
PIECE_WORDS = [
    (re.compile(r"\bnebun\w*|\bbishop", re.I), chess.BISHOP),
    (re.compile(r"\bca(l|lul|ii|i)\b|\bknight", re.I), chess.KNIGHT),
    (re.compile(r"\btur[ae]?\w*|\bturn\w*|\brook", re.I), chess.ROOK),
    (re.compile(r"\bregin\w*|\bdam[ae]\w*|\bqueen", re.I), chess.QUEEN),
    (re.compile(r"\brege(le)?\b|\bking", re.I), chess.KING),
    (re.compile(r"\bpion\w*|\bpawn", re.I), chess.PAWN),
]
MAX_HYPO = 4

CHAT_TOOLS = [{
    "functionDeclarations": [
        {
            "name": "simulate_line",
            "description": (
                "Simulează 1-6 mutări succesive cu Stockfish și întoarce evaluarea plus cea mai bună continuare. "
                "Folosește from_position='previous' dacă utilizatorul întreabă de alternative la ultima mutare jucată."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "moves": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "Lista mutărilor de jucat pe rând (SAN, ex. 'Bc5', 'Nf3', UCI ex. 'f8c5', sau în română).",
                    },
                    "from_position": {
                        "type": "STRING",
                        "enum": ["current", "previous"],
                        "description": "current = poziția actuală de pe tablă; previous = poziția imediat dinaintea ultimei mutări.",
                    },
                },
                "required": ["moves"],
            },
        },
        {
            "name": "compare_moves",
            "description": (
                "Compară cu Stockfish 2-4 mutări candidate din aceeași poziție (de ex. bc5 vs bb4), "
                "întorcând evaluarea și cel mai bun răspuns pentru fiecare."
            ),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "moves": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "2-4 mutări candidate de comparat din aceeași poziție.",
                    },
                    "from_position": {
                        "type": "STRING",
                        "enum": ["current", "previous"],
                        "description": "current = poziția de pe tablă; previous = poziția dinaintea ultimei mutări.",
                    },
                },
                "required": ["moves"],
            },
        },
        {
            "name": "inspect_position",
            "description": "Evaluează poziția curentă, anterioară sau după o secvență de mutări și arată top 3 continuări Stockfish.",
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "from_position": {
                        "type": "STRING",
                        "enum": ["current", "previous"],
                    },
                    "after_moves": {
                        "type": "ARRAY",
                        "items": {"type": "STRING"},
                        "description": "Opțional: 1-6 mutări aplicate înainte de evaluare.",
                    },
                },
            },
        },
    ]
}]


def _normalize_san(tok):
    tok = re.sub(r"[+#!?]+$", "", tok.strip())
    low = tok.lower()
    if low in ("0-0", "o-o"):
        return "O-O"
    if low in ("0-0-0", "o-o-o"):
        return "O-O-O"
    return tok


def _parse_direct_move(board, raw):
    """Parse SAN (exact or lowercase like 'bc5'/'nf6') or UCI without scanning prose."""
    s = (raw or "").strip()
    if not s:
        return None
    tok = _normalize_san(s)
    for candidate in (
        tok,
        (tok[0].upper() + tok[1:]) if len(tok) >= 3 and tok[0] in "kqrbn" else None,
        (tok[:-1] + tok[-1].upper()) if len(tok) >= 3 and tok[-1] in "qrbn" and tok[-2] in "18=" else None,
    ):
        if not candidate:
            continue
        try:
            return board.parse_san(candidate)
        except ValueError:
            pass
    if re.fullmatch(r"[a-h][1-8][a-h][1-8][qrbn]?", tok, re.I):
        try:
            mv = chess.Move.from_uci(tok.lower())
            if mv in board.legal_moves:
                return mv
        except ValueError:
            pass
    return None


def _parse_any_move(board, raw):
    """Parse SAN, lowercase SAN, UCI, or Romanian phrase like 'Nebunul la b4'."""
    mv = _parse_direct_move(board, raw)
    if mv is not None:
        return mv
    s = (raw or "").strip()
    if not s:
        return None
    legal, _, _ = mentioned_moves(board, s)
    if len(legal) == 1 or (legal and any(rx.search(s) for rx, _ in PIECE_WORDS)):
        return legal[0]
    return None


def mentioned_moves(board, question, *, include_squares=True):
    legal, illegal = [], []
    for tok in SAN_RE.findall(question):
        tok = _normalize_san(tok)
        try:
            mv = board.parse_san(tok)
        except ValueError:
            if not re.fullmatch(r"[a-h][1-8]", tok):
                illegal.append(tok)
            continue
        if mv not in legal:
            legal.append(mv)
    for tok in LOWER_SAN_RE.findall(question):
        mv = _parse_direct_move(board, tok)
        if mv is not None and mv not in legal:
            legal.append(mv)
    pieces = {pt for rx, pt in PIECE_WORDS if rx.search(question)}
    squares = []
    for s in SQ_RE.findall(question):
        sq = chess.parse_square(s)
        if sq not in squares:
            squares.append(sq)
    if include_squares:
        for sq in squares:
            for mv in board.legal_moves:
                if mv.to_square != sq or mv in legal:
                    continue
                if pieces and board.piece_at(mv.from_square).piece_type not in pieces:
                    continue
                legal.append(mv)
    return legal[:MAX_HYPO], illegal[:4], squares[:4]


def hypothetical(board, mv, player, depth):
    after = board.copy(stack=False)
    after.push(mv)
    if after.is_game_over():
        res = E.terminal_eval(after)
        reply = []
    else:
        res = E.ENGINE.analyse(after, depth=depth, time=0.5)[0]
        reply = res["pv"]
    line, steps = F.line_facts(board, F.trim_pv(board, [mv] + reply), player)
    return {
        "descriere_mutare": F.move_to_ro(board, mv, short=True),
        "mutarea": board.san(mv),
        "evaluare_dupa": E.fmt_eval(res["cp"], res["mate"], player),
        "cel_mai_bun_raspuns_si_continuarea": line,
        "ce_schimba": F.move_facts(board, mv, player),
    }, steps


class ChatToolbox:
    """Executes live Stockfish line simulations and move comparisons requested by the AI coach."""

    def __init__(self, fen, player, prev_fen=None, depth=12, checked=None):
        self.board = chess.Board(fen)
        self.prev_board = (
            chess.Board(prev_fen)
            if prev_fen and prev_fen.split()[:4] != fen.split()[:4]
            else None
        )
        self.player = player
        self.depth = depth
        self.checked = list(checked or [])
        self._seen = {
            (c.get("start_fen") or fen, tuple(s.get("uci") for s in (c.get("steps") or [])[:1]))
            for c in self.checked
        }

    def _add_chip(self, start_fen, key_moves, ro, san, eval_str, steps):
        sig = (start_fen, tuple(m.uci() for m in key_moves))
        if sig in self._seen or not steps:
            return
        self._seen.add(sig)
        self.checked.append({"ro": ro, "san": san, "eval": eval_str, "steps": steps, "start_fen": start_fen})

    def _pick_board(self, from_position, first_token=None):
        prefer_prev = from_position == "previous" and self.prev_board is not None
        primary = self.prev_board if prefer_prev else self.board
        secondary = self.board if prefer_prev else self.prev_board
        if first_token:
            if _parse_any_move(primary, first_token) is not None:
                return primary.copy(stack=False), ("anterioara" if prefer_prev else "curenta")
            if secondary is not None and _parse_any_move(secondary, first_token) is not None:
                return secondary.copy(stack=False), ("curenta" if prefer_prev else "anterioara")
        return primary.copy(stack=False), ("anterioara" if prefer_prev else "curenta")

    def execute(self, name, args):
        args = args if isinstance(args, dict) else {}
        if name == "simulate_line":
            return self._simulate_line(args.get("moves") or [], args.get("from_position", "current"))
        if name == "compare_moves":
            return self._compare_moves(args.get("moves") or [], args.get("from_position", "current"))
        if name == "inspect_position":
            return self._inspect_position(args.get("from_position", "current"), args.get("after_moves") or [])
        return {"eroare": f"Unealtă necunoscută: {name}"}

    def _simulate_line(self, raw_moves, from_position):
        tokens = [str(m).strip() for m in raw_moves if str(m).strip()][:6]
        if not tokens:
            return {"eroare": "Nu ai specificat nicio mutare pentru simulare."}
        base, pos_label = self._pick_board(from_position, tokens[0])
        b = base.copy(stack=False)
        applied, applied_ro, applied_facts = [], [], None
        for idx, tok in enumerate(tokens):
            mv = _parse_any_move(b, tok)
            if mv is None:
                return {
                    "eroare": f"Mutarea «{tok}» nu este legală la pasul {idx + 1} (la mutare: {F.SIDE[b.turn]}).",
                    "pozitie_folosita": pos_label,
                    "pasi_reusiti_pana_aici": applied_ro,
                    "exemple_mutari_legale": [F.move_to_ro(b, m, short=True) for m in list(b.legal_moves)[:10]],
                }
            if idx == len(tokens) - 1:
                applied_facts = F.move_facts(b, mv, self.player)
            ro = F.move_to_ro(b, mv, short=True)
            applied_ro.append(f"{F.SIDE_ART[b.turn]}: {ro}")
            applied.append(mv)
            b.push(mv)
        if b.is_game_over():
            res = E.terminal_eval(b)
            pv = []
        else:
            res = E.ENGINE.analyse(b, depth=self.depth, time=0.45)[0]
            pv = res["pv"]
        tail = F.trim_pv(b, pv, min_plies=4, max_plies=6)
        line, steps = F.line_facts(base, applied + tail, self.player)
        eval_str = E.fmt_eval(res["cp"], res["mate"], self.player)
        chip_ro = " → ".join(F.move_to_ro(base, m, short=True) if i == 0 else m_step["short_ro"]
                             for i, (m, m_step) in enumerate(zip(applied, steps)))
        chip_san = base.variation_san(applied)
        self._add_chip(base.fen(), applied, chip_ro, chip_san, eval_str, steps)
        return {
            "pozitie_folosita": pos_label,
            "pasi_simulati_in_romana": applied_ro,
            "evaluare_dupa": eval_str,
            "cel_mai_bun_raspuns_si_continuarea": line,
            "fapte_dupa_ultima_mutare": applied_facts,
            "pozitia_dupa": F.position_facts(b, self.player),
        }

    def _compare_moves(self, raw_moves, from_position):
        tokens = [str(m).strip() for m in raw_moves if str(m).strip()][:4]
        if not tokens:
            return {"eroare": "Nu ai specificat mutări de comparat."}
        base, pos_label = self._pick_board(from_position, tokens[0])
        if base.is_game_over():
            return {"pozitie_folosita": pos_label, "eroare": "Partida s-a încheiat deja în această poziție."}
        base_ev = E.ENGINE.analyse(base, depth=self.depth, time=0.45)[0]
        rows = []
        for tok in tokens:
            mv = _parse_any_move(base, tok)
            if mv is None:
                rows.append({
                    "mutare_ceruta": tok,
                    "eroare": f"Nu e legală pe poziția {pos_label} (la mutare: {F.SIDE[base.turn]}).",
                })
                continue
            h, steps = hypothetical(base, mv, self.player, self.depth)
            self._add_chip(base.fen(), [mv], h["descriere_mutare"], h["mutarea"], h["evaluare_dupa"], steps)
            rows.append(h)
        return {
            "pozitie_folosita": pos_label,
            "evaluare_initiala": E.fmt_eval(base_ev["cp"], base_ev["mate"], self.player),
            "comparatie": rows,
        }

    def _inspect_position(self, from_position, after_moves):
        tokens = [str(m).strip() for m in after_moves if str(m).strip()][:6]
        base, pos_label = self._pick_board(from_position, tokens[0] if tokens else None)
        b = base.copy(stack=False)
        applied_ro = []
        for tok in tokens:
            mv = _parse_any_move(b, tok)
            if mv is None:
                return {
                    "eroare": f"Mutarea «{tok}» nu este legală aici (la mutare: {F.SIDE[b.turn]}).",
                    "pozitie_folosita": pos_label,
                }
            applied_ro.append(f"{F.SIDE_ART[b.turn]}: {F.move_to_ro(b, mv, short=True)}")
            b.push(mv)
        if b.is_game_over():
            return {"pozitie_folosita": pos_label, "pasi": applied_ro, "partida_terminata": b.result()}
        top = E.ENGINE.analyse(b, depth=self.depth, time=0.5, multipv=3)
        top_out = []
        for t in top:
            if not t.get("pv"):
                continue
            ln, _ = F.line_facts(b, F.trim_pv(b, t["pv"]), self.player)
            top_out.append({
                "descriere_mutare": F.move_to_ro(b, t["pv"][0], short=True),
                "evaluare": E.fmt_eval(t["cp"], t["mate"], self.player),
                "pasi_in_romana": ln["pasi_in_romana"],
            })
        return {
            "pozitie_folosita": pos_label,
            "pasi_aplicati": applied_ro,
            "la_mutare": F.SIDE[b.turn],
            "evaluare": E.fmt_eval(top[0]["cp"], top[0]["mate"], self.player),
            "top_mutari": top_out,
            "pozitia": F.position_facts(b, self.player),
        }


def build_sheet(fen, question, player, depth=14, moment_sheet=None, prev_fen=None):
    board = chess.Board(fen)
    if not board.is_valid():
        raise ValueError("Poziție ilegală.")
    sheet = {
        "jucatorul_joaca_cu": F.SIDE[player],
        "indicatie": "Explică doar în română, folosind pașii descriși în cuvinte. Numește piesa luată și câmpul.",
        "fen": fen,
    }
    if board.is_game_over():
        sheet["partida_s-a_terminat"] = board.result()
        return sheet, []
    top = E.ENGINE.analyse(board, depth=depth, time=0.8, multipv=3)
    sheet["evaluare_pozitie"] = E.fmt_eval(top[0]["cp"], top[0]["mate"], player)
    sheet["cele_mai_bune_mutari_engine"] = []
    for t in top:
        if not t["pv"]:
            continue
        line, _ = F.line_facts(board, F.trim_pv(board, t["pv"]), player)
        sheet["cele_mai_bune_mutari_engine"].append({
            "descriere_mutare": F.move_to_ro(board, t["pv"][0], short=True),
            "pasi_in_romana": line["pasi_in_romana"],
            "mutarea": board.san(t["pv"][0]),
            "evaluare": E.fmt_eval(t["cp"], t["mate"], player),
            "varianta": line["varianta"],
        })
    sheet["pozitia"] = F.position_facts(board, player)

    checked, prev_hypos, prev_moves = [], [], []
    prev_board = chess.Board(prev_fen) if prev_fen else None
    if prev_board is not None and prev_board.is_valid() and prev_board.fen().split()[:4] != fen.split()[:4] and not prev_board.is_game_over():
        sheet["pozitia_anterioara"] = {
            "fen": prev_board.fen(),
            "la_mutare": F.SIDE[prev_board.turn],
            "nota": "Poziția de dinaintea ultimei mutări. Folosește from_position='previous' pentru alternative la mutarea tocmai jucată.",
        }
        prev_moves, _, _ = mentioned_moves(prev_board, question)
        for mv in prev_moves:
            h, steps = hypothetical(prev_board, mv, player, min(depth, 12))
            prev_hypos.append(h)
            checked.append({"ro": h["descriere_mutare"], "san": h["mutarea"], "eval": h["evaluare_dupa"],
                            "steps": steps, "start_fen": prev_board.fen()})
        if prev_hypos:
            sheet["alternative_din_pozitia_anterioara"] = prev_hypos

    only_explicit = bool(prev_hypos) and board.turn != player and prev_board.turn == player
    moves, illegal, squares = mentioned_moves(board, question, include_squares=not only_explicit)
    hypos = []
    for mv in moves:
        h, steps = hypothetical(board, mv, player, depth)
        hypos.append(h)
        checked.append({"ro": h["descriere_mutare"], "san": h["mutarea"], "eval": h["evaluare_dupa"],
                        "steps": steps, "start_fen": board.fen()})
    if hypos:
        sheet["mutari_ipotetice"] = hypos
    if illegal:
        sheet["mutari_mentionate_dar_ilegale_aici"] = illegal
    if squares:
        sheet["campuri_mentionate"] = [F.square_report(board, s) for s in squares]
    if moment_sheet:
        sheet["momentul_din_partida_la_aceasta_pozitie"] = moment_sheet
    return sheet, checked
