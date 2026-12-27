"""Chess Coach: local FastAPI server — Chess.com-style Game Review. Run: python app.py (http://127.0.0.1:8765)"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import socket
import sys
import threading
import time
import uuid
from contextlib import asynccontextmanager

import chess
import chess.engine
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import coach
import engine as E
import facts as F
import sources
import whatif

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS, GAMES, PGN_CACHE, EVAL_CACHE, EXPLAIN_CACHE, DEEP_PLY_CACHE = {}, {}, {}, {}, {}, {}
ANALYSIS_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
CACHE_LIMITS = {"jobs": 50, "games": 30, "pgn": 100, "eval": 30, "explain": 300, "deep_ply": 300}


def _cache_set(cache, key, value, limit):
    cache[key] = value
    while len(cache) > limit:
        cache.pop(next(iter(cache)))


@asynccontextmanager
async def lifespan(_app):
    E.ENGINE.reopen()
    yield
    E.ENGINE.shutdown()


app = FastAPI(title="Chess Coach", lifespan=lifespan)


@app.middleware("http")
async def _no_cache_static(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path in ("/", "/favicon.ico") or (path.startswith("/static/") and not path.startswith("/static/vendor/")):
        response.headers["Cache-Control"] = "no-store"
    return response


class AnalyzeReq(BaseModel):
    source: str = Field(pattern="^(chesscom|lichess|pgn)$")
    id: str | None = Field(default=None, max_length=40)
    link: str | None = Field(default=None, max_length=300)
    pgn: str | None = Field(default=None, max_length=200_000)
    username: str = Field(default="", max_length=40)
    side: str = Field(default="auto", pattern="^(auto|white|black)$")
    depth: int = Field(default=14, ge=8, le=20)


class LLMChoice(BaseModel):
    pool: str = Field(default="special", pattern="^(special|normal|gemini)$")
    model: str = Field(max_length=80)
    effort: str = Field(default="medium", pattern="^(low|medium|high|xhigh)$")


class ExplainReq(LLMChoice):
    game_id: str = Field(max_length=60)
    moment: int | None = Field(default=None, ge=0, le=20)
    ply: int | None = Field(default=None, ge=0, le=500)
    refresh: bool = False


class ExplainLiveReq(LLMChoice):
    fen_before: str = Field(max_length=100)
    uci: str = Field(pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")
    player: str = Field(default="white", pattern="^(white|black)$")
    cls: str | None = Field(default=None, max_length=20)
    depth: int = Field(default=12, ge=8, le=18)
    refresh: bool = False


class Turn(BaseModel):
    role: str = Field(pattern="^(user|coach)$")
    text: str = Field(max_length=6000)


class ChatReq(LLMChoice):
    fen: str = Field(max_length=100)
    prev_fen: str | None = Field(default=None, max_length=100)
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=20)
    player: str = Field(default="white", pattern="^(white|black)$")
    game_id: str | None = Field(default=None, max_length=60)
    moment: int | None = Field(default=None, ge=0, le=20)
    ply: int | None = Field(default=None, ge=0, le=500)


class MoveReq(BaseModel):
    fen: str = Field(max_length=100)
    uci: str = Field(pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")


class EvalPosReq(BaseModel):
    fen: str = Field(max_length=100)
    depth: int = Field(default=14, ge=8, le=18)
    multipv: int = Field(default=3, ge=1, le=5)


class ContinueReq(BaseModel):
    fen: str = Field(max_length=100)
    plies: int = Field(default=8, ge=2, le=16)
    depth: int = Field(default=14, ge=8, le=18)


class LineEvalReq(BaseModel):
    fen: str = Field(max_length=100)
    moves: list[str] = Field(min_length=1, max_length=16)


class RetryReq(BaseModel):
    fen: str = Field(max_length=100)
    uci: str = Field(pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")
    best_uci: str | None = Field(default=None, pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")
    depth: int = Field(default=14, ge=8, le=18)


class PlayMoveReq(BaseModel):
    fen: str = Field(max_length=100)
    uci: str | None = Field(default=None, pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")
    reply_uci: str | None = Field(default=None, pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")
    skill: int = Field(default=8, ge=0, le=20)
    depth: int = Field(default=12, ge=8, le=18)


class ExploreMoveReq(BaseModel):
    fen: str = Field(max_length=100)
    uci: str = Field(pattern="^[a-h][1-8][a-h][1-8][qrbn]?$")
    player: str = Field(default="white", pattern="^(white|black)$")
    depth: int = Field(default=12, ge=8, le=18)


class CountriesReq(BaseModel):
    users: list[str] = Field(default_factory=list, max_length=40)


def _board(fen):
    try:
        b = chess.Board(fen)
    except ValueError:
        raise HTTPException(400, "FEN invalid.")
    if not b.is_valid():
        raise HTTPException(400, "Poziție ilegală.")
    return b


def _dests(board):
    d = {}
    for mv in board.legal_moves:
        d.setdefault(chess.square_name(mv.from_square), []).append(chess.square_name(mv.to_square))
    return d


def _public_game(g):
    return {k: v for k, v in g.items() if not k.startswith("_")}


@app.get("/api/chesscom/{user}")
def chesscom(user: str):
    try:
        games = sources.chesscom_games(user)
    except ValueError as e:
        raise HTTPException(400, str(e))
    with STATE_LOCK:
        for g in games:
            _cache_set(PGN_CACHE, g["id"], g["pgn"], CACHE_LIMITS["pgn"])
    return [{**{k: v for k, v in g.items() if k != "pgn"}, "opp_country": sources.cached_country(g.get("opponent"))}
            for g in games]


@app.get("/api/player/{user}/country")
def player_country(user: str):
    return {"user": user, "country": sources.chesscom_country(user)}


@app.post("/api/countries")
def countries_batch(req: CountriesReq):
    return {"countries": sources.chesscom_countries(req.users)}


def _run_job(jid, req, game_id, pgn_text, source):
    def progress(p, stage):
        with STATE_LOCK:
            if jid in JOBS:
                JOBS[jid].update(progress=round(p, 3), stage=stage)

    try:
        with ANALYSIS_LOCK:
            game = sources.parse_pgn(pgn_text)
            player = sources.detect_player(game, [req.username], req.side)
            key = (game_id, req.depth)
            with STATE_LOCK:
                cached = EVAL_CACHE.get(key)
            result, evals = E.analyse(game, player, req.depth, progress, cached)
            with STATE_LOCK:
                _cache_set(EVAL_CACHE, key, evals, CACHE_LIMITS["eval"])
        h = game.headers
        countries = {
            "white": (h.get("WhiteCountry") or "").strip().upper(),
            "black": (h.get("BlackCountry") or "").strip().upper(),
        }
        is_cc = source == "chesscom" or (
            source == "pgn" and "chess.com" in ((h.get("Site") or "") + " " + (h.get("Link") or "")).lower()
        )
        if is_cc:
            need = [(side, h.get(tag)) for side, tag in (("white", "White"), ("black", "Black"))
                    if not countries[side] and h.get(tag)]
            if need:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futs = [(side, pool.submit(sources.chesscom_country, name)) for side, name in need]
                    for side, fut in futs:
                        countries[side] = fut.result()
        result.update(
            game_id=game_id,
            source=source,
            depth=req.depth,
            player="white" if player == chess.WHITE else "black",
            countries=countries,
            headers={
                k: h.get(k, "")
                for k in (
                    "White",
                    "Black",
                    "WhiteElo",
                    "BlackElo",
                    "Result",
                    "Date",
                    "Termination",
                    "Opening",
                    "ECO",
                    "ECOUrl",
                    "Link",
                    "Site",
                    "TimeControl",
                )
            },
            _evals=evals[0],
        )
        with STATE_LOCK:
            _cache_set(GAMES, game_id, result, CACHE_LIMITS["games"])
            for k in [k for k in EXPLAIN_CACHE if k[0] == game_id]:
                EXPLAIN_CACHE.pop(k, None)
            for k in [k for k in DEEP_PLY_CACHE if k[0] == game_id]:
                DEEP_PLY_CACHE.pop(k, None)
            if jid in JOBS:
                JOBS[jid].update(status="done", progress=1.0, stage="Gata", result=_public_game(result))
    except Exception as e:
        with STATE_LOCK:
            if jid in JOBS:
                JOBS[jid].update(status="error", error=str(e))


@app.post("/api/analyze")
def analyze(req: AnalyzeReq):
    try:
        if req.source == "chesscom":
            with STATE_LOCK:
                pgn_text = PGN_CACHE.get(req.id) if req.id else None
            if not pgn_text:
                raise ValueError("Reîncarcă lista de meciuri Chess.com.")
            game_id = req.id
        elif req.source == "lichess":
            game_id, pgn_text = sources.lichess_pgn(req.link or "")
            sources.parse_pgn(pgn_text)
        else:
            sources.parse_pgn(req.pgn or "")
            game_id, pgn_text = "pgn-" + uuid.uuid4().hex[:8], req.pgn
    except ValueError as e:
        raise HTTPException(400, str(e))
    jid = uuid.uuid4().hex[:10]
    with STATE_LOCK:
        _cache_set(
            JOBS,
            jid,
            {"status": "running", "progress": 0.0, "stage": "Pornesc Stockfish…", "started": time.time()},
            CACHE_LIMITS["jobs"],
        )
    threading.Thread(target=_run_job, args=(jid, req, game_id, pgn_text, req.source), daemon=True).start()
    return {"job_id": jid}


@app.get("/api/job/{jid}")
def job(jid: str):
    with STATE_LOCK:
        j = JOBS.get(jid)
        if not j:
            raise HTTPException(404, "Job necunoscut.")
        return dict(j)


@app.get("/api/legal")
def legal(fen: str = Query(..., min_length=1, max_length=120)):
    b = _board(fen)
    return {
        "dests": _dests(b),
        "turn": "white" if b.turn == chess.WHITE else "black",
        "check": b.is_check(),
        "captured": F.captured_pieces(b),
    }


@app.post("/api/move")
def move(req: MoveReq):
    b = _board(req.fen)
    mv = chess.Move.from_uci(req.uci)
    if mv not in b.legal_moves:
        if len(req.uci) == 4:
            mv = chess.Move.from_uci(req.uci + "q")
        if mv not in b.legal_moves:
            raise HTTPException(400, "Mutare ilegală.")
    san = b.san(mv)
    ro = F.move_to_ro(b, mv, short=True)
    b.push(mv)
    return {
        "san": san,
        "ro": ro,
        "uci": mv.uci(),
        "fen": b.fen(),
        "dests": _dests(b),
        "turn": "white" if b.turn == chess.WHITE else "black",
        "check": b.is_check(),
        "captured": F.captured_pieces(b),
    }


@app.post("/api/eval_pos")
def eval_pos(req: EvalPosReq):
    b = _board(req.fen)
    try:
        return E.eval_position_multipv(b, depth=req.depth, multipv=req.multipv)
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))


@app.post("/api/continue_line")
def continue_line(req: ContinueReq):
    b = _board(req.fen)
    try:
        steps = E.continue_from(b, plies=req.plies, depth=req.depth)
        return {"steps": steps}
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))


@app.post("/api/line_evals")
def line_evals(req: LineEvalReq):
    """One short, bounded pass for the bar, independent of full live MultiPV."""
    board = _board(req.fen)
    scores = []
    try:
        for uci in [None, *req.moves]:
            if uci is not None:
                board.push_uci(uci)
            ev = E.terminal_eval(board) if board.is_game_over() else E.ENGINE.analyse(board, depth=10, time=0.08)[0]
            scores.append({"cp_white": ev["cp"], "mate_white": ev["mate"],
                           "eval_white": E.fmt_white_bar(ev["cp"], ev["mate"])})
    except ValueError:
        raise HTTPException(400, "Continuare ilegală.")
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))
    return {"scores": scores}


@app.post("/api/retry")
def retry_endpoint(req: RetryReq):
    b = _board(req.fen)
    try:
        return E.evaluate_retry(b, req.uci, best_uci=req.best_uci, depth=req.depth)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))


@app.post("/api/play_move")
def play_move_endpoint(req: PlayMoveReq):
    b = _board(req.fen)
    try:
        out = E.play_vs_engine(b, user_uci=req.uci, skill=req.skill, depth=req.depth, reply_uci=req.reply_uci)
        nb = chess.Board(out["fen"])
        out["dests"] = _dests(nb)
        return out
    except ValueError as e:
        raise HTTPException(400, str(e))
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))


@app.post("/api/explore_move")
def explore_move_endpoint(req: ExploreMoveReq):
    b = _board(req.fen)
    player = chess.WHITE if req.player == "white" else chess.BLACK
    try:
        out = E.grade_explore_move(b, req.uci, player, depth=req.depth)
        nb = chess.Board(out["fen"])
        out["dests"] = _dests(nb)
        return out
    except ValueError as e:
        raise HTTPException(400, str(e))
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))


def _gemini_header(request: Request) -> str | None:
    key = (request.headers.get("x-gemini-key") or "").strip()
    return key or None


@app.get("/api/config")
def app_config():
    cloud = os.environ.get("CHESS_COACH_CLOUD") == "1" or bool(os.environ.get("SPACE_ID"))
    has_key = bool(coach._gemini_key())
    local_proxy = os.path.isfile(os.path.join(os.environ.get("LOCALAPPDATA", ""), "orch", "proxy-special.json"))
    default_pool = "gemini" if (cloud or (has_key and not local_proxy)) else "special"
    return {"cloud": cloud, "default_pool": default_pool, "has_server_gemini_key": has_key}


@app.get("/api/models")
def models(pool: str = "special", refresh: bool = False):
    if pool not in coach.POOLS:
        raise HTTPException(400, "Pool necunoscut.")
    try:
        return {"pool": pool, "url": coach.pool_url(pool), "models": coach.list_models(pool, force=refresh)}
    except RuntimeError as e:
        raise HTTPException(503, str(e))


def _moment(game_id, idx):
    with STATE_LOCK:
        g = GAMES.get(game_id)
        if not g or idx is None or idx < 0 or idx >= len(g["moments"]):
            return None
        return g["moments"][idx]


def _deep_bundle_for_ply(game_id, ply_idx):
    with STATE_LOCK:
        g = GAMES.get(game_id)
        if not g or ply_idx is None or ply_idx < 0 or ply_idx >= len(g["plies"]):
            return None
        p = g["plies"][ply_idx]
        if p.get("moment_idx") is not None:
            return g["moments"][p["moment_idx"]]
        cached = DEEP_PLY_CACHE.get((game_id, ply_idx))
        if cached:
            return cached
        start_fen = g["start_fen"]
        moves_uci = list(g.get("_moves_uci") or [])
        evals = g.get("_evals")
        player = chess.WHITE if g["player"] == "white" else chess.BLACK
        depth = g.get("depth", 14)
        cls = p["cls"]
    if not moves_uci or not evals:
        return None
    start_board = chess.Board(start_fen)
    moves = [chess.Move.from_uci(u) for u in moves_uci]
    bundle = E.deep_ply_bundle(moves, start_board, ply_idx, cls, evals, player, depth)
    with STATE_LOCK:
        _cache_set(DEEP_PLY_CACHE, (game_id, ply_idx), bundle, CACHE_LIMITS["deep_ply"])
    return bundle


def _run_explain(key, req, bundle_fn, api_key=None):
    with STATE_LOCK:
        if key in EXPLAIN_CACHE and not req.refresh:
            return EXPLAIN_CACHE[key]
    try:
        bundle = bundle_fn()
        if bundle is None:
            raise HTTPException(404, "Momentul nu există (reanalizează partida).")
        extra = {"api_key": api_key} if api_key else {}
        out = coach.explain(req.pool, req.model, req.effort, bundle["facts"], **extra)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))
    out["played_steps"] = bundle.get("played_steps") or []
    out["best_steps"] = bundle.get("best_steps") or []
    out["alt_steps"] = bundle.get("alt_steps") or []
    with STATE_LOCK:
        _cache_set(EXPLAIN_CACHE, key, out, CACHE_LIMITS["explain"])
    return out


@app.post("/api/explain")
def explain(req: ExplainReq, request: Request):
    if req.moment is not None:
        cache_slot = ("m", req.moment)
        bundle_fn = lambda: _moment(req.game_id, req.moment)
    elif req.ply is not None:
        cache_slot = ("p", req.ply)
        bundle_fn = lambda: _deep_bundle_for_ply(req.game_id, req.ply)
    else:
        raise HTTPException(404, "Momentul nu există (reanalizează partida).")
    key = (req.game_id, cache_slot, req.pool, req.model, req.effort)
    return _run_explain(key, req, bundle_fn, api_key=_gemini_header(request))


@app.post("/api/explain_live")
def explain_live(req: ExplainLiveReq, request: Request):
    b = _board(req.fen_before)
    player = chess.WHITE if req.player == "white" else chess.BLACK
    key = ("live", b.fen(), req.uci, req.player, req.pool, req.model, req.effort)
    return _run_explain(
        key,
        req,
        lambda: E.live_move_bundle(b, req.uci, player, depth=req.depth, cls_override=req.cls),
        api_key=_gemini_header(request),
    )


@app.post("/api/chat")
def chat_endpoint(req: ChatReq, request: Request):
    b = _board(req.fen)
    prev_b = _board(req.prev_fen) if req.prev_fen else None
    player = chess.WHITE if req.player == "white" else chess.BLACK
    api_key = _gemini_header(request)
    try:
        bundle = None
        if req.game_id:
            if req.moment is not None:
                bundle = _moment(req.game_id, req.moment)
            elif req.ply is not None:
                bundle = _deep_bundle_for_ply(req.game_id, req.ply)
        moment_sheet = None
        if bundle:
            played = bundle.get("played_steps") or []
            positions = [bundle["fen"], *([played[0]["fen"]] if played else [])]
            if any(fen.split()[:4] == b.fen().split()[:4] for fen in positions):
                moment_sheet = bundle["facts"]
                if prev_b is None and bundle["fen"].split()[:4] != b.fen().split()[:4]:
                    prev_b = _board(bundle["fen"])
        prev_fen = prev_b.fen() if (prev_b and prev_b.fen().split()[:4] != b.fen().split()[:4]) else None
        sheet, checked = whatif.build_sheet(b.fen(), req.question, player, moment_sheet=moment_sheet, prev_fen=prev_fen)
        toolbox = whatif.ChatToolbox(b.fen(), player, prev_fen=prev_fen, checked=checked)
        extra = {"api_key": api_key} if api_key else {}
        out = coach.chat(
            req.pool, req.model, req.effort, [t.model_dump() for t in req.history], req.question, sheet,
            tools=whatif.CHAT_TOOLS, tool_runner=toolbox.execute, **extra,
        )
    except ValueError as e:
        raise HTTPException(400, str(e))
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))
    out["checked"] = toolbox.checked
    return out


@app.get("/api/engine")
def api_engine():
    try:
        return E.ENGINE.info()
    except (RuntimeError, chess.engine.EngineError, OSError) as e:
        raise HTTPException(502, str(e))


app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(HERE, "static", "index.html"))


@app.get("/favicon.ico")
def favicon():
    return FileResponse(os.path.join(HERE, "static", "favicon.ico"), media_type="image/x-icon")


def _bind_exclusive(host, port):
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen(2048)
        sock.set_inheritable(True)
        return sock
    except Exception:
        sock.close()
        raise


if __name__ == "__main__":
    import uvicorn

    default_host = os.environ.get("HOST", "0.0.0.0" if (os.environ.get("SPACE_ID") or os.environ.get("PORT")) else "127.0.0.1")
    default_port = int(os.environ.get("PORT", "8765"))
    ap = argparse.ArgumentParser(description="Chess Coach local & cloud server")
    ap.add_argument("--host", default=default_host, help="use 0.0.0.0 in Docker or your Tailscale IP on LAN")
    ap.add_argument("--port", type=int, default=default_port)
    ap.add_argument("--open", action="store_true", help="open the browser once the server is up")
    a = ap.parse_args()
    url = f"http://{a.host}:{a.port}"
    try:
        sock = _bind_exclusive(a.host, a.port)
    except OSError as e:
        print(f"Nu pot porni pe {url}: portul este deja folosit ({e}).", file=sys.stderr)
        sys.exit(1)
    print(f"Chess Coach -> {url}")
    if a.open:
        import webbrowser
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    try:
        uvicorn.Server(uvicorn.Config(app, host=a.host, port=a.port, log_level="warning")).run(sockets=[sock])
    finally:
        try:
            sock.close()
        except OSError:
            pass
