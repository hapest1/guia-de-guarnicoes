/* Anúncio nativo do AdMob na página da cidade (só no app). O build-www.mjs inclui este arquivo só nas fichas.
   Um por página, entre "Clima" e "O que fazer e lazer": é onde não há botão nem link por perto.
   A página só reserva o lugar; quem desenha é o app (AnuncioNativo.swift).
   - só pede depois do consentimento (abas.js avisa com gg_ads_ok / evento gg-anuncios);
   - o espaço nasce fechado e só abre com o anúncio pronto, a rolagem parada e o lugar ainda abaixo da tela:
     o texto que a pessoa está lendo nunca pula;
   - sem anúncio, o espaço não aparece;
   - some enquanto houver menu ou aviso aberto, porque a parte nativa ficaria por cima deles. */
(function () {
  'use strict';
  var CFG = window.GG_APP || {}, P = (window.Capacitor && window.Capacitor.Plugins) || {}, N = P.AnuncioNativo;
  var TESTE = 'ca-app-pub-3940256099942544/3986624511'; /* ID de teste do Google para nativo */
  var adId = CFG.testing ? TESTE : CFG.nativeId;
  var depois = document.getElementById('sec-cultura');
  if (!N || !adId || !depois || !document.getElementById('sec-clima')) return;

  var root = document.documentElement, menu = document.getElementById('menu');
  var css = document.createElement('style');
  css.textContent = '.gg-nativo{box-sizing:border-box;width:100%;max-width:480px;margin:0 auto;height:0}' +
    '.gg-nativo.aberto{margin-top:36px;margin-bottom:20px}' +
    '@media (min-width:860px){.gg-nativo{margin-left:252px;margin-right:0;max-width:min(480px,calc(100% - 252px))}}' +
    'html.gg-nativo-na-tela .totop{visibility:hidden;pointer-events:none}@media print{.gg-nativo{display:none}}';
  document.head.appendChild(css);
  var vaga = document.createElement('div');
  vaga.className = 'gg-nativo'; vaga.setAttribute('role', 'complementary'); vaga.setAttribute('aria-label', 'Anúncio');
  vaga.hidden = true;
  depois.parentNode.insertBefore(vaga, depois);

  var pagina = Date.now().toString(36) + Math.random().toString(36).slice(2);
  var estado = 'ocioso', altura = 0, largura = 0, quando = 0;

  function liberado() { try { return sessionStorage.getItem('gg_ads_ok') === '1'; } catch (e) { return false; } }
  function larguraDaVaga() {
    if (!vaga.hidden) return vaga.getBoundingClientRect().width;
    vaga.hidden = false; var l = vaga.getBoundingClientRect().width; vaga.hidden = true; return l;
  }
  function coberto() {
    return !!(menu && (menu.classList.contains('open') || (innerWidth >= 860 && menu.querySelector('details[open]')))) ||
      !!document.querySelector('.gg-offline');
  }

  function carregar() {
    estado = 'carregando'; largura = larguraDaVaga();
    N.carregar({ pagina: pagina, adId: adId, largura: largura }).then(function (r) {
      altura = (r && r.altura) || 0; quando = Date.now();
      if (!altura) { fechar(); return; }
      estado = vaga.hidden ? 'pronto' : 'aberto';
      if (estado === 'aberto') vaga.style.height = altura + 'px';
      agir();
    }).catch(fechar); /* sem anúncio: não insiste nesta página */
  }
  function fechar() { estado = 'fim'; vaga.hidden = true; vaga.classList.remove('aberto'); vaga.style.height = ''; root.classList.remove('gg-nativo-na-tela'); }

  function posicionar() {
    if (estado !== 'aberto') return;
    if (coberto()) { N.esconder({ pagina: pagina }); return; }
    var r = vaga.getBoundingClientRect(), topo = 0, fixo = document.querySelector('header.top'), nav = document.querySelector('main > .secnav');
    if (Math.abs(r.width - largura) > 0.5) {
      largura = r.width;
      N.medir({ pagina: pagina, largura: largura }).then(function (m) { altura = m.altura; vaga.style.height = altura + 'px'; posicionar(); }).catch(function () {});
      return;
    }
    if (fixo) topo = (parseFloat(getComputedStyle(fixo).top) || 0) + fixo.offsetHeight;
    if (nav) { var n = nav.getBoundingClientRect(); if (n.height && n.left < r.right && n.right > r.left) topo += n.height; }
    var base = parseFloat(getComputedStyle(root).getPropertyValue('--ad-h')) || 0;
    var lugar = { pagina: pagina, x: r.left + scrollX, y: r.top + scrollY, largura: r.width, topo: topo, base: base };
    N.posicionar(lugar).then(function (x) {
      /* outra cidade usou a vaga e a pessoa voltou para cá: pede um anúncio novo */
      if (x && x.ok === false && estado === 'aberto' && !document.hidden) carregar();
    }).catch(function () {});
  }

  /* Chamado só com a rolagem parada */
  function agir() {
    if (estado === 'fim' || estado === 'carregando') return;
    if (estado === 'aberto') { posicionar(); return; }
    var dist = depois.getBoundingClientRect().top - innerHeight; /* quanto falta para a vaga entrar na tela */
    if (estado === 'pronto') {
      if (Date.now() - quando > 33e5) { estado = 'ocioso'; N.remover({ pagina: pagina }); } /* anúncio vale 1 hora */
      else if (dist > 0 && parado) {
        vaga.hidden = false; vaga.classList.add('aberto'); vaga.style.height = altura + 'px';
        estado = 'aberto'; posicionar(); return;
      }
    }
    if (estado === 'ocioso' && liberado() && navigator.onLine && dist > 0 && dist < innerHeight * 2) carregar();
  }

  var parado = true, relogio;
  function parou() { parado = true; agir(); }
  addEventListener('scroll', function () { parado = false; clearTimeout(relogio); relogio = setTimeout(parou, 160); }, { passive: true });
  addEventListener('resize', function () { clearTimeout(relogio); relogio = setTimeout(parou, 160); });
  addEventListener('gg-anuncios', agir);
  addEventListener('online', agir);
  addEventListener('pagehide', function () { N.esconder({ pagina: pagina }); });
  addEventListener('pageshow', function (e) { if (e.persisted) agir(); });
  /* Texto acima mudou de altura (foto que carregou, lista que abriu): o anúncio acompanha na hora */
  if (window.ResizeObserver) new ResizeObserver(function () { posicionar(); }).observe(document.body);
  if (window.MutationObserver) {
    if (menu) new MutationObserver(posicionar).observe(menu, { attributes: true, attributeFilter: ['class', 'open'], subtree: true });
    new MutationObserver(posicionar).observe(document.body, { childList: true });
    new MutationObserver(posicionar).observe(root, { attributes: true, attributeFilter: ['style'] }); /* altura do banner e do cabeçalho */
  }
  /* O botão "voltar ao topo" flutua sobre a página: some enquanto o anúncio está na tela, para não encostar nele */
  if (window.IntersectionObserver) new IntersectionObserver(function (es) {
    root.classList.toggle('gg-nativo-na-tela', estado === 'aberto' && es[es.length - 1].isIntersecting);
  }).observe(vaga);
  agir();
})();
