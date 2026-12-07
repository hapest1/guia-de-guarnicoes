// Prazos e calendário do checklist da chegada (checklist.js). Uso, na raiz do repositório: node --test bizu/testes/
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const raiz = fileURLToPath(new URL('../../', import.meta.url));
const janela = {};
vm.runInContext(fs.readFileSync(raiz + 'checklist.js', 'utf8'), vm.createContext({ window: janela }));
const CK = janela.CK;
const D = '2027-01-12';   // apresentação
const grupos = (feitos = {}) => [
  ['assim-que-sair', 'Assim que sair a movimentação', 2], ['familia', 'Família e documentos', 2], ['casa', 'Casa e contas', 1], ['carro', 'Carro e viagem', 1], ['chegada', 'Na primeira semana', 3],
].map(([id, titulo, n]) => ({ id, titulo, itens: Array.from({ length: n }, (_, i) => ({ txt: `${titulo}, item ${i + 1}`, feito: !!(feitos[id] && feitos[id] > i) })) }));

test('datas: só aceita dia que existe', () => {
  assert.equal(CK.valida('2027-01-12'), true);
  for (const ruim of ['', '2027-02-30', '12/01/2027', '2027-13-01', '1999-01-01', null, undefined]) assert.equal(CK.valida(ruim), false, String(ruim));
  assert.equal(CK.somar('2026-12-31', 1), '2027-01-01');
  assert.equal(CK.somar('2028-03-01', -1), '2028-02-29', 'ano bissexto');
  assert.equal(CK.entre('2026-12-06', D), 37);
  assert.equal(CK.hojeLocal(new Date(2026, 11, 6, 23, 59)), '2026-12-06', 'o dia é o do aparelho, não o de Greenwich');
});

test('prazo de cada bloco, com a apresentação a 37 dias', () => {
  const hoje = '2026-12-06';
  assert.deepEqual({ ...CK.prazo('assim-que-sair', D, hoje) }, { tipo: 'ja', quando: hoje, fim: hoje, texto: 'o quanto antes', atrasado: false });
  assert.equal(CK.prazo('familia', D, hoje).texto, 'até 13/12 · faltam 7 dias');
  assert.equal(CK.prazo('casa', D, hoje).texto, 'até 28/12 · faltam 22 dias');
  assert.equal(CK.prazo('carro', D, hoje).texto, 'até 05/01/2027 · faltam 30 dias', 'ano diferente do de hoje aparece');
  assert.deepEqual({ ...CK.prazo('chegada', D, hoje) }, { tipo: 'semana', quando: D, fim: '2027-01-19', texto: 'de 12/01/2027 a 19/01/2027', atrasado: false });
  assert.equal(CK.prazo('nao-existe', D, hoje), null);
  assert.equal(CK.prazo('familia', '', hoje), null, 'sem data não há prazo');
});

test('prazo: no dia, na véspera e depois', () => {
  assert.equal(CK.prazo('familia', D, '2026-12-13').texto, 'até 13/12 · é hoje');
  assert.equal(CK.prazo('familia', D, '2026-12-12').texto, 'até 13/12 · falta 1 dia');
  const passou = CK.prazo('familia', D, '2026-12-20');
  assert.deepEqual({ ...passou }, { tipo: 'ate', quando: '2026-12-20', fim: '2026-12-20', texto: 'o quanto antes (o prazo sugerido era 13/12)', atrasado: true });
  assert.equal(CK.prazo('chegada', D, '2027-01-12').texto, 'nesta semana, até 19/01');
  assert.equal(CK.prazo('chegada', D, '2027-01-19').atrasado, false);
  assert.deepEqual({ ...CK.prazo('chegada', D, '2027-01-20') }, { tipo: 'semana', quando: '2027-01-20', fim: '2027-01-20', texto: 'o quanto antes (a primeira semana terminou em 19/01)', atrasado: true });
});

test('contagem até a apresentação', () => {
  assert.equal(CK.contagem(D, '2026-12-06'), 'Faltam 37 dias para a apresentação (12/01/2027).');
  assert.equal(CK.contagem(D, '2027-01-11'), 'Falta 1 dia para a apresentação (12/01/2027).');
  assert.equal(CK.contagem(D, '2027-01-12'), 'A apresentação é hoje (12/01/2027).');
  assert.equal(CK.contagem(D, '2027-01-13'), 'A apresentação foi ontem (12/01/2027).');
  assert.equal(CK.contagem(D, '2027-01-22'), 'A apresentação foi há 10 dias (12/01/2027).');
});

test('o que fazer primeiro', () => {
  const hoje = '2026-12-06';
  assert.deepEqual({ ...CK.proximo(grupos(), D, hoje) }, { texto: 'Agora: Assim que sair a movimentação (2 itens em aberto).', alerta: false });
  assert.deepEqual({ ...CK.proximo(grupos({ 'assim-que-sair': 2 }), D, hoje) }, { texto: 'Próximo prazo: Família e documentos, até 13/12 (2 itens em aberto).', alerta: false });
  assert.equal(CK.proximo(grupos({ 'assim-que-sair': 2, familia: 2, casa: 1, carro: 1 }), D, hoje).texto, 'Próximo prazo: Na primeira semana, de 12/01/2027 a 19/01/2027 (3 itens em aberto).');
  assert.equal(CK.proximo(grupos({ 'assim-que-sair': 2, familia: 2, casa: 1, carro: 1, chegada: 3 }), D, hoje).texto, 'Tudo feito.');
  // prazo que passou vem na frente e vira alerta
  assert.deepEqual({ ...CK.proximo(grupos({ 'assim-que-sair': 2, familia: 1 }), D, '2026-12-20') }, { texto: 'Agora: Família e documentos (1 item em aberto).', alerta: true });
});

test('calendário: um evento por bloco em aberto e um para a apresentação', () => {
  const texto = CK.ics(grupos({ casa: 1 }), D, '2026-12-06', new Date(Date.UTC(2026, 11, 6, 15, 4, 5)));
  assert.ok(texto.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\n') && texto.endsWith('END:VCALENDAR\r\n'));
  assert.ok(!/[^\r]\n/.test(texto), 'todas as linhas terminam em CRLF');
  const eventos = texto.split('BEGIN:VEVENT').slice(1).map((e) => e.replace(/\r\n /g, ''));
  const campo = (e, k) => (e.match(new RegExp('\\r\\n' + k + '[:;]([^\\r]*)')) || [])[1];
  assert.deepEqual(eventos.map((e) => campo(e, 'SUMMARY')), ['Checklist da chegada: Assim que sair a movimentação', 'Checklist da chegada: Família e documentos', 'Checklist da chegada: Carro e viagem', 'Checklist da chegada: Na primeira semana', 'Apresentação na nova OM'], '"Casa e contas" está feito e não entra');
  assert.deepEqual(eventos.map((e) => [campo(e, 'DTSTART'), campo(e, 'DTEND')]), [
    ['VALUE=DATE:20261206', 'VALUE=DATE:20261207'], ['VALUE=DATE:20261213', 'VALUE=DATE:20261214'], ['VALUE=DATE:20270105', 'VALUE=DATE:20270106'],
    ['VALUE=DATE:20270112', 'VALUE=DATE:20270120'], ['VALUE=DATE:20270112', 'VALUE=DATE:20270113'],
  ]);
  assert.ok(eventos.every((e) => campo(e, 'DTSTAMP') === '20261206T150405Z' && /@bizudatropa\.com$/.test(campo(e, 'UID'))));
  assert.equal(new Set(eventos.map((e) => campo(e, 'UID'))).size, 5, 'identificadores diferentes');
  assert.ok(campo(eventos[1], 'DESCRIPTION').startsWith('Em aberto:\\n- Família e documentos\\, item 1\\n- Família e documentos\\, item 2\\n\\n'), 'vírgula e quebra de linha escapadas');
  assert.ok(campo(eventos[1], 'DESCRIPTION').includes('O prazo que vale é o da sua OM.'));
});

test('calendário: linhas de até 75 octetos, com acento contado em bytes', () => {
  const texto = CK.ics(grupos(), D, '2026-12-06', new Date(0));
  for (const l of texto.split('\r\n')) assert.ok(Buffer.byteLength(l, 'utf8') <= 75, `${Buffer.byteLength(l, 'utf8')} octetos: ${l}`);
  const longa = 'DESCRIPTION:' + 'ção '.repeat(60);
  const dobrada = CK.dobrar(longa);
  assert.equal(dobrada.replace(/\r\n /g, ''), longa, 'desdobrar devolve o texto igual');
  assert.ok(dobrada.split('\r\n').length > 3);
  assert.equal(CK.dobrar('😀'.repeat(30)).replace(/\r\n /g, ''), '😀'.repeat(30), 'não parte um caractere no meio');
});

test('calendário: depois da apresentação não cria o evento dela; sem data não cria nada', () => {
  const depois = CK.ics(grupos({ 'assim-que-sair': 2, familia: 2, casa: 1, carro: 1 }), D, '2027-01-15', new Date(0));
  assert.equal(depois.split('BEGIN:VEVENT').length - 1, 1);
  assert.ok(depois.includes('DTSTART;VALUE=DATE:20270115') && depois.includes('DTEND;VALUE=DATE:20270120'), 'a primeira semana vai de hoje até o fim dela');
  assert.equal(CK.ics(grupos(), '', '2026-12-06'), '');
});
