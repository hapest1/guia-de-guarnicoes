// Gera app/www a partir do conteúdo com a marca Bizu da Tropa (bizu/saida/app),
// que o bizu/gerar_bizu.py monta a partir do site na raiz do repositório.
//
// O que muda em relação ao site:
// - remove Google Analytics, AdSense e o contador de visitas (no app os anúncios são AdMob, nativos);
// - links internos sem extensão (/manaus-am) passam a apontar para o arquivo (/manaus-am.html),
//   porque o servidor do app (capacitor://localhost) não resolve URLs "limpas";
// - baixa as fontes do Google Fonts para dentro do app, para tudo funcionar offline;
// - liga o modo app do abas.js (window.GG_APP: links com .html, compartilhar nativo, AdMob);
//   a barra de abas, o Salvar e a página Salvos são os mesmos do site (abas.js, abas.css, salvos.html).
//
// Uso: python3 bizu/gerar_bizu.py app --descontos --futuro-soldado --comparador-soldo --soldo-liquido --teste-fisico --calculadoras --grupo-ofertas && node scripts/build-www.mjs   (variáveis opcionais: ADMOB_BANNER_ID_IOS, ADMOB_NATIVE_ID_IOS, ADMOB_TESTING=0)

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const APP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SITE = path.resolve(APP, '..', 'bizu', 'saida', 'app');
if (!fs.existsSync(path.join(SITE, 'index.html'))) {
  console.error('Falta bizu/saida/app: rode antes "python3 bizu/gerar_bizu.py app --descontos --futuro-soldado --comparador-soldo --soldo-liquido --teste-fisico --calculadoras --grupo-ofertas" na raiz do repositório.');
  process.exit(1);
}
const OUT = path.join(APP, 'www');

// Arquivos e pastas do site que não vão para o app
const EXCLUIR = new Set([
  'app', 'og', 'dados', 'node_modules', 'graphify-out', '.git', '.github',
  '.htaccess', '.gitignore', 'CNAME', 'ads.txt', 'robots.txt', 'sitemap.xml', 'site.webmanifest',
  'anuncie.html', 'anuncie.js', // página de venda de anúncios do site: não faz sentido no app
]);
const EXT_OK = new Set(['.html', '.js', '.css', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.ico', '.json', '.woff2']);

// Páginas que só redirecionam para outra (ficam de fora; links para elas são corrigidos)
const REDIRECIONA = {};

fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });

function copiarArvore(dir, rel = '') {
  for (const nome of fs.readdirSync(dir)) {
    if (EXCLUIR.has(nome) || nome.startsWith('.')) continue;
    const abs = path.join(dir, nome), r = path.join(rel, nome);
    const st = fs.statSync(abs);
    if (st.isDirectory()) { copiarArvore(abs, r); continue; }
    if (!EXT_OK.has(path.extname(nome).toLowerCase())) continue;
    if (nome.endsWith('.html')) {
      const s = fs.readFileSync(abs, 'utf8');
      const m = s.match(/http-equiv="refresh" content="0; url=\/([^"]+)"/);
      if (m) { REDIRECIONA['/' + r.replace(/\.html$/, '')] = '/' + m[1]; continue; }
    }
    fs.mkdirSync(path.join(OUT, rel), { recursive: true });
    fs.copyFileSync(abs, path.join(OUT, r));
  }
}
copiarArvore(SITE);

const existe = (p) => fs.existsSync(path.join(OUT, p));

// Converte um caminho interno do site para o arquivo correspondente no app
function resolverCaminho(p) {
  if (REDIRECIONA[p]) p = REDIRECIONA[p];
  if (p === '/' || p === '') return '/index.html';
  if (p.endsWith('/')) return existe(p + 'index.html') ? p + 'index.html' : null;
  if (path.extname(p)) return null; // já aponta para um arquivo
  if (existe(p + '.html')) return p + '.html';
  if (existe(p + '/index.html')) return p + '/index.html';
  return null;
}

function reescreverLinks(html, ehIndex) {
  return html.replace(/(href|action)="(\/[^"]*)"/g, (tudo, attr, url) => {
    const m = url.match(/^([^?#]*)([?#].*)?$/);
    const p = m[1], resto = m[2] || '';
    // Na página inicial, o menu.js trata os links "/#cm..." sem recarregar a página
    if (ehIndex && p === '/' && resto.startsWith('#')) return tudo;
    const novo = resolverCaminho(p);
    return novo ? `${attr}="${novo}${resto}"` : tudo;
  });
}

// ---------- Fontes (offline) ----------
const FONTES_URL = 'https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@500;600;700&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500&display=swap';
let fontesLocais = false;
try {
  const ua = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
  let css = await (await fetch(FONTES_URL, { headers: { 'User-Agent': ua } })).text();
  if (!css.includes('@font-face')) throw new Error('CSS de fontes inesperado');
  fs.mkdirSync(path.join(OUT, 'fonts'), { recursive: true });
  const urls = [...new Set(css.match(/https:\/\/fonts\.gstatic\.com\/[^)]+/g) || [])];
  let i = 0;
  for (const u of urls) {
    const nome = `f${i++}.woff2`;
    const buf = Buffer.from(await (await fetch(u)).arrayBuffer());
    fs.writeFileSync(path.join(OUT, 'fonts', nome), buf);
    css = css.split(u).join(`/fonts/${nome}`);
  }
  fs.writeFileSync(path.join(OUT, 'fonts', 'fontes.css'), css);
  fontesLocais = true;
  console.log(`Fontes: ${urls.length} arquivos baixados para uso offline.`);
} catch (e) {
  console.warn('Aviso: não foi possível baixar as fontes; o app usará as do Google Fonts quando online.', e.message);
}

// ---------- Índice de cidades (para a página Salvos) ----------
const cidades = {};

// ---------- Transformação das páginas ----------
const CONFIG = {
  bannerId: process.env.ADMOB_BANNER_ID_IOS || 'ca-app-pub-3940256099942544/2435281174', // ID de teste do Google
  nativeId: process.env.ADMOB_NATIVE_ID_IOS || '', // anúncio nativo da ficha de cidade; em teste o app usa o ID de teste do Google
  testing: process.env.ADMOB_TESTING !== '0',
  site: 'https://bizudatropa.com',
};

const MISSAO_APP_STORE = 'https://apps.apple.com/br/app/miss%C3%A3o-idiomas/id6834984819';
// Endereços que não podem aparecer em nenhum arquivo do app: sites e serviços que vendem fora da Apple.
const PROIBIDOS = /missaoidiomas\.com|mercadopago|mpago\.la|pagseguro|paypal\.com|stripe\.com|hotmart|kiwify|picpay/i;
// Link clicável para a versão web (o site do Bizu, novo ou antigo): também não pode existir no app.
const LINK_SITE = /<a\b[^>]*href="https?:\/\/(?:www\.)?(?:bizudatropa|guiadeguarnicoes)\.com[^"]*"[^>]*>([\s\S]*?)<\/a>/g;

function transformar(rel, html) {
  const ehIndex = rel === 'index.html';
  // Analytics, AdSense e contador
  html = html.replace(/<script async src="https:\/\/www\.googletagmanager\.com\/[^"]*"><\/script>\s*/g, '');
  html = html.replace(/<script(?: id="terceiros")?>(?:(?!<\/script>)[\s\S])*?(?:gtag\(|adsbygoogle)(?:(?!<\/script>)[\s\S])*?<\/script>\s*/g, '');
  html = html.replace(/<script src="\/contador\.js"[^>]*><\/script>\s*/g, '');
  html = html.replace(/<link rel="manifest"[^>]*>/g, '');
  html = html.replace(/<p class="eyebrow"[^>]*id="visitas-wrap">[\s\S]*?<\/p>\s*/g, '');
  html = html.replace('Este site usa o Google Analytics para contar visitas e exibe anúncios do Google AdSense.', 'Este app exibe anúncios do Google AdMob.');
  // Sobre: no app os anúncios são do AdMob e não há página de venda de espaço
  html = html.replace('são cobertos por anúncios do Google AdSense e por espaços de divulgação para empresas que atendem famílias em mudança (veja <a href="/anuncie">Anuncie</a>).',
    'são cobertos por anúncios (Google AdMob no app e Google AdSense no site).');
  html = html.replace(/ · <a href="\/anuncie"[^>]*>Anuncie<\/a>/g, '');
  // Rodapé antigo (o de hoje, com Avisos, Política de privacidade e Contato, já vem pronto do gerar_bizu.py)
  html = html.replace(/(<a href="\/privacidade" style="color:inherit">Política de privacidade<\/a>)(<\/p>\s*<\/div><\/footer>)/,
    '$1 · <a href="/sobre#contato" style="color:inherit">Contato</a>$2');
  html = html.replace(/<a href="\/anuncie"[^>]*>([\s\S]*?)<\/a>/g, '$1'); // demais menções viram texto
  // Missão Idiomas: no app o link abre a página do app na App Store. O site missaoidiomas.com vende Premium fora da
  // Apple, e dentro do app do iPhone não pode haver link para pagamento por fora.
  html = html.replace(/href="https?:\/\/(?:www\.)?missaoidiomas\.com[^"]*"/g, `href="${MISSAO_APP_STORE}"`);
  // Versão web: dentro do app do iPhone não há link para o site (regra fixa). O endereço fica como texto simples.
  html = html.replace(LINK_SITE, '$1');
  // Fontes locais
  if (fontesLocais) {
    html = html.replace(/<link rel="preconnect" href="https:\/\/fonts\.(googleapis|gstatic)\.com"[^>]*>\s*/g, '');
    html = html.replace(/<link rel="preload" as="style" href="https:\/\/fonts\.googleapis\.com[^>]*>(<noscript>.*?<\/noscript>)?/g,
      '<link rel="stylesheet" href="/fonts/fontes.css">');
    // Páginas que carregam as fontes com um <link rel="stylesheet"> simples (ex.: Planejamento de Rota)
    html = html.replace(/<link rel="stylesheet" href="https:\/\/fonts\.googleapis\.com[^>]*>/g,
      '<link rel="stylesheet" href="/fonts/fontes.css">');
  }
  // Tela cheia por baixo do notch (o CSS do app cuida das margens)
  html = html.replace(/<meta name="viewport" content="([^"]*)">/, (t, c) =>
    c.includes('viewport-fit') ? t : `<meta name="viewport" content="${c},viewport-fit=cover">`);
  // Redirecionamentos feitos por script
  html = html.replace("location.replace('/'+m[h])", "location.replace('/'+m[h]+'.html')");
  html = reescreverLinks(html, ehIndex);
  // Modo app do abas.js (as páginas do site já carregam abas.css e abas.js)
  // O cabeçalho da marca é escuro: relógio e ícones do iPhone em claro (reforço do "style": "DARK" do capacitor.config.json)
  html = html.replace('</head>', `<script>window.GG_APP=${JSON.stringify(CONFIG)};(function(){try{var S=window.Capacitor&&window.Capacitor.Plugins&&window.Capacitor.Plugins.StatusBar;if(S&&S.setStyle)S.setStyle({style:'DARK'});}catch(e){}})();</script>\n</head>`);

  // Ficha de cidade: recebe o anúncio nativo (e entra na contagem do fim)
  if (/<div class="fhead">/.test(html)) {
    html = html.replace('</body>', '<script src="/anuncio-nativo.js" defer></script>\n</body>');
    const h1 = html.match(/<div class="fhead">[\s\S]*?<h1>([^<]*)<span>([A-Z]{2})<\/span><\/h1>/);
    const desc = html.match(/<meta name="description" content="([^"]*)"/);
    const cm = html.match(/<span class="tag hot">([A-Z]+) ·/);
    if (h1) cidades[rel.replace(/\.html$/, '')] = { n: h1[1].trim(), uf: h1[2], cm: cm ? cm[1] : '', d: desc ? desc[1] : '' };
  }
  return html;
}

function percorrer(dir, rel = '') {
  for (const nome of fs.readdirSync(dir)) {
    const abs = path.join(dir, nome), r = rel ? `${rel}/${nome}` : nome;
    if (fs.statSync(abs).isDirectory()) { percorrer(abs, r); continue; }
    if (!nome.endsWith('.html')) continue;
    fs.writeFileSync(abs, transformar(r, fs.readFileSync(abs, 'utf8')));
  }
}

percorrer(OUT);
fs.copyFileSync(path.join(APP, 'anuncio-nativo.js'), path.join(OUT, 'anuncio-nativo.js'));
for (const f of ['abas.js', 'abas.css', 'salvos.html', 'cidades-salvos.js'])
  if (!existe('/' + f)) { console.error(`Falta ${f} no site (rode python3 gerar_salvos.py).`); process.exitCode = 1; }

// Verificação: todo link interno precisa apontar para um arquivo existente
let quebrados = 0;
(function checar(dir, rel = '') {
  for (const nome of fs.readdirSync(dir)) {
    const abs = path.join(dir, nome), r = rel ? `${rel}/${nome}` : nome;
    if (fs.statSync(abs).isDirectory()) { checar(abs, r); continue; }
    if (!nome.endsWith('.html')) continue;
    const s = fs.readFileSync(abs, 'utf8');
    for (const [, url] of s.matchAll(/href="(\/[^"#?]*)/g)) {
      if (url === '/' ) continue; // links /#cm... da página inicial
      if (!existe(url)) { quebrados++; if (quebrados <= 15) console.warn(`Link quebrado em ${r}: ${url}`); }
    }
  }
})(OUT);

// Links da App Store saem do app direto para a loja (como os do WhatsApp), em vez de abrir no Safari de dentro do app
{
  const abas = path.join(OUT, 'abas.js'), antes = fs.readFileSync(abas, 'utf8');
  const de = '!/(^|\\.)wa\\.me$|whatsapp\\.com$/.test(a.hostname)', para = '!/(^|\\.)wa\\.me$|whatsapp\\.com$|^apps\\.apple\\.com$/.test(a.hostname)';
  if (!antes.includes(de)) { console.error('abas.js mudou: não achei a regra dos links externos (ajuste o build-www.mjs).'); process.exitCode = 1; }
  else fs.writeFileSync(abas, antes.replace(de, para));
}

// Ferramentas de cálculo: o botão de compartilhar usa o endereço público da página (o de dentro do app não abre fora
// dele) e a folha de compartilhar do iPhone pelo plugin, como nas fichas (abas.js).
{
  const END = 'location.origin + location.pathname', FOLHA = 'if (navigator.share && matchMedia(';
  for (const nome of ['calc-comum.js', 'comparador-de-soldo.js', 'soldo-liquido.js', 'teste-fisico.js']) {
    const arq = path.join(OUT, nome);
    if (!fs.existsSync(arq)) continue;
    const s = fs.readFileSync(arq, 'utf8');
    if (s.split(END).length !== 2 || s.split(FOLHA).length !== 2) { console.error(`${nome} mudou: não achei o compartilhar (ajuste o build-www.mjs).`); process.exitCode = 1; continue; }
    fs.writeFileSync(arq, s
      .replace(END, () => "window.GG_APP.site + location.pathname.replace(/\\.html$/, '')")
      .replace(FOLHA, () => `var PS = window.Capacitor && window.Capacitor.Plugins && window.Capacitor.Plugins.Share;\n        if (PS) { PS.share({ text: t, url: url, dialogTitle: 'Compartilhar' }).catch(function () {}); return; }\n        ${FOLHA}`));
  }
}

// Verificação: nenhum endereço de venda fora da Apple em arquivo nenhum do app
let proibidos = 0;
(function vigiar(dir, rel = '') {
  for (const nome of fs.readdirSync(dir)) {
    const abs = path.join(dir, nome), r = rel ? `${rel}/${nome}` : nome;
    if (fs.statSync(abs).isDirectory()) { vigiar(abs, r); continue; }
    if (!/\.(html|js|json|css)$/.test(nome)) continue;
    // só endereços (href, src, url em script); texto corrido de notícia citada não conta
    for (const m of fs.readFileSync(abs, 'utf8').matchAll(/(?:href|src|action)=["']([^"']+)["']|["'](https?:\/\/[^"']+)["']/g)) {
      const url = m[1] || m[2];
      let host = ''; try { host = new URL(url, 'https://app.local').hostname; } catch { /* não é endereço */ }
      if (PROIBIDOS.test(host)) { proibidos++; if (proibidos <= 15) console.warn(`Endereço de venda fora da Apple em ${r}: ${url}`); }
    }
  }
})(OUT);
if (proibidos) process.exitCode = 1;

// Verificação: nenhum link para a versão web, nem nas páginas nem nos menus nativos (Swift)
let linksWeb = 0;
(function vigiarSite(dir, rel = '') {
  for (const nome of fs.readdirSync(dir)) {
    const abs = path.join(dir, nome), r = rel ? `${rel}/${nome}` : nome;
    if (fs.statSync(abs).isDirectory()) { vigiarSite(abs, r); continue; }
    if (!/\.html$/.test(nome)) continue;
    const n = (fs.readFileSync(abs, 'utf8').match(LINK_SITE) || []).length;
    if (n) { linksWeb += n; console.warn(`Link para a versão web em ${r}`); }
  }
})(OUT);
{
  const swift = path.join(path.dirname(OUT), 'ios', 'App', 'App');
  if (fs.existsSync(swift)) for (const nome of fs.readdirSync(swift)) {
    if (!nome.endsWith('.swift')) continue;
    const n = (fs.readFileSync(path.join(swift, nome), 'utf8').match(/\.externo\(\s*"https?:\/\/(?:www\.)?(?:bizudatropa|guiadeguarnicoes)\.com/g) || []).length;
    if (n) { linksWeb += n; console.warn(`Link para a versão web em ios/App/App/${nome}`); }
  }
}
if (linksWeb) process.exitCode = 1;

console.log(`www gerado: ${Object.keys(cidades).length} fichas de cidade, ${quebrados} links internos quebrados, ${proibidos} links de venda fora da Apple, ${linksWeb} links para a versão web.`);
if (quebrados) process.exitCode = 1;
