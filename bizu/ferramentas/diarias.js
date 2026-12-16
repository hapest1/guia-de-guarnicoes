/* Diárias no Brasil. Números em #di-dados (bizu/calculadoras.py). Decreto 4.307/2002, arts. 18 a 20; valores do Decreto 12.324/2024. */
(function () {
  var $ = function (i) { return document.getElementById(i); }, C = window.bzCalc;
  var D = JSON.parse($('di-dados').textContent), ultimo;

  // o = {g, destino, noites, pousada, carro, horas}. Devolve null quando não há diária.
  function conta(o) {
    var linha = D.tabela.filter(function (t) { return t.grupo === o.g; })[0], valor = C.cent(linha[o.destino]);
    if (o.noites === 0 && !(o.horas >= D.minimo_horas)) return null;
    var inteiras = o.pousada ? 0 : o.noites, meias = o.pousada ? o.noites + 1 : 1;
    var acrescimo = o.carro ? 0 : C.cent(D.acrescimo);
    // meia diária: metade do valor, meio centavo para cima
    var meia = Math.floor((valor + 1) / 2);
    return { valor: valor, inteiras: inteiras, meias: meias, acrescimo: acrescimo, total: inteiras * valor + meias * meia + acrescimo };
  }

  function tela() {
    var noites = C.inteiro($('di-noites').value), horas = C.valor($('di-horas').value);
    C.erro($('di-noites'), $('di-noites-e'), noites !== noites ? 'Digite as noites em número inteiro.' : '');
    C.erro($('di-horas'), $('di-horas-e'), horas !== horas || horas >= 24 ? 'Digite as horas fora da sede, de 0 a 23.' : '');
    $('di-horas-c').hidden = noites !== 0;
    $('di-pousada-l').hidden = !(noites > 0);
    var avisos = [], r = null;
    if ($('di-longo').checked) avisos.push('Afastamento de mais de 3 meses não dá diária, só ajuda de custo (art. 18, § 2º).');
    else if ($('di-garantido').checked) avisos.push('Com alimentação, pousada e locomoção urbana garantidas por órgão público ou instituição, não há diária (art. 19).');
    else if (noites === null) avisos.push('Digite quantas noites vai passar fora da sede. Bate-volta é 0.');
    else if (noites !== noites) avisos.push('Confira os campos marcados.');
    else if (noites === 0 && (horas === null || horas !== horas || horas >= 24)) avisos.push('No bate-volta, digite quantas horas vai ficar fora da sede.');
    else {
      r = conta({ g: $('di-grupo').value, destino: $('di-destino').value, noites: noites, pousada: $('di-pousada').checked, carro: $('di-carro').checked, horas: horas });
      if (!r) avisos.push('Afastamento de menos de ' + D.minimo_horas + ' horas não dá diária (art. 19).');
    }
    $('di-aviso').textContent = avisos.join(' ');
    $('di-val').textContent = r ? C.rs(r.total) : /^(Com|Afast)/.test(avisos[0]) ? C.rs(0) : '—';
    $('di-l').innerHTML = r ? C.lista([
      ['Valor da diária', C.rs(r.valor)],
      ['Diárias inteiras', r.inteiras + ' × ' + C.rs(r.valor)],
      ['Meias diárias', r.meias + ' × ' + C.rs(Math.floor((r.valor + 1) / 2))],
      ['Acréscimo de deslocamento', C.rs(r.acrescimo)],
      ['Total da viagem', C.rs(r.total), 'tot']]) : '';
    ultimo = r;
    $('cs-ok').textContent = '';
  }

  C.compartilha($('di-comp'), $('cs-ok'), function () {
    return ultimo ? 'Diárias da viagem: ' + C.rs(ultimo.total) + ' (' + ultimo.inteiras + ' inteiras, ' + ultimo.meias + (ultimo.meias === 1 ? ' meia' : ' meias') + '). Calcule a sua:' : 'Calcule as diárias da sua viagem:';
  });
  C.liga($('di-form'), tela);
  window.bzDiarias = conta; // usado pelo teste bizu/testes/calculadoras.test.mjs
  tela();
})();
