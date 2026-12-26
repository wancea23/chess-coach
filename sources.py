"""Game import: Chess.com public API (no key), player country flags, Lichess game export, raw PGN."""
from concurrent.futures import ThreadPoolExecutor
import http.client
import io
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

import chess
import chess.pgn

UA = "chess-coach-local/0.1"
USER_RE = re.compile(r"^[A-Za-z0-9_-]{2,40}$")
COUNTRY_CODE_RE = re.compile(r"^[A-Z]{2}$")
LICHESS_RE = re.compile(r"lichess\.org/(?:embed/)?(?:game/export/)?([A-Za-z0-9]{8})(?:[A-Za-z0-9]{4})?(?:/|\b|$)")
BARE_ID_RE = re.compile(r"^\s*([A-Za-z0-9]{8})(?:[A-Za-z0-9]{4})?\s*$")
DRAWS = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
_COUNTRY_LOCK = threading.Lock()
_COUNTRY_CACHE = {}


def _country_cache_path():
    base = os.environ.get("LOCALAPPDATA", "")
    return os.path.join(base, "chess-coach", "countries.json") if base else ""


def _load_country_cache():
    path = _country_cache_path()
    if not path or not os.path.isfile(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(k, str) and isinstance(v, str) and COUNTRY_CODE_RE.match(v):
                    _COUNTRY_CACHE[k.lower()] = v
    except (OSError, ValueError):
        pass


def _save_country_cache_unlocked():
    path = _country_cache_path()
    if not path:
        return
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_COUNTRY_CACHE, f, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        pass


_load_country_cache()


def _get(url, accept="application/json", timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError("Nu am găsit (404). Verifică numele sau linkul.")
        if e.code == 429:
            raise ValueError("Prea multe cereri: așteaptă un minut și încearcă din nou.")
        raise ValueError(f"Eroare HTTP {e.code} de la {url.split('/')[2]}")
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as e:
        raise ValueError(f"Nu pot contacta {url.split('/')[2]}: {e}")


def _json_dict(url, timeout=20):
    data = json.loads(_get(url, timeout=timeout))
    if not isinstance(data, dict):
        raise ValueError("Răspuns JSON neașteptat.")
    return data


def cached_country(user):
    """Return cached 2-letter country code for `user` without making a network request."""
    if not USER_RE.match(user or ""):
        return ""
    with _COUNTRY_LOCK:
        return _COUNTRY_CACHE.get(user.lower(), "")


def _fetch_country_code(key):
    for attempt in range(2):
        try:
            data = _json_dict(f"https://api.chess.com/pub/player/{key}", timeout=10)
            raw = str(data.get("country") or "").rstrip("/").split("/")[-1].upper()
            return raw if COUNTRY_CODE_RE.match(raw) else "", True
        except (ValueError, TypeError, KeyError, OSError):
            if attempt == 0:
                time.sleep(0.4)
    return "", False


def _store_country_unlocked(key, code):
    if len(_COUNTRY_CACHE) >= 600:
        _COUNTRY_CACHE.pop(next(iter(_COUNTRY_CACHE)))
    _COUNTRY_CACHE[key] = code


def chesscom_country(user):
    """Fetch and cache a Chess.com player's 2-letter uppercase country code, returning '' on any error."""
    if not USER_RE.match(user or ""):
        return ""
    key = user.lower()
    with _COUNTRY_LOCK:
        if key in _COUNTRY_CACHE:
            return _COUNTRY_CACHE[key]
    code, ok = _fetch_country_code(key)
    if not ok:
        return ""
    with _COUNTRY_LOCK:
        _store_country_unlocked(key, code)
        if code:
            _save_country_cache_unlocked()
    return code


def chesscom_countries(users, max_workers=6):
    """Resolve country codes for a batch of Chess.com usernames using disk cache + concurrent fetch."""
    keys = []
    seen = set()
    for u in users or ():
        if isinstance(u, str) and USER_RE.match(u):
            k = u.lower()
            if k not in seen:
                seen.add(k)
                keys.append(k)
    out = {}
    missing = []
    with _COUNTRY_LOCK:
        for k in keys:
            if k in _COUNTRY_CACHE:
                out[k] = _COUNTRY_CACHE[k]
            else:
                missing.append(k)
    if missing:
        fetched = {}
        with ThreadPoolExecutor(max_workers=min(max_workers, len(missing))) as pool:
            futs = [(k, pool.submit(_fetch_country_code, k)) for k in missing]
            for k, fut in futs:
                fetched[k] = fut.result()
        dirty = False
        with _COUNTRY_LOCK:
            for k, (code, ok) in fetched.items():
                if ok:
                    _store_country_unlocked(k, code)
                    out[k] = code
                    if code:
                        dirty = True
                else:
                    out[k] = ""
            if dirty:
                _save_country_cache_unlocked()
    return out


def chesscom_games(user, limit=25):
    if not USER_RE.match(user or ""):
        raise ValueError("Nume de utilizator Chess.com invalid.")
    archives = _json_dict(f"https://api.chess.com/pub/player/{user.lower()}/games/archives").get("archives") or []
    if not isinstance(archives, list):
        raise ValueError("Răspuns Chess.com invalid.")
    raw = []
    for url in reversed(archives):
        if not isinstance(url, str) or not url.startswith("https://api.chess.com/"):
            continue
        games = _json_dict(url).get("games") or []
        if isinstance(games, list):
            raw += list(reversed(games))
        if len(raw) >= limit:
            break
    out = []
    for g in raw:
        if not isinstance(g, dict) or g.get("rules") != "chess" or not g.get("pgn"):
            continue
        w, b = g.get("white") or {}, g.get("black") or {}
        url = g.get("url") or ""
        if not url:
            continue
        me_white = w.get("username", "").lower() == user.lower()
        me, opp = (w, b) if me_white else (b, w)
        res = me.get("result", "")
        out.append({
            "id": "cc-" + url.rstrip("/").split("/")[-1],
            "url": url,
            "pgn": g["pgn"],
            "color": "white" if me_white else "black",
            "opponent": opp.get("username"),
            "opp_rating": opp.get("rating"),
            "my_rating": me.get("rating"),
            "result": "win" if res == "win" else ("draw" if res in DRAWS else "loss"),
            "result_detail": res if res != "win" else opp.get("result", ""),
            "time_class": g.get("time_class"),
            "end_time": g.get("end_time"),
            "accuracy": (g.get("accuracies") or {}).get("white" if me_white else "black"),
        })
        if len(out) >= limit:
            break
    return out


def lichess_pgn(link):
    m = LICHESS_RE.search(link or "") or BARE_ID_RE.match(link or "")
    if not m:
        raise ValueError("Link Lichess invalid (exemplu: lichess.org/kXR5V42t).")
    gid = m.group(1)
    pgn = _get(f"https://lichess.org/game/export/{gid}?evals=true&clocks=true&opening=true",
               accept="application/x-chess-pgn")
    return "li-" + gid, pgn


def parse_pgn(text):
    if not text or len(text) > 200_000:
        raise ValueError("PGN gol sau prea mare.")
    game = chess.pgn.read_game(io.StringIO(text))
    if game is None or game.next() is None:
        raise ValueError("Nu am putut citi nicio mutare din PGN.")
    if game.errors:
        raise ValueError(f"PGN cu erori: {game.errors[0]}")
    variant = (game.headers.get("Variant") or "Standard").strip()
    board = game.board()
    if variant.lower() not in ("standard", "chess", "") or type(board) is not chess.Board or board.chess960:
        raise ValueError(f"Varianta {variant} nu este suportată.")
    if not board.is_valid():
        raise ValueError("Poziție de start invalidă în PGN.")
    return game


def detect_player(game, names, side="auto"):
    if side in ("white", "black"):
        return chess.WHITE if side == "white" else chess.BLACK
    wanted = {n.lower() for n in names if n}
    if game.headers.get("Black", "").lower() in wanted:
        return chess.BLACK
    return chess.WHITE
