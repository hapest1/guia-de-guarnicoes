/* Gratificação de Representação. Números em #gr-dados (bizu/calculadoras.py). Lei 13.954, Anexo IV; Decreto 11.002, arts. 4º a 8º. */
(function () {
  var $ = function (i) { return document.getElementById(i); }, C = window.bzCalc;
  var D = JSON.parse($('gr-dados').textContent), posto, nome, ultimo;

  // o = {soldo (centavos), geral, comando (dias no mês), evento (dias), diarias}
  function conta(o) {
    var mensal = o.geral ? C.parte(o.soldo, D.geral) : 0;
    // comando: soldo × 10% × dias ÷ 30, meio centavo para cima
    var comando = !o.geral && o.comando > 0 ? Math.floor((o.soldo * D.comando * o.comando * 2 + 100 * D.divisor) / (200 * D.divisor)) : 0;
    var evento = o.diarias ? 0 : o.evento * C.parte(o.soldo, D.evento);
    return { mensal: mensal, comando: comando, evento: evento, total: mensal + comando + evento };
  }

  function tela() {
    var geral = D.gerais.indexOf(posto) >= 0, soldo = C.cent(D.soldos[posto]);
    var dc = C.inteiro($('gr-cmd').value), de = C.inteiro($('gr-ev').value), dia = $('gr-dia').checked;
    C.erro($('gr-cmd'), $('gr-cmd-e'), dc !== dc || dc > D.divisor ? 'Digite de 0 a ' + D.divisor + ' dias.' : '');
    C.erro($('gr-ev'), $('gr-ev-e'), de !== de || de > 31 ? 'Digite de 0 a 31 dias.' : '');
    $('gr-geral').hidden = !geral;
    var ok = !(dc !== dc || dc > D.divisor || de !== de || de > 31);
    var r = ok ? conta({ soldo: soldo, geral: geral, comando: dc || 0, evento: de || 0, diarias: dia }) : null, avisos = [];
    if (geral && dc > 0) avisos.push('Os textos lidos não dizem se a gratificação de comando soma com a de oficial-general. A conta mostra só a de oficial-general.');
    if (dia && de > 0) avisos.push('Com diárias nos mesmos dias, a gratificação de 2% não é paga: ficam as diárias (Decreto 11.002, art. 8º).');
    if (!ok) avisos.push('Confira os campos marcados.');
    $('gr-aviso').textContent = avisos.join(' ');
    $('gr-val').textContent = r ? C.rs(r.total) : '—';
    var l = [['Soldo de ' + nome, C.rs(soldo)]];
    if (r) {
      if (geral) l.push(['Oficial-general, todo mês (' + D.geral + '%)', C.rs(r.mensal)]);
      else l.push(['Comando, direção ou chefia (' + D.comando + '% × ' + (dc || 0) + '/' + D.divisor + ')', C.rs(r.comando)]);
      l.push(['Viagem ou operação (' + D.evento + '% × ' + (de || 0) + (de === 1 ? ' dia' : ' dias') + ')', C.rs(r.evento)]);
      l.push(['Total no mês (bruto)', C.rs(r.total), 'tot']);
    }
    $('gr-l').innerHTML = C.lista(l);
    ultimo = r;
    $('cs-ok').textContent = '';
  }

  C.compartilha($('gr-comp'), $('cs-ok'), function () {
    return ultimo ? nome + ': gratificação de representação de ' + C.rs(ultimo.total) + ' no mês (bruto). Calcule a sua:' : 'Calcule a gratificação de representação:';
  });
  C.liga($('gr-form'), function (e) { if (!e || e.target.id !== 'posto') tela(); });
  window.bzRepresentacao = conta; // usado pelo teste bizu/testes/calculadoras.test.mjs
  bzPosto.liga($('posto'), function (id, n) { posto = id; nome = n; tela(); });
})();
