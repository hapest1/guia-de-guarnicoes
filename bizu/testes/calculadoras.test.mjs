// Contas das 5 calculadoras de carreira (bizu/calculadoras.py). Uso, na raiz do repositório: node --test bizu/testes/
// Os casos vêm dos próprios JSON (casos_teste), conferidos contra os .md da pesquisa.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const pasta = fileURLToPath(new URL('../ferramentas/', import.meta.url));
const ler = (n) => JSON.parse(fs.readFileSync(pasta + n, 'utf8'));
const K = (j) => Object.fromEntries(j.constantes.map((c) => [c.nome, c.valor]));
const el = () => ({ textContent: '', value: '', hidden: false, checked: false, className: '', selectedOptions: [{ hasAttribute: () => false, getAttribute: () => '50' }],
  addEventListener() {}, setAttribute() {} });

function carrega(js, id, D) {
  const janela = {};
  const ctx = vm.createContext({ window: janela, Intl, Date, Math,
    document: { getElementById: (i) => i === id ? { textContent: JSON.stringify(D) } : el(), createElement: el, body: { appendChild() {} } },
    bzPosto: { liga() {} }, location: {}, navigator: {}, matchMedia: () => ({ matches: false }) });
  vm.runInContext(fs.readFileSync(pasta + 'calc-comum.js', 'utf8'), ctx);
  vm.runInContext(fs.readFileSync(pasta + js, 'utf8'), ctx);
  return janela;
}
const cent = (v) => Math.round(v * 100);

test('previsão de reserva: casos do JSON', () => {
  const J = ler('previsao-reserva.json'), k = K(J);
  const D = { lei: k.data_publicacao_lei_13954, dias_ano: k.dias_por_ano, base: k.anos_base_transicao, pedagio: k.pedagio_sobre_tempo_que_falta,
    atividade_a: k.atividade_militar_classe_A, atividade_b: k.atividade_militar_classe_B, transicao_inicial: k.atividade_militar_transicao_inicial,
    acrescimo_meses: k.acrescimo_meses_por_ano_classe_A_desde_2021, servico_novo: k.anos_servico_minimo_novo };
  const w = carrega('previsao-reserva.js', 'pr-dados', D), C = w.bzCalc;
  for (const c of J.casos_teste) {
    const e = c.entrada, s = c.saida;
    const r = w.bzReserva({ praca: C.dia(e.praca), nasc: C.dia(e.nasc), classe: e.classe, idade: e.idade_lim, antes: 0, depois: 0 });
    if ('T0_dias' in s) {
      assert.equal(r.T0, s.T0_dias, c.nome + ' T0');
      assert.equal(r.falta, s.falta_dias, c.nome + ' falta');
      assert.equal(r.pedagio, s.pedagio_dias, c.nome + ' pedágio');
    }
    assert.equal(C.iso(r.tempo), s.data_tempo_servico, c.nome + ' tempo de serviço');
    assert.equal(C.iso(r.pedido), s.data_a_pedido, c.nome + ' a pedido');
    assert.equal(r.atividade, s.atividade_na_data_dias, c.nome + ' atividade');
    assert.equal(r.exigida, s.atividade_exigida_dias, c.nome + ' exigida');
    assert.equal(C.iso(r.idade), s.data_idade_limite, c.nome + ' idade-limite');
    assert.equal(r.primeiro === 'idade' ? 'idade-limite (de ofício, soldo integral)' : 'pedido de reserva', s.o_que_vem_primeiro, c.nome);
  }
  // 30 anos de serviço em 17/12/2019: direito assegurado
  assert.equal(w.bzReserva({ praca: C.dia('1989-12-01'), nasc: C.dia('1970-01-01'), classe: 'A', idade: 63, antes: 0, depois: 0 }).assegurado, true);
  // acréscimo depois da lei antecipa a data do tempo de serviço
  const sem = w.bzReserva({ praca: C.dia('2005-02-01'), nasc: C.dia('1986-03-15'), classe: 'B', idade: 56, antes: 0, depois: 0 });
  const com = w.bzReserva({ praca: C.dia('2005-02-01'), nasc: C.dia('1986-03-15'), classe: 'B', idade: 56, antes: 0, depois: 100 });
  assert.equal(sem.tempo - com.tempo, 100);
});

test('diárias: casos do JSON', () => {
  const J = ler('diarias.json');
  const D = { tabela: J.tabela, acrescimo: J.acrescimo_deslocamento.valor, minimo_horas: J.minimo_horas.valor };
  const w = carrega('diarias.js', 'di-dados', D);
  for (const c of J.casos_teste) {
    const e = c.entrada, s = c.saida;
    const r = w.bzDiarias({ g: e.g, destino: e.destino, noites: e.noites, pousada: e.pousada, carro: e.carro_oficial, horas: e.horas });
    assert.equal(r.valor, cent(s.valor_diaria), c.nome);
    assert.equal(r.inteiras, s.integrais, c.nome);
    assert.equal(r.meias, s.meias, c.nome);
    assert.equal(r.acrescimo, cent(s.acrescimo), c.nome);
    assert.equal(r.total, cent(s.total), c.nome);
  }
  assert.equal(w.bzDiarias({ g: 'C', destino: 'DEMAIS', noites: 0, pousada: false, carro: false, horas: 7 }), null, 'menos de 8 h');
});

test('compensação do temporário: casos do JSON', () => {
  const J = ler('compensacao-temporario.json'), k = K(J);
  const w = carrega('compensacao-temporario.js', 'ct-dados', { dias_ano: 365, fracao: k.fracao_que_vira_um_ano_dias });
  for (const c of J.casos_teste) {
    const e = c.entrada, s = c.saida;
    const r = w.bzCompensacao({ remuneracao: cent(e.remuneracao), anos: e.anos, dias: e.dias, obrigatorio: e.dias_obrigatorio || 0 });
    assert.equal(r.contam, s.dias_que_contam, c.nome);
    assert.equal(r.anos, s.anos_computados, c.nome);
    assert.equal(r.valor, cent(s.valor_bruto), c.nome);
  }
});

test('gratificação de representação: casos do JSON', () => {
  const J = ler('gratificacao-representacao.json'), k = K(J);
  const w = carrega('gratificacao-representacao.js', 'gr-dados', { geral: k.pct_oficial_general_mensal, comando: k.pct_comando_mensal, evento: k.pct_evento, divisor: 30, gerais: [], soldos: {} });
  for (const c of J.casos_teste) {
    const e = c.entrada, s = c.saida;
    const r = w.bzRepresentacao({ soldo: cent(e.soldo), geral: false, comando: e.dias_comando || 0, evento: e.dias_evento || 0, diarias: !!e.com_diarias });
    if ('parte_comando' in s) { assert.equal(r.comando, cent(s.parte_comando), c.nome); assert.equal(r.evento, cent(s.parte_evento), c.nome); }
    assert.equal(r.total, cent(s.gratificacao), c.nome);
  }
  const g = w.bzRepresentacao({ soldo: cent(14711), geral: true, comando: 0, evento: 2, diarias: true });
  assert.equal(g.total, cent(1471.10), 'general: 10% todo mês; com diárias o 2% não entra');
});

test('verbas da inatividade: casos do JSON', () => {
  const J = ler('verbas-inatividade.json'), k = K(J);
  const w = carrega('verbas-inatividade.js', 'vi-dados', { multiplicador: k.ajuda_de_custo_multiplicador, divisor: k.quotas_divisor_anos });
  for (const c of J.casos_teste) {
    const e = c.entrada, s = c.saida;
    const r = w.bzVerbas({ soldo: e.soldo, referencia: k.soldo_de_referencia_por_circulo[e.circulo], pcts: e.pcts, anos_quota: e.anos_quota ?? null, periodos: 0, meses: e.meses_ferias || 0 });
    assert.equal(e.circulo in k.soldo_de_referencia_por_circulo ? k.soldo_de_referencia_por_circulo[e.circulo] : 0, s.soldo_de_referencia, c.nome);
    assert.equal(r.referencia, cent(s.remuneracao_de_referencia), c.nome + ' remuneração de referência');
    assert.equal(r.ajuda, cent(s.ajuda_de_custo), c.nome + ' ajuda de custo');
    assert.equal(r.quota, s.quota_de_soldo, c.nome + ' quota');
    assert.equal(r.proventos, cent(s.proventos_mensais_brutos), c.nome + ' proventos');
    assert.equal(r.ferias, cent(s.ferias_na_saida), c.nome + ' férias');
  }
});
