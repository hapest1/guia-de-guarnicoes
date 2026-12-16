/* Teste Físico da Aeronáutica (TACF, NSCA 54-3/2026): conceito pelo Anexo IV e pontos pelo Anexo VI.
   Só a conta; a tela fica em teste-fisico.js. Dados em #tf-dados, chave "fab" (gerada por bizu/teste_fisico.py). */
(function () {
  var D = JSON.parse(document.getElementById('tf-dados').textContent).fab;
  var ORDEM = ['cintura_cm', 'flexao_bracos', 'abdominal', 'corrida_12min_m'];
  var NOMES = { cintura_cm: 'Cintura', flexao_bracos: 'Flexão de braços', abdominal: 'Flexão do tronco (abdominal)', corrida_12min_m: 'Corrida de 12 minutos' };
  var MAXIMO = { cintura_cm: 30, flexao_bracos: 10, abdominal: 10, corrida_12min_m: 50 };
  var GLOBAL = [[900, 'E'], [700, 'MB'], [400, 'B'], [200, 'S']]; // grau final em décimos (art. 41)

  function dentro(de, ate, x) { return (de === null || x >= de) && (ate === null || x <= ate); }
  function faixa(l, x, chave) { return l.filter(function (r) { return dentro(r[chave + '_de'], r[chave + '_ate'], x); })[0]; }
  // colunas da tabela de pontos: "ate 166", "167-171", "189+"
  function coluna(colunas, x) {
    for (var i = 0; i < colunas.length; i++) {
      var c = colunas[i], m;
      if ((m = /^ate (\d+)$/.exec(c)) && x <= +m[1]) return i;
      if ((m = /^(\d+)-(\d+)$/.exec(c)) && x >= +m[1] && x <= +m[2]) return i;
      if ((m = /^(\d+)\+$/.exec(c)) && x >= +m[1]) return i;
    }
    return -1;
  }
  // linhas: [valor, [pontos por coluna]]; "≥" e "≤" marcam as pontas. Devolve os pontos em décimos.
  function pontos(tab, coluna, v) {
    var perto = null;
    for (var i = 0; i < tab.linhas.length; i++) {
      var l = tab.linhas[i], s = l[0], n = parseFloat(s.replace(/[≥≤]/, ''));
      if ((s[0] === '≥' && v >= n) || (s[0] === '≤' && v <= n) || Math.abs(v - n) < 1e-9) return Math.round(l[1][coluna] * 10);
      if (perto === null || Math.abs(v - n) < Math.abs(v - perto[0])) perto = [n, l];
    }
    var nums = tab.linhas.map(function (l) { return parseFloat(l[0].replace(/[≥≤]/, '')); });
    var fora = v > Math.max.apply(null, nums) || v < Math.min.apply(null, nums);
    return fora ? Math.round(perto[1][1][coluna] * 10) : null; // além da última linha vale a ponta da tabela
  }
  function conceito(id, r, v) {
    if (id === 'cintura_cm') return v >= r.I_a_partir ? 'I' : v <= r.E_ate ? 'E' : v <= r.MB[1] ? 'MB' : v <= r.B[1] ? 'B' : 'S';
    return v <= r.I_ate ? 'I' : v >= r.E_a_partir ? 'E' : v >= r.MB[0] ? 'MB' : v >= r.B[0] ? 'B' : 'S';
  }

  // o = {sexo, idade, estatura, joelhos}; res = {prova: número}; prova sem número fica pendente
  function avalia(o, res) {
    var T = D.tabelas[o.sexo], P = D.pontos[o.sexo], falta = [], soma = 0, semPontos = false, algumI = false;
    var joelhos = o.sexo === 'feminino' && !!o.joelhos;
    var l = ORDEM.map(function (id) {
      var tabela = id === 'flexao_bracos' && joelhos ? T.flexao_bracos_com_joelhos_transicao : T[id];
      var x = id === 'cintura_cm' ? o.estatura : o.idade;
      var p = { id: id, nome: NOMES[id], maximo: MAXIMO[id], linha: faixa(tabela, x, id === 'cintura_cm' ? 'estatura' : 'idade'), joelhos: id === 'flexao_bracos' && joelhos };
      var v = res[id];
      if (v === undefined || v === null || v !== v) { p.pendente = true; falta.push(p.nome); return p; }
      p.valor = v;
      p.conceito = conceito(id, p.linha, v);
      if (p.conceito === 'I') algumI = true;
      if (p.joelhos) { p.pontos = null; semPontos = true; return p; }
      var c = coluna(P[id].colunas, x);
      p.pontos = c < 0 ? null : pontos(P[id], c, v);
      if (p.pontos === null) semPontos = true; else soma += p.pontos;
      return p;
    });
    var completo = !falta.length, grau = completo && !semPontos ? soma : null, global = null, apto = null;
    if (completo && algumI) { global = 'I'; apto = false; }
    else if (grau !== null) {
      global = 'I';
      GLOBAL.some(function (g) { if (grau >= g[0]) { global = g[1]; return true; } return false; });
      apto = global !== 'I';
    }
    return { provas: l, falta: falta, completo: completo, grau: grau, conceito: global, apto: apto, semPontos: completo && semPontos };
  }

  window.bzTacf = { avalia: avalia, ORDEM: ORDEM, NOMES: NOMES };
})();
