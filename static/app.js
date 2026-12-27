import { Chessground } from './vendor/chessground.esm.js';
import { flagSvg } from './flags.js?v=20261227c';
import { renderCoachMascot } from './mascot.js?v=20261227c';

const $ = (id) => document.getElementById(id);
const START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const LS = 'chesscoach.settings.v2';
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

const CLASS_META = {
  brilliant: { label: 'Brilliant', ro: 'Genială', color: '#26c2a3' },
  great: { label: 'Great', ro: 'Mutare cheie', color: '#749bbf' },
  best: { label: 'Best', ro: 'Cea mai bună', color: '#81b64c' },
  excellent: { label: 'Excellent', ro: 'Foarte bună', color: '#96bc4b' },
  good: { label: 'Good', ro: 'Bună', color: '#95af8a' },
  book: { label: 'Book', ro: 'Teorie', color: '#a88865' },
  inaccuracy: { label: 'Inaccuracy', ro: 'Imprecizie', color: '#f7c631' },
  mistake: { label: 'Mistake', ro: 'Greșeală', color: '#ffa459' },
  miss: { label: 'Miss', ro: 'Ocazie ratată', color: '#ff7769' },
  blunder: { label: 'Blunder', ro: 'Gafă', color: '#fa412d' },
};
const CLASS_ORDER = ['brilliant', 'great', 'best', 'excellent', 'good', 'book', 'inaccuracy', 'mistake', 'miss', 'blunder'];
const ERROR_CLASSES = new Set(['blunder', 'mistake', 'miss', 'inaccuracy']);
const CAP_GLYPH_W = { q: '♛', r: '♜', b: '♝', n: '♞', p: '♟' };
const CAP_GLYPH_B = { q: '♕', r: '♖', b: '♗', n: '♘', p: '♙' };
const AI_SKELETON = '<div class="ai-skeleton"><span></span><span></span><span></span></div>';

const loadSettings = () => {
  const defaults = {
    pool: 'special',
    model: 'claude-opus-5-5',
    effort: 'high',
    depth: '14',
    user: '',
    side: 'auto',
    playSkill: '5',
    geminiKey: '',
    sound: true,
  };
  try {
    const parsed = JSON.parse(localStorage.getItem(LS) || '{}');
    const s = parsed && typeof parsed === 'object' ? Object.assign(defaults, parsed) : defaults;
    if (s.modelMigrated !== '20261227c') {
      if (s.model === 'claude-sonnet-5-5' || s.model === 'gemini-3.5-flash-lite' || s.model === 'gemini-helium') s.model = 'claude-opus-5-5';
      if (s.effort === 'medium') s.effort = 'high';
      s.modelMigrated = '20261227c';
      localStorage.setItem(LS, JSON.stringify(s));
    }
    return s;
  } catch {
    return defaults;
  }
};
const settings = loadSettings();
settings.playSkill = ({ 4: '0', 8: '5', 14: '12' })[settings.playSkill] || String(settings.playSkill);
if (!['0', '5', '12', '20'].includes(settings.playSkill)) settings.playSkill = '5';
const save = () => localStorage.setItem(LS, JSON.stringify(settings));

const S = {
  game: null,
  ply: 0, // 0 = start position, k = after ply k-1 (1..plies.length)
  view: 'empty', // empty | summary | review
  tab: 'review', // review | analysis | chat
  mode: null, // line | retry | play
  orientation: 'white',
  games: [],
  models: [],
  myCountry: '',
  knownCountries: {},
  chat: [],
  busyChat: false,
  analyzing: false,
  aiCache: new Map(), // `${gid}:${plyIdx}:${pool}:${model}:${effort}` -> response
  playReplyCache: new Map(), // `${fen}|${userUci}|${skill}` -> Stockfish reply UCI
};

const destCache = new Map();
function cacheDests(fen, value) {
  destCache.set(fen, value);
  if (destCache.size > 400) destCache.delete(destCache.keys().next().value);
}
const display = { badge: null, hint: null, score: [20, null, '0.2'], captured: null };
let analysisTimer;
let posToken = 0, moveToken = 0, modelToken = 0, chatToken = 0, explainToken = 0, analysisToken = 0;

// ---------- Subtle Web Audio Chess.com-style sounds ----------
let audioCtx = null;
function playSound(kind = 'move') {
  if (!settings.sound) return;
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain);
    gain.connect(audioCtx.destination);
    if (kind === 'capture') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(220, now);
      osc.frequency.exponentialRampToValueAtTime(85, now + 0.08);
      gain.gain.setValueAtTime(0.16, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.09);
      osc.start(now); osc.stop(now + 0.09);
    } else if (kind === 'check') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(520, now);
      osc.frequency.exponentialRampToValueAtTime(340, now + 0.12);
      gain.gain.setValueAtTime(0.14, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.13);
      osc.start(now); osc.stop(now + 0.13);
    } else if (kind === 'good') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(587, now);
      osc.frequency.setValueAtTime(880, now + 0.07);
      gain.gain.setValueAtTime(0.11, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);
      osc.start(now); osc.stop(now + 0.22);
    } else if (kind === 'blunder') {
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(160, now);
      osc.frequency.exponentialRampToValueAtTime(110, now + 0.14);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.15);
      osc.start(now); osc.stop(now + 0.15);
    } else {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(175, now);
      osc.frequency.exponentialRampToValueAtTime(95, now + 0.055);
      gain.gain.setValueAtTime(0.12, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.06);
      osc.start(now); osc.stop(now + 0.06);
    }
  } catch { /* audio blocked */ }
}

const cg = Chessground($('board'), {
  fen: START,
  coordinates: true,
  movable: { free: false, color: undefined, showDests: true, events: { after: onUserMove } },
  premovable: { enabled: false },
  draggable: { showGhost: true },
  drawable: {
    enabled: true,
    visible: true,
    brushes: {
      green: { key: 'g', color: '#81b64c', opacity: 0.85, lineWidth: 11 },
      red: { key: 'r', color: '#fa412d', opacity: 0.85, lineWidth: 11 },
      blue: { key: 'b', color: '#749bbf', opacity: 0.85, lineWidth: 11 },
      yellow: { key: 'y', color: '#f7c631', opacity: 0.85, lineWidth: 11 },
    },
  },
  animation: { enabled: !reduceMotion, duration: 190 },
  highlight: { lastMove: true, check: true },
});

// ---------- helpers ----------
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const uciPair = (u) => (u && u.length >= 4 ? [u.slice(0, 2), u.slice(2, 4)] : undefined);
const llm = () => ({ pool: settings.pool, model: settings.model, effort: settings.effort });
const playerColor = () => (S.game ? S.game.player : settings.side === 'black' ? 'black' : 'white');

async function api(path, body) {
  const headers = {};
  if (settings.geminiKey && path.startsWith('/api/')) headers['X-Gemini-Key'] = settings.geminiKey;
  const opts = body === undefined
    ? (Object.keys(headers).length ? { headers } : {})
    : { method: 'POST', headers: { 'Content-Type': 'application/json', ...headers }, body: JSON.stringify(body) };
  const r = await fetch(path, opts);
  let data = {};
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) {
    const d = data.detail;
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? (d[0]?.msg || 'Cerere invalidă') : `Eroare ${r.status}`);
  }
  return data;
}

function md(text) {
  let out = '', list = false;
  for (const raw of esc(text).split(/\r?\n/)) {
    let l = raw.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`([^`]+)`/g, '$1').replace(/\s[—–]\s/g, ', ');
    const h = l.match(/^#{1,4}\s+(.*)/);
    if (h) l = `<b>${h[1]}</b>`;
    const li = l.match(/^\s*[-•*]\s+(.*)/);
    if (li) {
      if (!list) { out += '<ul>'; list = true; }
      out += `<li>${li[1]}</li>`;
      continue;
    }
    if (list) { out += '</ul>'; list = false; }
    if (l.trim()) out += `<p>${l}</p>`;
  }
  return out + (list ? '</ul>' : '');
}

const bang = '<path d="M9.7 4h4.6l-1 11h-2.6z"/><circle cx="12" cy="18.7" r="2"/>';
const question = '<path fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" d="M7.8 8.2c.6-5.3 9-5.1 8.6.1-.2 3.3-4.4 3-4.4 6"/><circle cx="12" cy="19" r="2"/>';
const tick = '<path fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="3.5" d="m5 12 4.5 4.5L19 7"/>';
const pair = (a, b) => `<g transform="translate(-2.5 1.2) scale(.76 .9)">${a}</g><g transform="translate(8.3 1.2) scale(.76 .9)">${b}</g>`;
const glyphs = {
  brilliant: pair(bang, bang), great: bang,
  best: '<path d="m12 2 3 6.4 7 .9-5.1 4.9 1.3 7L12 18l-6.2 3.2 1.3-7L2 9.3l7-.9z"/>',
  excellent: tick, good: tick,
  book: '<path d="M3 5q4-1.6 8 1v14q-4-2.6-8-1zm18 0q-4-1.6-8 1v14q4-2.6 8-1z"/>',
  inaccuracy: pair(question, bang), mistake: question, blunder: pair(question, question),
  miss: '<path d="m6 6 12 12M6 18 18 6" stroke="currentColor" stroke-width="3.8" stroke-linecap="round"/>',
};
const badgeSvg = (cls) => `<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">${glyphs[cls]}</svg>`;

function badgeIconHtml(cls, extraClass = '') {
  return `<span class="cls-badge cls-${esc(cls)} ${extraClass}" title="${esc(CLASS_META[cls].ro)}">${badgeSvg(cls)}</span>`;
}

function bubbleBadge(cls) {
  const el = $('bubbleBadge');
  el.hidden = !cls;
  if (!cls) return;
  el.className = `cls-badge cls-${cls}`;
  el.innerHTML = badgeSvg(cls);
  el.title = CLASS_META[cls].ro;
}

// ---------- Square positioning for on-board badge & hint ring ----------
function sqToPercent(sq) {
  if (!sq || sq.length < 2) return null;
  const file = sq.charCodeAt(0) - 97; // 0..7 (a..h)
  const rank = parseInt(sq[1], 10) - 1; // 0..7 (1..8)
  if (file < 0 || file > 7 || rank < 0 || rank > 7) return null;
  const col = S.orientation === 'white' ? file : 7 - file;
  const row = S.orientation === 'white' ? 7 - rank : rank;
  return { left: col * 12.5, top: row * 12.5 };
}

function setBoardBadge(sq, cls) {
  display.badge = sq && cls ? [sq, cls] : null;
  const el = $('boardBadge');
  if (!sq || !cls || !CLASS_META[cls]) {
    el.hidden = true;
    return;
  }
  const pos = sqToPercent(sq);
  if (!pos) { el.hidden = true; return; }
  el.className = `board-badge cls-${cls}${pos.top === 0 ? ' top-rank' : ''}`;
  el.innerHTML = badgeSvg(cls);
  // Top-right corner of the destination square
  el.style.left = `${pos.left + 12.5}%`;
  el.style.top = `${pos.top}%`;
  el.hidden = false;
}

function setHintRing(sq) {
  display.hint = sq;
  const el = $('hintRing');
  if (!sq) { el.hidden = true; return; }
  const pos = sqToPercent(sq);
  if (!pos) { el.hidden = true; return; }
  el.style.left = `${pos.left}%`;
  el.style.top = `${pos.top}%`;
  el.hidden = false;
}

// ---------- Eval Bar & Player Bars ----------
function updateEvalBar(cpWhite, mateWhite, evalWhiteLabel) {
  display.score = [cpWhite, mateWhite, evalWhiteLabel];
  const bar = $('evalBar');
  bar.classList.toggle('flipped', S.orientation === 'black');
  let whitePct = 50;
  if (mateWhite !== null && mateWhite !== undefined) {
    if (mateWhite === 0) whitePct = cpWhite >= 0 ? 100 : 0;
    else whitePct = mateWhite > 0 ? 98 : 2;
  } else {
    const wc = 2 / (1 + Math.exp(-0.00368208 * clamp(cpWhite || 0, -1000, 1000))) - 1;
    whitePct = clamp(50 + wc * 47, 3, 97);
  }
  $('evalFillWhite').style.height = `${whitePct.toFixed(1)}%`;
  const whiteAdv = (mateWhite !== null && mateWhite !== undefined) ? (mateWhite > 0 || (mateWhite === 0 && cpWhite > 0)) : (cpWhite || 0) >= 0;
  const label = evalWhiteLabel || '0.0';
  if (S.orientation === 'white') {
    $('evalBot').textContent = whiteAdv ? label : '';
    $('evalTop').textContent = whiteAdv ? '' : label;
  } else {
    $('evalTop').textContent = whiteAdv ? label : '';
    $('evalBot').textContent = whiteAdv ? '' : label;
  }
}

function showScore(ev) {
  if (ev) updateEvalBar(ev.cp_white, ev.mate_white, ev.eval_white);
}

function renderCaptured(captured) {
  display.captured = captured;
  const cap = captured || { white: [], black: [], diff: 0 };
  const renderRow = (side) => {
    const list = cap[side] || [];
    const map = side === 'white' ? CAP_GLYPH_W : CAP_GLYPH_B;
    const piecesHtml = list.map((p) => `<span class="cap-piece">${map[p] || ''}</span>`).join('');
    const adv = side === 'white' ? cap.diff : -cap.diff;
    const diffHtml = adv > 0 ? `<span class="cap-diff">+${adv}</span>` : '';
    return piecesHtml + diffHtml;
  };
  const topSide = S.orientation === 'white' ? 'black' : 'white';
  const botSide = S.orientation === 'white' ? 'white' : 'black';
  $('topCaptured').innerHTML = renderRow(topSide);
  $('botCaptured').innerHTML = renderRow(botSide);
}

function renderPlayers() {
  const h = S.game?.headers || {};
  const wName = S.game ? (h.White || 'Alb') : (S.orientation === 'white' ? (settings.user || 'Alb') : 'Adversar');
  const bName = S.game ? (h.Black || 'Negru') : (S.orientation === 'black' ? (settings.user || 'Negru') : 'Adversar');
  const wElo = h.WhiteElo ? `(${h.WhiteElo})` : '', bElo = h.BlackElo ? `(${h.BlackElo})` : '';
  const wCode = S.game?.countries?.white || S.knownCountries[(h.White || '').toLowerCase()] || (!S.game && S.orientation === 'white' ? S.myCountry : '');
  const bCode = S.game?.countries?.black || S.knownCountries[(h.Black || '').toLowerCase()] || (!S.game && S.orientation === 'black' ? S.myCountry : '');
  const wFlag = flagSvg(wCode);
  const bFlag = flagSvg(bCode);
  const topIsBlack = S.orientation === 'white';
  $('topName').textContent = topIsBlack ? bName : wName;
  $('topElo').textContent = topIsBlack ? bElo : wElo;
  $('topFlag').innerHTML = topIsBlack ? bFlag : wFlag;
  $('topAvatar').textContent = topIsBlack ? '♟' : '♙';
  $('topAvatar').className = `avatar ${topIsBlack ? 'avatar-dark' : 'avatar-light'}`;
  $('botName').textContent = topIsBlack ? wName : bName;
  $('botElo').textContent = topIsBlack ? wElo : bElo;
  $('botFlag').innerHTML = topIsBlack ? wFlag : bFlag;
  $('botAvatar').textContent = topIsBlack ? '♙' : '♟';
  $('botAvatar').className = `avatar ${topIsBlack ? 'avatar-light' : 'avatar-dark'}`;
}

function plyMood() {
  if (S.mode?.type === 'play' || S.mode?.type === 'explore') {
    const cls = S.mode.stack.at(-1)?.review?.cls;
    if (!cls) return 'idle';
    if (['blunder', 'mistake', 'miss', 'inaccuracy'].includes(cls)) return 'blunder';
    if (['brilliant', 'great', 'best'].includes(cls)) return 'great';
    return 'idle';
  }
  const cur = plyObj(S.ply);
  if (!cur) return 'idle';
  if (['blunder', 'mistake', 'miss'].includes(cur.cls)) return 'blunder';
  if (['brilliant', 'great', 'best'].includes(cur.cls)) return 'great';
  return 'idle';
}

function updateCoachAvatars(mood = null) {
  const m = S.models.find((x) => x.base === settings.model);
  const res = renderCoachMascot({
    model: settings.model,
    provider: m?.provider || '',
    effort: settings.effort,
    mood: mood || plyMood(),
  });
  document.querySelectorAll('[data-coach-avatar]').forEach((el) => {
    el.className = res.className;
    el.innerHTML = res.html;
    el.title = res.title;
  });
}

// ---------- Board state & legality ----------
async function legal(fen) {
  if (destCache.has(fen)) return destCache.get(fen);
  const d = await api('/api/legal?fen=' + encodeURIComponent(fen));
  const v = { dests: new Map(Object.entries(d.dests)), turn: d.turn, check: d.check, captured: d.captured };
  cacheDests(fen, v);
  return v;
}

const fenAt = (p) => (p === 0 ? S.game.start_fen : S.game.plies[p - 1].fen);
const plyObj = (p) => (S.game && p > 0 ? S.game.plies[p - 1] : null);
const lastMoveAt = (p) => (p === 0 ? undefined : uciPair(S.game.plies[p - 1].uci));

function currentFen() {
  if (S.mode) {
    if (S.mode.type === 'line') {
      return S.mode.idx === 0 ? S.mode.startFen : S.mode.steps[S.mode.idx - 1].fen;
    }
    if (S.mode.type === 'retry') return S.mode.attemptFen || S.mode.fen;
    if (S.mode.type === 'play' || S.mode.type === 'explore') return S.mode.stack[S.mode.stack.length - 1].fen;
  }
  return S.game ? fenAt(S.ply) : START;
}

async function showPosition(fen, lastMove, shapes = [], allowMoveColor = 'turn', captured = null) {
  if (captured) renderCaptured(captured);
  if (S.tab === 'analysis') refreshAnalysis();
  const token = ++posToken;
  cg.set({ fen, lastMove, check: false, movable: { color: undefined, dests: new Map() } });
  cg.setAutoShapes(shapes);
  try {
    const l = await legal(fen);
    if (token !== posToken) return;
    const movableColor = allowMoveColor === 'none' ? undefined : allowMoveColor === 'turn' ? l.turn : allowMoveColor;
    cg.set({ turnColor: l.turn, check: l.check ? l.turn : false, movable: { color: movableColor, dests: l.dests } });
    if (!captured && l.captured) renderCaptured(l.captured);
  } catch { /* stays view-only */ }
}

function arrowsForPly(p) {
  if (!p) return [];
  const shapes = [];
  if (ERROR_CLASSES.has(p.cls) && p.best_uci && p.best_uci !== p.uci) {
    const bp = uciPair(p.best_uci);
    if (bp) shapes.push({ orig: bp[0], dest: bp[1], brush: 'green' });
  }
  return shapes;
}

// ---------- Modes (Line Playback / Retry / Play From Here) ----------
function clearModeTimer() {
  if (S.mode?.timer) {
    clearTimeout(S.mode.timer);
    S.mode.timer = null;
  }
}

function clearAiStatus() {
  const el = $('bubbleAiStatus');
  el.hidden = true;
  el.classList.remove('is-error');
  el.innerHTML = '';
}

function setAiStatus(text, isError = false, loading = false) {
  const el = $('bubbleAiStatus');
  el.classList.toggle('is-error', isError);
  if (loading) el.innerHTML = `${AI_SKELETON}<span>${esc(text)}</span>`;
  else el.textContent = text;
  el.hidden = false;
}

const liveCacheKey = (rev) => `live:${rev.fen_before}:${rev.uci}:${settings.pool}:${settings.model}:${settings.effort}`;

function syncBoardBounds() {
  window.dispatchEvent(new Event('resize'));
  requestAnimationFrame(() => window.dispatchEvent(new Event('resize')));
}

function exitMode(returnToGame = true) {
  clearModeTimer();
  moveToken++;
  S.mode = null;
  setHintRing(null);
  clearAiStatus();
  $('bubbleBetter').hidden = true;
  $('liveCandidates').hidden = true;
  $('branchBox').hidden = true;
  $('btnExplorePlayBest').hidden = true;
  $('btnPlayCompare').hidden = true;
  $('btnPlayRetryMove').hidden = true;
  $('modeRibbon').hidden = true;
  $('lineStepControls').hidden = true;
  $('retryControls').hidden = true;
  $('playControls').hidden = true;
  $('exploreControls').hidden = true;
  syncBoardBounds();
  if (returnToGame) {
    if (S.game) goPly(S.ply, { silent: true, keepView: true });
    else {
      showSubView('empty');
      setBoardBadge(null, null);
      updateEvalBar(20, null, '0.2');
      showPosition(START);
      updateCoachAvatars('idle');
    }
  }
}

function updateLineRibbon() {
  if (!S.mode || S.mode.type !== 'line') return;
  const m = S.mode;
  $('modeRibbon').hidden = false;
  syncBoardBounds();
  $('lineStepControls').hidden = false;
  $('retryControls').hidden = true;
  $('playControls').hidden = true;
  $('exploreControls').hidden = true;
  $('modeTag').className = 'mode-tag';
  $('modeTag').textContent = m.title;
  const step = m.idx > 0 ? m.steps[m.idx - 1] : null;
  $('modeCaption').textContent = step
    ? `Pasul ${m.idx}/${m.steps.length} · ${step.ro}`
    : `Poziția de start (${m.steps.length} mutări)`;
  $('linePlayPause').textContent = m.playing ? '⏸' : '▶';
  $('linePrev').disabled = m.idx <= 0;
  $('lineNext').disabled = m.idx >= m.steps.length;
}

function stepLineTo(idx) {
  if (!S.mode || S.mode.type !== 'line') return;
  const m = S.mode;
  m.idx = clamp(idx, 0, m.steps.length);
  showScore(m.scores[m.idx]);
  setBoardBadge(null, null);
  setHintRing(null);
  explainToken++;
  clearAiStatus();
  $('bubbleBetter').hidden = true;
  $('liveCandidates').hidden = true;
  $('bubbleAiBox').hidden = true;
  $('bubbleActions').hidden = false;
  $('btnShowMoves').hidden = true;
  $('btnBest').hidden = true;
  $('btnRetry').hidden = true;
  $('btnPlayHere').hidden = true;
  $('btnExplorePlayBest').hidden = true;
  $('btnPlayCompare').hidden = true;
  $('btnPlayRetryMove').hidden = true;
  $('btnAskAi').hidden = !(S.game && S.ply > 0);
  $('btnAskAi').disabled = false;
  $('btnAskAi').textContent = 'Explică AI';

  if (m.idx === 0) {
    const firstArrow = m.steps[0] ? [{ orig: m.steps[0].uci.slice(0, 2), dest: m.steps[0].uci.slice(2, 4), brush: m.isBest ? 'green' : 'blue' }] : [];
    showPosition(m.startFen, undefined, firstArrow, 'turn');
    bubbleBadge(null);
    $('bubbleTitle').textContent = `${m.title} · Poziția de start`;
    $('bubbleInstant').hidden = false;
    $('bubbleInstant').textContent = 'Apasă ▶ pentru următorul pas sau mută liber orice piesă pe tablă ca să testezi altă variantă.';
  } else {
    const s = m.steps[m.idx - 1];
    const next = m.steps[m.idx];
    const arrow = next ? [{ orig: next.uci.slice(0, 2), dest: next.uci.slice(2, 4), brush: 'green' }] : [];
    showPosition(s.fen, uciPair(s.uci), arrow, 'turn');
    playSound(s.san.includes('x') ? 'capture' : s.san.includes('+') ? 'check' : 'move');
    const isBestFirst = m.isBest && m.idx === 1;
    if (isBestFirst) setBoardBadge(s.uci.slice(2, 4), 'best');
    bubbleBadge(isBestFirst ? 'best' : null);
    $('bubbleTitle').textContent = `${m.title} (${m.idx}/${m.steps.length}) · ${s.ro}`;
    const nextHint = next ? ` Următorul răspuns: ${next.ro}.` : ' Final de variantă.';
    $('bubbleInstant').hidden = false;
    $('bubbleInstant').textContent = `Poți muta orice piesă (Alb sau Negru) pe tablă ca să vezi ce s-ar întâmpla.${nextHint}`;
  }
  const sc = m.scores[m.idx];
  $('bubbleEval').hidden = !sc;
  if (sc) {
    $('bubbleEval').textContent = sc.eval_white;
    $('bubbleEval').className = `eval-pill ${(sc.cp_white ?? 0) >= 0 ? 'white-adv' : ''}`;
  }
  renderBranchList(m);
  updateLineRibbon();
}

function startLinePlayback(steps, startFen, title, isBest = false, autoplay = true) {
  if (!steps?.length || S.mode?.type === 'play') return;
  exitMode(false);
  ensureReviewVisible();
  if (S.game && $('bubbleActions').hidden && S.ply) renderCoachBubble();
  const line = { type: 'line', title, startFen, steps, idx: 0, playing: Boolean(autoplay), timer: null, isBest, scores: [] };
  S.mode = line;
  stepLineTo(1);
  api('/api/line_evals', { fen: startFen, moves: steps.map((s) => s.uci) }).then(({ scores }) => {
    if (S.mode !== line) return;
    line.scores = scores;
    showScore(scores[line.idx]);
    const sc = scores[line.idx];
    if (sc) {
      $('bubbleEval').hidden = false;
      $('bubbleEval').textContent = sc.eval_white;
      $('bubbleEval').className = `eval-pill ${(sc.cp_white ?? 0) >= 0 ? 'white-adv' : ''}`;
    }
  }).catch(() => {
    if (S.mode === line) $('modeCaption').textContent += ' · Evaluare indisponibilă';
  });
  const schedule = () => {
    if (!S.mode || S.mode.type !== 'line' || !S.mode.playing) return;
    if (S.mode.idx >= S.mode.steps.length) {
      S.mode.playing = false;
      updateLineRibbon();
      return;
    }
    S.mode.timer = setTimeout(() => {
      if (!S.mode || S.mode.type !== 'line' || !S.mode.playing) return;
      stepLineTo(S.mode.idx + 1);
      schedule();
    }, 1050);
  };
  if (autoplay) schedule();
}

async function handleShowBest() {
  const p = plyObj(S.ply);
  if (!p) return;
  const token = ++moveToken;
  const startFen = p.fen_before;
  let steps = p.best_steps?.length ? p.best_steps : p.quick_best_steps || [];
  // Extend a short PV from its own first move, so a fresh search cannot change that move.
  if (steps.length < 4) {
    $('btnBest').disabled = true;
    $('btnBest').textContent = 'Calculez…';
    try {
      const first = steps[0];
      const r = await api('/api/continue_line', { fen: first?.fen || startFen, plies: first ? 7 : 8, depth: +settings.depth });
      if (token !== moveToken) return;
      steps = first ? [first, ...r.steps] : r.steps;
      p.best_steps = steps;
    } catch (e) {
      if (!steps.length && token === moveToken) $('modeCaption').textContent = e.message;
    } finally {
      $('btnBest').disabled = false;
      $('btnBest').textContent = 'Mutarea bună';
    }
  }
  if (token === moveToken && steps?.length) {
    startLinePlayback(steps, startFen, 'Mutarea bună', true, false);
  }
}

async function handleShowMoves() {
  const p = plyObj(S.ply);
  if (!p) return;
  const token = ++moveToken;
  if (p.played_steps && p.played_steps.length) {
    startLinePlayback(p.played_steps, p.fen_before, ERROR_CLASSES.has(p.cls) ? 'Răspuns' : 'Continuare', false);
    return;
  }
  $('btnShowMoves').disabled = true;
  $('btnShowMoves').textContent = 'Calculez…';
  try {
    const r = await api('/api/continue_line', { fen: p.fen, plies: 7, depth: +settings.depth });
    const full = [{ uci: p.uci, san: p.san, ro: `${p.color === 'white' ? 'Albul' : 'Negrul'}: ${p.ro}`, short_ro: p.ro, fen: p.fen }, ...(r.steps || [])];
    if (token !== moveToken) return;
    p.played_steps = full;
    startLinePlayback(full, p.fen_before, ERROR_CLASSES.has(p.cls) ? 'Răspuns' : 'Continuare', false);
  } catch { /* ignore */ }
  finally {
    $('btnShowMoves').disabled = false;
    $('btnShowMoves').textContent = ERROR_CLASSES.has(plyObj(S.ply)?.cls) ? 'Arată răspunsul' : 'Arată continuarea';
  }
}

function practiceBubble(title, message, cls = null, ev = null) {
  explainToken++;
  clearAiStatus();
  bubbleBadge(cls);
  $('bubbleTitle').textContent = title;
  $('bubbleInstant').hidden = false;
  $('bubbleInstant').textContent = message;
  $('bubbleBetter').hidden = true;
  $('liveCandidates').hidden = true;
  $('bubbleAiBox').hidden = true;
  $('branchBox').hidden = true;
  $('btnExplorePlayBest').hidden = true;
  $('btnPlayCompare').hidden = true;
  $('btnPlayRetryMove').hidden = true;
  $('bubbleActions').hidden = true;
  $('bubbleEval').hidden = !ev;
  if (ev) {
    $('bubbleEval').textContent = ev.eval_white;
    $('bubbleEval').className = `eval-pill ${ev.cp_white >= 0 ? 'white-adv' : ''}`;
  }
}

function startRetryMode() {
  const p = plyObj(S.ply);
  if (!p || p.color !== playerColor() || !ERROR_CLASSES.has(p.cls)) return;
  exitMode(false);
  ensureReviewVisible();
  S.mode = {
    type: 'retry', plyIdx: S.ply - 1, fen: p.fen_before,
    bestUci: p.best_uci, hintSq: p.best_uci?.slice(0, 2), busy: false,
  };
  $('modeRibbon').hidden = false;
  $('retryControls').hidden = false;
  syncBoardBounds();
  $('retryHint').hidden = false;
  $('retryGiveUp').hidden = false;
  $('retryContinue').hidden = true;
  $('modeTag').className = 'mode-tag retry';
  $('modeTag').textContent = 'Retry';
  resetRetry(S.mode, `Găsește o mutare mai bună decât „${p.ro}”.`);
  practiceBubble('Încearcă din nou!', 'Ce piesă ai muta acum? Încearcă pe tablă sau cere un indiciu.', 'inaccuracy');
}

function resetRetry(m, caption) {
  m.attemptFen = null;
  m.busy = false;
  setBoardBadge(null, null);
  setHintRing(null);
  const prev = plyObj(m.plyIdx);
  showScore(prev || S.game.start_eval);
  showPosition(m.fen, lastMoveAt(m.plyIdx), [], playerColor(), prev?.captured || S.game.start_captured);
  $('modeCaption').textContent = caption;
  $('retryHint').disabled = !m.hintSq;
  $('retryGiveUp').disabled = false;
}

function lockBoard() {
  posToken++;
  cg.set({ movable: { color: undefined, dests: new Map() } });
  cg.setAutoShapes([]);
}

async function handleRetryDrop(orig, dest) {
  const m = S.mode;
  if (m?.type !== 'retry' || m.busy || m.passedFen) return;
  m.busy = true;
  lockBoard();
  setHintRing(null);
  $('retryHint').disabled = $('retryGiveUp').disabled = true;
  $('modeCaption').textContent = 'Stockfish verifică mutarea ta…';
  try {
    const r = await api('/api/retry', { fen: m.fen, uci: orig + dest, best_uci: m.bestUci, depth: +settings.depth });
    if (S.mode !== m) return;
    m.hintSq = r.hint_sq || m.hintSq;
    m.attemptFen = r.fen;
    showScore(r);
    showPosition(r.fen, [orig, dest], [], 'none', r.captured);
    setBoardBadge(dest, r.cls);
    if (r.passed) {
      playSound('good');
      practiceBubble(r.status === 'best' ? 'Cea mai bună mutare!' : 'Foarte bine!', r.message, r.cls, r);
      $('modeCaption').textContent = 'Corect! Poți continua de aici cu Stockfish.';
      m.passedFen = r.fen;
      m.passedMove = [orig, dest];
      $('retryHint').hidden = $('retryGiveUp').hidden = true;
      $('retryContinue').hidden = false;
    } else {
      playSound('blunder');
      practiceBubble('Mai încearcă', r.message, r.cls);
      $('modeCaption').textContent = 'Revenim la poziția inițială.';
      await sleep(950);
      if (S.mode === m) resetRetry(m, 'Mai încearcă sau apasă „Indiciu”.');
    }
  } catch (e) {
    if (S.mode === m) resetRetry(m, e.message);
  }
}

const turnOf = (fen) => fen.split(' ')[1] === 'w' ? 'white' : 'black';

const makeExploreNode = (fen, lastMove, caption = 'Explorează liber: mută orice piesă (Alb sau Negru) pentru a testa variante.', extra = {}) => ({
  fen,
  lastMove,
  caption,
  review: null,
  moveRo: null,
  moveCls: null,
  moveUci: null,
  nextBest: null,
  topReplies: [],
  score: null,
  captured: null,
  finished: false,
  comparing: false,
  ...extra,
});

function flattenPlayToExploreStack(pm) {
  if (!pm?.stack?.length) return null;
  const s0 = pm.stack[0];
  const rootFen = pm.baseFen || s0.fen;
  const rootLm = pm.baseLastMove !== undefined ? pm.baseLastMove : s0.lastMove;
  const out = [];
  if (s0.engineStep) {
    out.push(makeExploreNode(rootFen, rootLm));
    out.push(makeExploreNode(s0.fen, s0.lastMove, s0.caption || `Stockfish: ${s0.engineStep.short_ro}`, {
      moveRo: s0.engineStep.short_ro,
      moveUci: s0.engineStep.uci || null,
      review: s0.engineReview || null,
      moveCls: s0.engineReview?.cls || null,
      score: s0.score || null,
      captured: s0.captured || null,
      finished: Boolean(s0.finished),
    }));
  } else {
    out.push(makeExploreNode(s0.fen, s0.lastMove, undefined, {
      score: s0.score || null,
      captured: s0.captured || null,
      finished: Boolean(s0.finished),
    }));
  }
  for (let i = 1; i < pm.stack.length; i++) {
    const st = pm.stack[i];
    const rev = st.review;
    const eng = st.engineStep;
    const userRo = rev?.ro || st.moveRo;
    if (userRo && eng) {
      const userFen = rev?.fen_after_user || st.userFen || st.fen;
      const userLm = rev?.uci ? uciPair(rev.uci) : (st.userLastMove !== undefined ? st.userLastMove : st.lastMove);
      out.push(makeExploreNode(userFen, userLm, st.userCaption || (rev ? `Tu: ${rev.ro} · ${rev.label}` : `Tu: ${userRo}`), {
        review: rev || null,
        moveRo: userRo,
        moveCls: rev?.cls || st.moveCls || null,
        moveUci: rev?.uci || st.moveUci || null,
        score: rev ? { eval_white: rev.eval_after.replace(/^[+-]/, ''), cp_white: rev.cp_after_white } : null,
      }));
      out.push(makeExploreNode(st.fen, eng.uci ? uciPair(eng.uci) : st.lastMove, st.caption, {
        review: st.engineReview || null,
        moveRo: eng.short_ro,
        moveCls: st.engineReview?.cls || null,
        moveUci: eng.uci || st.engineReview?.uci || null,
        score: st.score || null,
        captured: st.captured || null,
        finished: Boolean(st.finished),
      }));
    } else if (userRo) {
      out.push(makeExploreNode(st.fen, st.lastMove, st.caption, {
        review: rev || null,
        moveRo: userRo,
        moveCls: rev?.cls || st.moveCls || null,
        moveUci: rev?.uci || st.moveUci || null,
        score: st.score || null,
        captured: st.captured || null,
        finished: Boolean(st.finished),
      }));
    } else if (eng) {
      out.push(makeExploreNode(st.fen, st.lastMove, st.caption, {
        review: st.engineReview || null,
        moveRo: eng.short_ro,
        moveCls: st.engineReview?.cls || null,
        moveUci: eng.uci || st.engineReview?.uci || null,
        score: st.score || null,
        captured: st.captured || null,
        finished: Boolean(st.finished),
      }));
    }
  }
  return out;
}

function exploreToPlayCarry(em) {
  if (!em?.stack?.length) return null;
  const myColor = em.myColor || playerColor();
  const e0 = em.stack[0];
  const stack = [{
    fen: e0.fen,
    lastMove: e0.lastMove,
    caption: 'Rândul tău! Mută o piesă pe tablă.',
    score: e0.score || null,
    captured: e0.captured || null,
    finished: Boolean(e0.finished),
    review: null,
    engineStep: null,
    comparing: false,
  }];
  for (let i = 1; i < em.stack.length; i++) {
    const cur = em.stack[i];
    const prev = em.stack[i - 1];
    const ro = cur.review?.ro || cur.moveRo || '…';
    const uci = cur.moveUci || cur.review?.uci || null;
    if (turnOf(prev.fen) === myColor) {
      const entry = {
        fen: cur.fen,
        lastMove: cur.lastMove,
        caption: cur.caption,
        score: cur.score || null,
        captured: cur.captured || null,
        finished: Boolean(cur.finished),
        review: cur.review || null,
        moveRo: ro,
        moveCls: cur.review?.cls || cur.moveCls || null,
        moveUci: uci,
        userFen: cur.fen,
        userLastMove: cur.lastMove,
        userCaption: cur.caption,
        engineStep: null,
        engineReview: null,
        comparing: false,
      };
      const nxt = em.stack[i + 1];
      if (nxt && turnOf(cur.fen) !== myColor) {
        const engRo = nxt.review?.ro || nxt.moveRo || '…';
        entry.fen = nxt.fen;
        entry.lastMove = nxt.lastMove;
        entry.score = nxt.score || entry.score;
        entry.captured = nxt.captured || entry.captured;
        entry.finished = Boolean(nxt.finished);
        entry.engineStep = { short_ro: engRo, uci: nxt.moveUci || nxt.review?.uci || null, fen: nxt.fen };
        entry.engineReview = nxt.review || null;
        entry.caption = `Tu: ${ro} · Stockfish: ${engRo}`;
        i++;
      }
      stack.push(entry);
    } else {
      stack.push({
        fen: cur.fen,
        lastMove: cur.lastMove,
        caption: cur.caption,
        score: cur.score || null,
        captured: cur.captured || null,
        finished: Boolean(cur.finished),
        review: null,
        engineStep: { short_ro: ro, uci, fen: cur.fen },
        engineReview: cur.review || null,
        comparing: false,
      });
    }
  }
  return { myColor, baseFen: e0.fen, baseLastMove: e0.lastMove, stack };
}

function lineToExploreCarry(lm) {
  if (!lm || lm.type !== 'line' || lm.idx <= 1) return null;
  const rootLm = S.game && S.ply > 0 && lm.startFen === fenAt(S.ply - 1)
    ? lastMoveAt(S.ply - 1)
    : (S.game && lm.startFen === currentFen() ? lastMoveAt(S.ply) : undefined);
  const out = [makeExploreNode(lm.startFen, rootLm, undefined, { score: lm.scores?.[0] || null })];
  for (let i = 0; i < lm.idx; i++) {
    const s = lm.steps[i];
    out.push(makeExploreNode(s.fen, uciPair(s.uci), s.ro || s.short_ro, {
      moveRo: s.short_ro,
      moveCls: lm.isBest && i === 0 ? 'best' : null,
      moveUci: s.uci,
      score: lm.scores?.[i + 1] || null,
    }));
  }
  return out;
}

function applyPlayPoppedState(m) {
  while (m.stack.length > 1 && turnOf(m.stack.at(-1).fen) !== m.myColor) m.stack.pop();
  if (turnOf(m.stack.at(-1).fen) !== m.myColor) {
    startExploreFromHere(m.stack[0].fen, m.stack[0].lastMove, null, flattenPlayToExploreStack(m));
    return;
  }
  renderPractice(m);
}

async function startPlayFromHere(startFen = null, lastMv = undefined, carry = null) {
  const p = plyObj(S.ply);
  const hasCarry = Boolean(carry?.stack?.length);
  const myColor = carry?.myColor || playerColor();
  const useBest = !hasCarry && !startFen && !S.mode && p?.color === myColor && ERROR_CLASSES.has(p.cls) && p.best_uci;
  const initialStack = hasCarry ? carry.stack.map((item) => ({ ...item, comparing: false })) : null;
  const carryTip = initialStack?.at(-1);
  let fen = carryTip?.fen || startFen || currentFen();
  let lm = carryTip ? carryTip.lastMove : (startFen ? lastMv : (S.mode?.type === 'line' ? uciPair(S.mode.steps[S.mode.idx - 1]?.uci) : uciPair(p?.uci)));
  exitMode(false);
  ensureReviewVisible();
  const m = {
    type: 'play',
    myColor,
    baseFen: carry?.baseFen || fen,
    baseLastMove: carry?.baseLastMove !== undefined ? carry.baseLastMove : lm,
    stack: initialStack || [{ fen, lastMove: lm }],
    busy: true,
  };
  S.mode = m;
  lockBoard();
  setBoardBadge(null, null);
  $('modeRibbon').hidden = false;
  $('playControls').hidden = false;
  syncBoardBounds();
  $('modeTag').className = 'mode-tag play';
  $('modeTag').textContent = 'Joacă de aici';
  $('playUndoBtn').disabled = $('playHintBtn').disabled = true;
  $('playRetryBtn').hidden = true;
  $('modeCaption').textContent = 'Pregătesc poziția…';
  practiceBubble('Joacă de aici', `Joci cu ${myColor === 'white' ? 'albul' : 'negrul'} împotriva lui Stockfish.`);
  if (useBest) {
    try {
      const best = await api('/api/move', { fen: p.fen_before, uci: p.best_uci });
      if (S.mode !== m) return;
      fen = best.fen;
      lm = uciPair(best.uci);
    } catch (e) {
      if (S.mode !== m) return;
      exitMode(true);
      $('bubbleInstant').textContent = e.message;
      return;
    }
  }
  if (!hasCarry) {
    m.baseFen = fen;
    m.baseLastMove = lm;
    m.stack[0] = { fen, lastMove: lm, caption: 'Rândul tău! Mută o piesă pe tablă.', review: null, engineStep: null, comparing: false };
  }
  m.busy = false;
  const tip = m.stack.at(-1);
  if (turnOf(tip.fen) !== myColor && !tip.finished) {
    showPosition(tip.fen, tip.lastMove, [], 'none', tip.captured);
    await triggerPlayMove(null);
  } else {
    renderPractice(m);
    if (tip.score && tip.score.lines) return;
    try {
      const ev = await api('/api/eval_pos', { fen: tip.fen, depth: 10, multipv: 1 });
      if (S.mode !== m || m.busy || m.stack.at(-1) !== tip) return;
      tip.score = tip.score || ev;
      showScore(ev);
      if (!ev.lines.length) {
        tip.finished = true;
        tip.caption = 'Partida s-a încheiat.';
        renderPractice(m);
      }
    } catch { /* Legal moves remain available without a score. */ }
  }
}

function renderBranchList(m) {
  const box = $('branchBox');
  const grid = $('branchMoves');
  const accEl = $('branchAcc');
  if (!m) {
    box.hidden = true;
    grid.innerHTML = '';
    return;
  }
  const baseFen = m.type === 'line' ? m.startFen : (m.baseFen || m.stack?.[0]?.fen);
  if (!baseFen) {
    box.hidden = true;
    return;
  }
  const parts = baseFen.split(' ');
  let fullmove = parseInt(parts[5], 10) || 1;
  let turn = parts[1] === 'b' ? 'black' : 'white';
  const plies = [];
  const pushPly = (ro, cls, sidx, active) => {
    plies.push({ moveNo: fullmove, side: turn, ro, cls, sidx, active });
    if (turn === 'black') fullmove++;
    turn = turn === 'white' ? 'black' : 'white';
  };

  if (m.type === 'line') {
    for (let i = 1; i <= m.steps.length; i++) {
      const s = m.steps[i - 1];
      pushPly(s.short_ro, m.isBest && i === 1 ? 'best' : null, i, i === m.idx);
    }
  } else if (m.type === 'play') {
    if (m.stack[0]?.engineStep) pushPly(m.stack[0].engineStep.short_ro, m.stack[0].engineReview?.cls || null, 0, m.stack.length === 1);
    for (let i = 1; i < m.stack.length; i++) {
      const st = m.stack[i];
      const userRo = st.review?.ro || st.moveRo;
      const userCls = st.review?.cls || st.moveCls || null;
      if (userRo) pushPly(userRo, userCls, i, i === m.stack.length - 1 && !st.engineStep);
      if (st.engineStep) pushPly(st.engineStep.short_ro, st.engineReview?.cls || null, i, i === m.stack.length - 1);
    }
  } else if (m.type === 'explore') {
    for (let i = 1; i < m.stack.length; i++) {
      const st = m.stack[i];
      const ro = st.review?.ro || st.moveRo;
      const cls = st.review?.cls || st.moveCls || null;
      if (ro) pushPly(ro, cls, i, i === m.stack.length - 1);
    }
  }

  if (!plies.length) {
    box.hidden = true;
    grid.innerHTML = '';
    accEl.hidden = true;
    return;
  }

  const graded = (m.stack || []).slice(1).map((x) => x.review).filter((r) => r && (m.type === 'play' || r.is_player_move));
  if (graded.length) {
    const avg = Math.round(graded.reduce((a, r) => a + (r.accuracy ?? 100), 0) / graded.length);
    accEl.textContent = `Acuratețe live: ${avg}%`;
    accEl.hidden = false;
  } else {
    accEl.hidden = true;
  }
  $('branchResetBtn').textContent = S.game ? 'Înapoi la partidă' : 'Resetează';

  const cellHtml = (item) => {
    if (!item) return '<span></span>';
    const badge = item.cls ? badgeIconHtml(item.cls, 'sm') : '';
    return `<span class="mv-cell${item.active ? ' cur' : ''}" data-sidx="${item.sidx}">${badge}<span>${esc(item.ro)}</span></span>`;
  };
  let html = '';
  let idx = 0;
  if (plies[0].side === 'black') {
    html += `<div class="move-row"><span class="move-no">${plies[0].moveNo}.</span><span class="mv-cell muted">…</span>${cellHtml(plies[0])}</div>`;
    idx = 1;
  }
  while (idx < plies.length) {
    const w = plies[idx];
    const b = plies[idx + 1];
    html += `<div class="move-row"><span class="move-no">${w.moveNo}.</span>${cellHtml(w)}${cellHtml(b)}</div>`;
    idx += 2;
  }
  grid.innerHTML = html;
  box.hidden = false;
  const cur = grid.querySelector('.cur');
  if (cur) grid.scrollTop = Math.max(0, cur.offsetTop - grid.clientHeight / 2);
}

function renderLiveCandidates(m) {
  const box = $('liveCandidates');
  const top = m?.type === 'explore' ? m.stack.at(-1) : null;
  const cands = (!top?.comparing && !top?.finished) ? (top?.topReplies || []) : [];
  if (!cands.length) {
    box.hidden = true;
    box.innerHTML = '';
    return;
  }
  box.innerHTML = cands.map((c, idx) =>
    `<button type="button" class="cand-chip" data-uci="${esc(c.uci)}" title="Simulează ${esc(c.ro)} (${esc(c.eval_white)})">` +
    `<span class="eval-pill ${String(c.eval_white).startsWith('-') ? '' : 'white-adv'}">${esc(c.eval_white)}</span>` +
    `<span>${idx === 0 ? '★ ' : ''}${esc(c.ro)}</span></button>`
  ).join('');
  box.hidden = false;
}

function renderSessionCoach(m, top, comparing, message, emptyTitle, isExplore) {
  const rev = top.review;
  const nextBest = isExplore ? top.nextBest : null;

  explainToken++;
  clearAiStatus();
  $('btnShowMoves').hidden = true;
  $('btnBest').hidden = true;
  $('btnRetry').hidden = true;
  $('btnPlayHere').hidden = true;
  $('bubbleInstant').hidden = false;
  $('bubbleAiBox').hidden = true;
  $('btnAskAi').disabled = false;
  $('btnAskAi').textContent = 'Explică AI';
  $('btnAskAi').title = '';

  if (rev) {
    bubbleBadge(rev.cls);
    const moverPrefix = isExplore ? (rev.is_player_move ? 'Tu' : (rev.mover === 'white' ? 'Albul' : 'Negrul')) + ': ' : '';
    $('bubbleTitle').textContent = `${moverPrefix}${rev.ro} · ${rev.label}`;
    const evObj = top.score || { eval_white: rev.eval_after.replace(/^[+-]/, ''), cp_white: rev.cp_after_white };
    $('bubbleEval').hidden = false;
    $('bubbleEval').textContent = evObj.eval_white || rev.eval_after;
    $('bubbleEval').className = `eval-pill ${(evObj.cp_white ?? rev.cp_after_white ?? 0) >= 0 ? 'white-adv' : ''}`;
    const engTxt = !isExplore && top.engineStep ? ` Stockfish a răspuns: ${top.engineStep.short_ro}.` : '';
    $('bubbleInstant').textContent = (message ? `${message} ` : '') + rev.comment + engTxt;

    const betterLines = [];
    if (isExplore && nextBest) {
      const sideLabel = nextBest.for_player ? 'pentru tine' : (nextBest.for_side === 'white' ? 'Alb' : 'Negru');
      betterLines.push(`<div>Cel mai bun răspuns acum (${sideLabel}): <b>${esc(nextBest.ro)}</b> <span class="eval-shift">(${esc(nextBest.eval_white)})</span></div>`);
    }
    if (rev.is_error && rev.best_ro && rev.best_uci !== rev.uci) {
      betterLines.push(`<div>Mai bine era: <b>${esc(rev.best_ro)}</b> <span class="eval-shift">(${esc(rev.eval_before)} → ${esc(rev.eval_after)})</span></div>`);
    }
    if (betterLines.length) {
      $('bubbleBetter').hidden = false;
      $('bubbleBetter').innerHTML = betterLines.join('');
    } else {
      $('bubbleBetter').hidden = true;
    }

    $('bubbleActions').hidden = false;
    $('btnExplorePlayBest').hidden = !(isExplore && nextBest && !top.finished && !comparing);
    const canCompare = Boolean(rev.is_error && rev.best_from && rev.best_to && rev.best_uci !== rev.uci);
    $('btnPlayCompare').hidden = !canCompare;
    $('btnPlayCompare').textContent = comparing ? 'Înapoi la poziția curentă' : 'Vezi unde era mai bine';
    $('btnPlayRetryMove').hidden = !(rev.is_error && m.stack.length >= 2);
    $('btnAskAi').hidden = false;

    const cached = S.aiCache.get(liveCacheKey(rev));
    if (cached) showAiExplanation(cached, true);
  } else {
    bubbleBadge(null);
    $('bubbleTitle').textContent = emptyTitle;
    $('bubbleInstant').textContent = message || top.caption;
    if (isExplore && nextBest) {
      const sideLabel = nextBest.for_player ? 'pentru tine' : (nextBest.for_side === 'white' ? 'Alb' : 'Negru');
      $('bubbleBetter').hidden = false;
      $('bubbleBetter').innerHTML = `<div>Cel mai bun răspuns acum (${sideLabel}): <b>${esc(nextBest.ro)}</b> <span class="eval-shift">(${esc(nextBest.eval_white)})</span></div>`;
      $('bubbleActions').hidden = false;
      $('btnExplorePlayBest').hidden = Boolean(top.finished);
      $('btnPlayCompare').hidden = true;
      $('btnPlayRetryMove').hidden = true;
      $('btnAskAi').hidden = true;
    } else {
      $('bubbleBetter').hidden = true;
      $('bubbleActions').hidden = true;
      $('btnExplorePlayBest').hidden = true;
      $('btnPlayCompare').hidden = true;
      $('btnPlayRetryMove').hidden = true;
    }
    $('bubbleEval').hidden = !top.score;
    if (top.score) {
      $('bubbleEval').textContent = top.score.eval_white;
      $('bubbleEval').className = `eval-pill ${(top.score.cp_white ?? 0) >= 0 ? 'white-adv' : ''}`;
    }
  }

  renderLiveCandidates(m);
  renderBranchList(m);
  updateCoachAvatars();
}

function renderPractice(m, message = '') {
  const top = m.stack.at(-1);
  const rev = top.review;
  const comparing = Boolean(top.comparing && rev);
  const mine = (comparing || turnOf(top.fen) === m.myColor) && !top.finished;

  showScore(comparing ? { cp_white: rev.cp_before_white, mate_white: null, eval_white: rev.eval_before.replace(/^[+-]/, '') } : top.score);
  if (comparing) {
    const shapes = [{ orig: rev.from_sq, dest: rev.to_sq, brush: 'red' }];
    if (rev.best_from && rev.best_to && rev.best_uci !== rev.uci) {
      shapes.push({ orig: rev.best_from, dest: rev.best_to, brush: 'green' });
    }
    const prevTop = m.stack[m.stack.length - 2];
    showPosition(rev.fen_before, prevTop?.lastMove, shapes, mine ? m.myColor : 'none', prevTop?.captured || null);
    setBoardBadge(rev.to_sq, rev.cls);
    $('modeCaption').textContent = `Compară: roșu = mutarea ta (${rev.ro}) · verde = ${rev.best_ro}`;
  } else {
    showPosition(top.fen, top.lastMove, [], mine ? m.myColor : 'none', top.captured);
    const engDest = top.engineStep?.uci?.slice(2, 4);
    if (rev && rev.to_sq !== engDest) setBoardBadge(rev.to_sq, rev.cls);
    else setBoardBadge(null, null);
    $('modeCaption').textContent = message || top.caption;
  }

  $('playUndoBtn').disabled = m.stack.length < 2;
  $('playHintBtn').disabled = !mine;
  $('playRetryBtn').hidden = mine || top.finished;
  renderSessionCoach(m, top, comparing, message, 'Joacă de aici', false);
}

async function startExploreFromHere(startFen = null, lastMv = undefined, initialMoveUci = null, carryStack = null) {
  const hasCarry = Boolean(carryStack?.length);
  const initialStack = hasCarry ? carryStack.map((item) => ({ ...item, comparing: false })) : null;
  const carryTip = initialStack?.at(-1);
  const fen = startFen || carryTip?.fen || currentFen();
  const lm = lastMv !== undefined ? lastMv : (carryTip ? carryTip.lastMove : (S.game ? lastMoveAt(S.ply) : undefined));
  const myColor = playerColor();
  exitMode(false);
  ensureReviewVisible();
  const m = {
    type: 'explore',
    myColor,
    stack: initialStack || [makeExploreNode(fen, lm)],
    busy: false,
  };
  S.mode = m;
  setBoardBadge(null, null);
  $('modeRibbon').hidden = false;
  $('exploreControls').hidden = false;
  syncBoardBounds();
  $('modeTag').className = 'mode-tag explore';
  $('modeTag').textContent = 'Explorează';
  if (initialMoveUci) {
    renderExplore(m, 'Analizez mutarea…');
    await triggerExploreMove(initialMoveUci);
    return;
  }
  renderExplore(m);
  const tip = m.stack.at(-1);
  if (tip.finished || (tip.topReplies?.length && tip.nextBest)) return;
  try {
    const ev = await api('/api/eval_pos', { fen: tip.fen, depth: 12, multipv: 2 });
    if (S.mode !== m || m.busy || m.stack.at(-1) !== tip) return;
    tip.score = ev;
    const ln = ev.lines?.[0];
    tip.topReplies = (ev.lines || []).slice(0, 2).map((line) => ({
      uci: line.first_uci,
      san: line.first_san,
      ro: line.first_ro,
      from_sq: line.first_uci.slice(0, 2),
      to_sq: line.first_uci.slice(2, 4),
      eval_white: line.eval,
    }));
    if (ln?.first_uci) {
      tip.nextBest = {
        uci: ln.first_uci,
        san: ln.first_san,
        ro: ln.first_ro,
        from_sq: ln.first_uci.slice(0, 2),
        to_sq: ln.first_uci.slice(2, 4),
        for_side: turnOf(tip.fen),
        for_player: turnOf(tip.fen) === myColor,
        eval_white: ln.eval,
      };
    } else if (!ev.lines?.length) {
      tip.finished = true;
      tip.caption = 'Partida s-a încheiat.';
    }
    renderExplore(m);
  } catch { /* Position stays interactive even if eval fails. */ }
}

function renderExplore(m, message = '') {
  const top = m.stack.at(-1);
  const rev = top.review;
  const comparing = Boolean(top.comparing && rev);
  const canMove = !top.finished;

  showScore(comparing ? { cp_white: rev.cp_before_white, mate_white: null, eval_white: rev.eval_before.replace(/^[+-]/, '') } : top.score);
  if (comparing) {
    const shapes = [{ orig: rev.from_sq, dest: rev.to_sq, brush: 'red' }];
    if (rev.best_from && rev.best_to && rev.best_uci !== rev.uci) {
      shapes.push({ orig: rev.best_from, dest: rev.best_to, brush: 'green' });
    }
    const prevTop = m.stack[m.stack.length - 2];
    showPosition(rev.fen_before, prevTop?.lastMove, shapes, 'turn', prevTop?.captured || null);
    setBoardBadge(rev.to_sq, rev.cls);
    $('modeCaption').textContent = `Compară: roșu = ${rev.ro} · verde = ${rev.best_ro}`;
  } else {
    const shapes = top.nextBest ? [{ orig: top.nextBest.from_sq, dest: top.nextBest.to_sq, brush: 'green' }] : [];
    showPosition(top.fen, top.lastMove, shapes, canMove ? 'turn' : 'none', top.captured);
    if (rev) setBoardBadge(rev.to_sq, rev.cls);
    else setBoardBadge(null, null);
    $('modeCaption').textContent = message || top.caption;
  }

  $('exploreUndoBtn').disabled = m.stack.length < 2;
  $('explorePlayBestBtn').disabled = !top.nextBest || top.finished || comparing;
  renderSessionCoach(m, top, comparing, message, 'Explorează liber', true);
}

async function triggerExploreMove(uci) {
  const m = S.mode;
  if (m?.type !== 'explore' || m.busy) return;
  const top = m.stack.at(-1);
  if (top.finished) return;
  m.busy = true;
  lockBoard();
  $('exploreUndoBtn').disabled = $('explorePlayBestBtn').disabled = true;
  $('modeCaption').textContent = 'Stockfish evaluează mutarea și cel mai bun răspuns…';
  try {
    const r = await api('/api/explore_move', {
      fen: top.fen, uci, player: m.myColor, depth: Math.min(+settings.depth, 14),
    });
    if (S.mode !== m) return;
    const finished = r.status !== 'ongoing';
    const sideStr = r.review.is_player_move ? 'Tu' : (r.review.mover === 'white' ? 'Albul' : 'Negrul');
    const parts = [`${sideStr}: ${r.move_step.short_ro}`];
    if (r.next_best) parts.push(`Cel mai bun răspuns: ${r.next_best.ro}`);
    const ending = { checkmate: 'Șah-mat!', stalemate: 'Pat. Remiză!', draw: 'Remiză!' }[r.status];
    if (ending) parts.push(ending);
    const next = {
      fen: r.fen,
      lastMove: uciPair(r.move_step.uci) || top.lastMove,
      caption: parts.join(' · '),
      score: r,
      captured: r.captured,
      finished,
      review: r.review,
      nextBest: r.next_best || null,
      topReplies: r.top_replies || [],
      comparing: false,
    };
    m.stack.push(next);
    cacheDests(r.fen, { dests: new Map(Object.entries(r.dests)), turn: r.turn, check: r.check, captured: r.captured });
    const cls = r.review.cls;
    if (cls === 'blunder' || cls === 'mistake') playSound('blunder');
    else if (cls === 'brilliant' || cls === 'great' || cls === 'best') playSound('good');
    else playSound(r.check ? 'check' : (r.move_step.san.includes('x') ? 'capture' : 'move'));
    renderExplore(m);
  } catch (e) {
    if (S.mode === m) renderExplore(m, e.message);
  } finally {
    m.busy = false;
  }
}

async function triggerPlayMove(userUci) {
  const m = S.mode;
  if (m?.type !== 'play' || m.busy) return;
  const top = m.stack.at(-1);
  if (top.finished || Boolean(userUci) !== (turnOf(top.fen) === m.myColor)) return;
  m.busy = true;
  lockBoard();
  $('playUndoBtn').disabled = $('playHintBtn').disabled = true;
  $('playRetryBtn').hidden = true;
  $('modeCaption').textContent = 'Stockfish analizează și răspunde…';
  const replyKey = userUci ? `${top.fen}|${userUci}|${settings.playSkill}` : null;
  const cachedReply = replyKey ? S.playReplyCache.get(replyKey) : null;
  try {
    const r = await api('/api/play_move', {
      fen: top.fen, uci: userUci, reply_uci: cachedReply || null,
      skill: +settings.playSkill, depth: Math.min(+settings.depth, 14),
    });
    if (S.mode !== m) return;
    if (replyKey && r.engine_step?.uci) S.playReplyCache.set(replyKey, r.engine_step.uci);
    const finished = r.status !== 'ongoing';
    if (!finished && r.turn !== m.myColor) throw new Error('Stockfish nu a răspuns. Reîncearcă.');
    const parts = [];
    if (r.user_step) parts.push(`Tu: ${r.user_step.short_ro}`);
    if (r.engine_step) parts.push(`Stockfish: ${r.engine_step.short_ro}`);
    const ending = { checkmate: 'Șah-mat!', stalemate: 'Pat. Remiză!', draw: 'Remiză!' }[r.status];
    if (ending) parts.push(ending);
    else if (!r.user_step && r.engine_step) parts.push('Rândul tău!');
    const lastMove = uciPair((r.engine_step || r.user_step)?.uci) || top.lastMove;
    const next = {
      fen: r.fen,
      lastMove,
      caption: parts.join(' · '),
      score: r,
      captured: r.captured,
      finished,
      review: r.user_review || null,
      engineStep: r.engine_step || null,
      comparing: false,
    };
    // Keep undo points on the user's turn, including when Stockfish opened practice or replied to a carried explore line.
    if (userUci) m.stack.push(next);
    else if (m.stack.length > 1) {
      const prevCaption = top.review ? `Tu: ${top.review.ro}` : (top.moveRo ? `Tu: ${top.moveRo}` : '');
      const engCaption = r.engine_step ? `Stockfish: ${r.engine_step.short_ro}` : ending || '';
      Object.assign(top, next, {
        review: top.review || next.review,
        moveRo: top.moveRo || null,
        moveCls: top.moveCls || null,
        moveUci: top.moveUci || null,
        caption: [prevCaption, engCaption].filter(Boolean).join(' · ') || next.caption,
      });
    } else m.stack[0] = next;
    cacheDests(r.fen, { dests: new Map(Object.entries(r.dests)), turn: r.turn, check: r.check, captured: r.captured });
    const cls = r.user_review?.cls;
    if (cls === 'blunder' || cls === 'mistake') playSound('blunder');
    else if (cls === 'brilliant' || cls === 'great' || cls === 'best') playSound('good');
    else playSound(r.check ? 'check' : (r.engine_step?.san?.includes('x') ? 'capture' : 'move'));
    renderPractice(m);
  } catch (e) {
    if (S.mode === m) renderPractice(m, e.message);
  } finally {
    m.busy = false;
  }
}

async function onUserMove(orig, dest) {
  if (S.mode?.type === 'retry') {
    await handleRetryDrop(orig, dest);
    return;
  }
  const piece = cg.state.pieces.get(dest);
  const promo = piece && piece.role === 'pawn' && (dest[1] === '8' || dest[1] === '1') ? 'q' : '';
  const moveUci = orig + dest + promo;
  if (S.mode?.type === 'explore') {
    const m = S.mode;
    if (m.busy) return;
    if (m.stack.length > 1 && m.stack.at(-1)?.comparing) m.stack.pop();
    playSound('move');
    await triggerExploreMove(moveUci);
    return;
  }
  if (S.mode?.type === 'play') {
    const m = S.mode;
    if (m.busy) return;
    if (m.stack.length > 1 && m.stack.at(-1)?.comparing) m.stack.pop();
    playSound('move');
    await triggerPlayMove(moveUci);
    return;
  }
  if (S.mode?.type === 'line') {
    const m = S.mode;
    const lm = m.idx > 0 ? uciPair(m.steps[m.idx - 1].uci) : undefined;
    const carry = lineToExploreCarry(m);
    playSound('move');
    await startExploreFromHere(currentFen(), lm, moveUci, carry);
    return;
  }
  // Dragging any piece in Review opens free What-If sandbox with instant feedback for both sides.
  playSound('move');
  await startExploreFromHere(currentFen(), S.game ? lastMoveAt(S.ply) : undefined, moveUci);
}

// ---------- Navigation through game plies ----------
function goPly(p, opts = {}) {
  if (!S.game) return;
  exitMode(false);
  S.ply = clamp(p, 0, S.game.plies.length);
  if (S.view === 'summary' && !opts.keepView) showSubView('review');

  const cur = plyObj(S.ply);
  const fen = fenAt(S.ply);
  const lm = lastMoveAt(S.ply);
  const shapes = arrowsForPly(cur);

  showPosition(fen, lm, shapes, 'turn', cur?.captured || S.game.start_captured);
  if (cur) {
    setBoardBadge(cur.to_sq, cur.cls);
    showScore(cur);
    if (!opts.silent) {
      if (cur.cls === 'blunder') playSound('blunder');
      else if (cur.cls === 'brilliant' || cur.cls === 'great') playSound('good');
      else if (cur.san.includes('+')) playSound('check');
      else if (cur.san.includes('x')) playSound('capture');
      else playSound('move');
    }
  } else {
    setBoardBadge(null, null);
    showScore(S.game.start_eval);
  }

  renderMoveList();
  renderCharts();
  renderKeyMoments();
  renderCoachBubble();
  updateCoachAvatars();
  updateFooterNext();
}

function renderCoachBubble() {
  const cur = plyObj(S.ply);
  explainToken++;
  clearAiStatus();
  $('bubbleInstant').hidden = false;
  $('bubbleBetter').hidden = true;
  $('liveCandidates').hidden = true;
  $('branchBox').hidden = true;
  $('bubbleEval').hidden = false;
  $('bubbleAiBox').hidden = true;
  $('btnPlayCompare').hidden = true;
  $('btnPlayRetryMove').hidden = true;
  $('btnAskAi').title = '';
  $('btnAskAi').disabled = false;
  if (!cur) {
    bubbleBadge('book');
    $('bubbleTitle').textContent = 'Poziția de start';
    $('bubbleEval').textContent = S.game.start_eval?.eval_white || '0.0';
    $('bubbleEval').className = 'eval-pill white-adv';
    const op = S.game?.summary?.opening;
    $('bubbleInstant').textContent = op
      ? `Deschidere: ${op.name}${op.eco ? ` (${op.eco})` : ''}. Apasă „Următorul” sau alege un moment cheie ca să parcurgem partida.`
      : 'Apasă „Următorul” pentru a începe analiza mutare cu mutare.';
    $('bubbleAiBox').hidden = true;
    $('bubbleActions').hidden = true;
    return;
  }

  const m = CLASS_META[cur.cls] || CLASS_META.good;
  bubbleBadge(cur.cls);
  $('bubbleTitle').textContent = `${cur.ro} · ${m.ro}`;
  $('bubbleEval').textContent = cur.eval_white_signed;
  $('bubbleEval').className = `eval-pill ${cur.cp_white >= 0 ? 'white-adv' : ''}`;
  $('bubbleInstant').textContent = cur.coach_short;
  $('bubbleActions').hidden = false;

  const isErr = ERROR_CLASSES.has(cur.cls);
  $('btnShowMoves').hidden = false;
  $('btnPlayHere').hidden = false;
  $('btnExplorePlayBest').hidden = true;
  $('btnBest').hidden = !cur.best_uci || cur.best_uci === cur.uci;
  const mayRetry = isErr && cur.color === playerColor();
  $('btnRetry').hidden = !mayRetry;
  $('btnShowMoves').textContent = isErr ? 'Arată răspunsul' : 'Arată continuarea';
  $('btnPlayHere').textContent = mayRetry && cur.best_uci ? 'Joacă din mutarea bună' : 'Joacă de aici';

  // Restore cached AI explanation or auto-load for key moments
  const cacheKey = `${S.game.game_id}:${cur.k}:${settings.pool}:${settings.model}:${settings.effort}`;
  const cached = S.aiCache.get(cacheKey);
  $('btnAskAi').hidden = false;
  $('btnAskAi').textContent = 'Explică AI';
  if (cached) showAiExplanation(cached);
  else if (cur.is_key && S.models.length && S.view === 'review') loadAiExplanation(cur.k);
}

function showAiExplanation(reply, keepInstant = false) {
  clearAiStatus();
  $('bubbleInstant').hidden = !keepInstant;
  $('bubbleAiText').innerHTML = md(reply.text);
  $('bubbleAiMeta').textContent = `${reply.model} · ${reply.seconds}s`;
  $('bubbleAiBox').hidden = false;
  $('bubbleAiText').scrollTop = 0;
  $('btnAskAi').hidden = true;
  $('btnAskAi').disabled = false;
}

async function loadAiExplanation(plyIdx, refresh = false) {
  if (!S.game) return;
  const gid = S.game.game_id;
  const p = S.game.plies[plyIdx];
  if (!p) return;
  const token = ++explainToken;

  $('bubbleInstant').hidden = false;
  $('bubbleAiBox').hidden = true;
  $('btnAskAi').hidden = false;
  $('btnAskAi').disabled = true;
  $('btnAskAi').textContent = 'Se explică…';
  setAiStatus('Antrenorul AI analizează mutarea…', false, true);
  updateCoachAvatars('thinking');

  if (!S.models.length) {
    await loadModels(true);
    if (token !== explainToken || !S.game || S.game.game_id !== gid || S.ply - 1 !== plyIdx) return;
    if (!S.models.length) {
      setAiStatus('Proxy-ul Antigravity nu răspunde. Pornește-l și apasă „Reîncearcă AI”.', true);
      $('btnAskAi').disabled = false;
      $('btnAskAi').textContent = 'Reîncearcă AI';
      updateCoachAvatars();
      return;
    }
  }

  const cacheKey = `${gid}:${plyIdx}:${settings.pool}:${settings.model}:${settings.effort}`;
  const body = { game_id: gid, refresh, ...llm() };
  if (p.moment_idx !== null && p.moment_idx !== undefined) body.moment = p.moment_idx;
  else body.ply = plyIdx;

  try {
    let r;
    try {
      r = await api('/api/explain', body);
    } catch (err) {
      if (!String(err.message).includes('Momentul nu există')) throw err;
      r = await api('/api/explain_live', {
        fen_before: p.fen_before,
        uci: p.uci,
        player: playerColor(),
        cls: p.cls,
        depth: Math.min(+settings.depth, 14),
        refresh,
        ...llm(),
      });
    }
    if (token !== explainToken || !S.game || S.game.game_id !== gid || S.ply - 1 !== plyIdx) return;
    S.aiCache.set(cacheKey, r);
    if (r.played_steps?.length) p.played_steps = r.played_steps;
    if (r.best_steps?.length) {
      p.best_steps = r.best_steps;
      const best = r.best_steps[0];
      p.best_uci = best.uci;
      p.best_ro = best.short_ro;
      p.best_san = best.san;
      $('btnBest').hidden = p.best_uci === p.uci;
      if (!S.mode) cg.setAutoShapes(arrowsForPly(p));
    }
    showAiExplanation(r);
    updateCoachAvatars();
  } catch (e) {
    if (token !== explainToken || S.game?.game_id !== gid || S.ply - 1 !== plyIdx) return;
    setAiStatus(e.message || 'Eroare la explicația AI.', true);
    $('btnAskAi').disabled = false;
    $('btnAskAi').textContent = 'Reîncearcă AI';
    $('btnAskAi').title = e.message || '';
    updateCoachAvatars();
  }
}

async function loadLiveAiExplanation(rev, refresh = false) {
  const m = S.mode;
  if (!rev || (m?.type !== 'play' && m?.type !== 'explore')) return;
  const token = ++explainToken;

  $('bubbleAiBox').hidden = true;
  $('btnAskAi').hidden = false;
  $('btnAskAi').disabled = true;
  $('btnAskAi').textContent = 'Se explică…';
  setAiStatus('Antrenorul AI analizează mutarea ta…', false, true);
  updateCoachAvatars('thinking');

  if (!S.models.length) {
    await loadModels(true);
    if (token !== explainToken || S.mode !== m || m.stack.at(-1)?.review !== rev) return;
    if (!S.models.length) {
      setAiStatus('Proxy-ul Antigravity nu răspunde. Pornește-l și apasă „Reîncearcă AI”.', true);
      $('btnAskAi').disabled = false;
      $('btnAskAi').textContent = 'Reîncearcă AI';
      updateCoachAvatars();
      return;
    }
  }

  const key = liveCacheKey(rev);
  try {
    const r = await api('/api/explain_live', {
      fen_before: rev.fen_before,
      uci: rev.uci,
      player: playerColor(),
      cls: rev.cls,
      depth: Math.min(+settings.depth, 14),
      refresh,
      ...llm(),
    });
    if (token !== explainToken || S.mode !== m || m.stack.at(-1)?.review !== rev) return;
    S.aiCache.set(key, r);
    showAiExplanation(r, true);
    updateCoachAvatars();
  } catch (e) {
    if (token !== explainToken || S.mode !== m || m.stack.at(-1)?.review !== rev) return;
    setAiStatus(e.message || 'Eroare la explicația AI.', true);
    $('btnAskAi').disabled = false;
    $('btnAskAi').textContent = 'Reîncearcă AI';
    $('btnAskAi').title = e.message || '';
    updateCoachAvatars();
  }
}

// ---------- Summary View Rendering (Exact Chess.com Breakdown) ----------
function renderSummary() {
  if (!S.game) return;
  const g = S.game;
  const s = g.summary;
  const h = g.headers;
  const me = g.player;
  const myAcc = s.accuracy[me];
  const myCounts = s.counts[me];
  const blunders = myCounts.blunder || 0;
  const mistakes = myCounts.mistake || 0;
  const misses = myCounts.miss || 0;
  const errors = [
    blunders && (blunders === 1 ? 'o gafă' : `${blunders} gafe`),
    mistakes && (mistakes === 1 ? 'o greșeală' : `${mistakes} greșeli`),
    misses && (misses === 1 ? 'o ocazie ratată' : `${misses} ocazii ratate`),
  ].filter(Boolean);
  const msg = `Acuratețea ta a fost de ${myAcc}%. ` + (errors.length
    ? `Ai avut ${new Intl.ListFormat('ro').format(errors)}. Hai să vedem ce puteai juca.`
    : 'Ai evitat gafele și greșelile. Hai să vedem momentele importante.');

  $('summaryHeadline').textContent = `${h.White || 'Alb'} vs ${h.Black || 'Negru'} (${h.Result || '*'})`;
  $('summaryBody').textContent = msg;

  $('sumWhiteName').textContent = h.White || 'Alb';
  $('sumBlackName').textContent = h.Black || 'Negru';
  $('sumWhiteFlag').innerHTML = flagSvg(g.countries?.white);
  $('sumBlackFlag').innerHTML = flagSvg(g.countries?.black);
  $('sumWhiteAcc').textContent = s.accuracy.white.toFixed(1);
  $('sumBlackAcc').textContent = s.accuracy.black.toFixed(1);
  $('sumWhiteRating').textContent = s.game_rating.white;
  $('sumBlackRating').textContent = s.game_rating.black;

  // 10-row Chess.com classification table
  $('classTable').innerHTML = CLASS_ORDER.map((cls) => {
    const wc = s.counts.white[cls] || 0;
    const bc = s.counts.black[cls] || 0;
    const m = CLASS_META[cls];
    return `<div class="class-row">
      <span class="class-label">${esc(m.label)}</span>
      <span class="class-cnt${wc === 0 ? ' zero' : ''}" data-side="white" data-cls="${cls}">${wc}</span>
      <span class="class-icon-cell">${badgeIconHtml(cls)}</span>
      <span class="class-cnt${bc === 0 ? ' zero' : ''}" data-side="black" data-cls="${cls}">${bc}</span>
    </div>`;
  }).join('');

  // Phase badges
  const setPhase = (id, rating) => {
    const el = $(id);
    if (!rating || rating === 'none') {
      el.innerHTML = '<span class="muted">-</span>';
    } else {
      el.innerHTML = badgeIconHtml(rating, 'sm');
    }
  };
  setPhase('phWOpen', s.phases.white.opening);
  setPhase('phBOpen', s.phases.black.opening);
  setPhase('phWMid', s.phases.white.middlegame);
  setPhase('phBMid', s.phases.black.middlegame);
  setPhase('phWEnd', s.phases.white.endgame);
  setPhase('phBEnd', s.phases.black.endgame);
}

// ---------- Eval Charts (Chess.com White-over-Dark Area) ----------
function drawEvalChart(svgEl, H) {
  if (!S.game) { svgEl.innerHTML = ''; return; }
  const c = S.game.white_curve || S.game.eval_curve;
  const n = Math.max(1, c.length - 1);
  const W = 400;
  const y = (cp) => H / 2 - (2 / (1 + Math.exp(-0.00368208 * cp)) - 1) * (H / 2 - 2);
  const pts = c.map((v, i) => `${((i / n) * W).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const cx = ((S.ply / n) * W).toFixed(1);
  const dots = S.game.moments.map((m) => {
    const x = (((m.k + 1) / n) * W).toFixed(1);
    const cy = y(c[m.k + 1] ?? 0).toFixed(1);
    const col = (CLASS_META[m.kind] || CLASS_META.mistake).color;
    return `<circle cx="${x}" cy="${cy}" r="3.2" fill="${col}" stroke="#21201d" stroke-width="1"/>`;
  }).join('');
  svgEl.innerHTML = `
    <rect x="0" y="0" width="${W}" height="${H}" fill="#3d3a37"/>
    <polygon points="0,${H} 0,${y(c[0]).toFixed(1)} ${pts} ${W},${H}" fill="#e6e5e2"/>
    <line x1="0" x2="${W}" y1="${H / 2}" y2="${H / 2}" stroke="rgba(129,182,76,0.45)" stroke-width="1"/>
    <polyline points="${pts}" fill="none" stroke="#81b64c" stroke-width="1.3"/>
    ${dots}
    <line x1="${cx}" x2="${cx}" y1="0" y2="${H}" stroke="#81b64c" stroke-width="1.8"/>`;
}

function renderCharts() {
  drawEvalChart($('summaryChart'), 76);
  drawEvalChart($('chart'), 44);
}

// ---------- Move List & Key Moments Strip ----------
function renderMoveList() {
  const box = $('moves');
  if (!S.game) { box.innerHTML = ''; return; }
  let h = '';
  const plies = S.game.plies;
  for (let i = 0; i < plies.length; i += 2) {
    const w = plies[i];
    const b = plies[i + 1];
    const renderCell = (p, plyNum) => {
      if (!p) return '<span></span>';
      const badge = badgeIconHtml(p.cls, 'sm');
      return `<span class="mv-cell${S.ply === plyNum ? ' cur' : ''}" data-p="${plyNum}">${badge}<span>${esc(p.ro)}</span></span>`;
    };
    h += `<div class="move-row"><span class="move-no">${w.move_no}.</span>${renderCell(w, i + 1)}${renderCell(b, i + 2)}</div>`;
  }
  box.innerHTML = h;
  scrollToCurrentMove();
}

function scrollToCurrentMove() {
  const box = $('moves');
  const cur = box.querySelector('.cur');
  if (cur) {
    const top = cur.offsetTop;
    if (top < box.scrollTop || top > box.scrollTop + box.clientHeight - cur.offsetHeight) {
      box.scrollTop = top - box.clientHeight / 2;
    }
  }
}

function renderKeyMoments() {
  const bar = $('keyMomentsBar');
  if (!S.game || !S.game.moments.length) {
    bar.hidden = true;
    return;
  }
  bar.hidden = false;
  bar.innerHTML = S.game.moments.map((m) => {
    const active = S.ply === m.k + 1 ? ' active' : '';
    return `<button type="button" class="key-chip${active}" data-p="${m.k + 1}">${badgeIconHtml(m.kind, 'sm')}<span>${esc(m.move_ro || m.label)}</span></button>`;
  }).join('');
  const active = bar.querySelector('.active');
  if (active) bar.scrollLeft += active.getBoundingClientRect().left - bar.getBoundingClientRect().left - (bar.clientWidth - active.offsetWidth) / 2;
}

function updateFooterNext() {
  const btn = $('btnNextPrimary');
  if (!S.game) {
    btn.textContent = 'Următorul ›';
    btn.disabled = true;
    return;
  }
  btn.disabled = false;
  if (S.view === 'summary') {
    btn.textContent = 'Începe Review ›';
  } else if (S.ply >= S.game.plies.length) {
    btn.textContent = 'Vezi Rezumat';
  } else {
    btn.textContent = 'Următorul ›';
  }
}

// ---------- Tabs & Sub-views ----------
function syncGameChrome() {
  const hasGame = Boolean(S.game);
  $('openingBar').hidden = !hasGame;
  $('miniGraphCard').hidden = !hasGame;
  $('moves').hidden = !hasGame;
  if (!hasGame) $('keyMomentsBar').hidden = true;
}

function ensureReviewVisible() {
  syncGameChrome();
  if (S.view !== 'review') showSubView('review');
}

function showSubView(v) {
  S.view = v;
  syncGameChrome();
  $('emptyState').hidden = v !== 'empty';
  $('summaryView').hidden = v !== 'summary';
  $('reviewView').hidden = v !== 'review';
  updateFooterNext();
}

function setTab(tab) {
  S.tab = tab;
  for (const name of ['Review', 'Analysis', 'Chat']) {
    const active = name.toLowerCase() === tab;
    $('tab' + name).classList.toggle('active', active);
    $('tab' + name).setAttribute('aria-selected', String(active));
    $('pane' + name).hidden = !active;
    $('rail' + name).classList.toggle('active', active);
  }
  if (tab === 'analysis') refreshAnalysis(true);
  else {
    clearTimeout(analysisTimer);
    analysisToken++;
  }
}

// ---------- Live MultiPV Analysis Tab ----------
function refreshAnalysis(immediate = false) {
  clearTimeout(analysisTimer);
  const token = ++analysisToken;
  const fen = currentFen();
  const autoplay = S.mode?.type === 'line' && S.mode.playing;
  if (autoplay) $('analysisLines').innerHTML = '<p class="muted">Analiza se actualizează la pauză sau la finalul variantei.</p>';
  analysisTimer = setTimeout(() => fetchAnalysis(fen, token), immediate ? 0 : autoplay ? 1250 : 230);
}

async function fetchAnalysis(fen, token) {
  if (S.tab !== 'analysis' || token !== analysisToken || fen !== currentFen()) return;
  $('analysisLines').innerHTML = '<div class="engine-line"><div class="ai-skeleton"><span></span><span></span></div></div>';
  try {
    const r = await api('/api/eval_pos', { fen, depth: Math.min(+settings.depth, 14), multipv: 3 });
    if (token !== analysisToken || fen !== currentFen()) return;
    showScore(r);
    if (!r.lines || !r.lines.length) {
      $('analysisLines').innerHTML = '<p class="muted">Partida s-a încheiat în această poziție.</p>';
      return;
    }
    $('analysisLines').innerHTML = r.lines.map((ln, idx) => {
      const seq = ln.steps.slice(1, 6).map((s) => s.short_ro).join('  →  ');
      const whiteAdv = (ln.cp_white || 0) >= 0;
      return `<div class="engine-line" data-idx="${idx}">
        <div class="engine-line-top">
          <span class="eval-pill ${whiteAdv ? 'white-adv' : ''}">${esc(ln.eval)}</span>
          <span class="engine-line-ro">${esc(ln.first_ro)}</span>
        </div>
        <div class="engine-line-seq">${esc(seq)}</div>
      </div>`;
    }).join('');
    $('analysisLines').querySelectorAll('.engine-line').forEach((el) => {
      el.onclick = () => {
        if (token !== analysisToken || fen !== currentFen()) return;
        const ln = r.lines[+el.dataset.idx];
        if (ln?.steps?.length) startLinePlayback(ln.steps, fen, `Linia #${+el.dataset.idx + 1}`, +el.dataset.idx === 0);
      };
    });
  } catch (e) {
    if (token === analysisToken) {
      $('analysisLines').innerHTML = `<p class="error-text">${esc(e.message)}</p>`;
    }
  }
}

// ---------- Chat Tab ----------
function addChatMsg(role, html) {
  const div = document.createElement('div');
  div.className = `chat-msg ${role}`;
  div.innerHTML = html;
  $('chatLog').appendChild(div);
  $('chatLog').scrollTop = $('chatLog').scrollHeight;
  return div;
}

function previousFen() {
  const m = S.mode;
  if (!m) return S.game && S.ply > 0 ? fenAt(S.ply - 1) : null;
  if (m.type === 'explore' && m.stack.length >= 2) return m.stack.at(-2).fen;
  if (m.type === 'line' && m.idx > 0) return m.idx === 1 ? m.startFen : m.steps[m.idx - 2].fen;
  if (m.type === 'play') {
    if (m.stack.length >= 2) return m.stack.at(-2).fen;
    if (m.stack[0]?.engineStep && m.baseFen) return m.baseFen;
  }
  return null;
}

async function sendChat(e) {
  e.preventDefault();
  const q = $('chatInput').value.trim();
  if (!q || S.busyChat) return;
  $('chatInput').value = '';
  const token = chatToken;
  const fen = currentFen();
  const prevFen = previousFen();
  const history = S.chat.slice(-10);
  S.chat.push({ role: 'user', text: q });
  addChatMsg('user', esc(q));
  const pending = addChatMsg('coach', AI_SKELETON);
  S.busyChat = true;
  try {
    const body = { fen, question: q, history, player: playerColor(), ...llm() };
    if (prevFen && prevFen !== fen) body.prev_fen = prevFen;
    if (S.game && !S.mode && S.ply > 0) {
      body.game_id = S.game.game_id;
      const p = plyObj(S.ply);
      if (p?.moment_idx !== null && p?.moment_idx !== undefined) body.moment = p.moment_idx;
      else body.ply = S.ply - 1;
    }
    const r = await api('/api/chat', body);
    if (token !== chatToken) return;
    const description = (c) => c.ro || c.steps?.[0]?.short_ro || c.steps?.[0]?.ro || 'Varianta verificată';
    const chips = (r.checked || []).map((c, k) =>
      `<button type="button" class="btn-bubble" data-k="${k}">${esc(description(c))} (${esc(c.eval)})</button>`
    ).join('');
    pending.innerHTML = `${md(r.text)}${chips ? `<div class="chat-checked">${chips}</div>` : ''}<span class="chat-meta">${esc(r.model)} · ${r.seconds}s</span>`;
    pending.querySelectorAll('.chat-checked button').forEach((b) => {
      const c = r.checked[+b.dataset.k];
      b.onclick = () => startLinePlayback(c.steps, c.start_fen || fen, description(c), false);
    });
    S.chat.push({ role: 'coach', text: r.text });
  } catch (err) {
    if (token === chatToken) {
      pending.innerHTML = `<p class="error-text">${esc(err.message)}</p>`;
      S.chat.pop();
    }
  } finally {
    S.busyChat = false;
    $('chatLog').scrollTop = $('chatLog').scrollHeight;
  }
}

// ---------- Games list & Analysis Job ----------
function setProgress(p, text, isError = false) {
  $('progress').hidden = false;
  $('progressFill').style.width = `${Math.round(p * 100)}%`;
  $('progressStage').textContent = text;
  $('progressStage').className = isError ? 'error-text' : '';
  $('progressPct').textContent = isError ? '' : `${Math.round(p * 100)}%`;
}

function renderGames() {
  $('games').innerHTML = S.games.map((g, i) => {
    const date = g.end_time ? new Date(g.end_time * 1000).toLocaleDateString('ro-RO', { day: 'numeric', month: 'short' }) : '';
    const meta = [g.time_class, date].filter(Boolean).map(esc).join(' · ');
    const cur = S.game && S.game.game_id === g.id ? ' aria-current="true"' : '';
    const sym = g.result === 'win' ? '+' : g.result === 'loss' ? '−' : '=';
    const oppCode = g.opp_country || S.knownCountries[(g.opponent || '').toLowerCase()] || '';
    return `<li data-i="${i}"${cur}>
      <span class="res-sq ${esc(g.result)}">${sym}</span>
      <div style="min-width:0">
        <div class="game-opp"><span class="game-opp-name">${esc(g.opponent)}</span><span class="muted">(${esc(g.opp_rating)})</span>${flagSvg(oppCode)}</div>
        <div class="game-sub">${meta}</div>
      </div>
      <span class="game-side-dot ${esc(g.color)}" title="Ai jucat cu ${g.color === 'white' ? 'albul' : 'negrul'}"></span>
    </li>`;
  }).join('') || '<li class="muted" style="padding:10px">Niciun meci găsit.</li>';
}

async function analyze(body) {
  if (S.analyzing) return;
  S.analyzing = true;
  setProgress(0.03, 'Pornesc Stockfish…');
  try {
    const { job_id } = await api('/api/analyze', {
      ...body,
      username: settings.user || '',
      side: settings.side,
      depth: +settings.depth,
    });
    for (;;) {
      await sleep(550);
      const j = await api('/api/job/' + job_id);
      if (j.status === 'running') { setProgress(j.progress, j.stage); continue; }
      if (j.status === 'error') throw new Error(j.error);
      $('progress').hidden = true;
      loadGame(j.result);
      break;
    }
  } catch (e) {
    setProgress(0, e.message, true);
  } finally {
    S.analyzing = false;
  }
}

function loadGame(g) {
  exitMode(false);
  moveToken++;
  chatToken++;
  explainToken++;
  S.game = g;
  S.aiCache.clear();
  S.playReplyCache.clear();
  S.ply = 0;
  S.chat = [];
  S.orientation = g.player;
  cg.set({ orientation: S.orientation });
  const h = g.headers || {};
  if (h.White && g.countries?.white) S.knownCountries[h.White.toLowerCase()] = g.countries.white;
  if (h.Black && g.countries?.black) S.knownCountries[h.Black.toLowerCase()] = g.countries.black;
  if (settings.user && S.knownCountries[settings.user.toLowerCase()]) {
    S.myCountry = S.knownCountries[settings.user.toLowerCase()];
  }

  $('openingName').textContent = g.summary?.opening?.name
    ? `${g.summary.opening.name}${g.summary.opening.eco ? ` · ${g.summary.opening.eco}` : ''}`
    : 'Partidă analizată';
  $('chatLog').innerHTML = '<div class="chat-welcome">Întreabă orice despre poziția de pe tablă. Antrenorul verifică totul cu Stockfish și îți răspunde pe înțelesul tău.</div>';

  renderPlayers();
  renderGames();
  renderSummary();
  setTab('review');
  showSubView('summary');
  goPly(g.plies.length, { keepView: true, silent: true });
}

async function loadChesscom(e) {
  e?.preventDefault();
  const u = $('ccUser').value.trim();
  if (!u) return;
  settings.user = u;
  save();
  $('games').innerHTML = '<li class="skeleton"></li>'.repeat(6);
  try {
    S.games = await api('/api/chesscom/' + encodeURIComponent(u));
    S.games.forEach((g) => {
      if (g.opponent && g.opp_country) S.knownCountries[g.opponent.toLowerCase()] = g.opp_country;
    });
    renderGames();
    const need = [...new Set([u, ...S.games.map((g) => g.opponent).filter(Boolean)].map((x) => x.toLowerCase()))]
      .filter((k) => !(k in S.knownCountries));
    if (need.length) {
      try {
        const cr = await api('/api/countries', { users: need });
        Object.entries(cr.countries || {}).forEach(([k, v]) => {
          if (v) S.knownCountries[k.toLowerCase()] = v;
        });
      } catch { /* ignore batch country lookup failure */ }
    }
    if (S.knownCountries[u.toLowerCase()]) S.myCountry = S.knownCountries[u.toLowerCase()];
    renderGames();
    renderPlayers();
  } catch (err) {
    $('games').innerHTML = `<li class="error-text" style="padding:10px">${esc(err.message)}</li>`;
  }
}

function importGame(e) {
  e.preventDefault();
  const t = $('importText').value.trim();
  if (!t) return;
  const isLichess = /lichess\.org\//i.test(t) || /^[A-Za-z0-9]{8}([A-Za-z0-9]{4})?$/.test(t);
  if (isCompactViewport()) toggleDrawer(false);
  analyze(isLichess ? { source: 'lichess', link: t } : { source: 'pgn', pgn: t });
}

// ---------- Model & Effort Picker ----------
function renderEffort() {
  const m = S.models.find((x) => x.base === settings.model);
  const effs = m ? Object.keys(m.efforts) : [];
  if (!effs.includes(settings.effort)) settings.effort = effs.includes('high') ? 'high' : effs.includes('medium') ? 'medium' : (effs[0] || 'high');
  $('effort').innerHTML = effs.map((e) =>
    `<button type="button" role="radio" aria-checked="${e === settings.effort}" data-e="${esc(e)}">${esc(e === 'medium' ? 'med' : e)}</button>`
  ).join('');
  save();
  updateCoachAvatars();
}

async function loadModels(refresh = false) {
  const sel = $('model');
  const token = ++modelToken;
  $('retryModels').disabled = true;
  sel.disabled = true;
  try {
    const r = await api(`/api/models?pool=${encodeURIComponent(settings.pool)}${refresh ? '&refresh=true' : ''}`);
    if (token !== modelToken) return;
    if (!r.models?.length) throw new Error('Niciun model disponibil.');
    S.models = r.models;
    $('retryModels').hidden = true;
    sel.disabled = false;
    sel.innerHTML = r.models.map((m) => `<option value="${esc(m.base)}">${esc(m.label)}</option>`).join('') || '<option>Niciun model</option>';
    if (S.models.length && !S.models.find((x) => x.base === settings.model)) settings.model = S.models[0].base;
    if (S.models.length) sel.value = settings.model;
    sel.title = r.url;
    renderEffort();
  } catch (e) {
    if (token !== modelToken) return;
    S.models = [];
    $('retryModels').disabled = false;
    $('retryModels').hidden = false;
    sel.innerHTML = '<option>Proxy oprit</option>';
    sel.title = e.message;
    $('effort').innerHTML = '';
    updateCoachAvatars();
  }
}

// ---------- Wire up Events ----------
$('retryModels').onclick = () => loadModels(true);
$('reviewStar').innerHTML = badgeSvg('best');
$('ccUser').value = settings.user;
$('pool').value = settings.pool;
$('depth').value = settings.depth;
$('side').value = settings.side;
$('playSkill').value = settings.playSkill;
$('geminiKey').value = settings.geminiKey;
const syncGeminiKeyField = () => { $('geminiKeyWrap').hidden = settings.pool !== 'gemini'; };
syncGeminiKeyField();

const syncSoundIcon = () => {
  $('soundIconOn').hidden = !settings.sound;
  $('soundIconOff').hidden = !!settings.sound;
  $('soundBtn').setAttribute('aria-pressed', String(!!settings.sound));
};
syncSoundIcon();

$('soundBtn').onclick = () => { settings.sound = !settings.sound; save(); syncSoundIcon(); };

const isCompactViewport = () => window.matchMedia('(max-width: 1180px)').matches;
const isMobileViewport = () => window.matchMedia('(max-width: 960px)').matches;

const toggleDrawer = (force) => {
  const dr = $('gamesDrawer');
  const open = force !== undefined ? force : dr.classList.contains('collapsed');
  $('appShell').classList.toggle('drawer-open', open);
  dr.classList.toggle('collapsed', !open);
  $('drawerBackdrop').hidden = !(open && isCompactViewport());
  $('railGames').classList.toggle('active', open);
  $('railGames').setAttribute('aria-pressed', String(open));
  syncBoardBounds();
};
$('railGames').onclick = () => toggleDrawer();
$('drawerClose').onclick = () => toggleDrawer(false);
$('drawerBackdrop').onclick = () => toggleDrawer(false);
$('emptyOpenGames').onclick = () => {
  toggleDrawer(true);
  setTimeout(() => $('ccUser')?.focus(), 60);
};
$('railReview').onclick = () => setTab('review');
$('railAnalysis').onclick = () => setTab('analysis');
$('railChat').onclick = () => setTab('chat');
$('tabReview').onclick = () => setTab('review');
$('tabAnalysis').onclick = () => setTab('analysis');
$('tabChat').onclick = () => setTab('chat');

const toggleSettings = (open) => {
  $('settingsPanel').hidden = !open;
  $('settingsBtn').setAttribute('aria-expanded', String(open));
};
$('settingsBtn').onclick = (e) => { e.stopPropagation(); toggleSettings($('settingsPanel').hidden); };
$('settingsClose').onclick = () => toggleSettings(false);
document.addEventListener('click', (e) => { if (!e.target.closest('#settingsPanel') && !e.target.closest('#settingsBtn')) toggleSettings(false); });
window.addEventListener('resize', () => {
  const open = !$('gamesDrawer').classList.contains('collapsed');
  $('drawerBackdrop').hidden = !(open && isCompactViewport());
});

$('ccForm').onsubmit = loadChesscom;
$('importForm').onsubmit = importGame;
$('games').onclick = (e) => {
  const li = e.target.closest('li[data-i]');
  if (!li) return;
  if (isCompactViewport()) toggleDrawer(false);
  analyze({ source: 'chesscom', id: S.games[+li.dataset.i].id });
};

const refreshActiveBubble = () => {
  if (S.mode?.type === 'play') renderPractice(S.mode);
  else if (S.mode?.type === 'explore') renderExplore(S.mode);
  else if (S.game && !S.mode && S.view === 'review') renderCoachBubble();
};
$('model').onchange = () => { settings.model = $('model').value; renderEffort(); refreshActiveBubble(); };
$('effort').onclick = (e) => {
  const b = e.target.closest('button[data-e]');
  if (!b) return;
  settings.effort = b.dataset.e;
  renderEffort();
  refreshActiveBubble();
};
$('pool').onchange = () => { settings.pool = $('pool').value; syncGeminiKeyField(); save(); loadModels(); };
$('geminiKey').oninput = () => { settings.geminiKey = $('geminiKey').value.trim(); save(); };
$('depth').onchange = () => { settings.depth = $('depth').value; save(); };
$('side').onchange = () => { settings.side = $('side').value; save(); };
$('playSkill').onchange = () => { settings.playSkill = $('playSkill').value; save(); };

$('startReviewBtn').onclick = () => {
  if (!S.game) return;
  showSubView('review');
  const firstKey = S.game.moments[0];
  goPly(firstKey ? firstKey.k + 1 : Math.min(1, S.game.plies.length));
};
$('backSummaryBtn').onclick = () => {
  if (!S.game) return;
  if (S.mode) exitMode(true);
  showSubView('summary');
};

// Clicking a non-zero count in the Chess.com classification table jumps straight to that move!
$('classTable').onclick = (e) => {
  const cell = e.target.closest('.class-cnt:not(.zero)');
  if (!cell || !S.game) return;
  const side = cell.dataset.side, cls = cell.dataset.cls;
  const matches = S.game.plies.filter((p) => p.color === side && p.cls === cls).map((p) => p.k + 1);
  if (!matches.length) return;
  const next = matches.find((p) => p > S.ply) ?? matches[0];
  goPly(next);
};

$('moves').onclick = (e) => {
  const c = e.target.closest('.mv-cell');
  if (c) goPly(+c.dataset.p);
};
$('keyMomentsBar').onclick = (e) => {
  const b = e.target.closest('.key-chip');
  if (b) goPly(+b.dataset.p);
};

const wireChartClick = (svg) => {
  svg.onclick = (e) => {
    if (!S.game) return;
    const r = svg.getBoundingClientRect();
    if (!r.width) return;
    const targetPly = Math.round(((e.clientX - r.left) / r.width) * S.game.plies.length);
    goPly(targetPly);
  };
};
wireChartClick($('summaryChart'));
wireChartClick($('chart'));

const askBubbleAi = (refresh) => {
  if (S.mode?.type === 'play' || S.mode?.type === 'explore') {
    const rev = S.mode.stack.at(-1)?.review;
    if (rev) loadLiveAiExplanation(rev, refresh);
    return;
  }
  if (S.ply > 0) loadAiExplanation(S.ply - 1, refresh);
};
const renderActiveSession = (m, msg = '') => (m.type === 'explore' ? renderExplore(m, msg) : renderPractice(m, msg));
$('btnShowMoves').onclick = handleShowMoves;
$('btnBest').onclick = handleShowBest;
$('btnRetry').onclick = startRetryMode;
$('btnPlayHere').onclick = () => startPlayFromHere();
$('btnPlayCompare').onclick = () => {
  const m = S.mode;
  if ((m?.type !== 'play' && m?.type !== 'explore') || m.busy) return;
  const top = m.stack.at(-1);
  if (!top?.review) return;
  top.comparing = !top.comparing;
  renderActiveSession(m);
};
$('btnPlayRetryMove').onclick = () => {
  const m = S.mode;
  if ((m?.type !== 'play' && m?.type !== 'explore') || m.busy || m.stack.length < 2) return;
  m.stack.pop();
  renderActiveSession(m, 'Încearcă din nou această mutare!');
};
const playExploreNextBest = () => {
  const m = S.mode;
  if (m?.type !== 'explore' || m.busy) return;
  const top = m.stack.at(-1);
  if (!top?.nextBest?.uci || top.finished) return;
  if (top.comparing && m.stack.length > 1) m.stack.pop();
  triggerExploreMove(top.nextBest.uci);
};
$('btnExplorePlayBest').onclick = playExploreNextBest;
$('explorePlayBestBtn').onclick = playExploreNextBest;
$('exploreUndoBtn').onclick = () => {
  if (S.mode?.type !== 'explore' || S.mode.stack.length <= 1 || S.mode.busy) return;
  S.mode.stack.pop();
  renderExplore(S.mode);
};
$('exploreToPlayBtn').onclick = () => {
  const m = S.mode;
  if (m?.type !== 'explore' || m.busy) return;
  const top = m.stack.at(-1);
  startPlayFromHere(top.fen, top.lastMove, exploreToPlayCarry(m));
};
$('playToExploreBtn').onclick = () => {
  const m = S.mode;
  if (m?.type !== 'play' || m.busy) return;
  const top = m.stack.at(-1);
  startExploreFromHere(top.fen, top.lastMove, null, flattenPlayToExploreStack(m));
};
$('branchMoves').onclick = (e) => {
  const cell = e.target.closest('.mv-cell[data-sidx]');
  const m = S.mode;
  if (!cell || !m || m.busy) return;
  const idx = +cell.dataset.sidx;
  if (m.type === 'line') {
    clearModeTimer();
    m.playing = false;
    stepLineTo(idx);
    return;
  }
  if (idx === m.stack.length - 1) {
    const top = m.stack.at(-1);
    if (top.review?.is_error && top.review.best_from && top.review.best_to && top.review.best_uci !== top.review.uci) {
      top.comparing = !top.comparing;
      renderActiveSession(m);
    }
    return;
  }
  m.stack.length = idx + 1;
  m.stack.at(-1).comparing = false;
  if (m.type === 'play') applyPlayPoppedState(m);
  else renderActiveSession(m);
};
$('branchResetBtn').onclick = () => exitMode(true);
$('liveCandidates').onclick = (e) => {
  const btn = e.target.closest('.cand-chip[data-uci]');
  const m = S.mode;
  if (!btn || m?.type !== 'explore' || m.busy) return;
  triggerExploreMove(btn.dataset.uci);
};
$('quickAskForm').onsubmit = (e) => {
  e.preventDefault();
  const q = $('quickAskInput').value.trim();
  if (!q) return;
  $('quickAskInput').value = '';
  setTab('chat');
  $('chatInput').value = q;
  $('chatForm').dispatchEvent(new Event('submit', { cancelable: true }));
};
$('btnAskAi').onclick = () => askBubbleAi(false);
$('regenBtn').onclick = () => askBubbleAi(true);

// Mode dock controls
$('linePrev').onclick = () => {
  if (S.mode?.type === 'line') { clearModeTimer(); S.mode.playing = false; stepLineTo(S.mode.idx - 1); }
};
$('lineNext').onclick = () => {
  if (S.mode?.type === 'line') { clearModeTimer(); S.mode.playing = false; stepLineTo(S.mode.idx + 1); }
};
$('linePlayPause').onclick = () => {
  if (S.mode?.type !== 'line') return;
  if (S.mode.playing) {
    clearModeTimer();
    S.mode.playing = false;
    updateLineRibbon();
    if (S.tab === 'analysis') refreshAnalysis();
  } else {
    if (S.mode.idx >= S.mode.steps.length) stepLineTo(0);
    S.mode.playing = true;
    updateLineRibbon();
    const tick = () => {
      if (!S.mode || S.mode.type !== 'line' || !S.mode.playing) return;
      if (S.mode.idx >= S.mode.steps.length) { S.mode.playing = false; updateLineRibbon(); return; }
      stepLineTo(S.mode.idx + 1);
      S.mode.timer = setTimeout(tick, 1050);
    };
    S.mode.timer = setTimeout(tick, 750);
  }
};
$('lineExploreBtn').onclick = () => {
  if (S.mode?.type !== 'line') return;
  const fen = currentFen();
  const lm = S.mode.idx > 0 ? uciPair(S.mode.steps[S.mode.idx - 1].uci) : undefined;
  startExploreFromHere(fen, lm, null, lineToExploreCarry(S.mode));
};
$('linePlayHere').onclick = () => {
  if (S.mode?.type !== 'line') return;
  const fen = currentFen();
  const lm = S.mode.idx > 0 ? uciPair(S.mode.steps[S.mode.idx - 1].uci) : undefined;
  const expCarry = lineToExploreCarry(S.mode);
  const carry = expCarry ? exploreToPlayCarry({ myColor: playerColor(), stack: expCarry }) : null;
  startPlayFromHere(fen, lm, carry);
};
$('retryHint').onclick = () => {
  if (S.mode?.type === 'retry' && S.mode.hintSq) {
    setHintRing(S.mode.hintSq);
    $('bubbleBetter').hidden = false;
    $('bubbleBetter').innerHTML = `💡 Indiciu: uită-te la piesa de pe <b>${esc(S.mode.hintSq)}</b>!`;
    $('modeCaption').textContent = `Indiciu: uită-te la piesa de pe ${S.mode.hintSq}!`;
  }
};
$('retryGiveUp').onclick = () => {
  if (S.mode?.type === 'retry') handleShowBest();
};
$('retryContinue').onclick = () => {
  if (S.mode?.type === 'retry' && S.mode.passedFen) {
    startPlayFromHere(S.mode.passedFen, S.mode.passedMove);
  }
};
$('playHintBtn').onclick = async () => {
  const m = S.mode;
  if (m?.type !== 'play' || m.busy) return;
  const fen = currentFen();
  try {
    const r = await api('/api/eval_pos', { fen, depth: 12, multipv: 1 });
    if (S.mode !== m || m.busy || currentFen() !== fen) return;
    const ln = r.lines?.[0];
    if (ln?.first_uci) {
      const pair = uciPair(ln.first_uci);
      cg.setAutoShapes([{ orig: pair[0], dest: pair[1], brush: 'green' }]);
      $('bubbleBetter').hidden = false;
      $('bubbleBetter').innerHTML = `💡 Indiciu Stockfish: <b>${esc(ln.first_ro)}</b> <span class="eval-shift">(${esc(ln.eval)})</span>`;
      $('modeCaption').textContent = `Indiciu Stockfish: ${ln.first_ro}`;
    }
  } catch { /* ignore */ }
};
$('playUndoBtn').onclick = () => {
  const m = S.mode;
  if (m?.type !== 'play' || m.stack.length <= 1 || m.busy) return;
  m.stack.pop();
  applyPlayPoppedState(m);
};
$('playRetryBtn').onclick = () => triggerPlayMove(null);
$('modeExit').onclick = () => exitMode(true);

// Footer navigation
$('navStart').onclick = () => goPly(0);
$('navPrev').onclick = () => (S.mode?.type === 'line' ? $('linePrev').click() : S.mode ? exitMode(true) : goPly(S.ply - 1));
$('navNext').onclick = () => (S.mode?.type === 'line' ? $('lineNext').click() : S.mode ? exitMode(true) : goPly(S.ply + 1));
$('navEnd').onclick = () => S.game && goPly(S.game.plies.length);
$('btnNextPrimary').onclick = () => {
  if (!S.game) return;
  if (S.mode) exitMode(true);
  if (S.view === 'summary') {
    $('startReviewBtn').click();
  } else if (S.ply >= S.game.plies.length) {
    showSubView('summary');
  } else {
    goPly(S.ply + 1);
  }
};

$('flip').onclick = () => {
  S.orientation = S.orientation === 'white' ? 'black' : 'white';
  cg.set({ orientation: S.orientation });
  renderPlayers();
  if (display.badge) setBoardBadge(...display.badge);
  if (display.hint) setHintRing(display.hint);
  updateEvalBar(...display.score);
  renderCaptured(display.captured);
};

$('refreshAnalysisBtn').onclick = () => refreshAnalysis(true);
$('chatForm').onsubmit = sendChat;

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    toggleSettings(false);
    if (isCompactViewport() && !$('gamesDrawer').classList.contains('collapsed')) toggleDrawer(false);
    if (S.mode) exitMode(true);
  }
  if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName) || document.activeElement?.isContentEditable) return;
  if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.shiftKey) {
    if ($('settingsModal') && !$('settingsModal').hidden) return;
    let target = null;
    if (S.mode?.type === 'explore') target = $('explorePlayBestBtn');
    else if (S.mode?.type === 'play') target = $('playHintBtn');
    else if (S.mode?.type === 'line') target = $('lineNext');
    else if (S.mode?.type === 'retry') target = $('retryGiveUp');
    else if (!S.mode && S.game) {
      if (!$('btnBest').hidden) target = $('btnBest');
      else if (!$('btnShowMoves').hidden) target = $('btnShowMoves');
    }
    if (target && !target.hidden && !target.disabled) {
      e.preventDefault();
      target.click();
    }
    return;
  }
  if (S.mode?.type === 'explore') {
    if (e.key === 'ArrowLeft') { e.preventDefault(); $('exploreUndoBtn').click(); return; }
    if (e.key === 'ArrowRight') { e.preventDefault(); return; }
  }
  if (S.mode?.type === 'play' && ['ArrowLeft', 'ArrowRight'].includes(e.key)) {
    e.preventDefault();
    return;
  }
  if (e.key === 'ArrowLeft') {
    if (S.mode?.type === 'line') $('linePrev').click();
    else $('navPrev').click();
  }
  if (e.key === 'ArrowRight') {
    if (S.mode?.type === 'line') $('lineNext').click();
    else $('navNext').click();
  }
  if (e.key === 'f' || e.key === 'F') $('flip').click();
});

// Boot
if (typeof ResizeObserver !== 'undefined') new ResizeObserver(scrollToCurrentMove).observe($('moves'));
renderPlayers();
updateCoachAvatars('idle');
updateEvalBar(20, null, '0.2');
showPosition(START);
async function boot() {
  if (isMobileViewport()) toggleDrawer(false);
  try {
    const cfg = await api('/api/config');
    if (cfg.cloud) {
      [...$('pool').options].forEach((o) => { o.hidden = o.value !== 'gemini'; });
      settings.pool = 'gemini';
      $('pool').value = 'gemini';
      $('geminiKey').placeholder = cfg.has_server_gemini_key
        ? 'Secret activ pe server (opțional)'
        : 'AIza… cheie gratuită aistudio.google.com';
      syncGeminiKeyField();
      save();
    } else if (!localStorage.getItem(LS) && cfg.default_pool) {
      settings.pool = cfg.default_pool;
      $('pool').value = settings.pool;
      syncGeminiKeyField();
      save();
    }
  } catch { /* fallback to stored settings */ }
  loadModels();
  if (settings.user) loadChesscom();
}
boot();
