/* Imagens de compartilhamento das fichas (og/<cidade>.jpg, 1200×630) e do mapa Locais de servir, com a marca
   Bizu da Tropa. Os números vêm de comparar-dados.js (os mesmos do "Resumo rápido" e do Comparar) e de locais-dados.js.

   Uso, na raiz do repositório (precisa do Playwright; não é dependência do site):
     PLAYWRIGHT=/caminho/node_modules/playwright node bizu/og_cidades.cjs [pasta de saída] [slug,slug…]
   Sem pasta de saída grava em og/. Depois: python bizu/gerar_bizu.py site …
   Ao mudar o desenho, subir VERSAO_OG em bizu/gerar_bizu.py (o WhatsApp guarda a imagem antiga pelo endereço). */
const fs = require('fs'), path = require('path'), vm = require('vm');
const pw = require(process.env.PLAYWRIGHT || 'playwright');
const RAIZ = path.resolve(__dirname, '..');
const SAIDA = path.resolve(process.argv[2] || path.join(RAIZ, 'og'));
const SO = (process.argv[3] || '').split(',').filter(Boolean);

const ctx = { window: {} };
vm.runInNewContext(fs.readFileSync(path.join(RAIZ, 'comparar-dados.js'), 'utf8'), ctx);
const CMP = ctx.window.CMP;
vm.runInNewContext(fs.readFileSync(path.join(RAIZ, 'locais-dados.js'), 'utf8'), ctx);
const ARMAS = Object.values(ctx.window.LS.armas);
/* páginas que não são ficha de cidade */
const EXTRAS = [{ s: 'locais-de-servir', apoio: 'Mapa das OM do Exército por arma', titulo: 'Locais de servir', rodape: 'Onde serve cada arma, quadro e serviço',
  fatos: [['Mapa', CMP.length + ' guarnições'], ['Armas', ARMAS.length + ' armas'], ['OM', ARMAS.reduce((n, a) => n + a.oms.length, 0) + ' listadas']] }];
const LOGO = fs.readFileSync(path.join(__dirname, 'marca', 'logo-bizu.svg'), 'utf8').replace(/ width="\d+" height="\d+"/, '');
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/* Os três números da imagem: Comando, população e aluguel; sem amostra de aluguel, a distância até a cidade de apoio. */
function fichas(g) {
  const f = [['Comando', g.cmd]];
  if (g.pop && g.pop.v) f.push(['População', g.pop.v.replace(/^~/, '')]);
  if (g.alu && g.alu.v && !/sem amostra/i.test(g.alu.v)) f.push([/^60 m²/.test(g.alu.s || '') ? 'Aluguel 60 m²' : 'Aluguel', g.alu.v]);
  else if (g.dist && g.dist.v) f.push([(g.dist.s || 'Distância').split(' · ')[0], g.dist.v]);
  return f;
}

function pagina(g) {
  const apoio = g.apoio || 'Guia da guarnição para militares e famílias', rodape = g.rodape || 'OM, aluguel, saúde, escolas, clima e lazer';
  const nome = g.titulo ? esc(g.titulo) : `${esc(g.c)} <b>${esc(g.uf)}</b>`, fatos = g.fatos || fichas(g);
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@600;700&family=IBM+Plex+Sans:wght@400;500;600&display=block">
<style>
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#ECEFE7;color:#11261A;font-family:"IBM Plex Sans",Arial,sans-serif;position:relative;overflow:hidden}
.topo{position:absolute;left:72px;right:72px;top:44px;display:flex;align-items:center;justify-content:space-between}
.marca{display:flex;align-items:center;gap:16px;font:700 46px/1 "Saira Condensed","Arial Narrow",sans-serif;letter-spacing:.01em}
.marca svg{width:62px;height:57px;flex:none}
.marca i{font-style:normal;color:#A9781F}
.selo{font:500 19px/1 "IBM Plex Sans",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#58624F}
.apoio{position:absolute;left:72px;top:142px;font:600 22px/1 "IBM Plex Sans",sans-serif;letter-spacing:.16em;text-transform:uppercase;color:#2C5A37}
h1{position:absolute;left:72px;right:72px;top:176px;height:176px;display:flex;align-items:center;font:700 190px/.92 "Saira Condensed","Arial Narrow",sans-serif;text-transform:uppercase;letter-spacing:-.005em}
h1 span{display:block}
h1 b{color:#A9781F;font-weight:700}
.fatos{position:absolute;left:72px;top:372px;display:flex;gap:14px}
.fato{background:#fff;border:1.5px solid #CCD3C3;border-radius:14px;padding:14px 20px 16px;min-width:108px}
.fato small{display:block;font:500 16px/1 "IBM Plex Sans",sans-serif;letter-spacing:.14em;text-transform:uppercase;color:#58624F;margin-bottom:9px;white-space:nowrap}
.fato strong{display:block;font:600 33px/1 "IBM Plex Sans",sans-serif;white-space:nowrap}
.faixa{position:absolute;left:0;right:0;bottom:0;height:80px;background:#11261A;border-top:5px solid #DDB05A;display:flex;align-items:center;justify-content:space-between;padding:0 72px;color:#ECEFE7;font:400 25px/1 "IBM Plex Sans",sans-serif}
.faixa b{font-weight:600;color:#DDB05A}
</style></head><body>
<div class="topo"><div class="marca">${LOGO}<span>BIZU <i>DA TROPA</i></span></div><div class="selo">Independente · não oficial</div></div>
<div class="apoio">${esc(apoio)}</div>
<h1><span id="nome">${nome}</span></h1>
<div class="fatos">${fatos.map(([k, v]) => `<div class="fato"><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join('')}</div>
<div class="faixa"><span>${esc(rodape)}</span><b>bizudatropa.com</b></div>
<script>
/* o nome ocupa uma linha, o maior que couber; nomes muito longos quebram em duas */
(async function(){ await document.fonts.ready;
  var h=document.querySelector('h1'), n=document.getElementById('nome'), max=h.clientWidth, alt=h.clientHeight, t=190;
  n.style.whiteSpace='nowrap';
  while(t>96 && n.scrollWidth>max){ t-=2; h.style.fontSize=t+'px'; }
  if(n.scrollWidth>max){ n.style.whiteSpace='normal'; t=104; h.style.fontSize=t+'px'; while(t>60 && (n.scrollHeight>alt || n.scrollWidth>max)){ t-=2; h.style.fontSize=t+'px'; } }
  document.body.dataset.pronto=t;
})();
</script></body></html>`;
}

(async () => {
  fs.mkdirSync(SAIDA, { recursive: true });
  const b = await pw.chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 })).newPage();
  const lista = CMP.concat(EXTRAS).filter((g) => !SO.length || SO.includes(g.s));
  let pequenas = [];
  for (const g of lista) {
    await p.setContent(pagina(g), { waitUntil: 'load' });
    await p.waitForFunction(() => document.body.dataset.pronto, null, { timeout: 30000 });
    const fontes = await p.evaluate(() => document.fonts.check('700 100px "Saira Condensed"') && document.fonts.check('600 30px "IBM Plex Sans"'));
    if (!fontes) throw new Error('as fontes da marca não carregaram (sem internet?): ' + g.s);
    if (+(await p.evaluate(() => document.body.dataset.pronto)) < 110) pequenas.push(g.s);
    await p.screenshot({ path: path.join(SAIDA, g.s + '.jpg'), type: 'jpeg', quality: 88 });
  }
  await b.close();
  console.log(lista.length + ' imagens em ' + SAIDA + (pequenas.length ? ' · nome em letra menor: ' + pequenas.join(', ') : ''));
})().catch((e) => { console.error(e); process.exit(1); });
