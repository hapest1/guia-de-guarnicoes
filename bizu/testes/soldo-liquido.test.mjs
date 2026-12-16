// Contas do Soldo Líquido (bizu/ferramentas/soldo-liquido.js). Uso, na raiz do repositório: node --test bizu/testes/
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const pasta = fileURLToPath(new URL('../ferramentas/', import.meta.url));
const D = JSON.parse(fs.readFileSync(pasta + 'soldo-liquido.json', 'utf8'));
const el = () => ({ textContent: '', addEventListener() {} });
const janela = {};
vm.runInContext(fs.readFileSync(pasta + 'soldo-liquido.js', 'utf8'), vm.createContext({
  window: janela, bzPosto: { liga() {} }, Intl,
  document: { getElementById: (i) => i === 'sl-dados' ? { textContent: JSON.stringify(D) } : el() },
}));
const conta = (id, o = {}) => janela.bzLiquido(id, { especial: false, hab: 0, saude: 0, dependentes: 0, representacao: 0, localidade: 0, organica: 0, permanencia: 0, anos: 0, opcional: false, ...o });
const item = (l, nome) => (l.find((x) => x[0] === nome) || [0, 0, 0])[2];
const R = (v) => Math.round(v * 100);

// conferidos à mão na especificação de 12/12/2026
for (const [nome, id, o, bruto, pensao, saude, ir, liquido, comOpcional] of [
  ['soldado engajado', 'sdex', { hab: 12, saude: 3.5 }, 2505.10, 263.04, 87.68, 0, 2154.38, 2116.80],
  ['3º sargento', '3sgt', { hab: 12, saude: 3.5 }, 5597.18, 587.70, 195.90, 230.13, 4583.45, 4517.21],
  ['capitão', 'cap', { hab: 45, saude: 3.5 }, 17857.04, 1874.99, 625.00, 3486.33, 11870.72, 11676.52],
  ['3º sargento sem habilitação', '3sgt', { saude: 3 }, 5095.94, 535.07, 152.88, 34.36, 4373.63, 4298.16],
]) test(nome, () => {
  const r = conta(id, o);
  assert.deepEqual([r.bruto, item(r.descontos, 'Pensão militar'), item(r.descontos, 'Fundo de saúde'), r.ir.valor, r.liquido], [bruto, pensao, saude, ir, liquido].map(R));
  assert.equal(conta(id, { ...o, opcional: true }).liquido, R(comOpcional));
});

test('recruta: completa o salário mínimo e não paga fundo de saúde', () => {
  const r = conta('sdrec', { saude: 3.5 });
  assert.equal(r.bruto, R(D.salario_minimo));
  assert.equal(item(r.ganhos, 'Complemento até o salário mínimo'), 38515);
  assert.equal(item(r.descontos, 'Fundo de saúde'), 0);
  assert.equal(r.liquido, 162100 - 12976);
});

test('localidade e representação ficam fora da base da pensão; orgânica e permanência entram', () => {
  const b = conta('cap').base;
  assert.equal(conta('cap', { localidade: 20, representacao: 10 }).base, b);
  assert.equal(conta('cap', { organica: 20, permanencia: 5 }).base, b + R(9976 * 0.25));
});

test('tempo de serviço não soma com disponibilidade: vale o maior', () => {
  assert.equal(conta('cap', { anos: 12 }).bruto, conta('cap').bruto);
  const r = conta('cap', { anos: 13 });
  assert.equal(item(r.ganhos, 'Tempo de serviço'), R(9976 * 0.13));
  assert.equal(item(r.ganhos, 'Disponibilidade militar'), 0);
});

test('quadro especial e taifeiro-mor trocam a disponibilidade', () => {
  for (const [id, p] of [['2sgt', 26], ['3sgt', 16], ['cbeng', 5]])
    assert.equal(item(conta(id, { especial: true }).ganhos, 'Disponibilidade militar'), R(D.postos[id].soldo * p / 100));
  assert.equal(conta('cap', { especial: true }).bruto, conta('cap').bruto);
});

test('dependentes só valem quando passam do desconto simplificado', () => {
  assert.equal(conta('3sgt', { dependentes: 0 }).ir.simples, true);
  assert.equal(conta('3sgt', { dependentes: 1 }).ir.simples, false);
});

// casos novos de 15/12/2026 (02-soldo-liquido.json)
for (const [nome, id, o, pensao, complemento, deducao, ir, liquido] of [
  ['recruta sem curso', 'sdrec', {}, 129.76, 385.15, 607.20, 0, 1491.24],
  ['recruta com formação', 'sdrec', { hab: 12 }, 144.59, 243.91, 607.20, 0, 1476.41],
  ['capitão com pensão alimentícia', 'cap', { hab: 45, saude: 3.5, alimenticia: 300000 }, 1874.99, 0, 4874.99, 2661.33, 9695.72],
]) test(nome, () => {
  const r = conta(id, o);
  assert.deepEqual([item(r.descontos, 'Pensão militar'), item(r.ganhos, 'Complemento até o salário mínimo'), r.ir.deducao, r.ir.valor, r.liquido], [pensao, complemento, deducao, ir, liquido].map(R));
  assert.equal(item(r.descontos, 'Pensão alimentícia'), o.alimenticia || 0);
});
