// Cartografía compartida por el visor y la presentación. Sin dependencias externas.
const NS = 'http://www.w3.org/2000/svg';
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const MESES_LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const KY = 111195;

export const clave = lote => lote.slice(0, 8);
export const fecha = lote => `${+lote.slice(6, 8)} ${MESES[+lote.slice(4, 6) - 1]} ${lote.slice(0, 4)}`;
export const mesLargo = lote => `${MESES_LARGOS[+lote.slice(4, 6) - 1]} de ${lote.slice(0, 4)}`;
export const mes = lote => `${MESES[+lote.slice(4, 6) - 1]} ${lote.slice(0, 4)}`;
export const fechaISO = iso => { const [y, m, d] = iso.split('-'); return `${+d} ${MESES[m - 1]} ${y}`; };
export const fechaLarga = iso => { const [y, m, d] = iso.split('-'); return `${+d} de ${MESES_LARGOS[m - 1]} de ${y}`; };
export const metros = m => m >= 995 ? `${(m / 1000).toLocaleString('es-MX', { maximumFractionDigits: 1 })} km` : `${Math.round(m)} m`;
export const entero = n => Number(n).toLocaleString('es-MX');
export const lineas = g => !g ? [] : g.type === 'LineString' ? [g.coordinates] : g.type === 'MultiLineString' ? g.coordinates : [];
const instante = s => new Date(String(s).replace(' ', 'T'));
export const horaLocal = s => instante(s).toLocaleTimeString('es-MX', { timeZone: 'America/Hermosillo', hour: '2-digit', minute: '2-digit', hour12: false });

export function el(tag, attrs = {}, ...children) {
  const svg = ['svg', 'g', 'path', 'circle', 'line', 'rect', 'text', 'tspan', 'title', 'pattern', 'defs', 'polygon'].includes(tag);
  const e = svg ? document.createElementNS(NS, tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === false || v == null) continue;
    if (k === 'text') e.textContent = v; else e.setAttribute(k, v === true ? '' : v);
  }
  e.append(...children.filter(c => c != null));
  return e;
}

/** Comparación exportada para un par (consecutiva en gold o calculada al exportar). */
export function comparacion(datos, a, b) {
  return datos.comparaciones.find(c => c.origen === a.id && c.destino === b.id);
}

/** Intervalo medio entre posiciones de una pasada, en segundos. */
export function cadencia(pasada) {
  return pasada.puntos > 1 ? (instante(pasada.fin) - instante(pasada.inicio)) / 1000 / (pasada.puntos - 1) : null;
}

/**
 * Resuelve el par a mostrar desde la URL: ?atajo=cierre, ?a=20241215&b=20250115.
 * Devuelve {a, b, atajo, aviso}. Si la URL no describe un par válido usa el
 * primer atajo del caso o, sin atajos, el primer y el último mes.
 */
export function resolverPar(versiones, atajos, params) {
  const porClave = v => versiones.find(x => x.id === v || clave(x.lote) === v);
  const desdeAtajo = at => at && { a: versiones.find(v => v.id === at.origen), b: versiones.find(v => v.id === at.destino), atajo: at.id };
  const defecto = desdeAtajo(atajos[0]) || { a: versiones[0], b: versiones.at(-1), atajo: null };
  const pedido = params.get('atajo');
  if (pedido) {
    const at = atajos.find(x => x.id === pedido);
    return at ? { ...desdeAtajo(at), aviso: null } : { ...defecto, aviso: `No existe la comparación «${pedido}».` };
  }
  if (!params.has('a') && !params.has('b')) return { ...defecto, aviso: null };
  const a = porClave(params.get('a')), b = porClave(params.get('b'));
  if (!a || !b) return { ...defecto, aviso: 'Alguna de las fechas pedidas no tiene versión cargada.' };
  if (versiones.indexOf(a) >= versiones.indexOf(b)) return { ...defecto, aviso: 'La fecha de referencia debe ser anterior a la comparada.' };
  const at = atajos.find(x => x.origen === a.id && x.destino === b.id);
  return { a, b, atajo: at ? at.id : null, aviso: null };
}

/** Eventos del caso que ocurren entre dos versiones. */
export function eventosEntre(caso, a, b) {
  const iso = v => `${v.lote.slice(0, 4)}-${v.lote.slice(4, 6)}-${v.lote.slice(6, 8)}`;
  return caso.eventos.filter(e => iso(a) < e.fecha && e.fecha <= iso(b));
}

function limites(puntos) {
  const xs = puntos.map(p => p[0]), ys = puntos.map(p => p[1]);
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

/** Encuadre fijo para todo el caso: todas las versiones y el cruce. */
export function encuadre(datos, marco = 'corredor') {
  const cruce = datos.caso.cruce;
  if (marco === 'cruce' && cruce && cruce.lon != null) {
    const r = 420, dx = r / (KY * Math.cos(cruce.lat * Math.PI / 180)), dy = r / KY;
    return [cruce.lon - dx, cruce.lat - dy, cruce.lon + dx, cruce.lat + dy];
  }
  const puntos = datos.versiones.flatMap(v => lineas(v.geometria).flat());
  if (cruce && cruce.lon != null) puntos.push([cruce.lon, cruce.lat]);
  return limites(puntos);
}

export function proyeccion(bbox, w, h, margen = 28) {
  const [x0, y0, x1, y1] = bbox;
  const lat = (y0 + y1) / 2, kx = KY * Math.cos(lat * Math.PI / 180);
  const anchoM = Math.max(1, (x1 - x0) * kx), altoM = Math.max(1, (y1 - y0) * KY);
  const escala = Math.min((w - 2 * margen) / anchoM, (h - 2 * margen) / altoM); // px por metro
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const p = ([lon, lat2]) => [w / 2 + (lon - cx) * kx * escala, h / 2 - (lat2 - cy) * KY * escala];
  return { p, escala };
}

const d = (proy, linea) => linea.map((c, i) => (i ? 'L' : 'M') + proy.p(c).map(n => n.toFixed(1)).join(' ')).join('');
const trazar = (proy, geoms) => geoms.flatMap(lineas).map(l => d(proy, l)).join('');

function largoPx(proy, linea) {
  let s = 0;
  for (let i = 1; i < linea.length; i++) { const [a, b] = [proy.p(linea[i - 1]), proy.p(linea[i])]; s += Math.hypot(b[0] - a[0], b[1] - a[1]); }
  return s;
}

function puntoMedio(proy, linea) {
  const total = largoPx(proy, linea); let s = 0;
  for (let i = 1; i < linea.length; i++) {
    const [a, b] = [proy.p(linea[i - 1]), proy.p(linea[i])], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (s + l >= total / 2) { const t = (total / 2 - s) / (l || 1); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]; }
    s += l;
  }
  return proy.p(linea[0]);
}

function etiqueta(g, [x, y], texto, clase, w, h, evitar) {
  const ancho = texto.length * 8.2 + 14;
  const tx = Math.min(Math.max(x + 12, 4), w - ancho - 4);
  let ty = Math.min(Math.max(y - 14, 4), h - 26);
  if (evitar && Math.abs(evitar.ty - ty) < 26 && tx < evitar.tx + evitar.ancho && evitar.tx < tx + ancho) ty = evitar.ty + (ty >= evitar.ty ? 28 : -28);
  g.append(el('g', { class: `rotulo ${clase}` },
    el('line', { x1: x, y1: y, x2: tx + 2, y2: ty + 11 }),
    el('rect', { x: tx, y: ty, width: ancho, height: 22, rx: 3 }),
    el('text', { x: tx + 7, y: ty + 15.5, text: texto })));
  return { tx, ty, ancho };
}

function escalaGrafica(g, proy, w, h) {
  const opciones = [50, 100, 200, 250, 500, 1000];
  const m = opciones.find(o => o * proy.escala >= 70) || 1000, px = m * proy.escala;
  const x = w - px - 22, y = h - 22;
  g.append(el('g', { class: 'escala', 'aria-hidden': 'true' },
    el('rect', { x: x - 8, y: y - 22, width: px + 16, height: 30, rx: 3 }),
    el('path', { d: `M${x} ${y - 5}V${y}H${x + px}V${y - 5}` }),
    el('text', { x: x + px / 2, y: y - 9, 'text-anchor': 'middle', text: metros(m) }),
    el('g', { transform: `translate(${w - 30} 36)` },
      el('polygon', { points: '0,-16 7,6 0,1 -7,6' }),
      el('text', { y: 22, 'text-anchor': 'middle', text: 'N' }))));
}

/**
 * Dibuja el par en un <svg>. capas: conjunto de nombres activos
 * (calles, corredor, referencia, comparada, diferencias, posiciones).
 */
export function dibujarMapa(svg, datos, { a, b, w, h, marco = 'corredor', capas, rotulos = true, sintetico = false }) {
  capas = capas || new Set(['calles', 'corredor', 'referencia', 'comparada', 'diferencias', 'posiciones']);
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.replaceChildren();
  const proy = proyeccion(encuadre(datos, marco), w, h, marco === 'cruce' ? 8 : 34);
  const capa = (nombre, ...hijos) => { const g = el('g', { class: `capa capa-${nombre}`, 'data-capa': nombre }, ...hijos); if (!capas.has(nombre)) g.style.display = 'none'; svg.append(g); return g; };
  const tol = datos.tolerancia_m;
  const principales = datos.calles.features.filter(f => f.properties && f.properties.clase === 'principal').map(f => f.geometry);
  const locales = datos.calles.features.filter(f => !(f.properties && f.properties.clase === 'principal')).map(f => f.geometry);
  capa('calles',
    el('path', { class: 'calle-borde', d: trazar(proy, locales) }),
    el('path', { class: 'calle-borde principal', d: trazar(proy, principales) }),
    el('path', { class: 'calle', d: trazar(proy, locales) }),
    el('path', { class: 'calle principal', d: trazar(proy, principales) }));
  const comp = a && b ? comparacion(datos, a, b) : null;
  const dif = tipo => comp ? comp.diferencias.features.filter(f => f.properties.tipo === tipo) : [];
  if (a) capa('corredor', el('path', { class: 'corredor', d: trazar(proy, [a.geometria]), 'stroke-width': (2 * tol * proy.escala).toFixed(1) }));
  if (b) capa('diferencias', el('path', { class: 'añadido', d: trazar(proy, dif('añadido').map(f => f.geometry)) }));
  if (a) capa('referencia', el('path', { class: 'referencia', d: trazar(proy, [a.geometria]) }));
  if (b) capa('diferencias', el('path', { class: 'retirado-fondo', d: trazar(proy, dif('retirado').map(f => f.geometry)) }),
    el('path', { class: 'retirado', d: trazar(proy, dif('retirado').map(f => f.geometry)) }));
  if (b) capa('comparada', el('path', { class: 'comparada', d: trazar(proy, [b.geometria]) }));
  const puntos = (v, clase) => el('g', { class: clase }, ...v.pasadas.flatMap(p => lineas(p.geometria).flat()).map(c => { const [x, y] = proy.p(c); return el('circle', { cx: x.toFixed(1), cy: y.toFixed(1), r: 3.2 }); }));
  capa('posiciones', a ? puntos(a, 'pos-ref') : null, b ? puntos(b, 'pos-comp') : null);
  const sobre = el('g', { class: 'sobre' }); svg.append(sobre);
  const cruce = datos.caso.cruce;
  if (cruce && cruce.lon != null) {
    const [x, y] = proy.p([cruce.lon, cruce.lat]);
    sobre.append(el('g', { class: 'cruce' },
      el('circle', { cx: x, cy: y, r: 11 }), el('circle', { class: 'nucleo', cx: x, cy: y, r: 3.5 }),
      rotulos ? el('text', { x: x - 16, y: y + 4, 'text-anchor': 'end', text: cruce.nombre }) : null));
  }
  if (rotulos && comp) {
    const mayor = feats => feats.map(f => lineas(f.geometry)).flat().map(l => [l, largoPx(proy, l)]).sort((p, q) => q[1] - p[1])[0];
    const add = mayor(dif('añadido')), rem = mayor(dif('retirado'));
    const g = capa('diferencias');
    const primera = add && add[1] > 25 ? etiqueta(g, puntoMedio(proy, add[0]), `+ solo ${mes(b.lote)}`, 'r-añadido', w, h) : null;
    if (rem && rem[1] > 25) etiqueta(g, puntoMedio(proy, rem[0]), `− solo ${mes(a.lote)}`, 'r-retirado', w, h, primera);
  }
  escalaGrafica(sobre, proy, w, h);
  if (sintetico) sobre.append(el('text', { class: 'marca-sintetica', x: 14, y: 26, text: 'EJEMPLO SINTÉTICO · datos inventados' }));
  return proy;
}

/** Cronología con etapas, eventos, posiciones por mes y el par activo. */
export function dibujarCronologia(svg, datos, { a, b, w, h, barras = true }) {
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.replaceChildren();
  const vs = datos.versiones, caso = datos.caso;
  const t = s => Date.parse(s);
  const iso = v => `${v.lote.slice(0, 4)}-${v.lote.slice(4, 6)}-${v.lote.slice(6, 8)}`;
  const t0 = t(iso(vs[0])) - 12 * 864e5, t1 = t(iso(vs.at(-1))) + 12 * 864e5;
  const izq = 16, der = 16, x = s => izq + (t(s) - t0) / (t1 - t0) * (w - izq - der);
  const base = h - 24, alto = Math.max(10, base - 16);
  // Etapas: bandas entre eventos, rotuladas con el evento que las abre.
  const cortes = [t0, ...caso.eventos.map(e => t(e.fecha)), t1];
  const px = ms => izq + (ms - t0) / (t1 - t0) * (w - izq - der);
  for (let i = 0; i < cortes.length - 1; i++) {
    const xa = px(cortes[i]), xb = px(cortes[i + 1]), ultimo = i === cortes.length - 2;
    const ev = i ? caso.eventos[i - 1] : null;
    const texto = ev ? `${ev.nombre} · ${fechaISO(ev.fecha)}` : (caso.etapas[0] || '');
    svg.append(el('rect', { class: `etapa etapa-${i}`, x: xa, y: 0, width: Math.max(0, xb - xa), height: base }));
    if (texto.length * 6.6 < (i && ultimo ? xb - izq : xb - xa)) svg.append(el('text', { class: `etapa-nombre ${ev ? 'con-evento' : ''}`, x: ultimo && i ? xb - 2 : xa + 5, y: 11, 'text-anchor': ultimo && i ? 'end' : 'start', text: texto }));
  }
  const maxp = Math.max(...vs.map(v => +v.puntos));
  for (const v of vs) {
    const cx = x(iso(v)), activo = v === a ? 'a' : v === b ? 'b' : '';
    const hb = barras ? Math.max(3, (+v.puntos / maxp) * (alto - 14)) : 0;
    svg.append(el('g', { class: `mes ${activo ? 'mes-' + activo : ''}` },
      el('title', { text: `${fecha(v.lote)} · ${v.puntos} posiciones en ${v.trayectorias} pasadas` }),
      barras ? el('rect', { class: 'barra', x: cx - 5, y: base - hb, width: 10, height: hb }) : null,
      barras ? el('text', { class: 'conteo', x: cx, y: base - hb - 4, 'text-anchor': 'middle', text: activo ? `${activo.toUpperCase()} · ${v.puntos}` : v.puntos }) : null,
      el('line', { class: 'tick', x1: cx, x2: cx, y1: base, y2: base + 5 }),
      el('text', { class: 'mes-nombre', x: cx, y: base + 17, 'text-anchor': 'middle', text: MESES[+v.lote.slice(4, 6) - 1] + (v.lote.slice(4, 6) === '01' || v === vs[0] ? ' ' + v.lote.slice(2, 4) : '') })));
  }
  for (const e of caso.eventos) {
    const ex = x(e.fecha);
    svg.append(el('g', { class: 'evento' }, el('title', { text: `${e.nombre}, ${fechaISO(e.fecha)}` }),
      el('line', { x1: ex, x2: ex, y1: 0, y2: base })));
  }
  svg.append(el('line', { class: 'eje', x1: izq, x2: w - der, y1: base, y2: base }));
}
