import http.client
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

import chess
import chess.engine
import chess.pgn
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as chess_app
import coach
import engine as E
import facts as F
import sources
import whatif


EVAL_PGN = """[Event "Test"]
[White "demoplayer"]
[Black "Opponent"]
[Result "0-1"]

1. e4 { [%eval 0.25] } 1... e5 { [%eval 0.20] } 2. Qh5 { [%eval -0.40] } 2... Nc6 { [%eval -0.35] }
3. Qxf7+ { [%eval -7.50] } 3... Kxf7 { [%eval -7.50] } 0-1
"""

SHORT_NO_EVAL_PGN = """[Event "OneMove"]
[White "demoplayer"]
[Black "Opponent"]
[Result "*"]

1. e4 *
"""


MANUEL_PGN = """[White "manuelvp26"]
[Black "demoplayer"]
[WhiteElo "446"]
[BlackElo "390"]
[ECO "C57"]
[ECOUrl "https://www.chess.com/openings/Italian-Game-Knight-Attack"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Nf6 4. Ng5 Ke7 5. Nxf7 Rg8 6. Nxd8 Nxe4 7. Nxc6+ 1-0
"""


class FactsTests(unittest.TestCase):
    def test_capture_narration_and_promotion_counts(self):
        board = chess.Board()
        board.push_san("e4")
        board.push_san("d5")
        self.assertEqual(F.move_to_ro(board, board.parse_san("exd5"), short=True), "Pionul ia pionul de pe d5")
        ep = chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2")
        self.assertIn("pionul de pe d5", F.move_to_ro(ep, ep.parse_san("exd6"), short=True))
        for symbol in ("q", "r", "b", "n"):
            board = chess.Board("7k/P7/8/8/8/8/1PPPPPPP/RNBQKBNR w - - 0 1")
            board.push_uci("a7a8" + symbol)
            self.assertEqual(F.captured_pieces(board)["black"], [])
            self.assertEqual(F.captured_pieces(chess.Board(board.fen()))["black"], [])
        board = chess.Board("7k/P7/8/8/8/8/1PPPPPPP/RNB1KBNR w - - 0 1")
        board.push_uci("a7a8q")
        self.assertEqual(F.captured_pieces(board)["black"], ["q"])

    def test_material_balance_and_desc(self):
        b = chess.Board()
        self.assertEqual(F.material(b), {chess.WHITE: 39, chess.BLACK: 39})
        self.assertEqual(F.balance(b, chess.WHITE), 0)
        self.assertIn("calul alb", F.desc(b, chess.G1))
        self.assertIn("câmpul gol", F.desc(b, chess.E4))
        self.assertEqual(F.pawns_word(1), "1 pion")
        self.assertEqual(F.pawns_word(3), "3 pioni")

    def test_see_move_winning_losing_and_promotion(self):
        b = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1")
        self.assertEqual(F.see_move(b, chess.Move.from_uci("e4d5")), 1)

        b_lose = chess.Board("4k3/8/2p5/3p4/8/8/8/3QK3 w - - 0 1")
        self.assertEqual(F.see_move(b_lose, chess.Move.from_uci("d1d5")), -8)

        b_promo = chess.Board("3rk3/4P3/8/8/8/8/8/4K3 w - - 0 1")
        caps = F.captures(b_promo)
        self.assertTrue(any(c["mutare"].startswith("exd8=Q") and c["bilant_schimb"] > 0 for c in caps))

    def test_pieces_in_danger_pins_and_removed_defense(self):
        b = chess.Board("4k3/8/8/8/4n3/8/8/4K2R w - - 0 1")
        danger_b = F.pieces_in_danger(b, chess.BLACK)
        self.assertEqual(danger_b, [])

        b_hang = chess.Board("4k3/8/8/4n3/8/8/8/4R1K1 b - - 0 1")
        b_hang.turn = chess.WHITE
        danger = F.pieces_in_danger(b_hang, chess.BLACK)
        self.assertEqual(len(danger), 1)
        self.assertIn("3 pioni", danger[0]["se_pierde"])

        b_pin = chess.Board("4k3/8/8/8/8/8/4N3/4K3 w - - 0 1")
        b_pin.set_piece_at(chess.E7, chess.Piece(chess.ROOK, chess.BLACK))
        self.assertTrue(any("legat" in p for p in F.pins(b_pin, chess.WHITE)))

        b_qpin = chess.Board("4k3/8/8/1b6/8/3N4/4Q3/4K3 w - - 0 1")
        self.assertTrue(any("regină" in p for p in F.pins(b_qpin, chess.WHITE)))

        b_rem = chess.Board("4k3/8/8/8/3r4/8/3N4/3Q2K1 w - - 0 1")
        rem = F.removed_defense(b_rem, chess.Move.from_uci("d1b1"), chess.Board("4k3/8/8/8/3r4/8/3N4/1Q4K1 b - - 0 1"), chess.WHITE)
        self.assertTrue(any("calul alb de pe d2" in r for r in rem))

    def test_structure_events_king_move_does_not_claim_old_square_lines(self):
        before = chess.Board("4k3/8/8/8/8/8/4PPPP/4K2R w K - 0 1")
        mv = chess.Move.from_uci("e1f1")
        after = before.copy()
        after.push(mv)
        ev = F.structure_events(before, mv, after)
        self.assertTrue(any("pierde dreptul" in e for e in ev))
        self.assertFalse(any("deschide linii spre regele alb" in e for e in ev))

    def test_position_and_move_facts_and_trim_pv(self):
        b = chess.Board("r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3")
        pf = F.position_facts(b, chess.WHITE)
        self.assertEqual(pf["la_mutare"], "alb")
        self.assertIn("piese_nedezvoltate", pf)
        mv = chess.Move.from_uci("f1b5")
        mf = F.move_facts(b, mv, chess.WHITE)
        self.assertEqual(mf["mutarea"], "Bb5")
        pv = F.trim_pv(b, [mv, chess.Move.from_uci("a7a6"), chess.Move.from_uci("b5a4")], min_plies=2, max_plies=6)
        self.assertEqual(len(pv), 2)
        lf, steps = F.line_facts(b, pv, chess.WHITE)
        self.assertEqual(len(steps), 2)
        self.assertIn("Bb5", lf["varianta"])


class EngineTests(unittest.TestCase):
    def tearDown(self):
        E.ENGINE.reopen()
        E.ENGINE.close()

    def test_analyse_manuelvp26_real_stockfish(self):
        try:
            E.find_stockfish()
        except RuntimeError:
            self.skipTest("Stockfish binary not available")
        game = sources.parse_pgn(MANUEL_PGN)
        player = sources.detect_player(game, ["demoplayer"], "auto")
        self.assertEqual(player, chess.BLACK)
        E.ENGINE.reopen()
        result, _ = E.analyse(game, player, depth=8)
        plies = result["plies"]
        self.assertEqual(len(plies), 13)
        self.assertEqual([p["san"] for p in plies[7:]], ["Ke7", "Nxf7", "Rg8", "Nxd8", "Nxe4", "Nxc6+"])
        for i in (7, 8):
            text = plies[i]["coach_short"]
            for fact in ("furculiță", "regina", "tura"):
                self.assertIn(fact, text)
        for i in (7, 9):
            self.assertIn("ai pierdut regina neagră de pe d8", plies[i]["coach_short"])
            self.assertNotIn("bună și practică", plies[i]["coach_short"])
        self.assertIn("albul a luat regina neagră de pe d8", plies[8]["coach_short"].lower())
        self.assertIn("Calul ia regina de pe d8", plies[10]["ro"])
        self.assertIn("Calul ia calul de pe c6", plies[12]["ro"])
        for p in plies:
            text = p["coach_short"]
            self.assertNotIn("—", text)
            self.assertLessEqual(text.count(":"), 1)
            if p["color"] == "white":
                self.assertTrue(text.startswith("Albul "), text)
                self.assertNotRegex(text.lower(), r"\b(tu|ai|jucai|aveai|îți|ți-ai)\b")
        for moment in result["moments"]:
            self.assertEqual(moment["best_steps"][0]["uci"], plies[moment["k"]]["best_uci"])

    def test_all_classes_prioritize_real_tactics(self):
        game = sources.parse_pgn(MANUEL_PGN)
        moves = list(game.mainline_moves())
        board = game.board()
        for mv in moves[:7]:
            board.push(mv)
        for k in (7, 8, 9):
            follow = F.actual_game_follow(board, moves[k:], chess.BLACK)
            for cls in E.CLASS_ORDER:
                text = E._instant_coach_comment(board, moves[k], cls, None, None, {}, {}, follow,
                                                board.turn, chess.BLACK)
                if k == 8:
                    self.assertIn("Albul", text)
                    self.assertIn("tura neagră de pe h8", text)
                else:
                    self.assertIn("ai pierdut regina neagră de pe d8", text)
                if k != 9:
                    self.assertIn("furculiță", text)
            board.push(moves[k])

    def test_already_hanging_piece_is_not_a_sacrifice(self):
        board = chess.Board("4r1k1/8/8/8/8/8/4N3/1B4K1 w - - 0 1")
        self.assertFalse(E._is_real_sacrifice(board, board.parse_san("Bc2")))
        board = chess.Board("4r1k1/8/8/8/8/8/4R3/6K1 w - - 0 1")
        self.assertFalse(E._is_real_sacrifice(board, board.parse_san("Re3")))
        self.assertTrue(E._is_real_sacrifice(chess.Board("4r1k1/8/8/8/8/8/3R4/6K1 w - - 0 1"),
                                             chess.Move.from_uci("d2e2")))

    def test_positive_best_line_and_alternative_stay_separate(self):
        board = chess.Board()
        a, b = board.parse_san("e4"), board.parse_san("d4")
        top = [{"cp": 30, "mate": None, "pv": [a]}, {"cp": 15, "mate": None, "pv": [b]}]
        with patch.object(E.ENGINE, "analyse", return_value=top):
            for cls in ("great", "best", "excellent", "good", "mistake"):
                bundle = E.deep_ply_bundle([a], board, 0, cls, top, chess.BLACK, 8)
                self.assertEqual(bundle["best_steps"][0]["uci"], "e2e4")
                self.assertEqual(bundle["alt_steps"][0]["uci"], "d2d4")
                self.assertEqual(bundle["facts"]["mutarea_buna_romana"], "Pionul de pe e2 la e4")

    def test_win_chance_no_overflow(self):
        self.assertAlmostEqual(E.win_chance(0), 0.0, places=6)
        self.assertAlmostEqual(E.win_chance(100_000_000), 1.0, places=6)
        self.assertAlmostEqual(E.win_chance(-100_000_000), -1.0, places=6)

    def test_terminal_and_format_helpers(self):
        mate_b = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")
        t = E.terminal_eval(mate_b)
        self.assertEqual(t["cp"], -E.MATE)
        self.assertEqual(t["mate"], 0)
        self.assertIn("adversarul", E.fmt_eval(t["cp"], t["mate"], chess.WHITE))
        self.assertEqual(E.fmt_short(100, None, chess.WHITE), "+1.0")
        self.assertEqual(E.fmt_short(100, 3, chess.BLACK), "-M3")

    def test_fork_threat_uses_origin_square_and_prefers_engine_refutation(self):
        # Exact screenshot FEN (Bd6 blocks Qd8, so c4->d5 is unattacked; Stockfish refutation is Bxf7+)
        board = chess.Board("rnbq2k1/pp3rpp/3b1n2/8/2BpN3/8/PPP2PPP/R1BQR1K1 b - - 0 12")
        mv = chess.Move.from_uci("f6e4")
        mf = F.move_facts(board, mv, chess.BLACK)
        allowed = mf["furculite_permise_adversarului"]
        self.assertTrue(all("de pe d5" not in item for item in allowed), allowed)
        self.assertTrue(any("de pe c4" in item and "la d5" in item for item in allowed), allowed)

        comment = E._live_practice_comment(
            board, mv, "inaccuracy",
            chess.Move.from_uci("c8f5"), "Nebunul la f5",
            chess.BLACK, chess.WHITE,
            after_best_mv=chess.Move.from_uci("c4f7"),
        )
        self.assertNotIn("de pe d5", comment)
        self.assertIn("f7", comment)

        good_comment = E._live_practice_comment(
            board, mv, "good",
            None, None,
            chess.BLACK, chess.WHITE,
            after_best_mv=chess.Move.from_uci("c4f7"),
        )
        self.assertNotIn("de pe d5", good_comment)
        self.assertNotIn("furculiță", good_comment)

        # When Be6 + Qd8 attack d5 (and d4 blocks Qd1), c4->d5 loses a piece and stays filtered out
        unsound_board = chess.Board("rnbq2k1/pp3rpp/4bn2/8/2BpN3/8/PPP2PPP/R1BQR1K1 b - - 0 12")
        self.assertEqual(F.move_facts(unsound_board, mv, chess.BLACK)["furculite_permise_adversarului"], [])

    def test_captured_attacker_not_reported_as_fork_or_material_loss_on_equal_trade(self):
        # Exact screenshot 10...Bxc3+?!: bishop takes knight on c3 with check, 11.bxc3 recaptures equal
        b = chess.Board("r2qk2r/1bp2ppp/p1p2n2/1p2N3/1b2P3/P1NP4/1PP2PPP/R1BQK2R b KQkq - 0 10")
        mv = chess.Move.from_uci("b4c3")
        self.assertIsNone(F.detect_fork_after(b, mv))
        comment = E._instant_coach_comment(
            b, mv, "inaccuracy",
            chess.Move.from_uci("b4d6"), "Nebunul la d6",
            {"cp": 110, "mate": None},
            {"cp": 190, "mate": None, "pv": [chess.Move.from_uci("b2c3")]},
            {}, chess.BLACK, chess.BLACK,
        )
        self.assertNotIn("furculiță", comment.lower())
        self.assertNotIn("câștigând material", comment.lower())

    def test_one_move_pgn_without_eval_uses_stockfish_not_lichess(self):
        game = sources.parse_pgn(SHORT_NO_EVAL_PGN)
        with patch.object(E.ENGINE, "analyse", return_value=[{"cp": 30, "mate": None, "pv": []}, {"cp": 10, "mate": None, "pv": []}]):
            evals, src = E.evaluate_game(game, depth=8)
        self.assertEqual(src, "Stockfish d8")
        self.assertEqual(len(evals), 2)

    def test_evaluate_game_lichess_evals_and_find_moments(self):
        game = sources.parse_pgn(EVAL_PGN)
        evals, src = E.evaluate_game(game, depth=12)
        self.assertEqual(src, "lichess")
        self.assertEqual(len(evals), 7)
        moments = E.find_moments(game, evals, chess.WHITE)
        kinds = {m["kind"] for m in moments}
        self.assertIn("blunder", kinds)

    def test_engine_rejects_invalid_board_without_starting(self):
        bad = chess.Board("8/8/8/8/8/8/8/8 w - - 0 1")
        with self.assertRaises(ValueError):
            E.ENGINE.analyse(bad, depth=8)
        self.assertIsNone(E.ENGINE._eng)

    def test_engine_start_cleans_up_on_configure_failure(self):
        fake_eng = MagicMock()
        fake_eng.timeout = 10.0
        fake_eng.configure.side_effect = RuntimeError("bad option")
        with patch("engine.find_stockfish", return_value="stockfish.exe"), \
             patch("chess.engine.SimpleEngine.popen_uci", return_value=fake_eng):
            with self.assertRaises(RuntimeError):
                E.ENGINE.analyse(chess.Board(), depth=8)
        fake_eng.close.assert_called()
        self.assertIsNone(E.ENGINE._eng)

    def test_engine_shutdown_blocks_respawn_and_reopen_restores(self):
        E.ENGINE.shutdown()
        with self.assertRaises(RuntimeError):
            E.ENGINE.analyse(chess.Board(), depth=8)
        self.assertIsNone(E.ENGINE._eng)
        E.ENGINE.reopen()

    def test_real_stockfish_analyse_and_clean_shutdown(self):
        try:
            E.find_stockfish()
        except RuntimeError:
            self.skipTest("Stockfish binary not available")
        E.ENGINE.reopen()
        b = chess.Board("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
        res = E.ENGINE.analyse(b, depth=8, time=0.3, multipv=1)
        self.assertTrue(res[0]["pv"])
        self.assertIsNotNone(E.ENGINE._eng)
        pid = E.ENGINE._eng.transport.get_pid()
        E.ENGINE.shutdown()
        self.assertIsNone(E.ENGINE._eng)
        time.sleep(0.1)
        if sys.platform == "win32" and pid:
            import ctypes
            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
            if handle:
                code = ctypes.c_ulong()
                ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
                ctypes.windll.kernel32.CloseHandle(handle)
                self.assertNotEqual(code.value, 259)  # STILL_ACTIVE == 259


class SourcesTests(unittest.TestCase):
    def test_parse_pgn_validation(self):
        with self.assertRaises(ValueError):
            sources.parse_pgn("")
        with self.assertRaises(ValueError):
            sources.parse_pgn("   \n  ")
        with self.assertRaises(ValueError):
            sources.parse_pgn('[Event "Empty"]\n*')
        with self.assertRaises(ValueError):
            sources.parse_pgn('[Variant "Chess960"]\n[FEN "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"]\n\n1. e4 *')
        with self.assertRaises(ValueError):
            sources.parse_pgn('[Variant "Crazyhouse"]\n\n1. e4 *')
        with self.assertRaises(ValueError):
            sources.parse_pgn('[SetUp "1"]\n[FEN "4k3/8/8/8/4P3/8/8/8 w - - 0 1"]\n\n1. e5 *')
        g = sources.parse_pgn(SHORT_NO_EVAL_PGN)
        self.assertEqual(sources.detect_player(g, ["demoplayer"], "auto"), chess.WHITE)
        self.assertEqual(sources.detect_player(g, ["opponent"], "auto"), chess.BLACK)
        self.assertEqual(sources.detect_player(g, ["other"], "black"), chess.BLACK)

    def test_lichess_pgn_validation_and_mocked_fetch(self):
        for bad in ("", "https://lichess.org/study/abcdefgh", "not a url"):
            with self.assertRaises(ValueError):
                sources.lichess_pgn(bad)
        with patch("sources._get", return_value=SHORT_NO_EVAL_PGN) as m:
            gid, pgn = sources.lichess_pgn("https://lichess.org/kXR5V42tabcd/black")
        self.assertEqual(gid, "li-kXR5V42t")
        self.assertIn("1. e4", pgn)
        m.assert_called_once()

    def test_chesscom_country_cache_and_fallback(self):
        sources._COUNTRY_CACHE.clear()
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {"LOCALAPPDATA": td}):
            with patch("sources._get", return_value=json.dumps({"country": "https://api.chess.com/pub/country/MD"})) as m:
                self.assertEqual(sources.chesscom_country("demoplayer"), "MD")
                self.assertEqual(sources.chesscom_country("DEMOPLAYER"), "MD")
                self.assertEqual(sources.cached_country("demoplayer"), "MD")
                self.assertEqual(m.call_count, 1)

            with patch("sources._get", return_value=json.dumps({"country": "https://api.chess.com/pub/country/DZ"})) as m2:
                batch = sources.chesscom_countries(["demoplayer", "rostomad", "bad user!"])
                self.assertEqual(batch, {"demoplayer": "MD", "rostomad": "DZ"})
                self.assertEqual(m2.call_count, 1)

            with patch("sources._get", side_effect=ValueError("network down")), patch("sources.time.sleep"):
                self.assertEqual(sources.chesscom_country("other_user"), "")
            self.assertEqual(sources.chesscom_country("bad user!"), "")

    def test_chesscom_games_validation_and_malformed_json(self):
        for bad_user in ("", "a", "../admin", "bad user"):
            with self.assertRaises(ValueError):
                sources.chesscom_games(bad_user)

        with patch("sources._get", return_value="[]"):
            with self.assertRaises(ValueError):
                sources.chesscom_games("valid_user")

        archives = json.dumps({"archives": ["https://evil.example.com/1", "https://api.chess.com/pub/player/u/games/2026/12"]})
        month = json.dumps({"games": [
            {"rules": "chess960", "pgn": "1. e4 *", "url": "https://chess.com/1", "white": {}, "black": {}},
            {"rules": "chess", "pgn": SHORT_NO_EVAL_PGN, "url": "https://www.chess.com/game/live/123",
             "white": {"username": "demoplayer", "rating": 500, "result": "win"},
             "black": {"username": "foe", "rating": 490, "result": "resigned"},
             "time_class": "rapid", "end_time": 1700000000},
        ]})
        with patch("sources._get", side_effect=[archives, month]):
            games = sources.chesscom_games("demoplayer")
        self.assertEqual(len(games), 1)
        self.assertEqual(games[0]["id"], "cc-123")
        self.assertEqual(games[0]["result"], "win")


class WhatIfAndCoachTests(unittest.TestCase):
    def test_mentioned_moves_parses_san_illegal_and_romanian_pieces(self):
        b = chess.Board()
        legal, illegal, sqs = whatif.mentioned_moves(b, "De ce nu Nf3 sau Qh8 sau nebunul pe c4 ori d4?")
        sans = [b.san(m) for m in legal]
        self.assertIn("Nf3", sans)
        self.assertIn("Qh8", illegal)
        self.assertIn(chess.C4, sqs)

        b_promo = chess.Board("k7/4P3/8/8/8/8/8/4K3 w - - 0 1")
        legal_p, illegal_p, _ = whatif.mentioned_moves(b_promo, "Merge e8Q?")
        self.assertEqual([m.uci() for m in legal_p], ["e7e8q"])
        self.assertEqual(illegal_p, [])

        # Lowercase SAN parsing (bc5, bb4, nf6, o-o)
        prev_b = chess.Board("r1bqk2r/1pp1bppp/p1p2n2/8/2N1P3/2N5/PPPP1PPP/R1BQK2R b KQkq - 0 1")
        low_legal, low_illegal, _ = whatif.mentioned_moves(prev_b, "de ce bc5 e mai bun decat bb4 sau o-o?")
        low_sans = [prev_b.san(m) for m in low_legal]
        self.assertIn("Bc5", low_sans)
        self.assertIn("Bb4", low_sans)
        self.assertIn("O-O", low_sans)
        self.assertEqual(low_illegal, [])
        self.assertEqual(prev_b.san(whatif._parse_any_move(prev_b, "bc5")), "Bc5")
        self.assertEqual(prev_b.san(whatif._parse_any_move(prev_b, "f6e4")), "Nxe4")

    def test_chat_toolbox_and_multiround_tool_calling(self):
        prev_fen = "r1bqk2r/1pp1bppp/p1p2n2/8/2N1P3/2N5/PPPP1PPP/R1BQK2R b KQkq - 0 1"
        cur_fen = "r1bqk2r/1pp2ppp/p1p2n2/8/1bN1P3/2N5/PPPP1PPP/R1BQK2R w KQkq - 1 2"
        fake_top = [{"cp": 80, "mate": None, "pv": [chess.Move.from_uci("f2f3")]}]
        with patch.object(E.ENGINE, "analyse", return_value=fake_top):
            tb = whatif.ChatToolbox(cur_fen, chess.BLACK, prev_fen=prev_fen, depth=10)
            # Even if called with from_position="current" on Black moves bc5/bb4, smart fallback switches to previous!
            cmp_res = tb.execute("compare_moves", {"moves": ["bc5", "bb4"], "from_position": "current"})
            self.assertEqual(cmp_res["pozitie_folosita"], "anterioara")
            self.assertEqual([r["mutarea"] for r in cmp_res["comparatie"]], ["Bc5", "Bb4"])
            self.assertTrue(all(c["start_fen"] == prev_fen for c in tb.checked))

            sim_res = tb.execute("simulate_line", {"moves": ["bc5", "f3", "o-o"], "from_position": "previous"})
            self.assertEqual(len(sim_res["pasi_simulati_in_romana"]), 3)
            self.assertTrue(any("→" in c["ro"] and c["start_fen"] == prev_fen for c in tb.checked))

        calls = [
            {
                "text": "",
                "model": "Helium low",
                "seconds": 0.4,
                "parts": [{"functionCall": {"name": "compare_moves", "args": {"moves": ["bc5", "bb4"]}, "id": "call_1"}}],
                "function_calls": [{"name": "compare_moves", "args": {"moves": ["bc5", "bb4"]}, "id": "call_1"}],
            },
            {
                "text": "Nebunul pe c5 controlează centrul și nu pierde timp.",
                "model": "Helium low",
                "seconds": 0.5,
                "parts": [{"text": "Nebunul pe c5 controlează centrul și nu pierde timp."}],
                "function_calls": [],
            },
        ]
        seen_calls = []

        def runner(name, args):
            seen_calls.append((name, args))
            return {"pozitie_folosita": "anterioara", "comparatie": [{"descriere_mutare": "Nebunul la c5", "mutarea": "Bc5", "evaluare_dupa": "+0.1"}]}

        with patch("coach.generate", side_effect=calls) as mg:
            out = coach.chat("special", "gemini-helium", "low", [], "de ce bc5?", {"fen": cur_fen},
                             tools=whatif.CHAT_TOOLS, tool_runner=runner)
        self.assertEqual(seen_calls, [("compare_moves", {"moves": ["bc5", "bb4"]})])
        self.assertEqual(mg.call_count, 2)
        second_contents = mg.call_args_list[1][0][4]
        fr = second_contents[-1]["parts"][0]["functionResponse"]
        self.assertEqual(fr["id"], "call_1")
        self.assertNotIn("mutarea", fr["response"]["result"]["comparatie"][0])
        self.assertIn("Nebunul pe c5", out["text"])

    def test_build_sheet_rejects_illegal_and_skips_engine_on_gameover(self):
        with self.assertRaises(ValueError):
            whatif.build_sheet("8/8/8/8/8/8/8/8 w - - 0 1", "de ce?", chess.WHITE)
        mate_fen = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
        sheet, checked = whatif.build_sheet(mate_fen, "de ce?", chess.WHITE)
        self.assertEqual(checked, [])
        self.assertIn("partida_s-a_terminat", sheet)

    def test_empty_models_are_never_cached(self):
        with patch.dict(coach._MODELS, {}, clear=True), patch("coach.time.sleep"):
            for response in ({"models": {}}, {"models": []}, {"models": {"tab_hidden": {}}}):
                with patch("coach._post", return_value=response):
                    with self.assertRaises(RuntimeError):
                        coach.list_models()
                    self.assertNotIn("special", coach._MODELS)
            old = [{"base": "old"}]
            coach._MODELS["special"] = (0, old)
            with patch("coach._post", return_value={"models": {}}):
                self.assertEqual(coach.list_models(force=True), old)
                self.assertEqual(coach._MODELS["special"], (0, old))

    def test_no_raw_notation_in_ai_replies(self):
        for text in ("5. exd5 Na5 6. Bb5+ c6", "Joacă **Nxf7**.", "e4 e5", "e2e4"):
            with patch("coach.generate", return_value={"text": text}):
                with self.assertRaises(RuntimeError):
                    coach.chat("special", "m", "low", [], "De ce?", {})
        text = "Calul ia regina de pe d8."
        self.assertEqual(coach._plain_reply({"text": text})["text"], text)
        sheet = {"cine_a_mutat": "alb", "jucatorul_analizat_joaca_cu": "negru",
                 "ce_schimba_mutarea_jucata": {"furculita_creata": "calul atacă regina și tura"}}
        for wrong in ("Tu ai atacat regina și tura.", "Albul a atacat tura."):
            with patch("coach.generate", return_value={"text": wrong}):
                with self.assertRaises(RuntimeError):
                    coach.explain("special", "m", "low", sheet)
        right = "Albul a atacat simultan regina și tura."
        with patch("coach.generate", return_value={"text": right}):
            self.assertEqual(coach.explain("special", "m", "low", sheet)["text"], right)

        # Opponent move may mention the user's reply ("ai luat...") without attributing the opponent move to "tu".
        opp_reply = "În partidă, Negrul a mutat pionul la e5 și ai luat pionul cu calul."
        opp_sheet = {"cine_a_mutat": "negru", "jucatorul_analizat_joaca_cu": "alb",
                     "ce_s_a_intamplat_in_partida_reala": {}}
        with patch("coach.generate", return_value={"text": opp_reply}):
            self.assertEqual(coach.explain("special", "m", "low", opp_sheet)["text"], opp_reply)

        # Style-retry automatically fixes a first draft with notation or wrong color
        with patch("coach.generate", side_effect=[
            {"text": "5. exd5 Na5", "model": "M", "seconds": 0.1},
            {"text": "Pionul ia pionul de pe d5.", "model": "M", "seconds": 0.1},
        ]) as mg_retry:
            fixed = coach.explain("special", "m", "low", opp_sheet)
            self.assertEqual(fixed["text"], "Pionul ia pionul de pe d5.")
            self.assertEqual(mg_retry.call_count, 2)

    def test_coach_pool_url_list_models_generate_and_chat(self):
        with tempfile.TemporaryDirectory() as td:
            orch = os.path.join(td, "orch")
            os.makedirs(orch)
            with open(os.path.join(orch, "proxy-special.json"), "w", encoding="utf-8") as f:
                f.write("[1, 2, 3]")
            with patch.dict(os.environ, {"LOCALAPPDATA": td}):
                self.assertEqual(coach.pool_url("special"), "http://127.0.0.1:4791")

        coach._MODELS.clear()
        fake_models = {
            "models": {
                "tab_hidden": {"supportsThinking": True},
                "claude-sonnet-5-5-medium": {"supportsThinking": True, "displayName": "Sonnet 5.5 (Medium)", "modelProvider": "ANTHROPIC"},
                "gemini-flash": {"supportsThinking": True, "displayName": "Flash", "modelProvider": None},
            }
        }
        with patch("coach._post", return_value=fake_models):
            ms = coach.list_models("special", force=True)
        self.assertEqual(len(ms), 2)
        self.assertEqual(ms[0]["provider"], "anthropic")

        with patch("coach._post", side_effect=http.client.IncompleteRead(b"")), \
             patch("coach.time.sleep"):
            self.assertEqual(coach.list_models("special", force=True), ms)

        # Stale cache survives transient timeout when force=False
        coach._MODELS["special"] = (0.0, ms)
        with patch("coach._post", side_effect=TimeoutError("timed out")), \
             patch("coach.time.sleep"):
            fallback = coach.list_models("special", force=False)
        self.assertEqual(len(fallback), 2)

        with patch("coach.resolve", return_value=("claude-sonnet-5-5-medium", "medium", True, "Sonnet 5.5")), \
             patch("coach._post", side_effect=[http.client.RemoteDisconnected("bye"), {"response": {"candidates": [{"content": {"parts": [{"thought": True, "text": "secret"}, {"text": "Mută calul."}]}}]}}]), \
             patch("coach.time.sleep"):
            res = coach.explain("special", "claude-sonnet-5-5", "medium", {"a": 1})
        self.assertEqual(res["text"], "Mută calul.")

        with patch("coach.resolve", return_value=("m", "low", False, "Flash")), \
             patch("coach._post", return_value={"error": {"message": "bad prompt"}}):
            with self.assertRaises(RuntimeError):
                coach.explain("special", "m", "low", {"a": 1})

        with patch("coach.generate", return_value={"text": "ok", "model": "x", "seconds": 0.1}) as mg:
            coach.chat("special", "m", "low", [{"role": "coach", "text": None}, {"role": "coach", "text": "Salut"}, {"role": "user", "text": "A"}], "De ce?", {"fen": "x"})
        contents = mg.call_args[0][4]
        self.assertEqual(contents[0]["role"], "user")
        self.assertEqual(contents[1]["role"], "model")
        self.assertEqual(contents[2]["role"], "user")

    def test_gemini_api_pool_models_headers_and_config(self):
        ms = coach.list_models("gemini")
        self.assertEqual([m["base"] for m in ms], ["gemini-3.5-flash", "gemini-helium", "gemini-4-hydrogen", "gemini-3.5-flash-lite"])

        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "GOOGLE_API_KEY": ""}, clear=False):
            with self.assertRaises(RuntimeError) as cm:
                coach.generate("gemini", "gemini-3.5-flash", "low", "sys", [{"role": "user", "parts": [{"text": "hi"}]}])
            self.assertIn("GEMINI_API_KEY", str(cm.exception))

        seen = {}

        def fake_post_gemini(model_id, payload, api_key, timeout):
            seen["model_id"] = model_id
            seen["payload"] = payload
            seen["api_key"] = api_key
            return {
                "candidates": [{
                    "content": {
                        "parts": [
                            {"thought": True, "text": "thinking"},
                            {"functionCall": {"name": "simulate_line", "args": {"moves": ["e4"]}}},
                        ]
                    }
                }]
            }

        with patch("coach._post_gemini", side_effect=fake_post_gemini):
            out = coach.generate(
                "gemini", "gemini-3.5-flash", "medium", "SYS",
                [{"role": "user", "parts": [{"text": "hi"}]}],
                tools=whatif.CHAT_TOOLS, api_key="test-key-header",
            )
        self.assertEqual(seen["model_id"], "gemini-3.5-flash")
        self.assertEqual(seen["api_key"], "test-key-header")
        self.assertEqual(seen["payload"]["generationConfig"]["thinkingConfig"]["thinkingBudget"], 2048)
        self.assertEqual(out["function_calls"][0]["name"], "simulate_line")

        # Multi-key rotation: 429 on first key rotates immediately to second key
        seen_keys = []

        def fake_rotate_gemini(model_id, payload, api_key, timeout):
            seen_keys.append(api_key)
            if len(seen_keys) == 1:
                raise urllib.error.HTTPError("https://example.invalid", 429, "quota", {}, io.BytesIO(b"quota exceeded"))
            return {"candidates": [{"content": {"parts": [{"text": "Pionul la e4 controlează centrul."}]}}]}

        with patch.dict(os.environ, {"GEMINI_API_KEY": "k1,k2", "GOOGLE_API_KEY": ""}, clear=False):
            with patch.object(coach, "_GEMINI_KEY_IDX", 0), patch("coach._post_gemini", side_effect=fake_rotate_gemini), patch("coach.time.sleep"):
                rotated = coach.generate(
                    "gemini", "gemini-3.5-flash", "high", "SYS",
                    [{"role": "user", "parts": [{"text": "hi"}]}],
                )
        self.assertEqual(seen_keys, ["k1", "k2"])
        self.assertIn("e4", rotated["text"])

        # Cross-model failover: 503 across all keys on gemini-helium cascades to gemini-3.5-flash
        calls = []

        def fake_failover_gemini(model_id, payload, api_key, timeout):
            calls.append((model_id, api_key))
            if model_id == "gemini-helium":
                raise urllib.error.HTTPError("https://example.invalid", 503, "busy", {}, io.BytesIO(b"high demand"))
            return {"candidates": [{"content": {"parts": [{"text": "Pionul la e4 deschide centrul."}]}}]}

        with patch.dict(os.environ, {"GEMINI_API_KEY": "k1,k2", "GOOGLE_API_KEY": ""}, clear=False):
            with patch.object(coach, "_GEMINI_KEY_IDX", 0), patch("coach._post_gemini", side_effect=fake_failover_gemini), patch("coach.time.sleep"):
                fb_out = coach.generate(
                    "gemini", "gemini-helium", "low", "SYS",
                    [{"role": "user", "parts": [{"text": "hi"}]}],
                )
        self.assertEqual(calls, [("gemini-helium", "k1"), ("gemini-helium", "k2"), ("gemini-3.5-flash", "k1")])
        self.assertEqual(fb_out["model"], "Gemini 3.5 Flash low")
        self.assertIn("e4", fb_out["text"])

        with TestClient(chess_app.app) as client:
            with patch.dict(os.environ, {"CHESS_COACH_CLOUD": "1", "GEMINI_API_KEY": ""}, clear=False):
                cfg = client.get("/api/config")
                self.assertEqual(cfg.status_code, 200)
                self.assertEqual(cfg.json(), {"cloud": True, "default_pool": "gemini", "has_server_gemini_key": False})
            gms = client.get("/api/models", params={"pool": "gemini"})
            self.assertEqual(gms.status_code, 200)
            self.assertEqual(gms.json()["models"][0]["base"], "gemini-3.5-flash")


class ApiTests(unittest.TestCase):
    def setUp(self):
        chess_app.JOBS.clear()
        chess_app.GAMES.clear()
        chess_app.PGN_CACHE.clear()
        chess_app.EVAL_CACHE.clear()
        chess_app.EXPLAIN_CACHE.clear()

    def test_static_root_and_path_traversal_blocked(self):
        with TestClient(chess_app.app) as client:
            r = client.get("/")
            self.assertEqual(r.status_code, 200)
            self.assertIn("Chess Coach", r.text)
            self.assertEqual(client.get("/favicon.ico").status_code, 200)
            self.assertEqual(client.get("/static/favicon.svg").status_code, 200)
            r_trav = client.get("/static/../app.py")
            self.assertEqual(r_trav.status_code, 404)

    def test_legal_and_move_validation(self):
        with TestClient(chess_app.app) as client:
            ok = client.get("/api/legal", params={"fen": chess.STARTING_FEN})
            self.assertEqual(ok.status_code, 200)
            self.assertIn("e4", ok.json()["dests"]["e2"])

            bad_fen = client.get("/api/legal", params={"fen": "not-a-fen"})
            self.assertEqual(bad_fen.status_code, 400)

            illegal_board = client.get("/api/legal", params={"fen": "8/8/8/8/8/8/8/8 w - - 0 1"})
            self.assertEqual(illegal_board.status_code, 400)

            mv = client.post("/api/move", json={"fen": chess.STARTING_FEN, "uci": "e2e4"})
            self.assertEqual(mv.status_code, 200)
            self.assertEqual(mv.json()["san"], "e4")

            promo_fen = "k7/4P3/8/8/8/8/8/4K3 w - - 0 1"
            promo_auto = client.post("/api/move", json={"fen": promo_fen, "uci": "e7e8"})
            self.assertEqual(promo_auto.status_code, 200)
            self.assertEqual(promo_auto.json()["uci"], "e7e8q")

            promo_n = client.post("/api/move", json={"fen": promo_fen, "uci": "e7e8n"})
            self.assertEqual(promo_n.status_code, 200)
            self.assertEqual(promo_n.json()["uci"], "e7e8n")

            bad_mv = client.post("/api/move", json={"fen": chess.STARTING_FEN, "uci": "e2e5"})
            self.assertEqual(bad_mv.status_code, 400)

            bad_promo = client.post("/api/move", json={"fen": chess.STARTING_FEN, "uci": "e2e4q"})
            self.assertEqual(bad_promo.status_code, 400)

            bad_uci = client.post("/api/move", json={"fen": chess.STARTING_FEN, "uci": "invalid"})
            self.assertEqual(bad_uci.status_code, 422)

    def test_analyze_explain_chat_models_and_error_paths(self):
        fake_deep = [{"cp": -50, "mate": None, "pv": [chess.Move.from_uci("g8f6"), chess.Move.from_uci("f3e5")]},
                     {"cp": -120, "mate": None, "pv": [chess.Move.from_uci("d7d6")]}]
        with TestClient(chess_app.app) as client:
            self.assertEqual(client.get("/api/models", params={"pool": "bogus"}).status_code, 400)
            with patch("coach.list_models", side_effect=RuntimeError("proxy down")):
                self.assertEqual(client.get("/api/models").status_code, 503)

            with patch("sources.chesscom_games", return_value=[
                {"id": "cc-999", "url": "https://chess.com/game/999", "pgn": SHORT_NO_EVAL_PGN,
                 "color": "white", "opponent": "foe", "opp_rating": 500, "my_rating": 500,
                 "result": "win", "result_detail": "resigned", "time_class": "rapid", "end_time": 1700000000, "accuracy": 90.0}
            ]):
                cc = client.get("/api/chesscom/demoplayer")
                self.assertEqual(cc.status_code, 200)
                self.assertNotIn("pgn", cc.json()[0])
                self.assertIn("cc-999", chess_app.PGN_CACHE)

            self.assertEqual(client.get("/api/chesscom/!bad!").status_code, 400)
            self.assertEqual(client.post("/api/analyze", json={"source": "chesscom", "id": "missing"}).status_code, 400)
            self.assertEqual(client.post("/api/analyze", json={"source": "pgn", "pgn": '[Variant "Chess960"]\n\n1. e4 *'}).status_code, 400)
            self.assertEqual(client.get("/api/job/doesnotexist").status_code, 404)

            with patch("sources.lichess_pgn", return_value=("li-bad12345", '[Variant "Crazyhouse"]\n\n1. e4 *')):
                self.assertEqual(client.post("/api/analyze", json={"source": "lichess", "link": "https://lichess.org/bad12345"}).status_code, 400)

            with patch.object(E.ENGINE, "analyse", return_value=fake_deep):
                r = client.post("/api/analyze", json={"source": "pgn", "pgn": EVAL_PGN, "username": "demoplayer"})
                self.assertEqual(r.status_code, 200)
                jid = r.json()["job_id"]
                job_data = None
                for _ in range(50):
                    jr = client.get(f"/api/job/{jid}")
                    self.assertEqual(jr.status_code, 200)
                    job_data = jr.json()
                    if job_data["status"] != "running":
                        break
                    time.sleep(0.05)
                self.assertEqual(job_data["status"], "done")
                gid = job_data["result"]["game_id"]
                self.assertTrue(job_data["result"]["moments"])

            self.assertEqual(client.post("/api/explain", json={"game_id": "nope", "moment": 0, "model": "m"}).status_code, 404)
            self.assertEqual(client.post("/api/explain", json={"game_id": gid, "moment": -1, "model": "m"}).status_code, 422)

            with patch("coach.explain", return_value={"text": "Explicație clară.", "model": "M", "seconds": 0.2}) as mexp:
                ex1 = client.post("/api/explain", json={"game_id": gid, "moment": 0, "model": "m"})
                ex2 = client.post("/api/explain", json={"game_id": gid, "moment": 0, "model": "m"})
                self.assertEqual(ex1.status_code, 200)
                self.assertEqual(ex2.status_code, 200)
                self.assertEqual(mexp.call_count, 1)

            with patch("coach.explain", side_effect=RuntimeError("boom")):
                ex_err = client.post("/api/explain", json={"game_id": gid, "moment": 0, "model": "m", "refresh": True})
                self.assertEqual(ex_err.status_code, 502)

            with patch("whatif.build_sheet", return_value=({"fen": chess.STARTING_FEN}, [{"san": "Nf3", "eval": "+0.2", "steps": []}])), \
                 patch("coach.chat", return_value={"text": "Bună mutare.", "model": "M", "seconds": 0.1}):
                ch = client.post("/api/chat", json={"fen": chess.STARTING_FEN, "question": "Nf3?", "model": "m"})
                self.assertEqual(ch.status_code, 200)
                self.assertEqual(ch.json()["checked"][0]["san"], "Nf3")

            with patch("whatif.build_sheet", side_effect=chess.engine.EngineTerminatedError("crashed")):
                ch_err = client.post("/api/chat", json={"fen": chess.STARTING_FEN, "question": "Nf3?", "model": "m"})
                self.assertEqual(ch_err.status_code, 502)

            self.assertEqual(client.post("/api/chat", json={"fen": "invalid", "question": "Nf3?", "model": "m"}).status_code, 400)

    def test_chat_engine_error_during_deep_bundle_and_line_evaluation(self):
        with TestClient(chess_app.app) as client:
            with patch("app._deep_bundle_for_ply", side_effect=chess.engine.EngineError("unavailable")):
                r = client.post("/api/chat", json={"fen": chess.STARTING_FEN, "question": "De ce?",
                                                   "model": "m", "game_id": "g", "ply": 0})
                self.assertEqual(r.status_code, 502)
            scores = [[{"cp": cp, "mate": None, "pv": []}] for cp in (15, 25, -10)]
            with patch.object(E.ENGINE, "analyse", side_effect=scores):
                r = client.post("/api/line_evals", json={"fen": chess.STARTING_FEN, "moves": ["e2e4", "e7e5"]})
                self.assertEqual(r.status_code, 200)
                self.assertEqual([s["cp_white"] for s in r.json()["scores"]], [15, 25, -10])

    def test_game_review_features_and_endpoints(self):
        # Test fork detection + actual game Queen loss on manuelvp26 game
        b_ke7 = chess.Board("r1bqkb1r/pppp1ppp/2n2n2/4p1N1/2B1P3/8/PPPP1PPP/RNBQK2R b KQkq - 5 4")
        mv_ke7 = chess.Move.from_uci("e8e7")
        mf = F.move_facts(b_ke7, mv_ke7, chess.BLACK)
        self.assertTrue(any("furculiță" in f and "regina" in f and "tura" in f for f in mf["furculite_permise_adversarului"]))
        self.assertIn("Regele", F.move_to_ro(b_ke7, mv_ke7))

        g = sources.parse_pgn(MANUEL_PGN)
        moves = [n.move for n in g.mainline()]
        b4 = g.board()
        for m in moves[:7]:
            b4.push(m)
        follow = F.actual_game_follow(b4, moves[7:], chess.BLACK, max_plies=5)
        self.assertTrue(any("regina neagră de pe d8" in x for x in follow["piese_pierdute_de_jucator_in_partida"]))
        # Also exercise instant coach comment on Ke7 (fork + queen loss branch)
        inst = E._instant_coach_comment(
            b_ke7, mv_ke7, "blunder", chess.Move.from_uci("d7d5"), "Pionul la d5",
            {"cp": -10, "mate": None}, {"cp": 800, "mate": None}, follow, chess.BLACK
        )
        self.assertIn("furculiță", inst)
        self.assertIn("regina", inst)

        # Test accuracy & opening detection
        book_plies, eco, name = E.detect_opening(moves, dict(g.headers))
        self.assertGreaterEqual(book_plies, 6)
        self.assertEqual(eco, "C57")
        self.assertIn("Italian", name)
        self.assertEqual(E.move_accuracy(50.0, 50.0), 100.0)
        self.assertLess(E.move_accuracy(50.0, 10.0), 30.0)

        # Test new API endpoints: eval_pos, continue_line, retry, play_move, explain by ply
        with TestClient(chess_app.app) as client:
            fake_mv = [{"cp": 20, "mate": None, "pv": [chess.Move.from_uci("d7d5"), chess.Move.from_uci("e4d5")]},
                       {"cp": -300, "mate": None, "pv": [chess.Move.from_uci("e8e7")]}]
            with patch.object(E.ENGINE, "analyse", return_value=fake_mv):
                ev = client.post("/api/eval_pos", json={"fen": b_ke7.fen(), "depth": 10, "multipv": 2})
                self.assertEqual(ev.status_code, 200)
                self.assertTrue(ev.json()["lines"])
                self.assertIn("Pionul", ev.json()["lines"][0]["first_ro"])

                cont = client.post("/api/continue_line", json={"fen": b_ke7.fen(), "plies": 4, "depth": 10})
                self.assertEqual(cont.status_code, 200)
                self.assertGreaterEqual(len(cont.json()["steps"]), 2)

                ret_ok = client.post("/api/retry", json={"fen": b_ke7.fen(), "uci": "d7d5", "best_uci": "d7d5", "depth": 10})
                self.assertEqual(ret_ok.status_code, 200)
                self.assertTrue(ret_ok.json()["passed"])
                self.assertEqual(ret_ok.json()["cp_white"], 20)
                self.assertIn("captured", ret_ok.json())

            with patch.object(E.ENGINE, "play_move", return_value=chess.Move.from_uci("e4d5")), \
                 patch.object(E.ENGINE, "analyse", return_value=[{"cp": 35, "mate": None, "pv": [chess.Move.from_uci("c6a5")]}]):
                pl = client.post("/api/play_move", json={"fen": b_ke7.fen(), "uci": "d7d5", "skill": 8, "depth": 10})
                self.assertEqual(pl.status_code, 200)
                self.assertEqual(pl.json()["user_step"]["san"], "d5")
                self.assertEqual(pl.json()["engine_step"]["san"], "exd5")
                self.assertIn("dests", pl.json())
                self.assertIn("user_review", pl.json())

            # Real-Stockfish live move grading: Ke7 blunder vs d5 best move
            try:
                E.find_stockfish()
                has_sf = True
            except RuntimeError:
                has_sf = False
            if has_sf:
                E.ENGINE.reopen()
                bad_pl = client.post("/api/play_move", json={"fen": b_ke7.fen(), "uci": "e8e7", "skill": 5, "depth": 10})
                self.assertEqual(bad_pl.status_code, 200)
                brev = bad_pl.json()["user_review"]
                self.assertEqual(brev["cls"], "blunder")
                self.assertTrue(brev["is_error"])
                self.assertTrue(brev["best_uci"])
                self.assertTrue(brev["best_ro"])
                self.assertIn("furculiță", brev["comment"].lower())
                self.assertIn("Mai bine era", brev["comment"])

                good_pl = client.post("/api/play_move", json={"fen": b_ke7.fen(), "uci": "d7d5", "skill": 5, "depth": 10})
                self.assertEqual(good_pl.status_code, 200)
                grev = good_pl.json()["user_review"]
                self.assertIn(grev["cls"], ("best", "great", "excellent", "good"))
                self.assertFalse(grev["is_error"])

            # Locked reply_uci avoids random Stockfish tactic changes after undo, with legal fallback
            with patch.object(E.ENGINE, "play_move", return_value=chess.Move.from_uci("c4b5")) as m_pm, \
                 patch.object(E.ENGINE, "analyse", return_value=[{"cp": 35, "mate": None, "pv": [chess.Move.from_uci("c6a5")]}]):
                locked = client.post("/api/play_move", json={
                    "fen": b_ke7.fen(), "uci": "d7d5", "reply_uci": "e4d5", "skill": 5, "depth": 10,
                })
                self.assertEqual(locked.status_code, 200)
                self.assertEqual(locked.json()["engine_step"]["uci"], "e4d5")
                m_pm.assert_not_called()

                fallback = client.post("/api/play_move", json={
                    "fen": b_ke7.fen(), "uci": "d7d5", "reply_uci": "e1e8", "skill": 5, "depth": 10,
                })
                self.assertEqual(fallback.status_code, 200)
                self.assertEqual(fallback.json()["engine_step"]["uci"], "c4b5")
                m_pm.assert_called_once()

            # Free what-if sandbox /api/explore_move (handles both opponent and player moves + next_best)
            if has_sf:
                E.ENGINE.reopen()
                ex_opp = client.post("/api/explore_move", json={
                    "fen": b_ke7.fen(), "uci": "e8e7", "player": "white", "depth": 10,
                })
                self.assertEqual(ex_opp.status_code, 200)
                ej = ex_opp.json()
                self.assertFalse(ej["review"]["is_player_move"])
                self.assertEqual(ej["review"]["mover"], "black")
                self.assertEqual(ej["review"]["cls"], "blunder")
                self.assertIn("Negrul", ej["review"]["comment"])
                self.assertTrue(ej["next_best"]["for_player"])
                self.assertEqual(ej["next_best"]["for_side"], "white")
                self.assertIn("uci", ej["next_best"])
                self.assertTrue(ej["top_replies"])
                self.assertIn("dests", ej)

                ex_me = client.post("/api/explore_move", json={
                    "fen": b_ke7.fen(), "uci": "d7d5", "player": "black", "depth": 10,
                })
                self.assertEqual(ex_me.status_code, 200)
                mj = ex_me.json()
                self.assertTrue(mj["review"]["is_player_move"])
                self.assertIn(mj["review"]["cls"], ("best", "great", "excellent", "good"))
                self.assertFalse(mj["next_best"]["for_player"])
            self.assertEqual(client.post("/api/explore_move", json={
                "fen": b_ke7.fen(), "uci": "e1e8", "player": "white",
            }).status_code, 400)

            # /api/explain_live validation, caching, and output
            with patch.object(E.ENGINE, "analyse", return_value=fake_mv), \
                 patch("coach.explain", return_value={"text": "Regele pe e7 pierde imediat.", "model": "M", "seconds": 0.1}) as mel:
                el1 = client.post("/api/explain_live", json={
                    "fen_before": b_ke7.fen(), "uci": "e8e7", "player": "black", "cls": "blunder", "model": "m",
                })
                self.assertEqual(el1.status_code, 200)
                self.assertEqual(el1.json()["text"], "Regele pe e7 pierde imediat.")
                el2 = client.post("/api/explain_live", json={
                    "fen_before": b_ke7.fen(), "uci": "e8e7", "player": "black", "cls": "blunder", "model": "m",
                })
                self.assertEqual(el2.status_code, 200)
                self.assertEqual(mel.call_count, 1)
            self.assertEqual(client.post("/api/explain_live", json={
                "fen_before": "bad-fen", "uci": "e2e4", "model": "m",
            }).status_code, 400)
            self.assertEqual(client.post("/api/explain_live", json={
                "fen_before": b_ke7.fen(), "uci": "e2e4", "model": "m",
            }).status_code, 400)

            # Test explain by ply (non-key move) + summary fields in analyze result
            with patch.object(E.ENGINE, "analyse", return_value=fake_mv):
                r = client.post("/api/analyze", json={"source": "pgn", "pgn": EVAL_PGN, "username": "demoplayer"})
                jid = r.json()["job_id"]
                for _ in range(50):
                    jr = client.get(f"/api/job/{jid}").json()
                    if jr["status"] != "running":
                        break
                    time.sleep(0.05)
                self.assertEqual(jr["status"], "done")
                res = jr["result"]
                self.assertIn("summary", res)
                self.assertIn("accuracy", res["summary"])
                self.assertIn("game_rating", res["summary"])
                self.assertIn("counts", res["summary"])
                self.assertIn("countries", res)
                self.assertNotIn("_moves_uci", res)
                gid = res["game_id"]

            # Test PGN WhiteCountry / BlackCountry header propagation with zero external calls
            country_pgn = '[White "A"]\n[Black "B"]\n[WhiteCountry "us"]\n[BlackCountry "md"]\n[Result "*"]\n\n1. e4 e5 *\n'
            with patch.object(E.ENGINE, "analyse", return_value=fake_mv):
                rc = client.post("/api/analyze", json={"source": "pgn", "pgn": country_pgn})
                jid2 = rc.json()["job_id"]
                for _ in range(50):
                    jc = client.get(f"/api/job/{jid2}").json()
                    if jc["status"] != "running":
                        break
                    time.sleep(0.05)
                self.assertEqual(jc["status"], "done")
                self.assertEqual(jc["result"]["countries"], {"white": "US", "black": "MD"})

            # Test /api/player/{user}/country + Chess.com Site PGN lookup + cached opp_country in /api/chesscom
            sources._COUNTRY_CACHE.clear()
            with patch("sources.chesscom_country", side_effect=lambda u: {"demoplayer": "MD", "foe": "AR"}.get(u.lower(), "")):
                pr = client.get("/api/player/demoplayer/country")
                self.assertEqual(pr.status_code, 200)
                self.assertEqual(pr.json(), {"user": "demoplayer", "country": "MD"})

                cc_pgn = '[Site "Chess.com"]\n[White "demoplayer"]\n[Black "foe"]\n[Result "*"]\n\n1. e4 e5 *\n'
                r3 = client.post("/api/analyze", json={"source": "pgn", "pgn": cc_pgn})
                jid3 = r3.json()["job_id"]
                for _ in range(50):
                    j3 = client.get(f"/api/job/{jid3}").json()
                    if j3["status"] != "running":
                        break
                    time.sleep(0.05)
                self.assertEqual(j3["status"], "done")
                self.assertEqual(j3["result"]["countries"], {"white": "MD", "black": "AR"})

            sources._COUNTRY_CACHE["foe"] = "AR"
            with patch("sources.chesscom_games", return_value=[
                {"id": "cc-998", "url": "https://chess.com/game/998", "pgn": SHORT_NO_EVAL_PGN,
                 "color": "white", "opponent": "foe", "opp_rating": 500, "my_rating": 500,
                 "result": "win", "result_detail": "resigned", "time_class": "rapid", "end_time": 1700000000, "accuracy": 90.0}
            ]):
                cc2 = client.get("/api/chesscom/demoplayer")
                self.assertEqual(cc2.status_code, 200)
                self.assertEqual(cc2.json()[0]["opp_country"], "AR")

            with patch("sources.chesscom_countries", return_value={"demoplayer": "MD", "rostomad": "DZ"}) as m_batch:
                cb = client.post("/api/countries", json={"users": ["demoplayer", "rostomad"]})
                self.assertEqual(cb.status_code, 200)
                self.assertEqual(cb.json(), {"countries": {"demoplayer": "MD", "rostomad": "DZ"}})
                m_batch.assert_called_once()

                with patch("coach.explain", return_value={"text": "Bună dezvoltare.", "model": "M", "seconds": 0.1}):
                    ex_ply = client.post("/api/explain", json={"game_id": gid, "ply": 0, "model": "m"})
                    self.assertEqual(ex_ply.status_code, 200)
                    self.assertIn("best_steps", ex_ply.json())

    def test_api_engine_endpoint(self):
        with TestClient(chess_app.app) as client:
            res = client.get("/api/engine")
            self.assertEqual(res.status_code, 200)
            data = res.json()
            self.assertIn("Stockfish", data.get("name", ""))
            self.assertGreaterEqual(data.get("threads", 0), 1)
            self.assertGreaterEqual(data.get("hash_mb", 0), 1)

    def test_bind_exclusive_rejects_duplicate_port(self):
        s1 = chess_app._bind_exclusive("127.0.0.1", 0)
        try:
            port = s1.getsockname()[1]
            with self.assertRaises(OSError):
                s2 = chess_app._bind_exclusive("127.0.0.1", port)
                s2.close()
        finally:
            s1.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
