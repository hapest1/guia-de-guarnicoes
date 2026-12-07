// A busca de guarnição (busca-guarnicao.js) sobre os dados de verdade (comparar-dados.js).
// Uso, na raiz do repositório: node --test bizu/testes/
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const raiz = fileURLToPath(new URL('../../', import.meta.url));
const janela = {};
const ctx = vm.createContext({ window: janela, document: { readyState: 'complete', querySelectorAll: () => [] }, location: {} });
vm.runInContext(fs.readFileSync(raiz + 'comparar-dados.js', 'utf8'), ctx);
vm.runInContext(fs.readFileSync(raiz + 'busca-guarnicao.js', 'utf8'), ctx);
const B = janela.buscaGuarnicao, CMP = janela.CMP;
// os resultados nascem noutro contexto (vm): Array.from traz para este, senão o deepEqual estranha
const slugs = (q, n) => Array.from(B.buscar(q, n), (r) => r.g.s);
const sugere = (q, b = B) => Array.from(b.sugerir(q), (g) => g.s);
const todos = (q) => slugs(q, 999);

test('o nome da cidade vem antes de qualquer outra coisa', () => {
  assert.equal(slugs('manaus')[0], 'manaus-am');
  assert.equal(slugs('Manaus AM')[0], 'manaus-am');
  assert.equal(slugs('porto al')[0], 'porto-alegre-rs');
  assert.equal(slugs('janeiro')[0], 'rio-de-janeiro-rj');
  const rio = todos('rio');
  assert.ok(rio.indexOf('rio-de-janeiro-rj') < 6 && rio.indexOf('rio-branco-ac') < 6, 'cidades que começam com "rio" vêm primeiro');
  assert.ok(rio.indexOf('rio-branco-ac') < rio.indexOf('niteroi-rj'), 'o nome vem antes do estado');
});

test('"sp" traz só São Paulo (estado), e não "hospital"', () => {
  const sp = todos('sp');
  assert.ok(sp.length >= 10 && sp.length < 30, 'achei ' + sp.length);
  assert.ok(sp.every((s) => s.endsWith('-sp')), sp.filter((s) => !s.endsWith('-sp')).join(','));
  assert.ok(!sp.includes('manaus-am'));
});

test('sigla da OM casa como palavra inteira: "1º BIS" é Manaus, e não 61º ou 11º BIS', () => {
  const r = B.buscar('1º BIS', 999);
  assert.equal(r[0].g.s, 'manaus-am');
  assert.equal(r[0].om, '1º BIS (Amv)');
  const s = r.map((x) => x.g.s);
  assert.ok(!s.includes('cruzeiro-do-sul-ac'), '61º BIS não é 1º BIS');
  assert.deepEqual(Array.from(s), ['manaus-am'], 'nem cidade que só tem um "1º" e um BIS separados');
  assert.ok(todos('61 bis').includes('cruzeiro-do-sul-ac'));
});

test('as OM da tabela da ficha entram na busca (BAvEx, 2º Gpt E, CIGS)', () => {
  assert.ok(slugs('BAvEx').includes('manaus-am'));
  assert.equal(slugs('4º BAvEx')[0], 'manaus-am');
  assert.ok(slugs('2º Gpt E').includes('manaus-am'));
  assert.equal(slugs('cigs')[0], 'manaus-am');
  assert.ok(slugs('18 rc mec').includes('boa-vista-rr'));
  assert.ok(slugs('rc me').includes('boa-vista-rr'), 'a última palavra pode estar pela metade');
});

test('apelidos: BH, POA, Sampa, CMPA, CMRJ', () => {
  assert.equal(slugs('BH')[0], 'belo-horizonte-mg');
  assert.equal(slugs('poa')[0], 'porto-alegre-rs');
  assert.equal(slugs('Sampa')[0], 'sao-paulo-sp');
  assert.equal(B.buscar('CMPA')[0].g.s, 'porto-alegre-rs');
  assert.equal(B.buscar('CMPA')[0].om, 'Colégio Militar de Porto Alegre');
  assert.equal(slugs('cmrj')[0], 'rio-de-janeiro-rj');
});

test('todo apelido aponta para uma ficha que existe; colégio militar só onde a ficha lista o colégio', () => {
  const por = Object.fromEntries(CMP.map((g) => [g.s, g]));
  const fonte = fs.readFileSync(raiz + 'busca-guarnicao.js', 'utf8');
  const bloco = fonte.slice(fonte.indexOf('var APELIDOS={'), fonte.indexOf('};', fonte.indexOf('var APELIDOS={')));
  const pares = [...bloco.matchAll(/(\w+):\['([a-z0-9-]+)'(?:,'([^']+)')?\]/g)];
  assert.ok(pares.length >= 20);
  for (const [, apelido, slug, om] of pares) {
    assert.ok(por[slug], apelido + ' -> ' + slug + ' não existe');
    if (om) assert.ok(por[slug].om.includes(om), apelido + ': a ficha de ' + slug + ' não lista "' + om + '"');
  }
});

test('Comando e estado continuam valendo; a sede do Comando vem primeiro', () => {
  const cma = todos('cma');
  assert.equal(cma[0], 'manaus-am');
  assert.ok(cma.length > 20);
  assert.ok(todos('roraima').includes('boa-vista-rr'));
  assert.ok(todos('bis roraima').includes('boa-vista-rr'), 'termos de campos diferentes');
});

test('sem resultado: "você quis dizer" com o nome parecido', () => {
  assert.deepEqual(slugs('manuas'), []);
  assert.equal(B.sugerir('manuas')[0].s, 'manaus-am');
  assert.equal(B.sugerir('porto alegri')[0].s, 'porto-alegre-rs');
  assert.equal(B.sugerir('tabatnga')[0].s, 'tabatinga-am');
  assert.deepEqual(sugere('xyzxyz'), []);
  assert.deepEqual(sugere('zz'), []);
});

test('a mesma busca serve para outra lista (os cartões da lista de guarnições)', () => {
  const lista = B.criar([
    { i: 0, s: 'manaus-am', c: 'Manaus', uf: 'AM', om: ['1º BIS (Amv)', 'CIGS'], txt: 'manaus am amazonas norte cma hospital de area' },
    { i: 1, s: 'cruzeiro-do-sul-ac', c: 'Cruzeiro do Sul', uf: 'AC', om: ['Cmdo Fron Juruá / 61º BIS'], txt: 'cruzeiro do sul ac acre norte cma' },
    { i: 2, s: 'sao-paulo-sp', c: 'São Paulo', uf: 'SP', om: [], txt: 'sao paulo sp sudeste cmse' },
  ]);
  assert.deepEqual(Array.from(lista.buscar('1 bis'), (r) => r.g.i), [0]);
  assert.deepEqual(Array.from(lista.buscar('sp'), (r) => r.g.i), [2]);
  assert.deepEqual(Array.from(lista.buscar('acre'), (r) => r.g.i), [1]);
  assert.deepEqual(Array.from(lista.buscar('cma'), (r) => r.g.i).sort(), [0, 1]);
  assert.equal(lista.sugerir('manau')[0].i, 0);
});
