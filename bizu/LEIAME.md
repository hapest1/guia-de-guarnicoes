# Bizu da Tropa: como publicar

No ar desde 04/12/2026: https://bizudatropa.com (Hostinger). guiadeguarnicoes.com redireciona (301) página por página.

**Atenção:** o conteúdo continua sendo editado na raiz do repositório, mas **não envie a raiz para guiadeguarnicoes.com**:
o `.htaccess` da raiz é o antigo e desligaria o redirecionamento.

## Site
```bash
python bizu/gerar_bizu.py site --descontos --futuro-soldado
```
Enviar o conteúdo de `bizu/saida/site` para a `public_html` de bizudatropa.com e limpar o cache.
Não envie para o GitHub nada de `bizu/saida` (está no `.gitignore`).

## Redirecionamento do domínio antigo
```bash
python bizu/redirecionar.py            # gera bizu/saida/redirecionamento (rodar depois do gerador)
python bizu/testar_redirecionamento.py # confere no ar, só leitura
```
Só muda quando entra, sai ou troca de nome uma página. Manter por 1 ano ou mais.

## App
`python bizu/gerar_bizu.py app --descontos --futuro-soldado` e depois o build em `app/` (o Codemagic faz isso a cada envio
para a `main` sem `[skip ci]`, só até o TestFlight). O app recebe o mesmo visual, os descontos, o Bizu do futuro Soldado e
o rodapé compacto com `/avisos/`. Não recebe: barra de abas do site (o app tem barra nativa), "Sobre" e "Contribua" no menu
(ficam na aba Mais), Anuncie, selo da App Store, contador de visitas, Google Analytics e AdSense. Envio à Apple só com aprovação do usuário. Quando a versão 1.1 estiver na loja, apagar
`nota_app` em `gerar_bizu.py` (o aviso ao lado do selo da App Store).

## Descontos
Dados em `bizu/descontos.json`. `publicar: false` esconde (fonte não aberta); `validade` tira o item depois da data;
sem conferência há mais de 90 dias aparece um aviso, e com mais de 180 dias o item sai (na próxima geração).

## Visual (site e app)
`bizu/tema.css` é embutido no fim do `<head>` de cada página por `tema()` em `gerar_bizu.py`, que também junta Comparar,
Planejamento de Rota e Checklist no menu "Ferramentas" e põe ícone e linha de resumo nos três blocos da tela inicial.
Endereços, títulos, textos, AdSense e scripts não mudam. No app entram também as regras de `TEMA_APP` (faixa do relógio
na cor do cabeçalho e base da grade dos cartões); as cores da barra de abas nativa ficam em
`app/ios/App/App/SceneDelegate.swift` e o relógio claro em `app/capacitor.config.json` (StatusBar DARK). Para voltar ao
visual anterior, tirar a chamada `tema(destino, modo)`.

Ícones dos descontos: `bizu/icones/` (origem de cada um em `bizu/icones/ORIGEM.md`).

## Bizu do futuro Soldado (site e app; no ar desde 04/12/2026, então publicar sempre com a opção)
```bash
python bizu/futuro_soldado_importar.py <bizu-futuro-soldado-textos.md>   # grava bizu/futuro_soldado.json sem mudar palavra
python bizu/gerar_bizu.py site --descontos --futuro-soldado
```
Cria `/bizu-do-futuro-soldado` (8 seções que abrem e fecham, fontes e data de conferência em cada uma, perguntas
frequentes), o item "Futuro Soldado" no menu (com isso "Hotéis de Trânsito" passa para dentro de "Ferramentas") e um
cartão na tela inicial. Sem a opção nada disso entra. Texto marcado `"provisorio": true` sai com aviso, sem indexação,
fora do sitemap e sem o FAQ para o Google. O menu muda em todas as páginas: ao publicar, enviar todos os HTML.
No app: mesmo conteúdo, cartão na tela inicial depois dos descontos e linha própria na aba Mais (lista nativa).

## Rodapé compacto e /avisos/
`avisos()` em `gerar_bizu.py` deixa o rodapé só com "Visitas ao site", a linha "Avisos · Política de privacidade" e o
"feito por". O que ficava nele (aviso de site independente, Google Analytics/AdSense, Contribua, Anuncie, selo da App
Store com a nota do nome antigo e os links Sobre, Guias, Metodologia, Atualizações) vai, com o mesmo texto, para a
página `/avisos/`, montada com a moldura da política de privacidade e sem o script de anúncios.
Metodologia, Atualizações e Anuncie não estão no menu: o caminho até eles é rodapé > Avisos.
No app: rodapé com "Avisos · Política de privacidade · Contato" e o "feito por" (sem visitas); a página de avisos
traz o aviso de guia independente, a frase dos anúncios (AdMob, trocada no build do app), Contribua e os links Sobre,
Guias, Metodologia, Atualizações, Política de privacidade e Contato. Sem Anuncie e sem selo da App Store.

## "Sobre" e "Contribua" no menu do topo (só no site)
`menu_sobre()` em `gerar_bizu.py` (chamado por `avisos()`) põe os dois antes de "Missão Idiomas". No celular são dois
links diretos (`a.menu-so`). No computador (860 px ou mais) vira um item só, "Sobre", que abre "Sobre o Bizu da Tropa" e
"Contribua" (`details.menu-sobre`): com os dois soltos o menu não cabia ao lado da marca e o cabeçalho passava de 70
para 120 px. As regras ficam em `TEMA_SITE` (só no site): quem aparece em cada largura, 7 px de espaço lateral nos
itens e, a partir de 1060 px, menu sem quebra de linha. Ao pôr mais um item no menu, medir a folga ao lado da marca
(hoje 7 px em 1060 px ou mais; 17 px em 860 px). No app os dois ficam na aba Mais e na página de avisos.

## Trilha das fichas (só no site)
No celular os links da trilha ("Guarnições › CMA › Manaus") têm 44 px de altura. A regra `.crumbs{align-items:center}`
em `tema.css` mantém o "›" e o nome da cidade na mesma altura dos links. O tema vai dentro de cada página: ao mudar
`tema.css`, reenviar todas as páginas HTML.

## Barra de abas do celular (só no site)
`abas_do_site()` em `gerar_bizu.py` troca as abas do `abas.js`: Início, Guia, Mapa, Calcular, Salvos ("Guia" fica marcada
na lista e nas fichas). Ao mudar as abas, subir `VERSAO_ABAS` (as páginas pedem `/abas.js?v=N`; o navegador guarda o
arquivo por 7 dias) e reenviar o `abas.js` e todas as páginas HTML. O app do iPhone tem barra nativa, em
`app/ios/App/App/SceneDelegate.swift`, e não usa esta.

## Busca, números e imagens (P1 de 06/12/2026)
- **Busca de guarnição** (`busca-guarnicao.js`, na raiz): uma só para a lista (`/guia-de-guarnicoes`), o Comparar, as
  calculadoras, o Contribua e o campo "Para onde você vai?" da tela inicial. Ordem do resultado: nome da cidade, UF,
  palavra do nome, OM (a sigla casa como palavra inteira: "1º BIS" não traz o 61º BIS), depois estado e Comando.
  Apelidos (BH, POA, Sampa, CMPA, CMRJ…) ficam em `APELIDOS`, no começo do arquivo. Sem resultado, sugere o nome
  parecido ("você quis dizer"). Testes: `node --test bizu/testes/`. Ao mudar o arquivo ou o `comparar-dados.js`, subir
  `VERSAO_BUSCA` em `gerar_bizu.py` e o `?v=` nas páginas da raiz que carregam os dois.
- **Tela inicial**: o campo fica na faixa do alto (`ONDE` em `gerar_bizu.py`). No site, a lista das cidades só é
  baixada no primeiro toque no campo; no app ela já está na tela.
- **OM, população e cesta básica** (`python acertar_dados.py`, na raiz; pode rodar sempre):
  `om` tira as OM da tabela "OM sediadas" de cada ficha e leva para o Comparar e para a busca da lista;
  `populacao` acerta o resumo que diz "Censo 2022" com número diferente do Censo citado no texto;
  `cesta` aplica a tabela única `dados/cesta.json` (DIEESE, um mês para todas as capitais) no resumo, no texto e no
  Comparar. Todo mês: atualizar `dados/cesta.json` e rodar `python acertar_dados.py cesta`.
  `python acertar_dados.py --conferir` não grava nada e avisa se algo saiu do lugar.
- **Data de atualização**: o `dateModified` de cada página sai do `lastmod` do `sitemap.xml` da raiz (`jsonld()` em
  `gerar_bizu.py`). Ao atualizar uma ficha, mudar a data na página ("Ficha atualizada em…") e no sitemap; o resto acompanha.
- **Imagens de compartilhamento das cidades** (`og/<cidade>.jpg`): `node bizu/og_cidades.cjs` (precisa do Playwright)
  refaz as 171 e a de Locais de servir com a marca e os números do `comparar-dados.js`. Ao mudar o desenho, subir
  `VERSAO_OG` em `gerar_bizu.py`: o endereço da imagem muda e o WhatsApp busca a nova.
- **Nome antigo**: as trocas de "o Guia" (como marca) por "Bizu da Tropa" ficam em `NOME_ANTIGO`, em `gerar_bizu.py`.
  "Guia de Guarnições" continua sendo o nome da seção das fichas.
