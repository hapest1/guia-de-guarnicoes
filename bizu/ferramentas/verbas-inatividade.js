/* Verbas da Inatividade. Números em #vi-dados (bizu/calculadoras.py). Lei 13.954/2019, arts. 12 e 15 e Anexo V, f; MP 2.215-10, art. 9º; Decreto 11.002, art. 11. */
(function () {
  var $ = function (i) { return document.getElementById(i); }, C = window.bzCalc;
  var D = JSON.parse($('vi-dados').textContent), posto, nome, ultimo;
  function pct(l, v) { for (var i = 0; i < l.length; i++) if (String(l[i][0]) === String(v)) return l[i][2]; return 0; }

  // remuneração sobre uma base (centavos): base + cada adicional arredondado em centavos antes da soma
  function remuneracao(base, p) {
    var tempo = Math.max(p.disponibilidade, p.anos || 0);
    return [p.militar, p.habilitacao, tempo, p.organica || 0, p.permanencia || 0]
      .reduce(function (s, x) { return s + C.parte(base, x); }, base);
  }

  // o = {soldo, referencia (reais), pcts: {militar, habilitacao, disponibilidade, anos, organica, permanencia}, anos_quota (null = integral), periodos, meses}
  function conta(o) {
    var soldo = C.cent(o.soldo), ref = remuneracao(C.cent(o.referencia), o.pcts);
    var mil = o.anos_quota == null ? 1000 : Math.round(Math.min(o.anos_quota, D.divisor) * 1000 / D.divisor); // quota com 3 casas
    var soldoQ = Math.floor((soldo * mil * 2 + 1000) / 2000), cheia = remuneracao(soldo, o.pcts);
    var dozeavos = (o.periodos || 0) * 12 + (o.meses || 0);
    return { referencia: ref, ajuda: D.multiplicador * ref, quota: mil / 1000, soldo_quota: soldoQ, proventos: remuneracao(soldoQ, o.pcts),
      cheia: cheia, dozeavos: dozeavos, ferias: Math.floor((cheia * dozeavos * 2 + 12) / 24) };
  }

  function tela() {
    var p = D.postos[posto], circ = D.circulo[posto], prop = $('vi-tipo').value === 'prop';
    var anos = C.inteiro($('vi-anos').value), per = C.inteiro($('vi-per').value), mes = C.inteiro($('vi-mes').value), dia = C.inteiro($('vi-dia').value);
    $('vi-anos-c').hidden = !prop;
    C.erro($('vi-anos'), $('vi-anos-e'), prop && (anos !== anos || anos > D.divisor) ? 'Digite de 0 a ' + D.divisor + ' anos.' : '');
    C.erro($('vi-per'), $('vi-per-e'), per !== per ? 'Digite um número inteiro.' : '');
    C.erro($('vi-mes'), $('vi-mes-e'), mes !== mes || mes > 11 ? 'Digite de 0 a 11 meses.' : dia !== dia || dia > 30 ? 'Digite de 0 a 30 dias.' : '');
    var hab = $('vi-hab').value, avisos = [], r = null;
    if (!circ) avisos.push('Para praças especiais, os textos lidos não trazem o soldo de referência da ajuda de custo nem as regras desta conta.');
    else if (prop && anos === null) avisos.push('Digite os anos de serviço para os proventos proporcionais.');
    else if ((prop && (anos !== anos || anos > D.divisor)) || per !== per || mes !== mes || mes > 11 || dia !== dia || dia > 30) avisos.push('Confira os campos marcados.');
    else {
      r = conta({ soldo: p.soldo, referencia: D.referencia[circ], anos_quota: prop ? anos : null, periodos: per || 0, meses: (mes || 0) + ((dia || 0) >= D.fracao_dias ? 1 : 0),
        pcts: { militar: p.militar, habilitacao: pct(D.habilitacao, hab), disponibilidade: p.disponibilidade, anos: +$('vi-a2000').value || 0,
          organica: pct(D.organica, $('vi-org').value), permanencia: +$('vi-perm').value || 0 } });
      if (!hab) avisos.push('Escolha a habilitação para fechar a conta.');
    }
    $('vi-aviso').textContent = avisos.join(' ');
    $('vi-val').textContent = r ? C.rs(r.proventos) : '—';
    $('vi-aj').textContent = r ? C.rs(r.ajuda) : '—';
    $('vi-fe').textContent = r ? C.rs(r.ferias) : '—';
    $('vi-l').innerHTML = r ? C.lista([
      ['Soldo de ' + nome, C.rs(C.cent(p.soldo))],
      ['Quota de soldo', r.quota === 1 ? 'integral' : r.quota.toFixed(3).replace('.', ',') + ' → ' + C.rs(r.soldo_quota)],
      ['Proventos por mês (bruto)', C.rs(r.proventos), 'tot'],
      ['Soldo de referência (' + D.circulo_nome[circ] + ')', C.rs(C.cent(D.referencia[circ]))],
      ['Remuneração sobre esse soldo', C.rs(r.referencia)],
      ['Ajuda de custo (' + D.multiplicador + ' ×)', C.rs(r.ajuda), 'tot'],
      ['Remuneração do mês na ativa', C.rs(r.cheia)],
      ['Férias a receber', r.dozeavos + '/12'],
      ['Férias na saída', C.rs(r.ferias), 'tot']]) : '';
    ultimo = r;
    $('cs-ok').textContent = '';
  }

  C.compartilha($('vi-comp'), $('cs-ok'), function () {
    return ultimo ? nome + ' na inatividade: proventos de ' + C.rs(ultimo.proventos) + ' por mês e ajuda de custo de ' + C.rs(ultimo.ajuda) + ' (bruto). Calcule os seus:' : 'Calcule as verbas da passagem para a inatividade:';
  });
  C.liga($('vi-form'), function (e) { if (!e || e.target.id !== 'posto') tela(); });
  window.bzVerbas = conta; // usado pelo teste bizu/testes/calculadoras.test.mjs
  bzPosto.liga($('posto'), function (id, n) { posto = id; nome = n; tela(); });
})();
