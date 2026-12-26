/** Crisp inline SVG country flags (24x16) for Chess.com-style player bars & summary. */

const r = (x, y, w, h, f) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}"/>`;
const h3 = (a, b, c) => r(0, 0, 24, 5.4, a) + r(0, 5.3, 24, 5.4, b) + r(0, 10.6, 24, 5.4, c);
const v3 = (a, b, c) => r(0, 0, 8.2, 16, a) + r(8, 0, 8.2, 16, b) + r(16, 0, 8, 16, c);
const h2 = (a, b) => r(0, 0, 24, 8.2, a) + r(0, 8, 24, 8, b);
const nordic = (bg, outer, inner) => {
  let s = r(0, 0, 24, 16, bg) + r(7, 0, 4, 16, outer) + r(0, 6, 24, 4, outer);
  if (inner) s += r(7.9, 0, 2.2, 16, inner) + r(0, 6.9, 24, 2.2, inner);
  return s;
};
const star5 = (cx, cy, R, fill) => {
  let pts = '';
  for (let i = 0; i < 10; i++) {
    const a = (i * Math.PI) / 5 - Math.PI / 2;
    const rad = i % 2 === 0 ? R : R * 0.42;
    pts += `${(cx + rad * Math.cos(a)).toFixed(1)},${(cy + rad * Math.sin(a)).toFixed(1)} `;
  }
  return `<polygon points="${pts.trim()}" fill="${fill}"/>`;
};
const unionCanton = (w = 12, h = 9) =>
  `<g transform="scale(${(w / 24).toFixed(3)} ${(h / 16).toFixed(3)})">${GB_RAW()}</g>`;

function GB_RAW() {
  return (
    r(0, 0, 24, 16, '#012169') +
    '<path d="M0 0l24 16M24 0L0 16" stroke="#fff" stroke-width="3.2"/>' +
    '<path d="M0 0l24 16M24 0L0 16" stroke="#C8102E" stroke-width="1.5"/>' +
    '<path d="M12 0v16M0 8h24" stroke="#fff" stroke-width="5"/>' +
    '<path d="M12 0v16M0 8h24" stroke="#C8102E" stroke-width="3"/>'
  );
}

const FLAGS = {
  MD: () =>
    v3('#0046AE', '#FFD200', '#CC092F') +
    '<rect x="10.2" y="5.4" width="3.6" height="5.2" rx="0.6" fill="#6B3E26"/>' +
    '<rect x="11" y="6.6" width="2" height="2.6" fill="#CC092F"/>' +
    '<rect x="11" y="8" width="2" height="1.2" fill="#0046AE"/>' +
    '<circle cx="12" cy="4.8" r="0.6" fill="#FFD200"/>',
  RO: () => v3('#002B7F', '#FCD116', '#CE1126'),
  US: () => {
    let s = r(0, 0, 24, 16, '#FFFFFF');
    for (let y = 0; y < 16; y += 2.46) s += r(0, y, 24, 1.25, '#B22234');
    s += r(0, 0, 10.5, 8.6, '#3C3B6E');
    for (let y = 1.6; y <= 7.2; y += 2.6) {
      for (let x = 1.8; x <= 8.8; x += 2.4) s += `<circle cx="${x}" cy="${y}" r="0.55" fill="#fff"/>`;
    }
    return s;
  },
  GB: GB_RAW,
  UK: GB_RAW,
  DE: () => h3('#111111', '#DD0000', '#FFCE00'),
  FR: () => v3('#0055A4', '#FFFFFF', '#EF4135'),
  RU: () => h3('#FFFFFF', '#0039A6', '#D52B1E'),
  UA: () => h2('#0057B7', '#FFD700'),
  IT: () => v3('#009246', '#FFFFFF', '#CE2B37'),
  ES: () =>
    r(0, 0, 24, 4, '#AA151B') +
    r(0, 4, 24, 8, '#F1BF00') +
    r(0, 12, 24, 4, '#AA151B') +
    '<rect x="5.6" y="6" width="2.4" height="4" rx="0.6" fill="#AA151B"/><circle cx="6.8" cy="5.5" r="0.7" fill="#D4AF37"/>',
  PL: () => h2('#FFFFFF', '#DC143C'),
  BR: () =>
    r(0, 0, 24, 16, '#009C3B') +
    '<polygon points="12,2.2 21.4,8 12,13.8 2.6,8" fill="#FFDF00"/>' +
    '<circle cx="12" cy="8" r="3.2" fill="#002776"/>' +
    '<path d="M9.1 7.6q3 1.4 5.8-.2" fill="none" stroke="#fff" stroke-width="0.75"/>',
  IN: () =>
    h3('#FF9933', '#FFFFFF', '#138808') +
    '<circle cx="12" cy="8" r="2.1" fill="none" stroke="#000080" stroke-width="0.7"/><circle cx="12" cy="8" r="0.6" fill="#000080"/>',
  CA: () =>
    r(0, 0, 6.2, 16, '#FF0000') +
    r(6, 0, 12, 16, '#FFFFFF') +
    r(17.8, 0, 6.2, 16, '#FF0000') +
    '<polygon points="12,3.6 13.1,6.2 15.6,5.8 14,8.1 15.3,9.6 12.6,9.8 12.5,12.2 11.5,12.2 11.4,9.8 8.7,9.6 10,8.1 8.4,5.8 10.9,6.2" fill="#FF0000"/>',
  TR: () =>
    r(0, 0, 24, 16, '#E30A17') +
    '<circle cx="9.6" cy="8" r="3.7" fill="#fff"/><circle cx="10.7" cy="8" r="3" fill="#E30A17"/>' +
    '<polygon points="14.2,8 16.5,7.3 15.2,9.3 15.2,6.7 16.5,8.7" fill="#fff"/>',
  NL: () => h3('#AE1C28', '#FFFFFF', '#21468B'),
  SE: () => nordic('#006AA7', '#FECC02'),
  NO: () => nordic('#BA0C2F', '#FFFFFF', '#00205B'),
  FI: () => nordic('#FFFFFF', '#003580'),
  DK: () => nordic('#C8102E', '#FFFFFF'),
  IS: () => nordic('#02529C', '#FFFFFF', '#DC1E35'),
  KZ: () =>
    r(0, 0, 24, 16, '#00AFCA') +
    r(1.2, 1, 1.5, 14, '#FEC50C') +
    '<circle cx="13" cy="7.5" r="2.6" fill="#FEC50C"/>' +
    '<path d="M9.6 11.3q3.4 1.5 6.8 0" fill="none" stroke="#FEC50C" stroke-width="1.1"/>',
  AZ: () =>
    h3('#00B5E2', '#EF3340', '#509E2F') +
    '<circle cx="11.4" cy="8" r="2" fill="#fff"/><circle cx="12.1" cy="8" r="1.6" fill="#EF3340"/><circle cx="14.1" cy="8" r="0.7" fill="#fff"/>',
  AM: () => h3('#D90012', '#0033A0', '#F2A800'),
  GE: () =>
    r(0, 0, 24, 16, '#FFFFFF') +
    r(10.5, 0, 3, 16, '#FF0000') +
    r(0, 6.5, 24, 3, '#FF0000') +
    '<g fill="#FF0000"><rect x="4.5" y="2.2" width="1.2" height="2.4"/><rect x="3.9" y="2.8" width="2.4" height="1.2"/><rect x="18.3" y="2.2" width="1.2" height="2.4"/><rect x="17.7" y="2.8" width="2.4" height="1.2"/><rect x="4.5" y="11.4" width="1.2" height="2.4"/><rect x="3.9" y="12" width="2.4" height="1.2"/><rect x="18.3" y="11.4" width="1.2" height="2.4"/><rect x="17.7" y="12" width="2.4" height="1.2"/></g>',
  CZ: () => h2('#FFFFFF', '#D7141A') + '<polygon points="0,0 11,8 0,16" fill="#11457E"/>',
  HU: () => h3('#CD2A3E', '#FFFFFF', '#436F4D'),
  BG: () => h3('#FFFFFF', '#00966E', '#D62612'),
  GR: () => {
    let s = '';
    for (let i = 0; i < 9; i++) s += r(0, i * 1.78, 24, 1.85, i % 2 === 0 ? '#0D5EAF' : '#FFFFFF');
    s += r(0, 0, 9.6, 8.9, '#0D5EAF') + r(3.8, 0, 2, 8.9, '#FFFFFF') + r(0, 3.4, 9.6, 2, '#FFFFFF');
    return s;
  },
  PT: () =>
    r(0, 0, 9.6, 16, '#006600') +
    r(9.5, 0, 14.5, 16, '#FF0000') +
    '<circle cx="9.6" cy="8" r="2.7" fill="#FFCC00"/><rect x="8.3" y="6.6" width="2.6" height="2.8" rx="0.5" fill="#fff"/>',
  MX: () => v3('#006847', '#FFFFFF', '#CE1126') + '<circle cx="12" cy="8.2" r="1.7" fill="#6E4726"/>',
  AR: () => h3('#74ACDF', '#FFFFFF', '#74ACDF') + '<circle cx="12" cy="8" r="1.8" fill="#F6B40E"/>',
  AU: () =>
    r(0, 0, 24, 16, '#012169') +
    unionCanton(11.5, 8) +
    '<g fill="#fff"><circle cx="6" cy="12" r="1.2"/><circle cx="17" cy="4" r="0.8"/><circle cx="20" cy="7" r="0.8"/><circle cx="17.5" cy="12.5" r="0.9"/><circle cx="14.8" cy="7.8" r="0.7"/></g>',
  NZ: () =>
    r(0, 0, 24, 16, '#012169') +
    unionCanton(11.5, 8) +
    '<g fill="#CC142B" stroke="#fff" stroke-width="0.4"><circle cx="17" cy="4" r="0.9"/><circle cx="20.2" cy="7" r="0.9"/><circle cx="17.5" cy="12.5" r="1"/><circle cx="14.8" cy="7.5" r="0.8"/></g>',
  JP: () => r(0, 0, 24, 16, '#FFFFFF') + '<circle cx="12" cy="8" r="4.3" fill="#BC002D"/>',
  KR: () =>
    r(0, 0, 24, 16, '#FFFFFF') +
    '<path d="M12 4.4a3.6 3.6 0 0 1 0 7.2 1.8 1.8 0 0 1 0-3.6 1.8 1.8 0 0 0 0-3.6Z" fill="#0047A0"/>' +
    '<path d="M12 4.4a3.6 3.6 0 0 0 0 7.2 1.8 1.8 0 0 0 0-3.6 1.8 1.8 0 0 1 0-3.6Z" fill="#CD2E3A"/>' +
    '<g stroke="#111" stroke-width="1"><path d="M4 3.5l2.5 2M17.5 5.5l2.5-2M4 12.5l2.5-2M17.5 10.5l2.5 2"/></g>',
  CN: () =>
    r(0, 0, 24, 16, '#DE2910') +
    '<polygon points="4.6,2.8 5.2,4.6 7,4.6 5.5,5.6 6,7.3 4.6,6.3 3.2,7.3 3.7,5.6 2.2,4.6 4,4.6" fill="#FFDE00"/>' +
    '<g fill="#FFDE00"><circle cx="8.8" cy="2.6" r="0.65"/><circle cx="10" cy="4.2" r="0.65"/><circle cx="10" cy="6.2" r="0.65"/><circle cx="8.8" cy="7.8" r="0.65"/></g>',
  PH: () =>
    h2('#0038A8', '#CE1126') +
    '<polygon points="0,0 10.5,8 0,16" fill="#FFFFFF"/>' +
    '<circle cx="4.2" cy="8" r="1.7" fill="#FCD116"/>',
  ID: () => h2('#CE1126', '#FFFFFF'),
  EG: () => h3('#CE1126', '#FFFFFF', '#111111') + '<rect x="10.8" y="6.2" width="2.4" height="3.6" rx="0.5" fill="#C09300"/>',
  MA: () =>
    r(0, 0, 24, 16, '#C1272D') +
    '<polygon points="12,4 13,7 16,7 13.6,8.8 14.5,11.8 12,10 9.5,11.8 10.4,8.8 8,7 11,7" fill="none" stroke="#006233" stroke-width="1.2"/>',
  IL: () =>
    r(0, 0, 24, 16, '#FFFFFF') +
    r(0, 2, 24, 2.2, '#0038B8') +
    r(0, 11.8, 24, 2.2, '#0038B8') +
    '<polygon points="12,5 14.6,9.5 9.4,9.5" fill="none" stroke="#0038B8" stroke-width="0.9"/><polygon points="12,11 14.6,6.5 9.4,6.5" fill="none" stroke="#0038B8" stroke-width="0.9"/>',
  CH: () => r(0, 0, 24, 16, '#D52B1E') + r(10.2, 3.2, 3.6, 9.6, '#FFFFFF') + r(7.2, 6.2, 9.6, 3.6, '#FFFFFF'),
  AT: () => h3('#ED2939', '#FFFFFF', '#ED2939'),
  BE: () => v3('#111111', '#FDDA24', '#EF3340'),
  IE: () => v3('#169B62', '#FFFFFF', '#FF883E'),
  RS: () => h3('#C6363C', '#0C4076', '#FFFFFF') + '<rect x="6.8" y="5" width="3" height="5" rx="0.8" fill="#EDB92E"/>',
  HR: () => h3('#FF0000', '#FFFFFF', '#171796') + '<rect x="10.3" y="5.2" width="3.4" height="4.4" rx="0.6" fill="#FF0000"/>',
  SK: () => h3('#FFFFFF', '#0B4EA2', '#EE1C25') + '<rect x="6.2" y="5.2" width="3.4" height="4.8" rx="1" fill="#EE1C25" stroke="#fff" stroke-width="0.4"/>',
  LT: () => h3('#FDB913', '#006A44', '#C1272D'),
  LV: () => r(0, 0, 24, 6.4, '#9E3039') + r(0, 6.2, 24, 3.6, '#FFFFFF') + r(0, 9.6, 24, 6.4, '#9E3039'),
  EE: () => h3('#0072CE', '#111111', '#FFFFFF'),
  BY: () => r(0, 0, 24, 10.6, '#D22730') + r(0, 10.5, 24, 5.5, '#007A33') + r(0, 0, 3.2, 16, '#FFFFFF') + r(0.8, 1, 1.6, 14, '#D22730'),
  VN: () => r(0, 0, 24, 16, '#DA251D') + '<polygon points="12,3.5 13.1,6.8 16.5,6.8 13.8,8.8 14.8,12.1 12,10.1 9.2,12.1 10.2,8.8 7.5,6.8 10.9,6.8" fill="#FFFF00"/>',
  CO: () => r(0, 0, 24, 8, '#FCD116') + r(0, 8, 24, 4, '#003893') + r(0, 12, 24, 4, '#CE1126'),
  CL: () => r(0, 0, 24, 8, '#FFFFFF') + r(0, 0, 9, 8, '#0039A6') + r(0, 8, 24, 8, '#D52B1E') + '<circle cx="4.5" cy="4" r="1.4" fill="#fff"/>',
  PE: () => v3('#D91023', '#FFFFFF', '#D91023'),
  ZA: () =>
    r(0, 0, 24, 6, '#DE3831') +
    r(0, 10, 24, 6, '#002395') +
    r(0, 5.5, 24, 5, '#FFFFFF') +
    '<polygon points="0,0 10.5,8 0,16" fill="#007A4D"/>' +
    r(8, 6.4, 16, 3.2, '#007A4D') +
    '<polygon points="0,2.5 7,8 0,13.5" fill="#FFB612"/><polygon points="0,4 5,8 0,12" fill="#111"/>',
  NG: () => v3('#008751', '#FFFFFF', '#008751'),
  SA: () => r(0, 0, 24, 16, '#006C35') + r(5, 5, 14, 2.2, '#FFFFFF') + r(6, 9.6, 12, 1.4, '#FFFFFF'),
  AE: () => r(0, 0, 6.4, 16, '#FF0000') + r(6.2, 0, 17.8, 5.4, '#00732F') + r(6.2, 5.3, 17.8, 5.4, '#FFFFFF') + r(6.2, 10.6, 17.8, 5.4, '#111111'),
  PK: () => r(0, 0, 6.2, 16, '#FFFFFF') + r(6, 0, 18, 16, '#01411C') + '<circle cx="15" cy="8" r="3.4" fill="#fff"/><circle cx="16.1" cy="7.3" r="2.8" fill="#01411C"/><circle cx="17" cy="6.6" r="0.8" fill="#fff"/>',
  BD: () => r(0, 0, 24, 16, '#006A4E') + '<circle cx="11" cy="8" r="4.2" fill="#F42A41"/>',
  DZ: () =>
    r(0, 0, 12, 16, '#006233') +
    r(12, 0, 12, 16, '#FFFFFF') +
    '<circle cx="12" cy="8" r="4.2" fill="#D21034"/><circle cx="13.2" cy="8" r="3.4" fill="#FFFFFF"/>' +
    '<path d="M12.2 4.6a3.4 3.4 0 0 0-3.2 3.4 3.4 3.4 0 0 0 3.2 3.4V4.6Z" fill="#006233" opacity="0"/>' +
    '<clipPath id="dzc"><rect x="0" y="0" width="12" height="16"/></clipPath>' +
    '<circle cx="13.2" cy="8" r="3.4" fill="#006233" clip-path="url(#dzc)"/>' +
    star5(13.8, 8, 1.8, '#D21034'),
  TN: () =>
    r(0, 0, 24, 16, '#E70013') +
    '<circle cx="12" cy="8" r="4.5" fill="#FFFFFF"/><circle cx="12" cy="8" r="3.1" fill="#E70013"/><circle cx="12.9" cy="8" r="2.5" fill="#FFFFFF"/>' +
    star5(13.7, 8, 1.4, '#E70013'),
  LY: () =>
    r(0, 0, 24, 4.2, '#E70013') +
    r(0, 4.2, 24, 7.6, '#111111') +
    r(0, 11.8, 24, 4.2, '#239E46') +
    '<circle cx="11.5" cy="8" r="2.3" fill="#FFFFFF"/><circle cx="12.3" cy="8" r="1.8" fill="#111111"/>' +
    star5(13.8, 8, 1.1, '#FFFFFF'),
  IQ: () => h3('#CE1126', '#FFFFFF', '#111111') + r(8, 7.3, 8, 1.4, '#007A3D'),
  IR: () => h3('#239F40', '#FFFFFF', '#DA0000') + '<circle cx="12" cy="8" r="1.5" fill="#DA0000"/>',
  JO: () => h3('#111111', '#FFFFFF', '#007A3D') + '<polygon points="0,0 11,8 0,16" fill="#CE1126"/>' + star5(4.2, 8, 1.3, '#FFFFFF'),
  LB: () =>
    r(0, 0, 24, 4, '#ED1C24') +
    r(0, 4, 24, 8, '#FFFFFF') +
    r(0, 12, 24, 4, '#ED1C24') +
    '<polygon points="12,4.8 9,10.2 15,10.2" fill="#00A651"/><rect x="11.2" y="10" width="1.6" height="1.5" fill="#00A651"/>',
  SY: () => h3('#CE1126', '#FFFFFF', '#111111') + star5(9, 8, 1.3, '#007A3D') + star5(15, 8, 1.3, '#007A3D'),
  KW: () => h3('#007A3D', '#FFFFFF', '#CE1126') + '<polygon points="0,0 7,5.3 7,10.7 0,16" fill="#111111"/>',
  QA: () => r(0, 0, 24, 16, '#8D1B3D') + '<polygon points="0,0 7.5,0 6,1.6 7.5,3.2 6,4.8 7.5,6.4 6,8 7.5,9.6 6,11.2 7.5,12.8 6,14.4 7.5,16 0,16" fill="#FFFFFF"/>',
  OM: () => r(0, 0, 7, 16, '#DB161B') + r(7, 0, 17, 5.4, '#FFFFFF') + r(7, 5.3, 17, 5.4, '#DB161B') + r(7, 10.6, 17, 5.4, '#008000'),
  BH: () => r(0, 0, 24, 16, '#CE1126') + '<polygon points="0,0 7.5,0 6,1.6 7.5,3.2 6,4.8 7.5,6.4 6,8 7.5,9.6 6,11.2 7.5,12.8 6,14.4 7.5,16 0,16" fill="#FFFFFF"/>',
  YE: () => h3('#CE1126', '#FFFFFF', '#111111'),
  PS: () => h3('#111111', '#FFFFFF', '#007A3D') + '<polygon points="0,0 10,8 0,16" fill="#CE1126"/>',
  MY: () => {
    let s = r(0, 0, 24, 16, '#FFFFFF');
    for (let y = 0; y < 16; y += 2.3) s += r(0, y, 24, 1.15, '#CC0001');
    s += r(0, 0, 12, 8.6, '#010066') + '<circle cx="5.2" cy="4.3" r="2.7" fill="#FFCC00"/><circle cx="6.2" cy="4.3" r="2.2" fill="#010066"/>' + star5(8.4, 4.3, 1.6, '#FFCC00');
    return s;
  },
  SG: () => h2('#EF3340', '#FFFFFF') + '<circle cx="5.2" cy="4" r="2.5" fill="#fff"/><circle cx="6.2" cy="4" r="2.1" fill="#EF3340"/>' + star5(8.2, 4, 1, '#fff'),
  TH: () => r(0, 0, 24, 2.7, '#A51931') + r(0, 2.7, 24, 2.7, '#F4F5F8') + r(0, 5.4, 24, 5.2, '#2D2A4A') + r(0, 10.6, 24, 2.7, '#F4F5F8') + r(0, 13.3, 24, 2.7, '#A51931'),
  TW: () => r(0, 0, 24, 16, '#FE0000') + r(0, 0, 12, 8.5, '#000095') + '<circle cx="6" cy="4.2" r="2.3" fill="#FFFFFF"/>',
  HK: () => r(0, 0, 24, 16, '#DE2910') + star5(12, 8, 3.6, '#FFFFFF'),
  LK: () => r(0, 0, 24, 16, '#FFB300') + r(1.5, 1.5, 3, 13, '#00534E') + r(4.5, 1.5, 3, 13, '#EB7400') + r(9, 1.5, 13.5, 13, '#8D153A'),
  NP: () => r(0, 0, 24, 16, '#1f2328') + '<polygon points="2,1 18,7 8,7 18,15 2,15" fill="#DC143C" stroke="#003893" stroke-width="1.2"/>',
  UZ: () => h3('#0099B5', '#FFFFFF', '#1EB53A') + r(0, 5, 24, 0.7, '#CE1126') + r(0, 10.3, 24, 0.7, '#CE1126') + '<circle cx="4.5" cy="2.6" r="1.5" fill="#fff"/><circle cx="5.2" cy="2.6" r="1.2" fill="#0099B5"/>',
  KG: () => r(0, 0, 24, 16, '#E8112D') + '<circle cx="12" cy="8" r="3.8" fill="#FFEF00"/>',
  TJ: () => h3('#CC0000', '#FFFFFF', '#006600') + '<rect x="10.2" y="6.6" width="3.6" height="2.4" rx="0.4" fill="#F8C300"/>',
  TM: () => r(0, 0, 24, 16, '#00843D') + r(3, 0, 3.2, 16, '#D22630') + '<circle cx="10.5" cy="4.8" r="1.8" fill="#fff"/><circle cx="11.2" cy="4.8" r="1.5" fill="#00843D"/>',
  MN: () => v3('#C4272F', '#015197', '#C4272F') + r(3.2, 4, 2, 8, '#F9CF02'),
  VE: () => h3('#FFCC00', '#00247D', '#CF142B') + '<circle cx="12" cy="8" r="0.8" fill="#fff"/><circle cx="9.6" cy="8.4" r="0.7" fill="#fff"/><circle cx="14.4" cy="8.4" r="0.7" fill="#fff"/>',
  EC: () => r(0, 0, 24, 8, '#FFDD00') + r(0, 8, 24, 4, '#034EA2') + r(0, 12, 24, 4, '#ED1C24') + '<circle cx="12" cy="8" r="1.8" fill="#8B5A2B"/>',
  BO: () => h3('#D52B1E', '#F9E300', '#007934'),
  PY: () => h3('#D52B1E', '#FFFFFF', '#0038A8') + '<circle cx="12" cy="8" r="1.5" fill="#FCD116"/>',
  UY: () => {
    let s = r(0, 0, 24, 16, '#FFFFFF');
    for (let i = 1; i < 9; i += 2) s += r(0, i * 1.78, 24, 1.78, '#0038A8');
    s += r(0, 0, 9.6, 8.8, '#FFFFFF') + '<circle cx="4.8" cy="4.4" r="2.3" fill="#FCD116"/>';
    return s;
  },
  CR: () => r(0, 0, 24, 2.7, '#002B7F') + r(0, 2.7, 24, 2.7, '#FFFFFF') + r(0, 5.4, 24, 5.2, '#CE1126') + r(0, 10.6, 24, 2.7, '#FFFFFF') + r(0, 13.3, 24, 2.7, '#002B7F'),
  PA: () => r(0, 0, 12, 8, '#FFFFFF') + r(12, 0, 12, 8, '#D21034') + r(0, 8, 12, 8, '#005293') + r(12, 8, 12, 8, '#FFFFFF') + star5(6, 4, 2, '#005293') + star5(18, 12, 2, '#D21034'),
  DO: () => r(0, 0, 10.5, 6.6, '#002D62') + r(13.5, 0, 10.5, 6.6, '#CE1126') + r(0, 9.4, 10.5, 6.6, '#CE1126') + r(13.5, 9.4, 10.5, 6.6, '#002D62') + r(10.5, 0, 3, 16, '#FFFFFF') + r(0, 6.6, 24, 2.8, '#FFFFFF') + '<circle cx="12" cy="8" r="1.4" fill="#006600"/>',
  CU: () => r(0, 0, 24, 3.2, '#002A8F') + r(0, 3.2, 24, 3.2, '#FFFFFF') + r(0, 6.4, 24, 3.2, '#002A8F') + r(0, 9.6, 24, 3.2, '#FFFFFF') + r(0, 12.8, 24, 3.2, '#002A8F') + '<polygon points="0,0 11,8 0,16" fill="#CF142B"/>' + star5(4, 8, 1.8, '#FFFFFF'),
  GT: () => v3('#4997D0', '#FFFFFF', '#4997D0') + '<circle cx="12" cy="8" r="1.7" fill="#5D9B52"/>',
  HN: () => h3('#00BCE4', '#FFFFFF', '#00BCE4') + '<circle cx="12" cy="8" r="0.8" fill="#00BCE4"/><circle cx="9.6" cy="7.3" r="0.6" fill="#00BCE4"/><circle cx="14.4" cy="7.3" r="0.6" fill="#00BCE4"/>',
  SV: () => h3('#0047AB', '#FFFFFF', '#0047AB') + '<circle cx="12" cy="8" r="1.5" fill="#D4AF37"/>',
  NI: () => h3('#0067C6', '#FFFFFF', '#0067C6') + '<polygon points="12,6.4 13.6,9.4 10.4,9.4" fill="#D4AF37"/>',
  JM: () => r(0, 0, 24, 16, '#009B3A') + '<polygon points="0,0 10.2,8 0,16" fill="#111111"/><polygon points="24,0 13.8,8 24,16" fill="#111111"/><path d="M0 0l24 16M24 0L0 16" stroke="#FED100" stroke-width="2.4"/>',
  AL: () => r(0, 0, 24, 16, '#E41E20') + '<rect x="10" y="5" width="4" height="6" rx="1" fill="#111111"/><polygon points="8,6 10,8 8,10" fill="#111111"/><polygon points="16,6 14,8 16,10" fill="#111111"/>',
  MK: () => r(0, 0, 24, 16, '#D20000') + '<path d="M0 0l24 16M24 0L0 16M12 0v16M0 8h24" stroke="#FFE600" stroke-width="1.6"/><circle cx="12" cy="8" r="2.8" fill="#FFE600"/>',
  BA: () => r(0, 0, 24, 16, '#002395') + '<polygon points="6,0 19,0 19,16" fill="#FECB00"/>',
  ME: () => r(0, 0, 24, 16, '#C40308') + '<rect x="0.8" y="0.8" width="22.4" height="14.4" fill="none" stroke="#D4AF37" stroke-width="1.2"/><circle cx="12" cy="8" r="2.4" fill="#D4AF37"/>',
  SI: () => h3('#FFFFFF', '#005CE6', '#FF0000') + '<rect x="4.5" y="4" width="2.8" height="3.2" rx="0.6" fill="#005CE6" stroke="#fff" stroke-width="0.4"/>',
  CY: () => r(0, 0, 24, 16, '#FFFFFF') + '<ellipse cx="12" cy="7.5" rx="4.5" ry="2.5" fill="#D57800"/><path d="M8 11.8q4 1.6 8 0" fill="none" stroke="#4E5B31" stroke-width="1"/>',
  MT: () => r(0, 0, 12, 16, '#FFFFFF') + r(12, 0, 12, 16, '#CF142B') + r(2.2, 2.2, 2.4, 2.4, '#B5B5B5'),
  LU: () => h3('#EF3340', '#FFFFFF', '#00A3E0'),
  XK: () => r(0, 0, 24, 16, '#244AA5') + '<polygon points="10.2,5.6 13.8,5.6 14.5,9.8 11.4,11.6 9.5,9" fill="#D0A650"/>',
  KE: () => r(0, 0, 24, 4.8, '#111111') + r(0, 5.6, 24, 4.8, '#BB0000') + r(0, 11.2, 24, 4.8, '#006600') + r(0, 4.8, 24, 0.8, '#FFFFFF') + r(0, 10.4, 24, 0.8, '#FFFFFF') + '<ellipse cx="12" cy="8" rx="1.8" ry="3.6" fill="#BB0000" stroke="#fff" stroke-width="0.5"/>',
  GH: () => h3('#CE1126', '#FCD116', '#006B3F') + star5(12, 8, 2, '#111111'),
  ET: () => h3('#078930', '#FCDD09', '#DA121A') + '<circle cx="12" cy="8" r="2.8" fill="#0F47AF"/><circle cx="12" cy="8" r="1.4" fill="none" stroke="#FCDD09" stroke-width="0.6"/>',
  CM: () => v3('#007A5E', '#CE1126', '#FCD116') + star5(12, 8, 2, '#FCD116'),
  CI: () => v3('#F77F00', '#FFFFFF', '#009E60'),
  SN: () => v3('#00853F', '#FDEF42', '#E31B23') + star5(12, 8, 2, '#00853F'),
  TZ: () => r(0, 0, 24, 16, '#1EB53A') + '<polygon points="0,16 24,0 24,16" fill="#00A3DD"/><path d="M0 16L24 0" stroke="#FCD116" stroke-width="4.4"/><path d="M0 16L24 0" stroke="#111111" stroke-width="2.6"/>',
  UG: () => r(0, 0, 24, 2.7, '#111111') + r(0, 2.7, 24, 2.7, '#FCDC04') + r(0, 5.4, 24, 2.7, '#D90000') + r(0, 8.1, 24, 2.7, '#111111') + r(0, 10.8, 24, 2.7, '#FCDC04') + r(0, 13.5, 24, 2.5, '#D90000') + '<circle cx="12" cy="8" r="2.4" fill="#FFFFFF"/>',
  SD: () => h3('#D21034', '#FFFFFF', '#111111') + '<polygon points="0,0 9.5,8 0,16" fill="#007229"/>',
  AF: () => v3('#111111', '#BF0000', '#009900') + '<circle cx="12" cy="8" r="2.2" fill="#FFFFFF"/>',
  KH: () => r(0, 0, 24, 4, '#032EA1') + r(0, 4, 24, 8, '#E00025') + r(0, 12, 24, 4, '#032EA1') + '<polygon points="9,10.5 10.5,6.5 12,5.5 13.5,6.5 15,10.5" fill="#FFFFFF"/>',
  MM: () => h3('#FECB00', '#34B233', '#EA2839') + star5(12, 8, 3.6, '#FFFFFF'),
  LA: () => r(0, 0, 24, 4, '#CE1126') + r(0, 4, 24, 8, '#002868') + r(0, 12, 24, 4, '#CE1126') + '<circle cx="12" cy="8" r="3" fill="#FFFFFF"/>',
  XE: () => r(0, 0, 24, 16, '#FFFFFF') + r(10.2, 0, 3.6, 16, '#CE1124') + r(0, 6.2, 24, 3.6, '#CE1124'),
  XS: () =>
    r(0, 0, 24, 16, '#005EB8') +
    '<path d="M0 0l24 16M24 0L0 16" stroke="#FFFFFF" stroke-width="3.2"/>',
  XW: () =>
    h2('#FFFFFF', '#00AB39') +
    '<path d="M7 11.5c1-2.5 3-4.5 5.5-4.5 2 0 3.2.8 4.2 1.8l1.3-.8-.5 2 1.3 1-2.3.5c-.8 1-2 1.5-3.5 1.5l-1.5 1-1.2-1.2-2.5.4z" fill="#D30731"/>',
  EU: () => {
    let s = r(0, 0, 24, 16, '#003399');
    for (let i = 0; i < 12; i++) {
      const a = (i * Math.PI) / 6;
      s += `<circle cx="${(12 + 5 * Math.cos(a)).toFixed(1)}" cy="${(8 + 5 * Math.sin(a)).toFixed(1)}" r="0.65" fill="#FFCC00"/>`;
    }
    return s;
  },
  XX: () =>
    r(0, 0, 24, 16, '#334e68') +
    '<circle cx="12" cy="8" r="4.8" fill="none" stroke="#9fb3c8" stroke-width="1.2"/>' +
    '<path d="M7.5 8h9M12 3.2v9.6" stroke="#9fb3c8" stroke-width="1"/>',
  XI: () =>
    r(0, 0, 24, 16, '#334e68') +
    '<circle cx="12" cy="8" r="4.8" fill="none" stroke="#9fb3c8" stroke-width="1.2"/>' +
    '<path d="M7.5 8h9M12 3.2v9.6" stroke="#9fb3c8" stroke-width="1"/>',
};

const CODE_RE = /^[A-Z]{2}$/;

export function flagSvg(code) {
  const iso = String(code || '').trim().toUpperCase();
  if (!CODE_RE.test(iso)) return '';
  const body = FLAGS[iso]
    ? FLAGS[iso]()
    : `${r(0, 0, 24, 16, '#3d4652')}<text x="12" y="11.5" text-anchor="middle" fill="#ffffff" font-size="8.2" font-weight="800" font-family="system-ui,sans-serif">${iso}</text>`;
  return `<svg class="country-flag" viewBox="0 0 24 16" width="20" height="14" role="img" aria-label="${iso}"><title>${iso}</title>${body}</svg>`;
}
