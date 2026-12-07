/* Checklist da chegada: marcações, data de apresentação, prazos sugeridos e arquivo de calendário (.ics).
   As contas ficam em window.CK e são testadas em bizu/testes/checklist.test.mjs (node --test bizu/testes/).
   Os prazos são sugestões para se organizar: o que vale é o prazo da OM, e a página diz isso.
   Ao mudar este arquivo, subir o ?v= em checklist-da-chegada.html. */
(function (raiz) {
  'use strict';
  var DIA = 86400000;
  var SITE = 'https://bizudatropa.com/checklist-da-chegada';
  var AVISO = 'Datas sugeridas para se organizar. O prazo que vale é o da sua OM.';
  /* Cada bloco da página e o seu prazo, em dias a partir da apresentação (negativo = antes). */
  var FASES = {
    'assim-que-sair': { tipo: 'ja' },
    familia: { tipo: 'ate', dias: -30 },
    casa: { tipo: 'ate', dias: -15 },
    carro: { tipo: 'ate', dias: -7 },
    chegada: { tipo: 'semana', dias: 7 }
  };

  /* ---------- datas como "AAAA-MM-DD", sem fuso (a conta é em dias inteiros) ---------- */
  function ms(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(iso || ''));
    if (!m) return null;
    var t = Date.UTC(+m[1], +m[2] - 1, +m[3]), d = new Date(t);
    return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3] && +m[1] >= 2000 && +m[1] <= 2100 ? t : null;
  }
  function valida(iso) { return ms(iso) !== null; }
  function iso(t) { return new Date(t).toISOString().slice(0, 10); }
  function somar(d, n) { return iso(ms(d) + n * DIA); }
  function entre(de, ate) { return Math.round((ms(ate) - ms(de)) / DIA); }
  function hojeLocal(agora) { var d = agora || new Date(); return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); }
  function br(d) { return d.slice(8, 10) + '/' + d.slice(5, 7) + '/' + d.slice(0, 4); }
  /* dd/mm, com o ano só quando não é o ano de hoje */
  function curta(d, hoje) { return d.slice(8, 10) + '/' + d.slice(5, 7) + (d.slice(0, 4) !== hoje.slice(0, 4) ? '/' + d.slice(0, 4) : ''); }
  function faltam(n) { return n === 0 ? 'é hoje' : n === 1 ? 'falta 1 dia' : 'faltam ' + n + ' dias'; }
  function itens(n) { return n === 1 ? '1 item em aberto' : n + ' itens em aberto'; }

  /* Prazo de um bloco. Devolve { tipo, quando, fim, texto, atrasado }:
     quando = dia em que o bloco entra no calendário; atrasado = o prazo sugerido já passou. */
  function prazo(fase, apresentacao, hoje) {
    var f = FASES[fase];
    if (!f || !valida(apresentacao) || !valida(hoje)) return null;
    if (f.tipo === 'ja') return { tipo: 'ja', quando: hoje, fim: hoje, texto: 'o quanto antes', atrasado: false };
    if (f.tipo === 'ate') {
      var limite = somar(apresentacao, f.dias), n = entre(hoje, limite);
      if (n >= 0) return { tipo: 'ate', quando: limite, fim: limite, texto: 'até ' + curta(limite, hoje) + ' · ' + faltam(n), atrasado: false };
      return { tipo: 'ate', quando: hoje, fim: hoje, texto: 'o quanto antes (o prazo sugerido era ' + curta(limite, hoje) + ')', atrasado: true };
    }
    var fim = somar(apresentacao, f.dias);
    if (entre(hoje, apresentacao) > 0) return { tipo: 'semana', quando: apresentacao, fim: fim, texto: 'de ' + curta(apresentacao, hoje) + ' a ' + curta(fim, hoje), atrasado: false };
    if (entre(hoje, fim) >= 0) return { tipo: 'semana', quando: hoje, fim: fim, texto: 'nesta semana, até ' + curta(fim, hoje), atrasado: false };
    return { tipo: 'semana', quando: hoje, fim: hoje, texto: 'o quanto antes (a primeira semana terminou em ' + curta(fim, hoje) + ')', atrasado: true };
  }

  /* Quantos dias faltam para a apresentação, em frase. */
  function contagem(apresentacao, hoje) {
    var n = entre(hoje, apresentacao), d = ' (' + br(apresentacao) + ').';
    if (n > 1) return 'Faltam ' + n + ' dias para a apresentação' + d;
    if (n === 1) return 'Falta 1 dia para a apresentação' + d;
    if (n === 0) return 'A apresentação é hoje' + d;
    if (n === -1) return 'A apresentação foi ontem' + d;
    return 'A apresentação foi há ' + (-n) + ' dias' + d;
  }

  /* Blocos com item em aberto, do prazo mais próximo para o mais distante (empate: ordem da página). */
  function emOrdem(grupos, apresentacao, hoje) {
    return grupos.map(function (g, i) { return { g: g, i: i, p: prazo(g.id, apresentacao, hoje), abertos: g.itens.filter(function (x) { return !x.feito; }) }; })
      .filter(function (x) { return x.p && x.abertos.length; })
      .sort(function (a, b) { return entre(b.p.quando, a.p.quando) || a.i - b.i; });
  }

  /* A frase do alto: o que fazer primeiro. grupos = [{ id, titulo, itens: [{ txt, feito }] }] */
  function proximo(grupos, apresentacao, hoje) {
    var fila = emOrdem(grupos, apresentacao, hoje);
    if (!fila.length) return { texto: 'Tudo feito.', alerta: false };
    var x = fila[0], n = itens(x.abertos.length);
    if (x.p.tipo === 'ja' || x.p.atrasado || x.p.quando === hoje) return { texto: 'Agora: ' + x.g.titulo + ' (' + n + ').', alerta: x.p.atrasado };
    return { texto: 'Próximo prazo: ' + x.g.titulo + ', ' + x.p.texto.replace(/ · .*/, '') + ' (' + n + ').', alerta: false };
  }

  /* ---------- arquivo .ics (RFC 5545) ---------- */
  function escapar(t) { return String(t).replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\r?\n/g, '\\n'); }
  function octetos(c) { return c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4; }
  /* linha de até 75 octetos; a continuação começa com um espaço */
  function dobrar(linha) {
    var partes = [], atual = '', tam = 0, limite = 75;
    for (var i = 0; i < linha.length; i++) {
      var c = linha.codePointAt(i), ch = String.fromCodePoint(c), o = octetos(c);
      if (c > 0xFFFF) i++;
      if (tam + o > limite) { partes.push(atual); atual = ' '; tam = 1; }
      atual += ch; tam += o;
    }
    partes.push(atual);
    return partes.join('\r\n');
  }
  function dataIcs(d) { return d.replace(/-/g, ''); }
  function carimbo(agora) { return (agora || new Date()).toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z'); }
  function evento(uid, inicio, fim, titulo, descricao, agora) {
    return ['BEGIN:VEVENT', 'UID:' + uid, 'DTSTAMP:' + carimbo(agora), 'DTSTART;VALUE=DATE:' + dataIcs(inicio), 'DTEND;VALUE=DATE:' + dataIcs(somar(fim, 1)),
      'SUMMARY:' + escapar(titulo), 'DESCRIPTION:' + escapar(descricao), 'URL:' + SITE, 'TRANSP:TRANSPARENT',
      'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:' + escapar(titulo), 'TRIGGER:PT9H', 'END:VALARM', 'END:VEVENT'];
  }
  /* Um evento por bloco com item em aberto e um para o dia da apresentação (se ainda não passou). */
  function ics(grupos, apresentacao, hoje, agora) {
    if (!valida(apresentacao) || !valida(hoje)) return '';
    var chave = dataIcs(apresentacao), linhas = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Bizu da Tropa//Checklist da chegada//PT-BR', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH', 'X-WR-CALNAME:Checklist da chegada'];
    emOrdem(grupos, apresentacao, hoje).forEach(function (x) {
      var texto = 'Em aberto:\n' + x.abertos.map(function (i) { return '- ' + i.txt; }).join('\n') + '\n\nMarque o que já fez: ' + SITE + '\n' + AVISO;
      linhas = linhas.concat(evento('ck-' + x.g.id + '-' + chave + '@bizudatropa.com', x.p.quando, x.p.tipo === 'semana' ? x.p.fim : x.p.quando, 'Checklist da chegada: ' + x.g.titulo, texto, agora));
    });
    if (entre(hoje, apresentacao) >= 0) linhas = linhas.concat(evento('ck-apresentacao-' + chave + '@bizudatropa.com', apresentacao, apresentacao, 'Apresentação na nova OM', 'Data informada por você no checklist da chegada. Confirme com a seção de pessoal.\n' + SITE, agora));
    linhas.push('END:VCALENDAR');
    return linhas.map(dobrar).join('\r\n') + '\r\n';
  }

  raiz.CK = { FASES: FASES, valida: valida, somar: somar, entre: entre, hojeLocal: hojeLocal, br: br, prazo: prazo, contagem: contagem, proximo: proximo, ics: ics, dobrar: dobrar, AVISO: AVISO };

  /* ---------- a página ---------- */
  var doc = raiz.document;
  if (!doc || !doc.querySelector || !doc.querySelector('.ck')) return;
  var K = 'gg_checklist_v1', KD = 'gg_checklist_data_v1';
  var box = [].slice.call(doc.querySelectorAll('.ck input')), feito = {}, data = '';
  var $ = function (id) { return doc.getElementById(id); };
  var campo = $('ck-data'), tirar = $('ck-data-limpar'), linha = $('ck-prox'), calBox = $('ck-cal-box'), cal = $('ck-cal');
  var noApp = !!(raiz.GG_NATIVO || (raiz.Capacitor && raiz.Capacitor.isNativePlatform && raiz.Capacitor.isNativePlatform()));
  try { feito = JSON.parse(localStorage.getItem(K) || '{}') || {}; } catch (e) { feito = {}; }
  try { data = localStorage.getItem(KD) || ''; } catch (e) { data = ''; }
  if (!valida(data)) data = '';
  /* no app, as marcações e a data também ficam nas preferências do aparelho (GG_GUARDAR, do abas.js) */
  function guardar(chave, texto) { var G = raiz.GG_GUARDAR; try { localStorage.setItem(chave, texto); } catch (e) { /* sem espaço */ } if (G) G.gravar(chave, texto); }

  var secoes = [].slice.call(doc.querySelectorAll('.ck-grupo')).filter(function (s) { return FASES[s.id]; });
  var selos = {};
  secoes.forEach(function (s) {
    var p = doc.createElement('p'); p.className = 'ck-quando'; p.hidden = true;
    var h = s.querySelector('h2'); if (h) h.insertAdjacentElement('afterend', p);
    selos[s.id] = p;
  });
  /* cada item pertence ao bloco em que está, a não ser que diga outra fase (data-fase) */
  function grupos() {
    var por = {}, lista = secoes.map(function (s) { var g = { id: s.id, titulo: s.querySelector('h2').textContent.trim(), itens: [] }; por[s.id] = g; return g; });
    box.forEach(function (b) {
      var sec = b.closest('.ck-grupo'), fase = b.dataset.fase || (sec && sec.id), t = b.closest('label').querySelector('.txt');
      if (por[fase]) por[fase].itens.push({ txt: t ? t.textContent.trim() : '', feito: b.checked });
    });
    return lista;
  }
  function desenhar() {
    var n = box.filter(function (b) { return b.checked; }).length;
    $('feitos').textContent = n;
    $('barra').style.width = (100 * n / box.length) + '%';
    var hoje = hojeLocal(), gs = grupos(), tem = !!data;
    if (campo && campo.value !== data) campo.value = data;
    if (tirar) tirar.hidden = !tem;
    gs.forEach(function (g) {
      var selo = selos[g.id], p = tem ? prazo(g.id, data, hoje) : null;
      if (!selo) return;
      selo.hidden = !p;
      if (!p) return;
      var abertos = g.itens.filter(function (x) { return !x.feito; }).length;
      selo.textContent = abertos ? 'Prazo sugerido: ' + p.texto : 'Feito';
      selo.className = 'ck-quando' + (!abertos ? ' ok' : p.atrasado ? ' alerta' : '');
    });
    if (linha) {
      linha.hidden = !tem;
      if (tem) { var px = proximo(gs, data, hoje); linha.textContent = contagem(data, hoje) + ' ' + px.texto; linha.className = 'ck-prox' + (px.alerta ? ' alerta' : ''); }
    }
    if (calBox) calBox.hidden = !tem || noApp || n === box.length;
  }
  box.forEach(function (b) {
    b.checked = !!feito[b.dataset.id];
    b.addEventListener('change', function () { if (b.checked) feito[b.dataset.id] = 1; else delete feito[b.dataset.id]; guardar(K, JSON.stringify(feito)); desenhar(); });
  });
  if (campo) campo.addEventListener('change', function () {
    var v = campo.value;
    if (v && !valida(v)) return;
    data = v || ''; guardar(KD, data); desenhar();
    if (data && raiz.gtag) { try { raiz.gtag('event', 'checklist_data'); } catch (e) { /* sem métricas */ } }
  });
  if (tirar) tirar.addEventListener('click', function () { data = ''; guardar(KD, ''); desenhar(); if (campo) campo.focus(); });
  if (cal) cal.addEventListener('click', function () {
    var texto = ics(grupos(), data, hojeLocal());
    if (!texto) return;
    var a = doc.createElement('a'), url = URL.createObjectURL(new Blob([texto], { type: 'text/calendar;charset=utf-8' }));
    a.href = url; a.download = 'checklist-da-chegada.ics'; doc.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
    if (raiz.gtag) { try { raiz.gtag('event', 'checklist_calendario'); } catch (e) { /* sem métricas */ } }
  });
  $('imprimir').addEventListener('click', function () { raiz.print(); });
  $('limpar').addEventListener('click', function () {
    if (!raiz.confirm('Desmarcar todos os itens?')) return;
    feito = {}; guardar(K, '{}'); box.forEach(function (b) { b.checked = false; }); desenhar();
  });
  desenhar();
  /* o dia vira com a página aberta: refaz a conta quando a pessoa volta para ela */
  doc.addEventListener('visibilitychange', function () { if (!doc.hidden) desenhar(); });
  function doAparelho() {
    var G = raiz.GG_GUARDAR; if (!G) return;
    G.ler(K).then(function (t) { if (!t) return; try { feito = JSON.parse(t) || {}; } catch (e) { return; } box.forEach(function (b) { b.checked = !!feito[b.dataset.id]; }); desenhar(); });
    G.ler(KD).then(function (t) { if (t && valida(t)) { data = t; desenhar(); } });
  }
  if (doc.readyState === 'loading') doc.addEventListener('DOMContentLoaded', doAparelho); else doAparelho();
})(typeof window !== 'undefined' ? window : globalThis);
