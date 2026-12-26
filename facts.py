"""Tactical fact extractor & plain-Romanian move narrator, computed strictly with python-chess.

Nothing here guesses. Every string is derived from the real board so the coach (both instant
deterministic summaries and AI explanations) speaks plain Romanian without inventing facts.
"""
import chess

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
SEE_ORDER = {**VAL, chess.KING: 100}
NAME = {
    chess.PAWN: "pionul",
    chess.KNIGHT: "calul",
    chess.BISHOP: "nebunul",
    chess.ROOK: "tura",
    chess.QUEEN: "regina",
    chess.KING: "regele",
}
NAME_INDEF = {
    chess.PAWN: "un pion",
    chess.KNIGHT: "un cal",
    chess.BISHOP: "un nebun",
    chess.ROOK: "o tură",
    chess.QUEEN: "o regină",
    chess.KING: "regele",
}
SIDE = {chess.WHITE: "alb", chess.BLACK: "negru"}
SIDE_ART = {chess.WHITE: "Albul", chess.BLACK: "Negrul"}
SLIDERS = (chess.BISHOP, chess.ROOK, chess.QUEEN)
PIECE_SYMBOL = {
    chess.PAWN: "",
    chess.KNIGHT: "N",
    chess.BISHOP: "B",
    chess.ROOK: "R",
    chess.QUEEN: "Q",
    chess.KING: "K",
}


def color_word(piece_type, color):
    fem = piece_type in (chess.ROOK, chess.QUEEN)
    if color == chess.WHITE:
        return "albă" if fem else "alb"
    return "neagră" if fem else "negru"


def desc(board, sq):
    p = board.piece_at(sq)
    if p is None:
        return f"câmpul gol {chess.square_name(sq)}"
    return f"{NAME[p.piece_type]} {color_word(p.piece_type, p.color)} de pe {chess.square_name(sq)}"


def material(board):
    m = {chess.WHITE: 0, chess.BLACK: 0}
    for p in board.piece_map().values():
        m[p.color] += VAL[p.piece_type]
    return m


def balance(board, player):
    m = material(board)
    return m[player] - m[not player]


def captured_pieces(board):
    """Pieces captured BY each side (i.e. missing opponent pieces) and material lead."""
    start = {chess.QUEEN: 1, chess.ROOK: 2, chess.BISHOP: 2, chess.KNIGHT: 2, chess.PAWN: 8}
    order = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT, chess.PAWN)
    sym = {chess.QUEEN: "q", chess.ROOK: "r", chess.BISHOP: "b", chess.KNIGHT: "n", chess.PAWN: "p"}
    cap = {"white": [], "black": []}
    for owner, by_key in ((chess.BLACK, "white"), (chess.WHITE, "black")):
        # Preserve promotion identity when available. Standard FEN drops it,
        # so only excess pieces prove a promotion on a reconstructed board.
        promotions = 0
        for pt in order[:-1]:
            pieces = board.pieces(pt, owner)
            promoted = max(len(pieces & chess.SquareSet(board.promoted)), len(pieces) - start[pt])
            promotions += promoted
            missing = start[pt] - (len(pieces) - promoted)
            cap[by_key].extend([sym[pt]] * missing)
        missing_pawns = max(0, 8 - len(board.pieces(chess.PAWN, owner)) - promotions)
        cap[by_key].extend(["p"] * missing_pawns)
    mat = material(board)
    diff = mat[chess.WHITE] - mat[chess.BLACK]
    return {"white": cap["white"], "black": cap["black"], "diff": diff}


def pawns_word(n):
    return f"{n} pion" if abs(n) == 1 else f"{n} pioni"


def move_to_ro(board, move, short=False):
    """Translate a legal move on `board` into plain, beginner-friendly Romanian."""
    if board.is_kingside_castling(move):
        text = "rocada mică"
    elif board.is_queenside_castling(move):
        text = "rocada mare"
    else:
        p = board.piece_at(move.from_square)
        if p is None:
            raise ValueError("Lipsește piesa de pe câmpul de plecare.")
        to_sq = chess.square_name(move.to_square)
        from_sq = chess.square_name(move.from_square)
        pname = NAME[p.piece_type].capitalize()
        if board.is_capture(move):
            if board.is_en_passant(move):
                taken = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
                text = f"{pname} ia pionul de pe {chess.square_name(taken)} și ajunge pe {to_sq} (en passant)"
            else:
                vp = board.piece_at(move.to_square)
                victim = NAME[vp.piece_type] if vp else "piesa"
                text = f"{pname} ia {victim} de pe {to_sq}"
        else:
            if short:
                text = f"{pname} la {to_sq}"
            else:
                text = f"{pname} de pe {from_sq} la {to_sq}"
        if move.promotion:
            text += f" și devine {NAME_INDEF[move.promotion]}"
    after = board.copy(stack=False)
    after.push(move)
    if after.is_checkmate():
        text += " (șah-mat!)"
    elif after.is_check():
        text += " (șah)"
    return text


def line_to_ro_steps(board, moves):
    """Return human-readable Romanian descriptions for a sequence of moves."""
    b = board.copy(stack=False)
    out = []
    for mv in moves:
        if mv not in b.legal_moves:
            break
        who = SIDE_ART[b.turn]
        ro = move_to_ro(b, mv, short=True)
        san = b.san(mv)
        b.push(mv)
        out.append({"who": who, "ro": f"{who}: {ro}", "short_ro": ro, "san": san, "uci": mv.uci(), "fen": b.fen()})
    return out


# ---------- static exchange (who wins the fight on one square) ----------

def _cheapest_capture(board, sq):
    best = None
    for mv in board.generate_legal_captures(to_mask=chess.BB_SQUARES[sq]):
        key = (SEE_ORDER[board.piece_at(mv.from_square).piece_type], -_captured_value(board, mv))
        if best is None or key < best[0]:
            best = (key, mv)
    return best[1] if best else None


def _captured_value(board, mv):
    if board.is_en_passant(mv):
        gain = 1
    else:
        cap = board.piece_at(mv.to_square)
        gain = VAL[cap.piece_type] if cap else 0
    if mv.promotion:
        gain += VAL[mv.promotion] - 1
    return gain


def _see_square(board, sq, depth=0):
    if depth > 14:
        return 0
    mv = _cheapest_capture(board, sq)
    if mv is None:
        return 0
    gain = _captured_value(board, mv)
    board.push(mv)
    val = gain - _see_square(board, sq, depth + 1)
    board.pop()
    return max(0, val)


def see_move(board, mv):
    """Material the side making capture `mv` wins, if both sides then recapture on that square sensibly."""
    gain = _captured_value(board, mv)
    board.push(mv)
    val = gain - _see_square(board, mv.to_square)
    board.pop()
    return val


def captures(board, limit=8):
    """All legal captures for the side to move, with the simple exchange count."""
    out = []
    for mv in board.generate_legal_captures():
        out.append((see_move(board, mv), board.san(mv), move_to_ro(board, mv, short=True)))
    out.sort(key=lambda x: -x[0])
    return [{"mutare": san, "descriere": ro, "bilant_schimb": g} for g, san, ro in out[:limit]]


def checks(board, limit=8, *, romanian=False):
    moves = [mv for mv in board.legal_moves if board.gives_check(mv)][:limit]
    return [move_to_ro(board, mv, short=True) if romanian else board.san(mv) for mv in moves]


# ---------- forks, pieces in danger, pins, defenders ----------

def detect_fork_after(board, move):
    """Check if `move` lands a piece that simultaneously attacks 2+ valuable or undefended enemy pieces."""
    mover = board.turn
    after = board.copy(stack=False)
    after.push(move)
    sq = move.to_square
    p = after.piece_at(sq)
    if p is None:
        return None
    # If the opponent can immediately capture the attacking piece winning material on that square
    # (e.g., 10...Bxc3+ immediately met by 11.bxc3), it is NOT a real fork.
    if _see_square(after, sq) > 0:
        return None
    mover_val = VAL[p.piece_type]
    targets = []
    for t in chess.SquareSet(after.attacks(sq) & after.occupied_co[not mover]):
        tp = after.piece_at(t)
        if tp is None:
            continue
        is_king = tp.piece_type == chess.KING
        higher = VAL[tp.piece_type] > mover_val
        undefended = not after.attackers(not mover, t) and tp.piece_type != chess.PAWN
        if is_king or higher or undefended:
            targets.append((0 if is_king else -VAL[tp.piece_type], desc(after, t), NAME[tp.piece_type], chess.square_name(t)))
    if len(targets) >= 2:
        targets.sort(key=lambda x: x[0])
        return {
            "piesa_care_ataca": desc(after, sq),
            "tinte": [x[1] for x in targets[:3]],
            "descriere": f"{desc(after, sq)} face o furculiță și atacă simultan " + " și ".join(x[1] for x in targets[:3]),
        }
    return None


def format_fork_threat(board, move, fork):
    """Describe a potential future fork from its current origin square (never as if already on to_square)."""
    from_desc = desc(board, move.from_square)
    to_sq = chess.square_name(move.to_square)
    if board.is_en_passant(move):
        act = f"poate lua en passant pe {to_sq}"
    elif board.is_capture(move) and board.piece_at(move.to_square):
        act = f"poate lua {desc(board, move.to_square)}"
    else:
        act = f"poate muta la {to_sq}"
    return f"{from_desc} {act} și face o furculiță atacând simultan " + " și ".join(fork["tinte"])


def opponent_forks(board, color, limit=3):
    """Check if opponent of `color` has an immediate fork move on the next turn."""
    b = board.copy(stack=False)
    if b.turn == color:
        if b.is_check():
            return []
        b.turn = not color
        b.ep_square = None
    out = []
    for mv in b.legal_moves:
        after = b.copy(stack=False)
        after.push(mv)
        fork = detect_fork_after(b, mv)
        if not fork:
            continue
        if not after.is_check() and see_move(b, mv) < 0:
            continue
        # verify the forking piece isn't simply taken for free unless it's a check or already won material
        attacked = after.attackers(color, mv.to_square)
        defended = after.attackers(not color, mv.to_square)
        if attacked and not defended and not after.is_check():
            # e.g., Nxf7 with Bc4 defends f7; if not defended at all, skip unless capture already won equal+
            if not (b.is_capture(mv) and see_move(b, mv) >= 0):
                continue
        out.append({
            "mutare": b.san(mv),
            "descriere_mutare": move_to_ro(b, mv, short=True),
            **fork,
            "descriere": format_fork_threat(b, mv, fork),
        })
        if len(out) >= limit:
            break
    return out


def pieces_in_danger(board, color):
    """Pieces of `color` the opponent could capture winning material (exchange counted on the square)."""
    b = board.copy(stack=False)
    if b.turn == color:
        if b.is_check():
            return []
        b.turn = not color
        b.ep_square = None
    out = []
    for sq, p in board.piece_map().items():
        if p.color != color or p.piece_type == chess.KING:
            continue
        attackers = board.attackers(not color, sq)
        if not attackers:
            continue
        gains = [see_move(b, mv) for mv in b.generate_legal_captures(to_mask=chess.BB_SQUARES[sq])]
        best = max(gains, default=0)
        if best > 0:
            defenders = board.attackers(color, sq)
            out.append({
                "camp": chess.square_name(sq),
                "piesa": desc(board, sq),
                "atacata_de": [desc(board, s) for s in attackers],
                "aparata_de": [desc(board, s) for s in defenders] or ["nimeni (piesă în aer)"],
                "se_pierde": pawns_word(best),
                "valoare_pierduta": best,
            })
    out.sort(key=lambda x: -x["valoare_pierduta"])
    return out


HOME = chess.Board()


def loose_pieces(board, color):
    """Undefended non-pawn pieces that already left their starting square (not necessarily attacked yet)."""
    out = []
    for sq, p in board.piece_map().items():
        if p.color != color or p.piece_type in (chess.KING, chess.PAWN) or HOME.piece_at(sq) == p:
            continue
        if not board.attackers(color, sq):
            out.append(desc(board, sq))
    return out


def _is_diag(a, b):
    return chess.square_file(a) != chess.square_file(b) and chess.square_rank(a) != chess.square_rank(b)


def pins(board, color):
    """Pieces of `color` pinned to their king (absolute) or to their queen (relative)."""
    out = []
    king = board.king(color)
    for sq, p in board.piece_map().items():
        if p.color != color or p.piece_type == chess.KING or king is None:
            continue
        if board.is_pinned(color, sq):
            ray = chess.SquareSet(board.pin(color, sq))
            pinner = next((s for s in ray if board.piece_at(s) and board.piece_at(s).color != color), None)
            if pinner is not None:
                out.append(f"{desc(board, sq)} e legat(ă) de rege ({chess.square_name(king)}) de "
                           f"{desc(board, pinner)}: nu are voie să părăsească linia")
    for q in board.pieces(chess.QUEEN, color):
        for s, p in board.piece_map().items():
            if p.color == color or p.piece_type not in (chess.BISHOP, chess.ROOK):
                continue
            if not chess.ray(s, q):
                continue
            diag = _is_diag(s, q)
            if (diag and p.piece_type == chess.ROOK) or (not diag and p.piece_type == chess.BISHOP):
                continue
            between = chess.SquareSet(chess.between(s, q) & board.occupied)
            if len(between) == 1:
                mid = next(iter(between))
                mp = board.piece_at(mid)
                if mp.color == color and mp.piece_type != chess.KING:
                    out.append(f"{desc(board, mid)} e legat(ă) de regină ({chess.square_name(q)}) de "
                               f"{desc(board, s)}: dacă se mută, regina e atacată")
    return out


def square_report(board, sq):
    return {
        "camp": chess.square_name(sq),
        "pe_camp": desc(board, sq),
        "atacat_de_alb": [desc(board, s) for s in board.attackers(chess.WHITE, sq)],
        "atacat_de_negru": [desc(board, s) for s in board.attackers(chess.BLACK, sq)],
    }


def removed_defense(before, move, after, color):
    """Own pieces the moved piece used to defend that are now undefended and attacked."""
    out = []
    for t in chess.SquareSet(before.attacks(move.from_square) & before.occupied_co[color]):
        if t == move.to_square:
            continue
        p = after.piece_at(t)
        if p is None or p.color != color:
            continue
        if not after.attackers(color, t) and after.attackers(not color, t):
            out.append(f"după mutare, {desc(after, t)} a rămas fără apărare și se află sub atac")
    return out


# ---------- structure ----------

def _pawn_files(board, color):
    files = [0] * 8
    for sq in board.pieces(chess.PAWN, color):
        files[chess.square_file(sq)] += 1
    return files


def _king_lines(board, color):
    k = board.king(color)
    if k is None:
        return k, chess.SquareSet()
    b = board.copy(stack=False)
    b.set_piece_at(k, chess.Piece(chess.QUEEN, color))
    return k, chess.SquareSet(b.attacks(k))


def _open_lines_text(k, new_sqs):
    far = {}
    for t in new_sqs:
        df = chess.square_file(t) - chess.square_file(k)
        dr = chess.square_rank(t) - chess.square_rank(k)
        d = ((df > 0) - (df < 0), (dr > 0) - (dr < 0))
        dist = max(abs(df), abs(dr))
        if d not in far or dist > far[d][0]:
            far[d] = (dist, t)
    return [f"{chess.square_name(k)}-{chess.square_name(t)}" for _, t in far.values()]


def structure_events(before, move, after):
    color = before.turn
    side = SIDE[color]
    ev = []
    if before.is_castling(move):
        ev.append(f"{side} a făcut rocada")
    else:
        moved = before.piece_at(move.from_square)
        for name, had, has in (
            ("mică", before.has_kingside_castling_rights(color), after.has_kingside_castling_rights(color)),
            ("mare", before.has_queenside_castling_rights(color), after.has_queenside_castling_rights(color)),
        ):
            if had and not has:
                ev.append(f"{side} pierde dreptul la rocada {name}")
        if moved and moved.piece_type == chess.KING and before.fullmove_number < 25:
            ev.append(f"regele {side} s-a mutat fără rocadă")
    fb, fa = _pawn_files(before, color), _pawn_files(after, color)
    if sum(1 for n in fa if n >= 2) > sum(1 for n in fb if n >= 2):
        ev.append(f"{side} își creează pioni dublați")
    for f in range(8):
        if fb[f] and not fa[f]:
            enemy = _pawn_files(after, not color)[f]
            ev.append(f"coloana {'abcdefgh'[f]} devine {'semi-deschisă' if enemy else 'deschisă'} (fără pioni {side})")
    k, lines_before = _king_lines(before, color)
    k_after, lines_after = _king_lines(after, color)
    new = lines_after - lines_before
    if k is not None and k == k_after and len(new) >= 2:
        ev.append(f"mutarea deschide linii spre regele {side}: " + ", ".join(_open_lines_text(k, new)))
    for opp_k_color in (not color,):
        k2, lb = _king_lines(before, opp_k_color)
        _, la = _king_lines(after, opp_k_color)
        if k2 is not None and len(la - lb) >= 3:
            ev.append(f"se deschid linii spre regele {SIDE[opp_k_color]}: " + ", ".join(_open_lines_text(k2, la - lb)))
    return ev


def undeveloped(board):
    home = {chess.WHITE: (chess.B1, chess.G1, chess.C1, chess.F1), chess.BLACK: (chess.B8, chess.G8, chess.C8, chess.F8)}
    out = {}
    for c, sqs in home.items():
        left = [desc(board, s) for s in sqs if board.piece_at(s) and board.piece_at(s).color == c
                and board.piece_at(s).piece_type in (chess.KNIGHT, chess.BISHOP)]
        out[SIDE[c]] = left
    return out


# ---------- lines ----------

def trim_pv(board, pv, min_plies=6, max_plies=12):
    """Cut an engine line where it becomes quiet, so the material count at the end is honest."""
    b = board.copy(stack=False)
    out = []
    for mv in pv[:max_plies]:
        if mv not in b.legal_moves:
            break
        noisy = b.is_capture(mv) or b.gives_check(mv)
        out.append(mv)
        b.push(mv)
        if len(out) >= min_plies and not noisy and not b.is_check():
            break
    return out


def line_facts(board, moves, player):
    b = board.copy(stack=False)
    start = balance(b, player)
    caps, steps, ro_steps, forks = [], [], [], []
    for mv in moves:
        if mv not in b.legal_moves:
            break
        san = b.san(mv)
        ro = move_to_ro(b, mv, short=True)
        who = SIDE_ART[b.turn]
        fk = detect_fork_after(b, mv)
        if fk:
            forks.append(fk["descriere"])
        if b.is_capture(mv):
            caps.append(f"{who}: {ro}")
        b.push(mv)
        steps.append({"uci": mv.uci(), "san": san, "ro": f"{who}: {ro}", "short_ro": ro, "fen": b.fen()})
        ro_steps.append(f"{who}: {ro}")
    text = board.variation_san([chess.Move.from_uci(s["uci"]) for s in steps]) if steps else ""
    facts = {
        "pasi_in_romana": ro_steps,
        "varianta": text,
        "capturi_in_varianta": caps,
        "furculite_in_varianta": forks[:3],
        "schimbare_material_pentru_jucator": balance(b, player) - start,
        "se_termina_cu_mat": b.is_checkmate(),
    }
    return facts, steps


def actual_game_follow(board, remaining_moves, player, max_plies=5):
    """Summarize what ACTUALLY happened in the real game right after this position."""
    b = board.copy(stack=False)
    start_bal = balance(b, player)
    steps_ro = []
    captured_mine = []
    captured_theirs = []
    reply_fork = None
    for index, mv in enumerate(remaining_moves[:max_plies]):
        if mv not in b.legal_moves:
            break
        mover = b.turn
        if index == 1:
            reply_fork = detect_fork_after(b, mv)
        ro = move_to_ro(b, mv, short=True)
        who = SIDE_ART[mover]
        if b.is_capture(mv):
            vp = None if b.is_en_passant(mv) else b.piece_at(mv.to_square)
            vdesc = "pionul" if b.is_en_passant(mv) else (desc(b, mv.to_square) if vp else "o piesă")
            if mover != player:
                captured_mine.append(vdesc)
            else:
                captured_theirs.append(vdesc)
        b.push(mv)
        steps_ro.append(f"{who}: {ro}")
    return {
        "pasi_reali_din_partida": steps_ro,
        "furculita_la_raspuns": reply_fork["descriere"] if reply_fork else None,
        "piese_pierdute_de_jucator_in_partida": captured_mine,
        "piese_capturate_de_jucator_in_partida": captured_theirs,
        "schimbare_material_reala_dupa_pasi": balance(b, player) - start_bal,
        "se_termina_cu_mat": b.is_checkmate(),
    }


# ---------- bundles ----------

def position_facts(board, player):
    mat = material(board)
    facts = {
        "la_mutare": SIDE[board.turn],
        "material": {"alb": mat[chess.WHITE], "negru": mat[chess.BLACK], "bilant_pentru_jucator": balance(board, player)},
        "sah_acum": board.is_check(),
        "piese_in_pericol": {SIDE[c]: pieces_in_danger(board, c) for c in (chess.WHITE, chess.BLACK)},
        "legaturi_pins": {SIDE[c]: pins(board, c) for c in (chess.WHITE, chess.BLACK)},
        "piese_neaparate_ale_jucatorului": loose_pieces(board, player),
        "capturi_pentru_cine_muta": captures(board),
        "sahuri_in_romana": checks(board, romanian=True),
        "sahuri_pentru_cine_muta": checks(board),
    }
    if board.fullmove_number <= 15:
        facts["piese_nedezvoltate"] = undeveloped(board)
    return facts


def move_facts(before, move, player):
    """What one move changes: the facts before vs after it."""
    after = before.copy(stack=False)
    after.push(move)
    mover = before.turn
    danger_before = {d["piesa"] for d in pieces_in_danger(before, mover)}
    new_danger = [d for d in pieces_in_danger(after, mover) if d["piesa"] not in danger_before]
    fork_made = detect_fork_after(before, move)
    opp_forks = opponent_forks(after, mover)
    mates = [m for m in after.legal_moves if _mates(after, m)][:3]
    return {
        "descriere_mutare": move_to_ro(before, move),
        "mutarea": before.san(move),
        "cine_muta": SIDE[mover],
        "este_captura": before.is_capture(move),
        "da_sah": before.gives_check(move),
        "furculita_creata": fork_made["descriere"] if fork_made else None,
        "furculite_permise_adversarului": [f["descriere"] for f in opp_forks],
        "aparare_pierduta": removed_defense(before, move, after, mover),
        "piese_noi_in_pericol_pentru_cine_a_mutat": new_danger,
        "legaturi_dupa_mutare": {SIDE[c]: pins(after, c) for c in (chess.WHITE, chess.BLACK)},
        "evenimente_structurale": structure_events(before, move, after),
        "raspunsuri_adversar_capturi": captures(after),
        "raspunsuri_cu_sah_in_romana": checks(after, romanian=True),
        "raspunsuri_adversar_sahuri": checks(after),
        "mat_imediat_in_romana": [move_to_ro(after, m, short=True) for m in mates],
        "mat_imediat_pentru_adversar": [after.san(m) for m in mates],
    }


def _mates(board, mv):
    board.push(mv)
    mate = board.is_checkmate()
    board.pop()
    return mate
