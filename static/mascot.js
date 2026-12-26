/** Animated pixel-art Claude & Gemini Coach Mascot whose accessories & elegance scale with model & effort. */

const px = (x, y, w, h, fill, cls = '') =>
  `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}"${cls ? ` class="${cls}"` : ''}/>`;

function modelAccessoryKind(modelBase) {
  const m = String(modelBase || '').toLowerCase();
  if (m.includes('opus')) return 'opus';
  if (m.includes('sonnet')) return 'sonnet';
  if (m.includes('carbon')) return 'carbon';
  if (m.includes('neon')) return 'neon';
  if (m.includes('helium')) return 'helium';
  if (m.includes('hydrogen')) return 'hydrogen';
  if (m.includes('flash')) return 'flash';
  return 'default';
}

function claudeBody(effort) {
  const formal = effort === 'high' || effort === 'xhigh';
  let s = '';
  // Silhouette head/torso
  s += px(6, 7, 12, 9, '#D97757');
  s += px(6, 6, 12, 1, '#EE9B7D'); // top highlight
  s += px(17, 7, 1, 9, '#B85A3B'); // right shadow
  // Pixel arms
  s += px(4, 11, 2, 3, formal ? '#23262F' : '#D97757');
  s += px(18, 11, 2, 3, formal ? '#23262F' : '#D97757');
  if (!formal) {
    // Casual legs (hidden by suit at high/xhigh)
    s += px(7, 16, 2, 4, '#C56242');
    s += px(10, 16, 2, 3, '#A84E32');
    s += px(12, 16, 2, 3, '#A84E32');
    s += px(15, 16, 2, 4, '#C56242');
  }
  return s;
}

function geminiBody(effort) {
  const formal = effort === 'high' || effort === 'xhigh';
  let s = '';
  // Iconic 4-point star-crystal core
  s += px(11, 5, 2, 1, '#B3CCFF');
  s += px(9, 6, 6, 1, '#8EB4FF');
  s += px(7, 7, 10, 2, '#6293FA');
  s += px(6, 9, 12, 5, '#4E86F7');
  s += px(4, 10, 2, 2, formal ? '#1E2433' : '#7EA6FF'); // left wing
  s += px(18, 10, 2, 2, formal ? '#1E2433' : '#A78BFA'); // right wing
  // Subtle right violet facet
  s += px(14, 8, 3, 5, '#7C6EF6');
  s += px(7, 14, 10, 2, '#3D6FE2');
  if (!formal) {
    s += px(9, 16, 6, 2, '#2B54B8');
    s += px(11, 18, 2, 2, '#234399');
  }
  return s;
}

function renderEyesAndMouth(provider, effort, mood) {
  const eyeColor = provider === 'anthropic' ? '#1E1B18' : '#0F172A';
  const eyeWhite = '#FFFFFF';
  let eyes = '';
  if (provider === 'anthropic') {
    eyes = px(8, 10, 2, 2, eyeColor) + px(14, 10, 2, 2, eyeColor);
  } else {
    eyes =
      px(8, 10, 2, 2, eyeWhite) + px(9, 10, 1, 2, eyeColor) +
      px(14, 10, 2, 2, eyeWhite) + px(15, 10, 1, 2, eyeColor);
  }
  // Serious focused brows at high/xhigh or worried on blunder
  let brows = '';
  if (mood === 'blunder') {
    brows = px(8, 8, 1, 1, eyeColor) + px(9, 9, 1, 1, eyeColor) +
            px(15, 8, 1, 1, eyeColor) + px(14, 9, 1, 1, eyeColor);
  } else if (effort === 'high' || effort === 'xhigh') {
    brows = px(7, 9, 3, 1, eyeColor) + px(14, 9, 3, 1, eyeColor);
  }

  // Mouth scales from friendly smile (low) -> smirk (med) -> stoic (high/xhigh)
  let mouth = '';
  if (mood === 'blunder') {
    mouth = px(10, 14, 4, 1, eyeColor) + px(9, 15, 1, 1, eyeColor) + px(14, 15, 1, 1, eyeColor);
  } else if (effort === 'low') {
    mouth = px(10, 14, 4, 1, eyeColor) + px(9, 13, 1, 1, eyeColor) + px(14, 13, 1, 1, eyeColor);
  } else if (effort === 'medium') {
    mouth = px(10, 14, 3, 1, eyeColor) + px(13, 13, 1, 1, eyeColor);
  } else {
    mouth = px(10, 14, 4, 1, eyeColor);
  }

  return `<g class="px-eyes">${eyes}</g>${brows}${mouth}`;
}

function renderAttire(effort, acc) {
  if (effort === 'low') return '';
  if (effort === 'medium') {
    // Neat white pixel collar + crisp tie
    const tie = acc === 'opus' ? '#9B1C1C' : acc === 'neon' ? '#26C2A3' : '#4F7A38';
    return (
      px(9, 16, 6, 2, '#F3F4F6') +
      px(11, 16, 2, 1, tie) +
      px(11, 17, 2, 3, tie)
    );
  }
  // high & xhigh: Tailored dark tuxedo + white shirt V + bow tie (+ gold bow tie & lapel at xhigh)
  const suit = effort === 'xhigh' ? '#141720' : '#222630';
  const lapel = effort === 'xhigh' ? '#2C3245' : '#353B48';
  const bow = effort === 'xhigh' ? '#F7C631' : '#E11D48';
  const bowCenter = effort === 'xhigh' ? '#FFF3B0' : '#FDA4AF';
  let s = '';
  s += px(5, 15, 14, 7, suit);
  s += px(8, 15, 8, 5, '#FFFFFF'); // shirt front
  s += px(8, 15, 2, 4, lapel) + px(14, 15, 2, 4, lapel); // lapels
  s += px(10, 16, 1, 2, bow) + px(13, 16, 1, 2, bow) + px(11, 16, 2, 1, bowCenter); // bow tie
  s += px(11, 18, 2, 1, '#374151');
  if (effort === 'xhigh') {
    // Golden pixel King Crown on top!
    s += px(7, 1, 1, 3, '#F7C631') + px(11, 0, 2, 4, '#F7C631') + px(16, 1, 1, 3, '#F7C631');
    s += px(8, 2, 1, 2, '#F7C631') + px(15, 2, 1, 2, '#F7C631');
    s += px(7, 4, 10, 2, '#EAB308');
    s += px(11, 4, 2, 1, '#81B64C'); // emerald crown gem
    s += px(11, 1, 2, 1, '#FFF3B0');
  }
  return s;
}

function renderAccessory(acc, effort) {
  let s = '';
  if (acc === 'opus') {
    // Gold monocle over right eye + dangling chain (+ velvet top hat below xhigh)
    s += px(13, 9, 4, 1, '#F7C631') + px(13, 12, 4, 1, '#F7C631');
    s += px(13, 10, 1, 2, '#F7C631') + px(16, 10, 1, 2, '#F7C631');
    s += px(14, 10, 2, 2, 'rgba(255,243,176,0.38)', 'px-glint');
    s += px(16, 13, 1, 3, '#D97706'); // monocle chain
    if (effort !== 'xhigh') {
      // Classy top hat
      s += px(6, 5, 12, 1, '#18181B');
      s += px(8, 2, 8, 3, '#27272A');
      s += px(8, 4, 8, 1, '#D97757');
    }
  } else if (acc === 'sonnet') {
    // Rectangular scholar glasses + golden quill feather
    s += px(7, 9, 4, 1, '#E5E7EB') + px(13, 9, 4, 1, '#E5E7EB');
    s += px(11, 10, 2, 1, '#E5E7EB');
    s += px(7, 12, 4, 1, '#9CA3AF') + px(13, 12, 4, 1, '#9CA3AF');
    s += px(8, 10, 2, 2, 'rgba(147,197,253,0.32)', 'px-glint') + px(14, 10, 2, 2, 'rgba(147,197,253,0.32)', 'px-glint');
    s += px(19, 7, 1, 3, '#FDE68A') + px(18, 10, 1, 3, '#F59E0B'); // quill
  } else if (acc === 'carbon') {
    // Angular dark obsidian glasses + floating cyan pixel runes
    s += px(7, 9, 4, 3, '#0F172A') + px(13, 9, 4, 3, '#0F172A') + px(11, 10, 2, 1, '#334155');
    s += px(8, 10, 2, 1, '#38BDF8', 'px-glint') + px(14, 10, 2, 1, '#38BDF8', 'px-glint');
    s += px(2, 6, 1, 1, '#26C2A3', 'px-spark') + px(21, 7, 1, 1, '#26C2A3', 'px-spark');
  } else if (acc === 'neon') {
    // Emerald-cyan futuristic visor + knight pin
    s += px(7, 10, 10, 2, '#26C2A3');
    s += px(8, 10, 3, 1, '#A7F3D0', 'px-glint') + px(14, 10, 2, 1, '#A7F3D0', 'px-glint');
    if (effort === 'high' || effort === 'xhigh') s += px(15, 17, 1, 2, '#81B64C'); // lapel pin
  } else if (acc === 'helium') {
    // Round brass spectacles + warm spark
    s += px(7, 9, 4, 1, '#D97706') + px(13, 9, 4, 1, '#D97706') + px(11, 10, 2, 1, '#D97706');
    s += px(7, 12, 4, 1, '#B45309') + px(13, 12, 4, 1, '#B45309');
    s += px(20, 5, 1, 1, '#FBBF24', 'px-spark');
  } else if (acc === 'hydrogen') {
    // Sporty pixel headband
    if (effort !== 'xhigh') s += px(6, 7, 12, 2, '#14B8A6') + px(10, 7, 4, 1, '#FFFFFF');
  } else if (acc === 'flash') {
    // Energy lightning pin
    s += px(20, 8, 2, 1, '#FACC15') + px(19, 9, 2, 1, '#FACC15') + px(20, 10, 2, 1, '#F59E0B');
  }
  return s;
}

function renderMoodFx(mood, effort) {
  let s = '';
  if (mood === 'thinking') {
    s += '<g class="px-think">' +
      px(19, 4, 1, 1, '#FFFFFF') + px(21, 3, 1, 1, '#FFFFFF') + px(22, 1, 2, 2, '#81B64C') +
      '</g>';
  } else if (mood === 'blunder') {
    s += '<g class="px-sweat">' +
      px(17, 8, 1, 2, '#38BDF8') + px(17, 10, 1, 1, '#BAE6FD') +
      '</g>';
  } else if (mood === 'great' || effort === 'xhigh') {
    const col = effort === 'xhigh' ? '#F7C631' : '#81B64C';
    s += `<g class="px-sparkles">` +
      px(2, 4, 1, 1, col) + px(1, 5, 3, 1, col) + px(2, 6, 1, 1, col) +
      px(21, 4, 1, 1, '#FFF3B0') + px(20, 5, 3, 1, '#FFF3B0') + px(21, 6, 1, 1, '#FFF3B0') +
      `</g>`;
  }
  return s;
}

export function renderCoachMascot({ model = '', provider = '', effort = 'medium', mood = 'idle' } = {}) {
  const m = String(model || '').toLowerCase();
  const isClaude = provider === 'anthropic' || /claude|opus|sonnet/.test(m);
  const prov = isClaude ? 'anthropic' : 'google';
  const eff = ['low', 'medium', 'high', 'xhigh'].includes(effort) ? effort : 'medium';
  const acc = modelAccessoryKind(m);
  const md = ['idle', 'thinking', 'blunder', 'great'].includes(mood) ? mood : 'idle';

  const body = isClaude ? claudeBody(eff) : geminiBody(eff);
  const svg =
    `<svg class="pixel-mascot" viewBox="0 0 24 24" width="48" height="48" shape-rendering="crispEdges" aria-hidden="true">` +
    `<g class="px-rig">${body}${renderEyesAndMouth(prov, eff, md)}${renderAttire(eff, acc)}${renderAccessory(acc, eff)}</g>` +
    `${renderMoodFx(md, eff)}` +
    `</svg>`;

  const label = isClaude ? 'Claude' : 'Gemini';
  const tierName = { low: 'Casual', medium: 'Smart', high: 'Elegant', xhigh: 'Grandmaster' }[eff];
  const cls = `coach-avatar is-${prov} tier-${eff} mood-${md} acc-${acc}`;
  return {
    className: cls,
    html: svg,
    title: `${label} (${acc.toUpperCase()} · ${tierName})`,
  };
}
