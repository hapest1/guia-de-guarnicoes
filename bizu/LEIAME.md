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
(ficam na aba Mais), Anuncie, selo da App Store, contador de visitas, Google Analytics e AdSense. Envio à Apple só com aprovação do usuário.
O texto e o endereço da loja ficam em `NOTA_APP` e `LOJA`, em `gerar_bizu.py`.

## Descontos
Dados em `bizu/descontos.json`. `publicar: false` esconde (fonte não aberta); `validade` tira o item depois da data;
sem conferência há mais de 90 dias aparece um aviso, e com mais de 180 dias o item sai (na próxima geração).

### Loja anunciante (cartão "Publicidade", só no site)
Lista `anunciantes` em `bizu/descontos.json` (não existe enquanto não houver loja; aí as páginas saem como sempre). Código em `bizu/lojas_descontos.py`.
```json
"anunciantes": [{"id": "nome-da-loja", "nome": "Nome da Loja", "cidade": "manaus-am", "desconto": "10% na loja", "quem": "Militares da ativa e da reserva",
  "comprovacao": "Mostre a identidade no caixa", "cupom": "OPCIONAL", "link": "https://...", "inicio": "2027-01-10", "fim": "2027-02-08"}],
"aviso_publicidade_aprovado": true
```
- `cidade`: um dos endereços de `cidades` ou `nacional` (página `/descontos/`). Tudo é obrigatório, menos `cupom`. Período mínimo: 30 dias.
- O gerador para se faltar campo, a data ou o link estiverem errados, ou se o aviso ainda não tiver o ok do usuário (`aviso_publicidade_aprovado`).
- O cartão aparece no dia de início e some depois do dia de fim (horário de Brasília), sem publicar de novo. Cidade que só tem loja: gere e publique no dia
  de início, para a página nascer, e de novo depois do fim, para ela sair.
- Toques em "Ver a loja": evento `loja_clique` no GA4, com `loja` (o `id`) e `pagina`. Para separar por loja, crie antes no GA4 a dimensão personalizada `loja` (evento).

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

## Convite do app no iPhone (só no site, com `--convite-app`)
`bizu/convite_app.py` põe em todas as páginas do site uma tela cheia que convida quem está no iPhone a baixar o app, antes do conteúdo. Sem a opção nada disso entra.
- Configuração: `bizu/convite-app.json`. `ligado`, `ferramentas` (quantas existem no app que está na loja, contadas na grade; hoje 11), `dias_sem_repetir`, `paginas_sem_convite` e os textos. Mude e gere de novo.
- `paginas_sem_convite`: com `/` no fim vale para a pasta toda (`/planilha/`); sem `/` vale só para a página (`/privacidade`).
- Não aparece em iPad, Android, computador, robôs, dentro do app, nem quando o aparelho não deixa gravar dados.
- Com o convite aberto, o AdSense espera; carrega quando a pessoa fecha (`bz-anuncios`). Quem não vê o convite recebe os anúncios na hora.
- Eventos no GA4: `convite_app_exibido`, `convite_app_baixar`, `convite_app_continuar`.
- Ao publicar: subir todas as páginas geradas (menos `planilha/index.html`) e `convite-icone.png`.

## Comparador de Soldo (site e app, com `--comparador-soldo`)
`bizu/comparador_soldo.py` cria `/comparador-de-soldo`, a linha no sitemap e o ícone na grade de Ferramentas. Sem a opção nada disso entra.
- Números: `bizu/ferramentas/comparador-de-soldo.json` (soldo por posto, salário mínimo, índice do IPCA, leis e links). Só dados brutos; as contas são feitas na geração e na página.
- Em janeiro: trocar o IPCA do último ano (era até novembro) pelo índice de dezembro, incluir o ano novo com mínimo, soldos e norma, e gerar de novo.
- Seletor de posto para outras ferramentas: `bizu/posto.py` + `bizu/ferramentas/posto.js` + `postos.json`. Na página: `posto.campo()`, `posto.CSS`, `posto.script()`; no script: `bzPosto.liga(select, aoMudar)`. A escolha fica salva no aparelho e vale para todas.
- Prévia: `python bizu/previa_ferramenta.py <subdominio> comparador-de-soldo` grava `bizu/saida/previa` (sem busca, medição nem anúncios). Nunca enviar essa pasta para bizudatropa.com.

## Soldo Líquido (site e app, com `--soldo-liquido`; no ar desde 14/12/2026, então publicar sempre com a opção)
Antes de publicar a página inicial, compare com a que está no ar: a faixa da Planilha só entra com `--planilha`, e sem ela a faixa some.
`bizu/soldo_liquido.py` cria `/soldo-liquido`, a linha no sitemap e o ícone na grade de Ferramentas. Sem a opção nada disso entra.
- Números: `bizu/ferramentas/soldo-liquido.json` (soldo e percentuais por posto, salário mínimo, pensão, teto do fundo de saúde, Imposto de Renda, leis e links). A conta é feita em centavos em `soldo-liquido.js`.
- Em janeiro: conferir soldos, salário mínimo, tabela e redução do IR, mudar `vigencia` e `atualizado_em`, gerar de novo e rodar `node --test bizu/testes/soldo-liquido.test.mjs` (os casos têm valores de 2026: refazer à mão os que mudarem).
- A moldura da página (título, endereço, sitemap) é `bizu/ferramenta.py`, comum ao Comparador de Soldo.
- Prévia: igual à do Comparador, com `soldo-liquido` no lugar.

## Selo da App Store na página inicial (só no site, só no iPhone e iPad)
`inicio_enxuto()` em `bizu/icones.py` põe o selo "Baixar na App Store" logo abaixo da grade de ícones (`#bz-ios`). Ele vem
escondido e um script curto o mostra só em iPhone, iPad e iPod; em Android e computador a página não muda. Sem ele a
página inicial fica sem nenhum caminho para o app (o do rodapé foi para `/avisos/`). O link usa `ct=site-inicio`.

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

## Prazos, aluguel por mês, relatos e avaliação (P2 de 06/12/2026)
- **Checklist com prazos** (`checklist.js`, na raiz; a página é `checklist-da-chegada.html`): a pessoa informa a data de
  apresentação e cada bloco ganha um prazo sugerido: "Assim que sair a movimentação" = o quanto antes; "Família e
  documentos" = até 30 dias antes; "Casa e contas" = até 15 dias antes; "Carro e viagem" = até 7 dias antes; "Na primeira
  semana" = do dia da apresentação até 7 dias depois (o item do Detran conta neste bloco, por `data-fase`). Os dias ficam
  em `FASES`, no começo do arquivo. São sugestões para se organizar, não prazos oficiais, e a página diz isso.
  A data fica só no aparelho (`gg_checklist_data_v1`). No site, o botão "Pôr os prazos no calendário" baixa um arquivo
  `.ics` com um evento por bloco em aberto; no app o botão não aparece (a tela do app não baixa arquivos).
  Testes: `node --test bizu/testes/`. Ao mudar o arquivo, subir o `?v=` em `checklist-da-chegada.html`.
- **Aluguel por mês** (`python acertar_dados.py aluguel`): nas 28 cidades do índice FipeZAP, que só tinham R$/m², o
  resumo, o Comparar e a imagem de compartilhamento mostram quanto dá por mês num apartamento de 60 m² (m² × 60,
  arredondado para R$ 50; se a ficha já faz essa conta no texto, vale o número do texto). O m² e a fonte ficam na linha de
  baixo. Ao atualizar o índice: trocar o valor do m² no texto da ficha, rodar o passo, refazer as imagens
  (`node bizu/og_cidades.cjs og <cidades>`) e subir `VERSAO_OG` e `VERSAO_BUSCA`. As outras fichas não mudam: a mediana
  de anúncios já é em reais por mês.
- **Relatos de quem já serviu** (`bizu/relatos.py` e `bizu/relatos.json`): a seção "Quem já serviu conta" só aparece na
  ficha que tem relato aprovado; sem relato, a ficha não muda. Passo a passo de quem modera:
  1. o relato chega por e-mail, pelo formulário Contribua ("Minha vivência"); só serve se a pessoa marcou a autorização;
  2. escolher um trecho que fale só da cidade (moradia, bairros, custo, escola, saúde, clima, lazer), tirar nomes de
     pessoas e qualquer assunto de serviço, sem mudar o sentido do que a pessoa disse;
  3. copiar para `relatos` em `bizu/relatos.json` (campos explicados no próprio arquivo), com `"publicar": true`;
  4. gerar o site. O gerador confere de novo e para, dizendo o motivo, se o relato tiver e-mail, telefone, link, @,
     nome de pessoa com posto, assunto de serviço, texto fora de 60 a 700 caracteres ou vier sem autorização.
  Nome de lugar que parece pessoa ("Cabo Frio") entra em `"aceitar"` no relato. No máximo 6 por cidade, o mais recente
  primeiro. Para tirar um relato do ar: `"publicar": false` e gerar de novo. Testes:
  `python -m unittest discover -s bizu/testes -p "test_*.py"`.
- **Pedido de avaliação no app** (`PedidoDeAvaliacao`, em `app/ios/App/App/SceneDelegate.swift`): a folha de estrelas do
  próprio iOS, sem sair do app. O app tenta a partir do 4º dia de uso, com 7 dias ou mais desde a primeira abertura, uma
  vez por versão e com 120 dias ou mais entre um pedido e outro; o iOS decide se mostra (no máximo 3 vezes por ano) e
  não mostra em build do TestFlight. A contagem fica num arquivo do app e não sai do aparelho.
