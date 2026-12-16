/* Previsão de Reserva. Números em #pr-dados (bizu/calculadoras.py). Lei 13.954/2019, art. 22; Estatuto (Lei 6.880), arts. 97 e 98. */
(function () {
  var $ = function (i) { return document.getElementById(i); }, C = window.bzCalc;
  var D = JSON.parse($('pr-dados').textContent), ultimo;
  var LEI = C.dia(D.lei), ANO = D.dias_ano;

  function ano(d) { return new Date(d * 864e5).getUTCFullYear(); }
  // aniversário de n anos de quem nasceu no dia d (29/02 vira 01/03 em ano comum)
  function aniversario(d, n) { var x = new Date(d * 864e5); return Date.UTC(x.getUTCFullYear() + n, x.getUTCMonth(), x.getUTCDate()) / 864e5; }
  // atividade militar exigida no ano y, em dias (transição: classe A ganha 4 meses por ano desde 2021, até 30 anos)
  function exigida(classe, y) {
    if (classe === 'B') return D.atividade_b * ANO;
    var anos = Math.min(D.atividade_a, D.transicao_inicial + Math.max(0, y - 2020) * D.acrescimo_meses / 12);
    return Math.round(anos * ANO);
  }

  // o = {praca, nasc (dias), classe 'A'|'B', idade (anos), antes, depois (dias de acréscimo)}
  function conta(o) {
    var r = { idade: aniversario(o.nasc, o.idade) };
    if (o.praca < LEI) {
      r.regra = 'transicao';
      r.T0 = LEI - o.praca + o.antes;
      if (r.T0 >= D.base * ANO) { r.assegurado = true; r.primeiro = 'assegurado'; return r; }
      r.falta = D.base * ANO - r.T0;
      r.pedagio = Math.round(r.falta * Math.round(D.pedagio * 100) / 100); // meio dia para cima
      r.tempo = LEI + r.falta + r.pedagio - o.depois;
      for (var d = r.tempo; d - o.praca < exigida(o.classe, ano(d)); d++);
      r.pedido = d;
      r.exigida = exigida(o.classe, ano(d));
    } else {
      r.regra = 'nova';
      r.tempo = o.praca + D.servico_novo * ANO - o.antes - o.depois;
      r.exigida = (o.classe === 'A' ? D.atividade_a : D.atividade_b) * ANO;
      r.pedido = Math.max(r.tempo, o.praca + r.exigida);
    }
    r.atividade = r.pedido - o.praca;
    r.primeiro = r.idade <= r.pedido ? 'idade' : 'pedido';
    return r;
  }

  function tela() {
    var praca = C.dia($('pr-praca').value), nasc = C.dia($('pr-nasc').value);
    var antes = C.inteiro($('pr-antes').value), depois = C.inteiro($('pr-depois').value);
    var op = $('pr-posto').selectedOptions[0], quadro = op.hasAttribute('data-b');
    $('pr-quadro-c').hidden = !quadro;
    var idade = +(quadro && $('pr-quadro').value === 'B' ? op.getAttribute('data-b') : op.getAttribute('data-a'));
    C.erro($('pr-antes'), $('pr-antes-e'), antes !== antes ? 'Digite os dias em número inteiro.' : '');
    C.erro($('pr-depois'), $('pr-depois-e'), depois !== depois ? 'Digite os dias em número inteiro.' : '');
    var aviso = '', r = null;
    if (praca !== praca || nasc !== nasc) aviso = 'Preencha a data de praça e a de nascimento.';
    else if (praca <= nasc) aviso = 'A data de praça vem depois do nascimento. Confira as datas.';
    else if (antes !== antes || depois !== depois) aviso = 'Confira os campos marcados.';
    else r = conta({ praca: praca, nasc: nasc, classe: $('pr-classe').value, idade: idade, antes: antes || 0, depois: depois || 0 });
    $('pr-aviso').textContent = aviso;
    var res = $('pr-res');
    if (!r) { $('pr-rot').textContent = 'Primeira data possível'; $('pr-val').textContent = '—'; $('pr-sub').textContent = ''; $('pr-l').innerHTML = ''; ultimo = null; return; }
    var l = [];
    if (r.regra === 'transicao') {
      l.push(['Tempo de serviço em 17/12/2019', C.n(r.T0) + ' dias']);
      if (!r.assegurado) l.push(['Faltavam para 30 anos', C.n(r.falta) + ' dias'], ['Pedágio de 17%', C.n(r.pedagio) + ' dias'], ['Tempo de serviço completo em', C.br(r.tempo)]);
    } else l.push(['35 anos de serviço em', C.br(r.tempo)]);
    if (!r.assegurado) l.push(['Atividade militar exigida', C.n(r.exigida) + ' dias'], ['Atividade militar na data', C.n(r.atividade) + ' dias'], ['Reserva a pedido a partir de', C.br(r.pedido), 'tot']);
    l.push(['Idade-limite (' + idade + ' anos)', C.br(r.idade), r.assegurado ? 'tot' : '']);
    $('pr-l').innerHTML = C.lista(l);
    if (r.assegurado) {
      $('pr-rot').textContent = 'Em 17/12/2019 você já tinha 30 anos de serviço';
      $('pr-val').textContent = 'Direito assegurado';
      $('pr-sub').textContent = 'Valem as regras de antes da Lei 13.954 (art. 22, I). A idade-limite vem em ' + C.br(r.idade) + '.';
    } else if (r.primeiro === 'idade') {
      $('pr-rot').textContent = 'Vem primeiro a idade-limite';
      $('pr-val').textContent = C.br(r.idade);
      $('pr-sub').textContent = 'A ida para a reserva é de ofício, com soldo integral (Estatuto, art. 50, II, b). A reserva a pedido seria em ' + C.br(r.pedido) + '.';
    } else {
      $('pr-rot').textContent = 'Vem primeiro a reserva a pedido';
      $('pr-val').textContent = C.br(r.pedido);
      $('pr-sub').textContent = 'A idade-limite vem depois, em ' + C.br(r.idade) + '.';
    }
    res.className = 'ca-res';
    ultimo = r;
    $('cs-ok').textContent = '';
  }

  C.compartilha($('pr-comp'), $('cs-ok'), function () {
    if (!ultimo) return 'Calcule quando pode ir para a reserva:';
    return ultimo.assegurado ? 'Previsão de reserva: direito já assegurado pelas regras antigas. Calcule a sua:'
      : 'Previsão de reserva: ' + (ultimo.primeiro === 'idade' ? 'idade-limite em ' + C.br(ultimo.idade) : 'reserva a pedido a partir de ' + C.br(ultimo.pedido)) + '. Calcule a sua:';
  });
  C.liga($('pr-form'), tela);
  window.bzReserva = conta; // usado pelo teste bizu/testes/calculadoras.test.mjs
  tela();
})();
