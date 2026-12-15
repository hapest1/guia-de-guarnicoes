/* Teste Físico do Exército. Tabelas em #tf-dados (geradas por bizu/teste_fisico.py a partir de teste-fisico.json). */
(function () {
  var $ = function (i) { return document.getElementById(i); };
  var D = JSON.parse($('tf-dados').textContent), ultimo;
  var NIVEIS = ['I', 'R', 'B', 'MB', 'E'], MINIMO = { PBD: 'R', PAD: 'B', PED: 'MB' };
  var ORDEM = ['corrida_12min_m', 'flexao_bracos', 'abdominal_supra', 'barra_fixa', 'ppm'];
  var NOMES = { corrida_12min_m: 'Corrida de 12 minutos', flexao_bracos: 'Flexão de braços', abdominal_supra: 'Abdominal supra', barra_fixa: 'Barra fixa', ppm: 'Pista de obstáculos (PPM)' };
  var PADRAO = { PBD: 'Mínimo: Regular. Vale para todos, e também para quem está no 1º teste na unidade operativa, volta de licença ou é músico.',
    PAD: 'Mínimo: Bom. Para quem serve em unidade operativa.', PED: 'Mínimo: Muito Bom. Para a força de emprego estratégico da linha bélica.' };
  var n0 = new Intl.NumberFormat('pt-BR');

  function tempo(s) { return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function segundos(t) { var m = /^(\d{1,2})[:.,\s](\d{2})$/.exec(t) || /^(\d{1,2})(\d{2})$/.exec(t); return m && +m[2] < 60 ? +m[1] * 60 + +m[2] : NaN; }
  function faixa(l, idade) { return l.filter(function (r) { return idade >= r.idade_de && idade <= r.idade_ate; })[0]; }
  function tabela(sexo, linha) { return D.tabelas.filter(function (t) { return t.sexo === sexo && t.linha === linha; })[0]; }
  function pistaPossivel(o) { return o.linha === 'LEMB' && o.padrao !== 'PBD' && o.idade >= 18 && o.idade <= 39; }

  // o = {sexo, idade, linha, padrao, pista}. Devolve as provas que valem para o perfil, com a linha da tabela de cada uma.
  function provas(o) {
    var t = tabela(o.sexo, o.linha), l = [];
    if (o.padrao === 'PED' && o.linha !== 'LEMB') o.padrao = 'PAD';
    ORDEM.forEach(function (id) {
      if (!t.provas[id] || (id === 'ppm' && !(o.pista && pistaPossivel(o)))) return;
      var r = faixa(t.provas[id], o.idade);
      if (!r) return;
      var p = { id: id, nome: NOMES[id], linha: r, so: !!r.somente_suficiencia, segundos: id === 'ppm' || r.sustentacao_minima_segundos !== undefined };
      if (id === 'ppm') { p.minimo = segundos(r['tempo_maximo_' + o.padrao]); p.maximo = true; }
      else p.minimo = p.so ? (r.minimo !== undefined ? r.minimo : r.sustentacao_minima_segundos) : r[MINIMO[o.padrao]][0];
      l.push(p);
    });
    return l;
  }

  // res = {prova: número (repetições, metros ou segundos)}; prova sem número fica pendente
  function avalia(o, res) {
    var l = provas(o), menor = null, suf = true, falta = [];
    l.forEach(function (p) {
      var v = res[p.id], r = p.linha;
      if (v === undefined || v === null || v !== v) { p.pendente = true; falta.push(p.nome); return; }
      p.valor = v;
      p.suficiente = p.maximo ? v <= p.minimo : v >= p.minimo;
      p.conceito = p.so || p.maximo ? null : v >= r.E_a_partir ? 'E' : v >= r.MB[0] ? 'MB' : v >= r.B[0] ? 'B' : v >= r.R[0] ? 'R' : 'I';
      if (p.conceito && (menor === null || NIVEIS.indexOf(p.conceito) < NIVEIS.indexOf(menor))) menor = p.conceito;
      if (!p.suficiente) suf = false;
    });
    var completo = !falta.length, temConceito = o.idade < 50;
    return { provas: l, falta: falta, completo: completo, conceito: completo && temConceito ? menor : null, semConceito: !temConceito,
      suficiente: completo ? suf : null };
  }

  function unidade(p, v) { return p.id === 'ppm' ? tempo(v) : p.segundos ? v + ' s' : p.id === 'corrida_12min_m' ? n0.format(v) + ' m' : n0.format(v); }

  var sexo = 'masculino';
  function perfil() {
    var t = $('tf-idade').value.trim(), idade = /^\d+$/.test(t) ? +t : NaN;
    return { sexo: sexo, idade: idade, linha: $('tf-linha').value, padrao: $('tf-pad').value, pista: $('tf-pista').checked };
  }
  function ler(p) {
    var c = $('tf-' + p.id), t = c.value.trim(), v;
    if (t === '') v = null; else if (p.id === 'ppm') v = segundos(t); else v = /^\d+$/.test(t) ? +t : NaN;
    var erro = v !== v || (v !== null && p.id === 'corrida_12min_m' && v > 6000);
    $('tf-e-' + p.id).textContent = erro ? (p.id === 'ppm' ? 'Digite o tempo em minutos e segundos, como 5:30.' : 'Digite só números inteiros.') : '';
    c.setAttribute('aria-invalid', erro);
    return erro ? null : v;
  }

  function tela() {
    var o = perfil(), ok = o.idade >= 18 && o.idade <= 65, belica = o.linha === 'LEMB';
    var ped = $('tf-pad').querySelector('[value=PED]');
    ped.hidden = ped.disabled = !belica;
    if (!belica && $('tf-pad').value === 'PED') $('tf-pad').value = o.padrao = 'PAD';
    $('tf-idade-e').textContent = $('tf-idade').value.trim() && !ok ? 'As tabelas vão de 18 a 65 anos.' : '';
    $('tf-idade').setAttribute('aria-invalid', !!$('tf-idade-e').textContent);
    $('tf-pad-c').hidden = ok && o.idade >= 50;
    $('tf-pad-a').textContent = PADRAO[o.padrao];
    $('tf-pista-l').hidden = !(ok && pistaPossivel(o));
    $('tf-sem').textContent = !ok ? 'Digite a idade para ver as provas do seu perfil.' : o.idade >= 50 ? 'A partir de 50 anos vale só a suficiência, com um mínimo fixo por prova.' : '';
    var l = ok ? provas(o) : [], ids = l.map(function (p) { return p.id; }), res = {};
    ORDEM.forEach(function (id) { $('tf-c-' + id).hidden = ids.indexOf(id) < 0; });
    l.forEach(function (p) {
      if (p.id === 'barra_fixa') $('tf-r-' + p.id).textContent = p.segundos ? 'Barra fixa: sustentação em segundos' : 'Barra fixa';
      $('tf-' + p.id).placeholder = p.id === 'ppm' ? 'Tempo, como 5:30' : p.segundos ? 'Segundos' : p.id === 'corrida_12min_m' ? 'Distância em metros' : 'Repetições';
      res[p.id] = ler(p);
    });
    var r = ultimo = ok ? avalia(o, res) : null, box = $('tf-res');
    box.className = 'tf-res' + (r && r.completo ? (r.suficiente ? ' s' : ' ns') : '');
    $('tf-glob').textContent = !r ? '–' : r.semConceito ? 'Só suficiência' : r.conceito ? D.conceitos[r.conceito] + ' (' + r.conceito + ')' : '–';
    $('tf-suf').textContent = r && r.completo ? (r.suficiente ? 'Suficiente (S)' : 'Não suficiente (NS)') : '';
    $('tf-falta').textContent = !r ? '' : r.falta.length ? 'Falta o resultado de: ' + r.falta.join(', ').toLowerCase() + '.' : '';
    $('tf-lista').innerHTML = !r ? '' : r.provas.map(function (p) {
      var lim = (p.maximo ? 'máximo ' : 'mínimo ') + unidade(p, p.minimo);
      var dd = p.pendente ? '<span class="tf-s f">falta</span>' : (p.conceito ? '<span class="tf-c">' + p.conceito + '</span>' : '') +
        '<span class="tf-s ' + (p.suficiente ? 's">S' : 'ns">NS') + '</span>';
      return '<div><dt>' + p.nome + '<small>' + (p.pendente ? '' : unidade(p, p.valor) + ' · ') + lim + '</small></dt><dd>' + dd + '</dd></div>';
    }).join('');
    $('tf-tab-d').hidden = !r;
    if (r) $('tf-tab').innerHTML = indices(o, r.provas);
    $('cs-ok').textContent = '';
  }

  // Tabela curta: cada coluna mostra a partir de quanto vale o conceito (abaixo de R é I). Cabe no celular de 320 px.
  var CURTO = { corrida_12min_m: 'Corrida (m)', flexao_bracos: 'Flexão', abdominal_supra: 'Abdominal', barra_fixa: 'Barra', ppm: 'Pista' };
  function indices(o, l) {
    var cab = '<tr><th scope="col">Prova</th>', semC = l.every(function (p) { return p.so || p.maximo; }), min = MINIMO[o.padrao];
    if (semC) cab += '<th scope="col">Para ser suficiente</th></tr>';
    else NIVEIS.slice(1).forEach(function (n) { cab += '<th scope="col"' + (n === min ? ' class="tf-min"' : '') + '>' + n + '</th>'; }), cab += '</tr>';
    var lin = l.map(function (p) {
      var r = p.linha, nome = CURTO[p.id] + (p.segundos && p.id !== 'ppm' ? ' (s)' : ''), c = '<tr><th scope="row">' + nome + '</th>';
      var lim = (p.maximo ? 'até ' : 'a partir de ') + unidade(p, p.minimo);
      if (semC) return c + '<td>' + lim + '</td></tr>';
      if (p.so || p.maximo) return c + '<td colspan="4" class="tf-so">Só suficiência: ' + lim + '</td></tr>';
      return c + [r.R[0], r.B[0], r.MB[0], r.E_a_partir].map(function (v, i) {
        return '<td' + (NIVEIS[i + 1] === min ? ' class="tf-min"' : '') + '>' + n0.format(v) + '</td>'; }).join('') + '</tr>';
    }).join('');
    return '<table><thead>' + cab + '</thead><tbody>' + lin + '</tbody></table>' + (semC ? '' :
      '<p class="cs-dica">Cada coluna mostra a partir de quanto vale o conceito; abaixo de R é Insuficiente. Em negrito, o mínimo do seu padrão (' + o.padrao + ').</p>');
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
  $('tf-comp').addEventListener('click', function () {
    var r = ultimo, t;
    if (!r || !r.completo) t = 'Veja o conceito do seu teste físico do Exército:';
    else t = 'Teste físico do Exército: ' + (r.conceito ? 'conceito ' + D.conceitos[r.conceito] + ', ' : '') + (r.suficiente ? 'suficiente' : 'não suficiente') + '. Calcule o seu:';
    var url = location.origin + location.pathname;
    if (navigator.share && matchMedia('(pointer:coarse)').matches) { navigator.share({ text: t, url: url }).catch(function () {}); return; }
    copia(t + ' ' + url).then(function () { $('cs-ok').textContent = 'Texto e link copiados. É só colar.'; },
      function () { $('cs-ok').textContent = 'Não deu para copiar. Copie o endereço desta página.'; });
  });

  [].forEach.call($('tf-sexo').querySelectorAll('button'), function (b) {
    b.addEventListener('click', function () {
      sexo = b.getAttribute('data-v');
      [].forEach.call($('tf-sexo').querySelectorAll('button'), function (x) { x.setAttribute('aria-pressed', x === b); });
      tela();
    });
  });
  $('tf-form').addEventListener('input', tela);
  $('tf-form').addEventListener('change', tela);
  $('tf-form').addEventListener('submit', function (e) { e.preventDefault(); });
  window.bzTaf = { avalia: avalia, segundos: segundos }; // usado pelo teste bizu/testes/teste-fisico.test.mjs
  tela();
})();
