"""AI coach over the local Antigravity proxies (:4791 special pool, :4789 normal pool).
$0, model and effort chosen in the UI. Resilient model cache + plain-Romanian coaching."""
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

AGY_UA = "antigravity/1.5.17 (aidev_client; os_type=windows; arch=amd64; cl=1029496841; auth_method=consumer)"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
POOLS = {
    "special": ("proxy-special.json", "http://127.0.0.1:4791"),
    "normal": ("proxy.json", "http://127.0.0.1:4789"),
    "gemini": (None, GEMINI_API_BASE),
}
EFFORTS = ("low", "medium", "high", "xhigh")
EFFORT_RE = re.compile(r"^(.*)-(low|medium|high|xhigh)$")
SKIP_RE = re.compile(r"^tab_|image|banana|orchestrator|tiered|sonar|worker")
LABEL_EFFORT_RE = re.compile(r"\s*\((Low|Medium|High|XHigh)\)\s*$", re.I)
GEMINI_BUDGETS = {"low": 1024, "medium": 2048, "high": 4096, "xhigh": 6144}
GEMINI_MODELS = [
    {
        "base": "gemini-3.5-flash",
        "label": "Gemini 3.5 Flash",
        "efforts": {"low": "gemini-3.5-flash", "medium": "gemini-3.5-flash", "high": "gemini-3.5-flash"},
        "suffixed": False,
        "provider": "google",
        "quota": None,
    },
    {
        "base": "gemini-helium",
        "label": "Gemini 4 Helium",
        "efforts": {"low": "gemini-helium", "medium": "gemini-helium", "high": "gemini-helium", "xhigh": "gemini-helium"},
        "suffixed": False,
        "provider": "google",
        "quota": None,
    },
    {
        "base": "gemini-4-hydrogen",
        "label": "Gemini 4 Hydrogen",
        "efforts": {"low": "gemini-4-hydrogen", "medium": "gemini-4-hydrogen", "high": "gemini-4-hydrogen", "xhigh": "gemini-4-hydrogen"},
        "suffixed": False,
        "provider": "google",
        "quota": None,
    },
    {
        "base": "gemini-3.5-flash-lite",
        "label": "Gemini 3.5 Flash-Lite",
        "efforts": {"low": "gemini-3.5-flash-lite", "medium": "gemini-3.5-flash-lite", "high": "gemini-3.5-flash-lite"},
        "suffixed": False,
        "provider": "google",
        "quota": None,
    },
]
GEMINI_FALLBACKS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
_SLOW_GEMINI = {"gemini-helium", "gemini-4-hydrogen"}
_MODELS = {}
_MODELS_LOCK = threading.Lock()
MODELS_TTL_SEC = 1800  # 30 min; stale cache is also reused if a refresh times out
_GEMINI_KEY_LOCK = threading.Lock()
_GEMINI_KEY_IDX = 0


def _gemini_keys(api_key=None):
    raw = (api_key or "").strip() or os.environ.get("GEMINI_API_KEY", "") or os.environ.get("GOOGLE_API_KEY", "")
    out = []
    for part in re.split(r"[,\r\n]+", raw):
        cleaned = part.split("#", 1)[0].strip()
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return out


def _gemini_key(api_key=None):
    keys = _gemini_keys(api_key)
    return keys[0] if keys else ""


def pool_url(pool):
    fname, default = POOLS.get(pool, POOLS["special"])
    if not fname:
        return default
    try:
        with open(os.path.join(os.environ.get("LOCALAPPDATA", ""), "orch", fname), encoding="utf-8") as f:
            data = json.load(f)
            return ((data.get("url") if isinstance(data, dict) else None) or default).rstrip("/")
    except (OSError, ValueError):
        return default


def _post(pool, path, payload, timeout):
    req = urllib.request.Request(
        pool_url(pool) + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": AGY_UA},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    if not isinstance(data, dict):
        raise ValueError("Răspuns JSON invalid.")
    return data


def _post_gemini(model_id, payload, api_key, timeout):
    req = urllib.request.Request(
        f"{GEMINI_API_BASE}/models/{model_id}:generateContent",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    if not isinstance(data, dict):
        raise ValueError("Răspuns JSON invalid.")
    return data


def list_models(pool="special", force=False):
    if pool == "gemini":
        return [{**m, "efforts": dict(m["efforts"])} for m in GEMINI_MODELS]
    stale = None
    with _MODELS_LOCK:
        hit = _MODELS.get(pool)
        if hit and hit[1]:
            stale = hit[1]
            if not force and time.time() - hit[0] < MODELS_TTL_SEC:
                return hit[1]
    raw = None
    last_err = None
    for attempt in range(2):
        try:
            resp = _post(pool, "/v1internal:fetchAvailableModels", {"project": "aicode-consumers"}, 5)
            models = resp.get("models")
            if not isinstance(models, dict) or not models:
                raise ValueError("Lista de modele lipsește sau este goală.")
            raw = models
            break
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as e:
            last_err = e
            if attempt == 0:
                time.sleep(1.0)
    if raw is None:
        if stale:
            return stale
        raise RuntimeError(
            f"Proxy-ul Antigravity ({pool_url(pool)}) nu răspunde: {last_err}. Pornește-l (agyn / agy) și reîncearcă."
        )
    families = {}
    for mid, info in raw.items():
        if not isinstance(info, dict) or SKIP_RE.search(mid) or not info.get("supportsThinking"):
            continue
        m = EFFORT_RE.match(mid)
        base, eff = (m.group(1), m.group(2)) if m else (mid, None)
        label = LABEL_EFFORT_RE.sub("", str(info.get("displayName") or base)).strip()
        quota = info.get("quotaInfo")
        fam = families.setdefault(
            base,
            {
                "base": base,
                "label": label,
                "efforts": {},
                "suffixed": bool(eff),
                "provider": "anthropic" if "ANTHROPIC" in str(info.get("modelProvider") or "") else "google",
                "quota": quota.get("remainingFraction") if isinstance(quota, dict) else None,
            },
        )
        if eff:
            fam["efforts"][eff] = mid
        else:
            fam["efforts"] = {e: mid for e in ("low", "medium", "high")}
    by_label = {}
    for fam in families.values():
        slug = fam["label"].lower().replace(" ", "-")
        cur = by_label.get(fam["label"])
        if cur is None or (fam["base"] == slug and cur["base"] != slug):
            by_label[fam["label"]] = fam
    order = {"anthropic": 0, "google": 1}
    out = sorted(by_label.values(), key=lambda f: (order[f["provider"]], -len(f["efforts"]), f["label"]))
    if not out:
        if stale:
            return stale
        raise RuntimeError("Proxy-ul nu a returnat modele compatibile. Reîncearcă.")
    for f in out:
        f["efforts"] = {e: f["efforts"][e] for e in EFFORTS if e in f["efforts"]}
    with _MODELS_LOCK:
        _MODELS[pool] = (time.time(), out)
    return out


def resolve(pool, base, effort):
    for fam in list_models(pool):
        if fam["base"] == base:
            eff = effort if effort in fam["efforts"] else next(iter(fam["efforts"]))
            return fam["efforts"][eff], eff, fam["suffixed"], fam["label"]
    raise RuntimeError(f"Modelul {base} nu e disponibil pe pool-ul {pool}.")


def _generate_gemini(base, effort, system, contents, tools=None, api_key=None):
    global _GEMINI_KEY_IDX
    keys = _gemini_keys(api_key)
    if not keys:
        raise RuntimeError(
            "Lipsește cheia Gemini API. Adaugă GEMINI_API_KEY în secretele serverului (Render) sau în Setări."
        )
    model_id, eff, _, label = resolve("gemini", base, effort)
    label_by_id = {m["base"]: m["label"] for m in GEMINI_MODELS}
    cand_models = [model_id] + [fb for fb in GEMINI_FALLBACKS if fb != model_id]
    req_body = {
        "contents": contents,
        "systemInstruction": {"parts": [{"text": system}]},
        "generationConfig": {
            "maxOutputTokens": 8192,
            "temperature": 0.35,
            "thinkingConfig": {"thinkingBudget": GEMINI_BUDGETS.get(eff, 2048)},
        },
    }
    if tools:
        req_body["tools"] = tools
    with _GEMINI_KEY_LOCK:
        start = _GEMINI_KEY_IDX % len(keys)
        _GEMINI_KEY_IDX = (start + 1) % len(keys)
    t0 = time.time()
    deadline = t0 + 50.0
    data = None
    used_id = model_id
    used_key = keys[start]
    last_err = f"Gemini API nu a răspuns pe {model_id}."

    for m_idx, cur_id in enumerate(cand_models):
        if cur_id in _SLOW_GEMINI:
            per_attempt = 18.0
            n_attempts = min(2, len(keys))
        else:
            per_attempt = 25.0 if eff in ("high", "xhigh") else 20.0
            n_attempts = (len(keys) if len(keys) > 1 else 2) if m_idx == 0 else min(2, len(keys))
        for attempt in range(n_attempts):
            remaining = deadline - time.time()
            if remaining <= 2.0:
                if cur_id == "gemini-3.5-flash-lite" and attempt == 0:
                    req_timeout = 15.0
                else:
                    break
            else:
                req_timeout = max(5.0, min(per_attempt, remaining))
            key = keys[(start + attempt) % len(keys)]
            try:
                resp = _post_gemini(cur_id, req_body, key, req_timeout)
            except urllib.error.HTTPError as e:
                raw_msg = e.read().decode("utf-8", "replace") if getattr(e, "fp", None) else str(e)
                msg = raw_msg[:300].replace(key, "***")
                if e.code in (429, 500, 503):
                    last_err = f"Gemini API {e.code} pe {cur_id}: {msg}"
                    time.sleep(0.4)
                    continue
                raise RuntimeError(f"Gemini API {e.code} pe {cur_id}: {msg}")
            except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as e:
                last_err = f"Gemini API nu răspunde pe {cur_id}: {str(e).replace(key, '***')}"
                time.sleep(0.4)
                continue

            if isinstance(resp, dict) and resp.get("error"):
                err = resp["error"]
                err_msg = str(err.get("message", err) if isinstance(err, dict) else err).replace(key, "***")
                last_err = f"Gemini API eroare pe {cur_id}: {err_msg}"
                time.sleep(0.4)
                continue
            cand_probe = ((resp.get("candidates") if isinstance(resp, dict) else None) or [{}])[0]
            parts_probe = (cand_probe.get("content") or {}).get("parts") or [] if isinstance(cand_probe, dict) else []
            has_text = any((p.get("text") or "").strip() for p in parts_probe if isinstance(p, dict) and not p.get("thought"))
            has_fc = any(p.get("functionCall") for p in parts_probe if isinstance(p, dict))
            if not has_text and not has_fc:
                last_err = f"Răspuns gol de la {cur_id} (finishReason={cand_probe.get('finishReason') if isinstance(cand_probe, dict) else None})."
                time.sleep(0.4)
                continue

            data = resp
            used_id = cur_id
            used_key = key
            break
        if data is not None:
            break

    if data is None:
        raise RuntimeError(last_err)
    cand = ((data.get("candidates") if isinstance(data, dict) else None) or [{}])[0]
    parts = (cand.get("content") or {}).get("parts") or [] if isinstance(cand, dict) else []
    text = "".join((p.get("text") or "") for p in parts if isinstance(p, dict) and not p.get("thought")).strip()
    function_calls = [p["functionCall"] for p in parts if isinstance(p, dict) and p.get("functionCall")]
    if not text and not function_calls:
        raise RuntimeError(
            f"Răspuns gol de la {used_id} (finishReason={cand.get('finishReason') if isinstance(cand, dict) else None})."
        )
    out = {"text": text, "model": f"{label_by_id.get(used_id, label)} {eff}", "seconds": round(time.time() - t0, 1)}
    if tools:
        out["parts"] = parts
        out["function_calls"] = function_calls
    return out


def generate(pool, base, effort, system, contents, tools=None, api_key=None):
    if pool == "gemini":
        return _generate_gemini(base, effort, system, contents, tools=tools, api_key=api_key)
    model_id, eff, suffixed, label = resolve(pool, base, effort)
    heavy = eff in ("high", "xhigh")
    cfg = {"maxOutputTokens": 65536 if heavy else 16384, "temperature": 0.35}
    if not suffixed:
        cfg["thinkingConfig"] = {"thinkingLevel": eff.upper()}
    req_body = {
        "contents": contents,
        "systemInstruction": {"role": "user", "parts": [{"text": system}]},
        "generationConfig": cfg,
    }
    if tools:
        req_body["tools"] = tools
    payload = {
        "model": model_id,
        "project": "aicode-consumers",
        "userAgent": "antigravity",
        "requestType": "agent",
        "request": req_body,
    }
    t0 = time.time()
    for attempt in range(3):
        try:
            raw = _post(pool, "/v1internal:generateContent", payload, 180 if heavy else 110)
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")[:300]
            if e.code in (429, 500, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"Antigravity {e.code} pe {model_id}: {msg}")
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError, ValueError) as e:
            if attempt < 2:
                time.sleep(2)
                continue
            raise RuntimeError(f"Proxy-ul Antigravity nu răspunde: {e}")
    data = raw.get("response", raw)
    if isinstance(data, dict) and data.get("error"):
        err = data["error"]
        raise RuntimeError(
            f"Antigravity eroare pe {model_id}: {err.get('message', err) if isinstance(err, dict) else err}"
        )
    cand = ((data.get("candidates") if isinstance(data, dict) else None) or [{}])[0]
    parts = (cand.get("content") or {}).get("parts") or [] if isinstance(cand, dict) else []
    text = "".join((p.get("text") or "") for p in parts if isinstance(p, dict) and not p.get("thought")).strip()
    function_calls = [p["functionCall"] for p in parts if isinstance(p, dict) and p.get("functionCall")]
    if not text and not function_calls:
        raise RuntimeError(
            f"Răspuns gol de la {model_id} (finishReason={cand.get('finishReason') if isinstance(cand, dict) else None})."
        )
    out = {"text": text, "model": f"{label} {eff}", "seconds": round(time.time() - t0, 1)}
    if tools:
        out["parts"] = parts
        out["function_calls"] = function_calls
    return out


# Keep technical fields in API responses, but present only prose lines to the model.
def _prompt_facts(value):
    if isinstance(value, list):
        return [_prompt_facts(item) for item in value]
    if isinstance(value, dict):
        return {key: _prompt_facts(item) for key, item in value.items()
                if key not in ("varianta", "mutarea", "mutare", "san", "uci", "sahuri_pentru_cine_muta",
                               "raspunsuri_adversar_sahuri", "mat_imediat_pentru_adversar")
                and not key.endswith("_san")}
    return value


_NOTATION = re.compile(
    r"(?<!\w)(?:[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h]x[a-h][1-8]|[a-h][1-8]=[QRBN]|"
    r"[a-h][1-8][a-h][1-8][qrbn]?|[O0]-[O0](?:-[O0])?|\d+\.{1,3}\s*[a-h][1-8]|"
    r"[a-h][1-8][+#?!]*\s+[a-h][1-8])(?!\w)"
)


class _StyleError(RuntimeError):
    """Internal validation failure that can be auto-corrected with one style retry."""


def _plain_reply(reply):
    text = re.sub(r"\s*[—–]\s*", ", ", reply["text"]).strip()
    if not text or _NOTATION.search(re.sub(r"[*\x60_]", "", text)):
        raise _StyleError("Răspunsul nu a fost explicat în cuvinte. Reîncearcă.")
    return {**reply, "text": text}


RULES = """Reguli pentru explicații
1. Folosește numai faptele din fișă. Scrie în română pentru un începător de 400 Elo.
2. Nu folosi notație algebrică, coduri de mutări sau liste numerotate. Folosește descriere_mutare și pasi_in_romana. Numește piesa, câmpul și piesa capturată, de exemplu „calul ia regina de pe d8”.
3. Separă ce s-a întâmplat în partidă de ce s-ar fi putut juca. Dacă s-a pierdut regina sau o tură, precizează piesa și locul capturii reale.
4. Pentru o furculiță creată sau permisă, spune ce piesă atacă și numește ambele ținte.
5. Compară cine_a_mutat cu jucatorul_analizat_joaca_cu. Pentru mutarea adversarului spune «Albul» sau «Negrul» ca autor al mutării (nu spune «tu ai mutat»). Poți folosi «tu» doar pentru piesele sau răspunsul jucătorului. Fără titluri, emoji sau linii de pauză."""

EXPLAIN_SYSTEM = f"""Ești antrenorul de șah din Game Review. Primești fișa verificată a unei mutări.
{RULES}
Scrie un singur paragraf de cel mult 50 de cuvinte. Explică întâi consecința reală.
Dacă există o mutare mai bună, descrie-o și explică primul răspuns posibil în cuvinte simple."""

CHAT_SYSTEM = f"""Ești antrenorul personal de șah din Game Review. Jucătorul se uită la poziția de pe tablă și te întreabă despre mutări, idei sau variante.
Primești fișa poziției curente (plus `pozitia_anterioara` dacă există) și ai unelte Stockfish live (`simulate_line`, `compare_moves`, `inspect_position`).
{RULES}
6. Nu spune NICIODATĂ „fișa nu include analiza” sau „nu pot compara”: când utilizatorul menționează o mutare, o comparație („de ce X e mai bun decât Y”), o presiune tactică sau o idee („ce se întâmplă dacă...”), apelează imediat `compare_moves` sau `simulate_line` (cu `from_position="previous"` pentru alternative la ultima mutare jucată, sau `"current"` pentru poziția actuală).
7. Răspunde scurt și concret (sub 130 cuvinte), în română simplă pe piese și câmpuri, explicând exact ideea tactică/strategică și răspunsul cel mai bun al adversarului."""

_OPPONENT_SECOND_PERSON_RE = re.compile(
    r"(?:^|[.!?]\s*)(?:în partidă,?\s*)?(?:tu\s+(?:ai|ataci|muți|joci)|ai\s+(?:mutat|jucat|făcut|ratat|atacat|pierdut))"
    r"|\btu\s+ai\s+(?:mutat|jucat|atacat|făcut|ratat)\b"
)


def _validate_explain(reply, sheet):
    reply = _plain_reply(reply)
    text = reply["text"].lower()
    opponent = sheet.get("cine_a_mutat") != sheet.get("jucatorul_analizat_joaca_cu")
    real = sheet.get("ce_s_a_intamplat_in_partida_reala", {})
    changes = sheet.get("ce_schimba_mutarea_jucata", {})
    fork = changes.get("furculita_creata") or real.get("furculita_la_raspuns") or ""
    if opponent and _OPPONENT_SECOND_PERSON_RE.search(text):
        raise _StyleError("Explicația confundă culorile. Reîncearcă.")
    if "regina" in fork and "tura" in fork and ("regin" not in text or not re.search(r"\btur[ăai]", text)):
        raise _StyleError("Explicația nu numește ambele ținte ale furculiței.")
    if any(p.startswith("regina") for p in real.get("piese_pierdute_de_jucator_in_partida", [])) and "regin" not in text:
        raise _StyleError("Explicația omite pierderea reginei.")
    return reply


def _with_style_retry(pool, base, effort, system, contents, validate_fn, api_key=None):
    extra = {"api_key": api_key} if api_key else {}
    for attempt in range(2):
        reply = generate(pool, base, effort, system, contents, **extra)
        try:
            return validate_fn(reply)
        except _StyleError as err:
            if attempt == 1:
                raise RuntimeError(str(err))
            contents = [
                *contents,
                {"role": "model", "parts": [{"text": reply["text"]}]},
                {
                    "role": "user",
                    "parts": [{
                        "text": f"Corectează răspunsul anterior: {err} Rescrie într-un singur paragraf scurt în română simplă, fără notație algebrică."
                    }],
                },
            ]


def explain(pool, base, effort, sheet, api_key=None):
    contents = [
        {"role": "user", "parts": [{"text": "FIȘA MOMENTULUI (JSON):\n" + json.dumps(_prompt_facts(sheet), ensure_ascii=False, indent=1)}]}
    ]
    return _with_style_retry(pool, base, effort, EXPLAIN_SYSTEM, contents, lambda r: _validate_explain(r, sheet), api_key=api_key)


def chat(pool, base, effort, history, question, sheet, tools=None, tool_runner=None, api_key=None):
    contents = []
    for turn in history[-10:]:
        role = "model" if turn.get("role") == "coach" else "user"
        text = str(turn.get("text") or "")[:3000]
        if not text:
            continue
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"][0]["text"] += "\n\n" + text
        else:
            contents.append({"role": role, "parts": [{"text": text}]})
    if contents and contents[0]["role"] == "model":
        contents.insert(0, {"role": "user", "parts": [{"text": "(începutul discuției)"}]})
    msg = "FIȘA POZIȚIEI DE PE TABLĂ (JSON):\n" + json.dumps(_prompt_facts(sheet), ensure_ascii=False, indent=1) + "\n\nÎNTREBAREA MEA: " + question
    if contents and contents[-1]["role"] == "user":
        contents[-1]["parts"][0]["text"] += "\n\n" + msg
    else:
        contents.append({"role": "user", "parts": [{"text": msg}]})
    if not tools or tool_runner is None:
        return _with_style_retry(pool, base, effort, CHAT_SYSTEM, contents, _plain_reply, api_key=api_key)

    extra = {"api_key": api_key} if api_key else {}
    total_seconds = 0.0
    reply = None
    for _round in range(4):
        reply = generate(pool, base, effort, CHAT_SYSTEM, contents, tools=tools, **extra)
        total_seconds += reply.get("seconds", 0.0)
        fcalls = reply.get("function_calls") or []
        if not fcalls:
            break
        contents = [*contents, {"role": "model", "parts": reply.get("parts") or []}]
        resp_parts = []
        for fc in fcalls:
            res = tool_runner(fc["name"], fc.get("args") or {})
            fr = {"name": fc["name"], "response": {"result": _prompt_facts(res)}}
            if fc.get("id"):
                fr["id"] = fc["id"]
            resp_parts.append({"functionResponse": fr})
        contents.append({"role": "user", "parts": resp_parts})
        reply = None

    if reply is None or not reply.get("text"):
        reply = generate(pool, base, effort, CHAT_SYSTEM, contents, **extra)
        total_seconds += reply.get("seconds", 0.0)

    try:
        final = _plain_reply(reply)
    except _StyleError as err:
        contents = [
            *contents,
            {"role": "model", "parts": [{"text": reply["text"]}]},
            {
                "role": "user",
                "parts": [{
                    "text": f"Corectează răspunsul anterior: {err} Rescrie într-un singur paragraf scurt în română simplă, fără notație algebrică."
                }],
            },
        ]
        retried = generate(pool, base, effort, CHAT_SYSTEM, contents, **extra)
        total_seconds += retried.get("seconds", 0.0)
        final = _plain_reply(retried)
    return {**final, "seconds": round(total_seconds, 1)}
