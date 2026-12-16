/* Compensação do Temporário. Números em #ct-dados (bizu/calculadoras.py). Lei 7.963/1989, art. 1º. */
(function () {
  var $ = function (i) { return document.getElementById(i); }, C = window.bzCalc;
  var D = JSON.parse($('ct-dados').textContent), ultimo;

  // o = {remuneracao (centavos), anos, dias, obrigatorio (dias)}
  function conta(o) {
    var total = o.anos * D.dias_ano + o.dias, contam = Math.max(0, total - o.obrigatorio);
    var inteiros = Math.floor(contam / D.dias_ano), sobra = contam % D.dias_ano, anos = inteiros + (sobra >= D.fracao ? 1 : 0);
    return { total: total, contam: contam, inteiros: inteiros, sobra: sobra, anos: anos, valor: anos * o.remuneracao };
  }

  function tela() {
    var rem = C.valor($('ct-rem').value), anos = C.inteiro($('ct-anos').value), dias = C.inteiro($('ct-dias').value), obr = C.inteiro($('ct-obr').value);
    C.erro($('ct-rem'), $('ct-rem-e'), rem !== rem ? 'Digite um valor em reais, como 5.000,00.' : '');
    C.erro($('ct-dias'), $('ct-dias-e'), dias !== dias || dias > 364 ? 'Digite de 0 a 364 dias.' : anos !== anos ? 'Digite os anos em número inteiro.' : '');
    C.erro($('ct-obr'), $('ct-obr-e'), obr !== obr ? 'Digite os dias em número inteiro.' : '');
    var motivo = $('ct-mot').value, aviso = '', r = null;
    ultimo = null;
    if (motivo === 'disciplina') aviso = 'Quem é licenciado a bem da disciplina ou por condenação transitada em julgado não recebe a compensação (Lei 7.963, art. 3º).';
    else if (motivo === 'outro') aviso = 'A Lei 7.963 só trata do licenciamento pela própria Força ao fim da prorrogação. Para outro motivo, o valor depende de confirmação na sua Força, e por isso a conta não é mostrada.';
    else if (rem === null || anos === null) aviso = 'Preencha a remuneração e o tempo de serviço.';
    else if (rem !== rem || anos !== anos || dias !== dias || dias > 364 || obr !== obr) aviso = 'Confira os campos marcados.';
    else r = conta({ remuneracao: C.cent(rem), anos: anos, dias: dias || 0, obrigatorio: obr || 0 });
    $('ct-aviso').textContent = aviso;
    $('ct-val').textContent = r ? C.rs(r.valor) : '—';
    $('ct-l').innerHTML = r ? C.lista([
      ['Tempo total de serviço', C.n(r.total) + ' dias'],
      ['Serviço obrigatório (não conta)', '− ' + C.n(r.total - r.contam) + ' dias'],
      ['Dias que contam', C.n(r.contam) + ' dias'],
      ['Anos inteiros', C.n(r.inteiros) + (r.inteiros === 1 ? ' ano' : ' anos')],
      ['Sobra', C.n(r.sobra) + ' dias' + (r.sobra >= D.fracao ? ' (vale mais 1 ano)' : ' (menos de ' + D.fracao + ', não vale)')],
      ['Anos que contam', C.n(r.anos) + ' × ' + C.rs(C.cent(rem))],
      ['Compensação (bruto)', C.rs(r.valor), 'tot']]) : '';
    ultimo = r;
    $('cs-ok').textContent = '';
  }

  C.compartilha($('ct-comp'), $('cs-ok'), function () {
    return ultimo ? 'Compensação do temporário: ' + ultimo.anos + (ultimo.anos === 1 ? ' ano' : ' anos') + ' que contam, ' + C.rs(ultimo.valor) + ' bruto. Calcule a sua:' : 'Calcule a compensação do militar temporário:';
  });
  C.liga($('ct-form'), tela);
  window.bzCompensacao = conta; // usado pelo teste bizu/testes/calculadoras.test.mjs
  tela();
})();
