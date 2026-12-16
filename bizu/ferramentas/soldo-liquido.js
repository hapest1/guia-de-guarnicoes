/* Soldo Líquido. Números em #sl-dados (gerados por bizu/soldo_liquido.py). Contas em centavos inteiros, sem biblioteca. */
(function () {
  var $ = function (i) { return document.getElementById(i); };
  var D = JSON.parse($('sl-dados').textContent), posto, nome, ultimo;
  var f2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), fp = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 2 });
  function rs(c) { return 'R$\u00a0' + f2.format(c / 100); }
  function cent(v) { return Math.round(v * 100); }
  // p% de um valor em centavos, meio centavo para cima; p tem no máximo 2 casas
  function parte(c, p) { return Math.floor((c * cent(p) + 5000) / 10000); }
  function pct(l, v) { for (var i = 0; i < l.length; i++) if (l[i][0] === v) return l[i][2]; return 0; }

  function imposto(tributavel, pensao, dependentes, alimenticia) {
    var I = D.ir, R = I.reducao, legal = pensao + dependentes * cent(I.dependente) + (alimenticia || 0), simples = cent(I.simplificado);
    var base = Math.max(0, tributavel - Math.max(legal, simples));
    var f = I.faixas.filter(function (x) { return x[0] === null || base <= cent(x[0]); })[0];
    var bruto = Math.max(0, Math.round(base * f[1] / 100 - cent(f[2])));
    var red = tributavel <= cent(R.ate) ? cent(R.maxima) : tributavel <= cent(R.fim) ? Math.round(cent(R.constante) - R.coeficiente * tributavel) : 0;
    red = Math.min(bruto, Math.max(0, red));
    return { valor: bruto - red, base: base, antes: bruto, reducao: red, deducao: Math.max(legal, simples), simples: simples >= legal };
  }

  // o = {especial, hab, saude, dependentes, representacao, localidade, organica, permanencia, anos, opcional, alimenticia (centavos)}
  function conta(id, o) {
    var p = D.postos[id], soldo = cent(p.soldo), esp = o.especial && D.casos_especiais[id];
    var disp = esp ? esp.disponibilidade : p.disponibilidade, tempo = o.anos > disp;
    var ganhos = [['Soldo', null, soldo, 1], ['Adicional militar', p.militar, 0, 1], ['Habilitação', o.hab, 0, 1],
      tempo ? ['Tempo de serviço', o.anos, 0, 1] : ['Disponibilidade militar', disp, 0, 1],
      ['Compensação orgânica', o.organica, 0, 1], ['Permanência', o.permanencia, 0, 1],
      ['Localidade especial', o.localidade, 0, 0], ['Representação', o.representacao, 0, 0]];
    var bruto = 0, base = 0;
    ganhos.forEach(function (g) { if (g[1] !== null) g[2] = parte(soldo, g[1]); bruto += g[2]; if (g[3]) base += g[2]; });
    var falta = cent(D.salario_minimo) - bruto;
    if (falta > 0) { ganhos.push(['Complemento até o salário mínimo', null, falta, 0]); bruto += falta; }
    var pensao = parte(base, D.pensao.aliquota), extra = o.opcional ? parte(base, D.pensao.opcional) : 0;
    var saude = D.sem_fundo_saude.indexOf(id) < 0 ? parte(base, o.saude) : 0, alim = o.alimenticia || 0, ir = imposto(bruto, pensao + extra, o.dependentes, alim);
    return { ganhos: ganhos.filter(function (g) { return g[2] > 0; }), bruto: bruto, base: base, ir: ir,
      descontos: [['Pensão militar', D.pensao.aliquota, pensao], ['Pensão militar, parte opcional', D.pensao.opcional, extra], ['Fundo de saúde', o.saude, saude], ['Imposto de Renda', null, ir.valor], ['Pensão alimentícia', null, alim]]
        .filter(function (d, i) { return d[2] > 0 || i === 3; }),
      liquido: bruto - pensao - extra - saude - ir.valor - alim };
  }

  function numero(id, max) { var t = $(id).value.trim().replace(/^R\$\s*/, ''); t = t.indexOf(',') >= 0 ? t.replace(/\./g, '').replace(',', '.') : /^\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, '') : t; var v = t === '' ? null : /^\d*\.?\d*$/.test(t) && t !== '.' ? +t : NaN; return v !== null && !(v <= max) ? NaN : v; }
  function inteiro(id) { return +$(id).value || 0; }

  function tela() {
    var esp = D.casos_especiais[posto], semSaude = D.sem_fundo_saude.indexOf(posto) >= 0, geral = D.representacao.sempre.indexOf(posto) >= 0;
    $('sl-esp-l').hidden = !esp; if (esp) $('sl-esp-t').textContent = esp.rotulo;
    $('sl-saude-c').hidden = semSaude; $('sl-sem-saude').hidden = !semSaude;
    $('sl-rep-l').hidden = geral;
    var saude = semSaude ? 0 : numero('sl-saude', D.fundo_saude_maximo), erro = saude !== saude;
    if (!erro && saude !== null) saude = Math.round(saude * 100) / 100;
    $('sl-saude-e').textContent = erro ? 'Digite um número de 0 a ' + fp.format(D.fundo_saude_maximo) + '.' : '';
    $('sl-saude').setAttribute('aria-invalid', erro);
    var alim = numero('sl-alim', 1e7), erroAlim = alim !== alim;
    $('sl-alim-e').textContent = erroAlim ? 'Digite um valor em reais, como 1.500,00.' : '';
    $('sl-alim').setAttribute('aria-invalid', erroAlim);
    var hab = $('sl-hab').value;
    var r = ultimo = conta(posto, { especial: $('sl-esp').checked, hab: pct(D.habilitacao, hab), saude: erro ? 0 : saude || 0, dependentes: inteiro('sl-dep'),
      representacao: geral || $('sl-rep').checked ? D.representacao.percentual : 0, localidade: pct(D.localidade, $('sl-loc').value), organica: pct(D.organica, $('sl-org').value),
      permanencia: inteiro('sl-per'), anos: inteiro('sl-anos'), opcional: $('sl-opc').checked, alimenticia: erroAlim ? 0 : cent(alim || 0) });
    var falta = [];
    if (!hab) falta.push('a habilitação');
    if (erro || saude === null) falta.push('o fundo de saúde');
    r.falta = falta;
    $('sl-val').textContent = rs(r.liquido);
    $('sl-falta').textContent = falta.length ? 'Ainda sem ' + falta.join(' e ') + '. Preencha para fechar a conta.' : '';
    var q = r.liquido / r.bruto * 100;
    $('sl-cheio').style.width = q + '%';
    $('sl-cem').textContent = 'De cada R$\u00a0100 do bruto, R$\u00a0' + Math.round(q) + ' chegam na conta.';
    function linhas(l, s) { return l.map(function (x) { return '<div><dt>' + x[0] + (x[1] ? ' <small>' + fp.format(x[1]) + '%</small>' : '') + '</dt><dd>' + (s && x[2] ? s : '') + rs(x[2]) + '</dd></div>'; }).join(''); }
    function total(n, v) { return '<div class="tot"><dt>' + n + '</dt><dd>' + rs(v) + '</dd></div>'; }
    $('sl-ganhos').innerHTML = linhas(r.ganhos) + total('Total bruto', r.bruto);
    $('sl-desc').innerHTML = linhas(r.descontos, '\u2212') + total('Total de descontos', r.bruto - r.liquido);
    var i = r.ir;
    $('sl-ir').innerHTML = linhas([['Rendimento do mês', null, r.bruto], [i.simples ? 'Desconto simplificado' : 'Pensão militar, dependentes e pensão alimentícia', null, i.deducao], ['Base de cálculo', null, i.base], ['Imposto pela tabela', null, i.antes], ['Redução da Lei 15.270', null, i.reducao]]) + total('Imposto do mês', i.valor);
    $('cs-ok').textContent = '';
  }

  function copia(t) {
    function antigo() {
      var a = document.createElement('textarea'), ok = false;
      a.value = t; a.style.cssText = 'position:fixed;top:0;opacity:0'; document.body.appendChild(a); a.select();
      try { ok = document.execCommand('copy'); } catch (e) {}
      a.remove(); return ok ? Promise.resolve() : Promise.reject();
    }
    return navigator.clipboard ? navigator.clipboard.writeText(t).catch(antigo) : antigo();
  }
  $('sl-comp').addEventListener('click', function () {
    var t = (nome + ': bruto de ' + rs(ultimo.bruto) + ' e líquido estimado de ' + rs(ultimo.liquido) + (ultimo.falta.length ? ' (sem ' + ultimo.falta.join(' e ') + ')' : '') + '. Calcule o seu:').replace(/\u00a0/g, ' ');
    var url = location.origin + location.pathname + '?posto=' + posto;
    // no celular abre a folha de compartilhar; no computador copia o texto
    if (navigator.share && matchMedia('(pointer:coarse)').matches) { navigator.share({ text: t, url: url }).catch(function () {}); return; }
    copia(t + ' ' + url).then(function () { $('cs-ok').textContent = 'Texto e link copiados. É só colar.'; },
      function () { $('cs-ok').textContent = 'Não deu para copiar. Copie o endereço desta página.'; });
  });

  $('sl-form').addEventListener('input', function (e) { if (e.target.id !== 'posto') tela(); });
  $('sl-form').addEventListener('change', function (e) { if (e.target.id !== 'posto') tela(); });
  $('sl-form').addEventListener('submit', function (e) { e.preventDefault(); });
  window.bzLiquido = conta; // usado pelo teste bizu/testes/soldo-liquido.test.mjs
  bzPosto.liga($('posto'), function (id, n) { posto = id; nome = n; $('sl-esp').checked = false; tela(); });
})();
