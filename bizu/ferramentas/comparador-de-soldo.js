/* Comparador de Soldo. Números em #cs-dados (gerados por bizu/comparador_soldo.py). Gráfico em SVG, sem biblioteca. */
(function () {
  var $ = function (i) { return document.getElementById(i); };
  var D = JSON.parse($('cs-dados').textContent), N = D.anos.length, U = N - 1, A0 = D.anos[0], AU = D.anos[U];
  var posto, nome, visao = 'minimo', ano = U, geo;
  var f2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  var f1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  var fe = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });
  function rs(v) { return 'R$ ' + f2.format(v); }
  function soldo(i) { return D.soldos[posto][i]; }
  function corr(i) { return soldo(0) * D.fator[i]; }
  function min(i) { return soldo(i) / D.minimo[i]; }
  function r1(v) { return Math.round(v * 1000) / 10; }
  function dif(i) { return r1(soldo(i) / corr(i) - 1); }
  function vari() { return r1(min(U) / min(0) - 1); }
  function pct(v) { return (v > 0 ? '+' : v < 0 ? '−' : '') + f1.format(Math.abs(v)) + '%'; }
  function lado(v) { return v < 0 ? 'abaixo' : v > 0 ? 'acima' : 'igual'; }
  function linhas(l) { return l.map(function (x) { return '<div><dt>' + (x[2] ? '<i class="' + x[2] + '"></i>' : '') + x[0] + '</dt><dd>' + x[1] + '</dd></div>'; }).join(''); }

  function resultado() {
    var ip = visao === 'ipca', d = ip ? dif(U) : vari(), l = lado(d), r = rs(Math.abs(soldo(U) - corr(U)));
    $('cs-res').className = 'cs-res ' + l;
    $('cs-rot').textContent = ip ? 'Soldo atual x inflação desde ' + A0 : 'Soldo em salários mínimos, ' + A0 + ' a ' + AU;
    $('cs-pct').textContent = ip ? (l === 'igual' ? 'Igual à inflação' : f1.format(Math.abs(d)) + '% ' + l + ' da inflação') : pct(d);
    $('cs-txt').textContent = ip
      ? (l === 'igual' ? 'O soldo atual vale o mesmo que o de ' + A0 + ' corrigido pelo IPCA.'
        : 'O soldo atual é ' + r + (l === 'abaixo' ? ' menor' : ' maior') + ' que o de ' + A0 + ' corrigido pelo IPCA.')
      : 'No período, o soldo subiu ' + f1.format(r1(soldo(U) / soldo(0) - 1)) + '% e o salário mínimo subiu ' + f1.format(r1(D.minimo[U] / D.minimo[0] - 1)) + '%.';
    $('cs-vs').innerHTML = linhas(ip
      ? [['Soldo em ' + A0, rs(soldo(0))], ['Soldo de ' + A0 + ' corrigido pelo IPCA', rs(corr(U))], ['Soldo atual (' + AU + ')', rs(soldo(U))]]
      : [['Em ' + A0 + ', o soldo valia', f2.format(min(0)) + ' mínimos'], ['Em ' + AU + ', o soldo vale', f2.format(min(U)) + ' mínimos'], ['Variação', pct(d)]]);
    $('cs-ok').textContent = '';
  }

  function leitura() {
    var a = D.anos[ano], ip = visao === 'ipca';
    $('cs-ano').innerHTML = a + (ip && ano === U && D.parcial ? ' <small>(inflação até ' + D.parcial + ')</small>' : '');
    $('cs-itens').innerHTML = linhas(ip
      ? [['Soldo', rs(soldo(ano)), 's'], ['Soldo de ' + A0 + ' corrigido', rs(corr(ano)), 'c'], ['Diferença', pct(dif(ano))]]
      : [['Soldo', rs(soldo(ano))], ['Salário mínimo', rs(D.minimo[ano])], ['O soldo ' + (ano === U ? 'vale' : 'valia'), f2.format(min(ano)) + ' mínimos', 's']]);
    var b = $('cs-barra');
    b.value = a;
    b.setAttribute('aria-valuetext', a + ': ' + (ip ? 'soldo ' + rs(soldo(ano)) + ', soldo de ' + A0 + ' corrigido ' + rs(corr(ano)) : f2.format(min(ano)) + ' salários mínimos'));
  }

  function passo(max) {
    var p = Math.pow(10, Math.floor(Math.log(max / 4) / Math.LN10)), m = max / 4 / p;
    return p * (m <= 1 ? 1 : m <= 2 ? 2 : m <= 2.5 ? 2.5 : m <= 5 ? 5 : 10);
  }
  function desenha() {
    var g = $('cs-graf'), W = g.clientWidth, H = W < 560 ? 230 : 290;
    if (!W) return;
    var ip = visao === 'ipca', series = ip ? [[corr, 'c'], [soldo, 's']] : [[min, 's']], max = 0, s = '';
    series.forEach(function (q) { D.anos.forEach(function (_, k) { max = Math.max(max, q[0](k)); }); });
    var p = passo(max), topo = Math.ceil(max / p - 1e-9) * p, e = ip ? (topo >= 10000 ? 56 : 48) : 34, b = 26, t = 12, d = 8, fx = (W - e - d) / N;
    var x = function (k) { return +(e + fx * (k + 0.5)).toFixed(1); }, y = function (v) { return +(t + (H - t - b) * (1 - v / topo)).toFixed(1); };
    geo = { e: e, fx: fx };
    for (var v = 0; v <= topo + p / 2; v += p)
      s += '<line class="gr" x1="' + e + '" x2="' + (W - d) + '" y1="' + y(v) + '" y2="' + y(v) + '"/><text x="' + (e - 8) + '" y="' + (y(v) + 4) + '" text-anchor="end">' + fe.format(v) + '</text>';
    D.anos.forEach(function (a, i) {
      if ((U - i) % 5 === 0) s += '<text x="' + Math.min(x(i), W - 17) + '" y="' + (H - 5) + '" text-anchor="middle">' + a + '</text>';
    });
    s += '<line class="mira" x1="' + x(ano) + '" x2="' + x(ano) + '" y1="' + t + '" y2="' + y(0) + '"/>';
    series.forEach(function (q) {
      s += '<path class="l ' + q[1] + '" d="' + D.anos.map(function (_, k) { return (k ? 'L' : 'M') + x(k) + ' ' + y(q[0](k)); }).join('') + '"/>';
      if (!ip) D.anos.forEach(function (_, k) { s += '<circle class="p ' + q[1] + '" r="3.5" cx="' + x(k) + '" cy="' + y(q[0](k)) + '"/>'; });
    });
    series.forEach(function (q) { s += '<circle class="p ' + q[1] + '" r="6" cx="' + x(ano) + '" cy="' + y(q[0](ano)) + '"/>'; });
    g.innerHTML = '<svg width="' + W + '" height="' + H + '" viewBox="0 0 ' + W + ' ' + H + '">' + s + '</svg>';
    leitura();
  }

  function tabela() {
    var ip = visao === 'ipca', c = ip ? ['Soldo (R$)', 'Corrigido (R$)', 'Diferença'] : ['Soldo (R$)', 'Salário mínimo (R$)', 'Em mínimos'];
    $('cs-tab').innerHTML = '<thead><tr><th scope="col">Ano</th>' + c.map(function (t) { return '<th scope="col">' + t + '</th>'; }).join('') + '</tr></thead><tbody>'
      + D.anos.map(function (a, i) {
        return '<tr><th scope="row">' + a + '</th><td>' + f2.format(soldo(i)) + '</td><td>' + f2.format(ip ? corr(i) : D.minimo[i]) + '</td><td>' + (ip ? pct(dif(i)) : f2.format(min(i))) + '</td></tr>';
      }).join('') + '</tbody>';
  }
  function tudo() { resultado(); desenha(); tabela(); }

  function vaiPara(k) { k = Math.max(0, Math.min(U, k)); if (k !== ano) { ano = k; desenha(); } }
  var g = $('cs-graf');
  function toque(e) { if (geo) vaiPara(Math.floor((e.clientX - g.getBoundingClientRect().left - geo.e) / geo.fx)); }
  g.addEventListener('pointerdown', toque);
  g.addEventListener('pointermove', function (e) { if (e.pointerType === 'mouse' || e.buttons) toque(e); });
  $('cs-barra').addEventListener('input', function () { vaiPara(this.value - A0); });

  var botoes = [].slice.call(document.querySelectorAll('[data-visao]'));
  function muda(v) {
    visao = v;
    botoes.forEach(function (o) { o.setAttribute('aria-pressed', o.getAttribute('data-visao') === v); });
  }
  botoes.forEach(function (b) { b.addEventListener('click', function () { muda(b.getAttribute('data-visao')); tudo(); }); });

  function copia(t) {
    function antigo() {
      var a = document.createElement('textarea'), ok = false;
      a.value = t; a.style.cssText = 'position:fixed;top:0;opacity:0'; document.body.appendChild(a); a.select();
      try { ok = document.execCommand('copy'); } catch (e) {}
      a.remove(); return ok ? Promise.resolve() : Promise.reject();
    }
    return navigator.clipboard ? navigator.clipboard.writeText(t).catch(antigo) : antigo();
  }
  $('cs-comp').addEventListener('click', function () {
    var ip = visao === 'ipca', d = dif(U), l = lado(d), url = location.origin + location.pathname + '?posto=' + posto + (ip ? '&visao=ipca' : '');
    var t = nome + ': ' + (ip
      ? 'o soldo de ' + A0 + ' (' + rs(soldo(0)) + '), corrigido pelo IPCA, valeria ' + rs(corr(U)) + '. O soldo atual é ' + rs(soldo(U)) + ', ' + (l === 'igual' ? 'igual à inflação.' : f1.format(Math.abs(d)) + '% ' + l + ' da inflação.')
      : 'em ' + A0 + ' o soldo valia ' + f2.format(min(0)) + ' salários mínimos. Em ' + AU + ' vale ' + f2.format(min(U)) + '.') + ' Veja o seu no Comparador de Soldo:';
    t = t.replace(/ /g, ' ');
    // no celular abre a folha de compartilhar; no computador copia o texto
    if (navigator.share && matchMedia('(pointer:coarse)').matches) { navigator.share({ text: t, url: url }).catch(function () {}); return; }
    copia(t + ' ' + url).then(function () { $('cs-ok').textContent = 'Texto e link copiados. É só colar.'; },
      function () { $('cs-ok').textContent = 'Não deu para copiar. Copie o endereço desta página.'; });
  });

  if (/[?&]visao=ipca\b/.test(location.search)) muda('ipca');
  bzPosto.liga($('posto'), function (id, n) { posto = id; nome = n; tudo(); });
  var larg = g.clientWidth;
  addEventListener('resize', function () { if (g.clientWidth !== larg) { larg = g.clientWidth; desenha(); } });
})();
