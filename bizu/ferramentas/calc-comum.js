/* Peças comuns às calculadoras de carreira (bizu/calculadoras.py): números, datas, lista de resultado e botão de compartilhar. */
(function () {
  var f2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }), n0 = new Intl.NumberFormat('pt-BR');
  var C = window.bzCalc = {
    rs: function (c) { return 'R$ ' + f2.format(c / 100); },
    n: function (v) { return n0.format(v); },
    cent: function (v) { return Math.round(v * 100); },
    // p% de um valor em centavos, meio centavo para cima; p tem no máximo 2 casas
    parte: function (c, p) { return Math.floor((c * Math.round(p * 100) + 5000) / 10000); },
    // dia em número (dias desde 01/01/1970, sem fuso) a partir de AAAA-MM-DD, e de volta
    dia: function (s) { var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || ''); return m ? Date.UTC(+m[1], m[2] - 1, +m[3]) / 864e5 : NaN; },
    iso: function (n) { return new Date(n * 864e5).toISOString().slice(0, 10); },
    br: function (n) { var s = C.iso(n); return s.slice(8) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4); },
    // texto digitado: null se vazio, NaN se inválido. Aceita 5.000,00 e 5000.5
    valor: function (t) {
      t = String(t).trim().replace(/^R\$\s*/, '');
      if (t === '') return null;
      if (t.indexOf(',') >= 0) t = t.replace(/\./g, '').replace(',', '.');
      else if (/^\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, '');
      return /^\d+(\.\d{0,2})?$/.test(t) ? +t : NaN;
    },
    inteiro: function (t) { t = String(t).trim(); return t === '' ? null : /^\d+$/.test(t) ? +t : NaN; },
    // linhas [rótulo, valor já formatado, classe opcional] para um <dl>
    lista: function (l) {
      return l.map(function (x) { return '<div' + (x[2] ? ' class="' + x[2] + '"' : '') + '><dt>' + x[0] + '</dt><dd>' + x[1] + '</dd></div>'; }).join('');
    },
    compartilha: function (botao, ok, texto) {
      function copia(t) {
        function antigo() {
          var a = document.createElement('textarea'), feito = false;
          a.value = t; a.style.cssText = 'position:fixed;top:0;opacity:0'; document.body.appendChild(a); a.select();
          try { feito = document.execCommand('copy'); } catch (e) {}
          a.remove(); return feito ? Promise.resolve() : Promise.reject();
        }
        return navigator.clipboard ? navigator.clipboard.writeText(t).catch(antigo) : antigo();
      }
      botao.addEventListener('click', function () {
        var t = texto().replace(/ /g, ' '), url = location.origin + location.pathname;
        // no celular abre a folha de compartilhar; no computador copia o texto
        if (navigator.share && matchMedia('(pointer:coarse)').matches) { navigator.share({ text: t, url: url }).catch(function () {}); return; }
        copia(t + ' ' + url).then(function () { ok.textContent = 'Texto e link copiados. É só colar.'; },
          function () { ok.textContent = 'Não deu para copiar. Copie o endereço desta página.'; });
      });
    },
    // liga o formulário: qualquer mudança refaz a tela
    liga: function (form, tela) {
      form.addEventListener('input', tela); form.addEventListener('change', tela);
      form.addEventListener('submit', function (e) { e.preventDefault(); });
    },
    erro: function (campo, aviso, texto) { aviso.textContent = texto || ''; campo.setAttribute('aria-invalid', !!texto); }
  };
})();
