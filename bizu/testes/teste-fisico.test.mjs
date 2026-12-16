// Regras do Teste Físico (bizu/ferramentas/teste-fisico.js). Uso, na raiz do repositório: node --test bizu/testes/
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const pasta = fileURLToPath(new URL('../ferramentas/', import.meta.url));
const J = JSON.parse(fs.readFileSync(pasta + 'teste-fisico.json', 'utf8'));
const D = { tabelas: J.tabelas.map(({ sexo, linha, provas }) => ({ sexo, linha, provas })), conceitos: J.conceitos };
const el = () => ({ textContent: '', value: '', hidden: false, checked: true, addEventListener() {}, setAttribute() {}, querySelector: el, querySelectorAll: () => [] });
const janela = {};
vm.runInContext(fs.readFileSync(pasta + 'teste-fisico.js', 'utf8'), vm.createContext({
  window: janela, Intl,
  document: { getElementById: (i) => i === 'tf-dados' ? { textContent: JSON.stringify(D) } : el() },
}));
const { avalia, segundos } = janela.bzTaf;
const ANEXO = { A: ['masculino', 'LEMB'], B: ['feminino', 'LEMB'], C: ['masculino', 'LEMS_LEMC_LEMCT'], D: ['feminino', 'LEMS_LEMC_LEMCT'] };
const perfil = (anexo, idade, padrao = 'PBD', pista = true) => ({ sexo: ANEXO[anexo][0], linha: ANEXO[anexo][1], idade, padrao, pista });
const eq = (a, b, m) => assert.deepEqual(JSON.parse(JSON.stringify(a)), b, m); // arrays vêm de outro contexto (vm)
const valor = (p, v) => p === 'ppm' ? segundos(v) : v;

// os 3 casos conferidos pela Júlia contra o PDF oficial (casos_de_teste do JSON)
for (const c of J.casos_de_teste) test(c.nome, () => {
  const r = avalia(perfil(c.anexo, c.idade, c.padrao), Object.fromEntries(c.provas.map((p) => [p.prova, valor(p.prova, p.resultado)])));
  eq(r.provas.map((p) => p.id), c.provas.map((p) => p.prova), 'provas que valem para o perfil');
  for (const p of c.provas) {
    const q = r.provas.find((x) => x.id === p.prova);
    assert.equal(q.conceito, p.conceito, p.prova + ' conceito');
    assert.equal(q.suficiente ? 'S' : 'NS', p.suficiencia, p.prova + ' suficiência');
    assert.equal(q.minimo, valor(p.prova, p.minimo), p.prova + ' mínimo');
  }
  assert.equal(r.conceito, c.conceito_global);
  assert.equal(r.suficiente ? 'S' : 'NS', c.suficiencia_global);
});

test('provas por perfil: pista só na linha bélica, PAD ou PED, até 39 anos e se a pessoa faz', () => {
  const ids = (o) => avalia(o, {}).provas.map((p) => p.id).join(' ');
  assert.equal(ids(perfil('A', 39, 'PAD')), 'corrida_12min_m flexao_bracos abdominal_supra barra_fixa ppm');
  assert.equal(ids(perfil('A', 40, 'PED')), 'corrida_12min_m flexao_bracos abdominal_supra barra_fixa');
  assert.equal(ids(perfil('A', 24, 'PBD')), 'corrida_12min_m flexao_bracos abdominal_supra barra_fixa');
  assert.equal(ids(perfil('A', 24, 'PAD', false)), 'corrida_12min_m flexao_bracos abdominal_supra barra_fixa');
  assert.equal(ids(perfil('C', 24, 'PAD')), 'corrida_12min_m flexao_bracos abdominal_supra');
  assert.equal(ids(perfil('B', 50, 'PAD')), 'corrida_12min_m flexao_bracos abdominal_supra');
  assert.equal(ids(perfil('A', 66)), '');
});

test('conceito global é o menor; um NS deixa o global NS; faltando prova não há global', () => {
  const o = perfil('A', 24, 'PAD', false);
  const r = avalia(o, { corrida_12min_m: 3300, flexao_bracos: 41, abdominal_supra: 79, barra_fixa: 7 });
  eq([r.conceito, r.suficiente], ['R', false]);
  eq(r.provas.map((p) => p.conceito), ['E', 'E', 'E', 'R']);
  const f = avalia(o, { corrida_12min_m: 3300 });
  eq([f.completo, f.conceito, f.suficiente, f.falta.length], [false, null, null, 3]);
});

test('limites de cada conceito (anexo A, 22 a 25 anos, corrida)', () => {
  const c = (v, padrao = 'PBD') => avalia(perfil('A', 22, padrao, false), { corrida_12min_m: v }).provas[0];
  eq([2699, 2700, 2849, 2850, 3099, 3100, 3249, 3250].map((v) => c(v).conceito), ['I', 'R', 'R', 'B', 'B', 'MB', 'MB', 'E']);
  eq([c(2700).suficiente, c(2849, 'PAD').suficiente, c(2850, 'PAD').suficiente, c(3099, 'PED').suficiente, c(3100, 'PED').suficiente], [true, false, true, false, true]);
});

test('barra fixa de 40 a 49: só suficiência; mulher em segundos de sustentação', () => {
  const h = avalia(perfil('A', 44, 'PAD'), { barra_fixa: 2 }).provas.find((p) => p.id === 'barra_fixa');
  eq([h.conceito, h.suficiente, h.segundos, h.minimo], [null, true, false, 2]);
  const m = avalia(perfil('B', 47, 'PAD'), { barra_fixa: 29 }).provas.find((p) => p.id === 'barra_fixa');
  eq([m.conceito, m.suficiente, m.segundos, m.minimo], [null, false, true, 30]);
  const g = avalia(perfil('A', 44, 'PBD'), { corrida_12min_m: 2600, flexao_bracos: 25, abdominal_supra: 53, barra_fixa: 2 });
  eq([g.conceito, g.suficiente], ['MB', true]);
});

test('pista: tempo máximo por padrão e tempo digitado', () => {
  const p = (t, padrao) => avalia(perfil('B', 30, padrao), { ppm: segundos(t) }).provas.find((x) => x.id === 'ppm').suficiente;
  eq([p('6:50', 'PAD'), p('6:51', 'PAD'), p('6:20', 'PED'), p('6:21', 'PED')], [true, false, true, false]);
  eq(['5:30', '05:30', '5.30', '5,30', '5 30', '530', '0530'].map(segundos), Array(7).fill(330));
  assert.ok(Number.isNaN(segundos('5:75')) && Number.isNaN(segundos('abc')));
});

test('PED só na linha bélica: nas outras vale o PAD', () => {
  const r = avalia(perfil('D', 35, 'PED'), { flexao_bracos: 10 });
  assert.equal(r.provas.find((p) => p.id === 'flexao_bracos').minimo, 10);
});

// Aeronáutica (TACF, NSCA 54-3/2026): os 3 casos de J.aeronautica.casos_de_teste (15/12/2026)
const A = J.aeronautica, so4 = (p) => Object.fromEntries(Object.entries(p).filter(([k]) => k !== 'andar_4800m'));
const FAB = { conceitos: A.conceitos, tabelas: Object.fromEntries(A.tabelas.map((t) => [t.sexo, so4(t.provas)])),
  pontos: { masculino: so4(A.pontos.masculino), feminino: so4(A.pontos.feminino) } };
const jf = {};
vm.runInContext(fs.readFileSync(pasta + 'teste-fisico-fab.js', 'utf8'), vm.createContext({
  window: jf, document: { getElementById: () => ({ textContent: JSON.stringify({ fab: FAB }) }) } }));
for (const c of A.casos_de_teste) test('Aeronáutica: ' + c.nome, () => {
  const r = jf.bzTacf.avalia({ sexo: c.sexo, idade: c.idade, estatura: c.estatura_cm }, Object.fromEntries(c.provas.map((p) => [p.prova, p.resultado])));
  eq(r.provas.map((p) => [p.conceito, p.pontos / 10]), c.provas.map((p) => [p.conceito, p.pontos]));
  assert.equal(r.grau / 10, c.grau_final);
  assert.equal(r.conceito, c.conceito_global);
  assert.equal(r.apto, c.apreciacao === 'Apto');
});
test('Aeronáutica: flexão com joelhos tem só conceito; sem grau final', () => {
  const r = jf.bzTacf.avalia({ sexo: 'feminino', idade: 25, estatura: 164, joelhos: true }, { cintura_cm: 84, flexao_bracos: 30, abdominal: 40, corrida_12min_m: 2000 });
  assert.equal(r.provas[1].conceito, 'B'); assert.equal(r.provas[1].pontos, null);
  assert.equal(r.grau, null); assert.equal(r.apto, null); assert.equal(r.semPontos, true);
});
test('Aeronáutica: grau abaixo de 20 sem nenhum I é não apto', () => {
  const r = jf.bzTacf.avalia({ sexo: 'masculino', idade: 25, estatura: 175 }, { cintura_cm: 98.5, flexao_bracos: 22, abdominal: 37, corrida_12min_m: 2130 });
  assert.ok(r.provas.every((p) => p.conceito === 'S'));
  if (r.grau < 200) { assert.equal(r.apto, false); assert.equal(r.conceito, 'I'); } else assert.equal(r.apto, true);
});
