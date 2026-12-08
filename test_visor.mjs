// Navegación del visor: node --test test_visor.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { resolverPar, eventosEntre } from './mapa.js';

const vs = ['20241215', '20250115', '20250215', '20260115', '20260215'].map(l => ({ id: 'v' + l, lote: l + '.csv' }));
const atajos = [{ id: 'cierre', origen: 'v20241215', destino: 'v20250115' }, { id: 'reapertura', origen: 'v20260115', destino: 'v20260215' }];
const par = q => { const r = resolverPar(vs, atajos, new URLSearchParams(q)); return [r.a.lote.slice(0, 8), r.b.lote.slice(0, 8), r.atajo, !!r.aviso]; };

test('sin parámetros abre el primer atajo', () => assert.deepEqual(par(''), ['20241215', '20250115', 'cierre', false]));
test('atajo por nombre', () => assert.deepEqual(par('atajo=reapertura'), ['20260115', '20260215', 'reapertura', false]));
test('par libre no consecutivo', () => assert.deepEqual(par('a=20250115&b=20260215'), ['20250115', '20260215', null, false]));
test('par que coincide con un atajo lo marca', () => assert.deepEqual(par('a=20260115&b=20260215'), ['20260115', '20260215', 'reapertura', false]));
test('orden invertido vuelve al defecto con aviso', () => assert.deepEqual(par('a=20260215&b=20250115'), ['20241215', '20250115', 'cierre', true]));
test('fecha inexistente avisa', () => assert.deepEqual(par('a=19990101&b=20250115'), ['20241215', '20250115', 'cierre', true]));
test('eventos entre dos fechas', () => {
  const caso = { eventos: [{ fecha: '2025-01-02' }, { fecha: '2026-01-25' }] };
  assert.equal(eventosEntre(caso, vs[0], vs[1]).length, 1);
  assert.equal(eventosEntre(caso, vs[1], vs[3]).length, 0);
  assert.equal(eventosEntre(caso, vs[0], vs[4]).length, 2);
});
