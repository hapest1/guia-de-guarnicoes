#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Página de vendas da "Planilha Virada Financeira da Tropa" (/planilha/). Chamado por: gerar_bizu.py site --planilha

Só no site: no app do iPhone a página não entra (ali não pode haver link de pagamento por fora).
Página isolada (pedido do dono, 08/12/2026): sem o topo com o menu do site, sem a barra de abas do celular, sem a faixa
do app no iPhone e sem o contador de visitas. A marca aparece dentro da abertura, sem link; o rodapé continua. Ver isolar().
Textos e imagens ficam aqui; o que muda sem mexer no código fica em bizu/planilha.json:
  "checkout"  link do checkout da Kiwify. Vazio = venda ainda não aberta: os botões levam ao fim da página
              e a página sai marcada como pendente (não publicar assim).
  "preco"     texto do preço, como "R$ 00,00". Vazio = nenhum preço aparece. Só preencher com o ok do dono.
  "preco_nota" texto curto ao lado do preço (opcional).
  "indexar"   false = "noindex" e fora do sitemap (até o dono aprovar a página); true = entra no Google e no sitemap.
  "banner_inicio"  true = a página inicial do site ganha, no alto, um aviso da planilha com botão para /planilha/
              (só no site, nunca no app; só sai com o checkout preenchido). Ver faixa_inicio().
  "banner_dias"    por quantos dias o aviso fica escondido no aparelho de quem fechou no X (padrão 7).
  "banner_preco"   true = o aviso mostra o preço ao lado do botão. Padrão false: o dono pediu o aviso sem valor (08/12/2026).
Garantia e pagamento: o dono aprovou em 08/12/2026 exatamente as linhas de GARANTIA e PAGAMENTO. Também pediu (08/12/2026)
o preço fora do início: preço, pagamento e parcelamento ficam só no bloco de oferta do meio (oferta()); o alto, o fim e a
barra do celular têm só o botão (e a garantia). Outro texto de garantia, e qualquer promessa de resultado, só entram com o ok dele.

Imagens: bizu/planilha/img/, gravadas por
  python bizu/planilha.py importar <pasta com os arquivos 03-pagina-01 a 03-pagina-05 da Helena>
Todas são da versão EXEMPLO da planilha, com o selo.
"""
import io
import json
import os
import re
import shutil
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CAMINHO = "/planilha/"
CONFIG = os.path.join(AQUI, "planilha.json")
IMG = os.path.join(AQUI, "planilha", "img")
PRODUTO = "Planilha Virada Financeira da Tropa"
# Título sem promessa de resultado (nada de "saia do vermelho"): diz o que a pessoa faz e o que vê.
TITULO = "Escolha seu posto ou graduação e veja para onde vai o seu dinheiro"
SUBTITULO = ("A planilha estima o seu contracheque pela lei, já com o IR de 2026. "
             "Você lança os gastos e vê quanto sobrou no mês.")
# Linhas curtas junto do botão do alto: o que acontece depois da compra e para quem serve.
# Só fatos já aprovados na página (entrega e programas vêm das perguntas frequentes).
# Entrega: nunca "na hora" (no boleto só sai depois da compensação); é "assim que o pagamento é aprovado".
# Texto aprovado pelo dono em 08/12/2026; não mudar sem o ok dele. O checkout da Kiwify mostra Pix, cartão e boleto, sem assinatura.
GARANTIA = "7 dias de garantia: não gostou, devolvemos seu dinheiro."
PAGAMENTO = "Pagamento único · Pix, cartão ou boleto."
# Conferido no checkout da Kiwify em 08/12/2026: "3x de R$ 9,64" e "*Parcelamento com acréscimo." Se a Kiwify mudar, mudar aqui.
PARCELAS = "ou em até 3x no cartão, com acréscimo"
# Sem preço e sem pagamento no alto (pedido do dono, 08/12/2026): eles ficam no bloco de oferta do meio.
CERTEZAS = (GARANTIA,
            "Você recebe no e-mail assim que o pagamento é aprovado.",
            "Funciona no Excel e no LibreOffice.",
            "Do Soldado ao General, nas três Forças.")
# Como funciona: é uma sequência de verdade (a aba Início da planilha traz a mesma ordem).
PASSOS = (
    ("Escolha Força, posto ou graduação, curso e turma","Na aba Meu Perfil, é só escolher nas listas."),
    ("A planilha monta o contracheque estimado", "Soldo de 2026, adicionais, pensão militar, fundo de saúde e imposto de renda, "
     "de janeiro a dezembro. Se algum valor for diferente do seu contracheque, você digita por cima."),
    ("Lance os gastos e abra o painel", "Você vê quanto sobrou no mês, os gastos por categoria e o saldo acumulado no ano."),
)
DESCRICAO = ("Planilha de Excel para militares do Exército, da Marinha e da Aeronáutica, do Soldado ao General: estimativa do "
             "contracheque pela lei, com imposto de renda, outras receitas, orçamento, gastos, painel com gráficos, dívidas e metas.")
BOTAO = "Quero a planilha"

# arquivo da Helena (começo do nome) -> nome na página
ORIGEM = (("03-pagina-01", "abertura"), ("03-pagina-02", "meu-perfil"), ("03-pagina-03", "contracheque"),
          ("03-pagina-04", "dividas"), ("03-pagina-05", "desafio"))
LARGURAS = (1600, 800)

DORES = (
    ('<path d="M3 7l6 6 4-4 8 8"/><path d="M21 11v6h-6"/>', "O salário cai na conta e some antes do fim do mês."),
    ('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h3"/>', "Consignado e cartão comem o soldo, e ninguém soma quanto."),
    ('<path d="M3 17h13V7H3zM16 10h3l2 3v4h-5"/><circle cx="7.5" cy="18" r="1.8"/><circle cx="17.5" cy="18" r="1.8"/>', "A transferência sai e pega a família sem reserva."),
)

# (id, título, texto, pontos, imagem ou None), na ordem das abas da planilha
ABAS = (
    ("meu-perfil", "Meu Perfil",
     "Você escolhe a Força, o posto ou a graduação, o curso e a sua turma de formação, e a planilha monta a estimativa do contracheque.",
     ("Exército, Marinha e Aeronáutica, com os nomes de cada Força.",
      "Do Soldado-Recruta ao General de Exército, e os postos equivalentes na Marinha e na Aeronáutica.",
      "Soldo de 2026 e adicionais calculados pela lei.",
      "Pela turma de formação, calcula o adicional de tempo de serviço, o adicional de permanência e a pensão militar.",
      "Calcula até o imposto de renda, pela tabela de 2026, com os seus dependentes."),
     ("meu-perfil", "Aba Meu Perfil da planilha, versão de exemplo: escolha da Força, do posto e da turma de formação, e os valores calculados pela lei.")),
    ("contracheque", "Contracheque mês a mês",
     "Já vem preenchido pelo seu perfil, inclusive o imposto de renda. Você confere com o contracheque e ajusta o que for diferente.",
     ("Proventos, descontos e o líquido que cai na conta, de janeiro a dezembro.",
      "Espaço para auxílios e consignados.",
      "Mostra quanto do bruto vai embora em descontos."),
     ("contracheque", "Aba Contracheque da planilha, versão de exemplo: proventos, descontos e líquido de cada mês.")),
    ("outras-receitas", "Outras Receitas",
     "Todo dinheiro que entra fora do contracheque: bico, venda, restituição do IR, aluguel.",
     ("Entrada que se repete: você lança uma vez e informa por quantos meses.",), None),
    ("orcamento", "Orçamento planejado x realizado",
     "Você define quanto planeja gastar em cada categoria, mês a mês, e compara com o que gastou.",
     ("14 categorias, com PNR, fardamento, cursos e concursos, transferência e mudança.",), None),
    ("gastos", "Gastos",
     "Um gasto por linha: data, descrição, categoria e valor.",
     ("Compra parcelada: você digita o valor total e o número de parcelas, e a planilha divide pelos meses.",), None),
    ("painel", "Painel com gráficos",
     "Você escolhe o mês e vê o resultado em uma tela só. É o painel da imagem no alto desta página.",
     ("Quanto sobrou no mês.", "Gastos por categoria.", "Saldo acumulado no ano."), None),
    ("dividas", "Mapa das dívidas",
     "Você lista cartão, consignado e financiamentos e vê tudo o que deve em um lugar.",
     ("Total que falta pagar e mês previsto de quitação.",
      "Ordem de prioridade pela taxa de juros.",
      "Quanto do líquido vai em parcelas."),
     ("dividas", "Aba Mapa das Dívidas da planilha, versão de exemplo: lista de dívidas com parcela, juros e quitação prevista.")),
    ("desafio", "Desafio de metas",
     "Você anota as metas e acompanha a barra de cada uma encher.",
     ("Reserva de emergência e reserva para a próxima transferência.",
      "Quanto guardar por mês para chegar no prazo."),
     ("desafio", "Aba Desafio da planilha, versão de exemplo: metas com valor guardado, barra de progresso e prazo.")),
)
NUMERO = {7: "Sete", 8: "Oito", 9: "Nove"}[len(ABAS)]

MILITAR = (
    ("Soldos de 2026 pela lei", "A tabela de soldos vem do Anexo VI da Lei 13.954/2019, na redação da Lei 15.167/2025."),
    ("Calcula até o imposto de renda", "Pela tabela de 2026, já com a redução para quem ganha até R$ 7.350 (Lei 15.270/2025) "
     "e a dedução por dependentes. O valor vai sozinho para o Contracheque."),
    ("Adicionais com o percentual ao lado", "Na lista de cursos, o adicional de habilitação aparece junto do nome: "
     "Formação (12%), Especialização (27%), Aperfeiçoamento (45%), Altos Estudos – Categoria II (68%) e Categoria I (73%). "
     "O adicional militar e o de compensação por disponibilidade militar entram conforme o posto."),
    ("A sua turma conta", "Com o ano em que você entrou, a planilha calcula o adicional de tempo de serviço "
     "(1% por ano até 2000) e o adicional de permanência."),
    ("As três Forças", "Os postos e as graduações aparecem com o nome usado em cada Força, como Capitão-Tenente, "
     "Suboficial e Brigadeiro."),
    ("Descontos de militar", "Pensão militar (10,5%, mais 1,5% para quem já servia em 2000) e fundo de saúde "
     "(FUSEx, FUSMA ou FUNSA, estimado em 3,5%) já entram na estimativa."),
)

# Na ordem das dúvidas de quem está para comprar. A resposta dos programas é fixa (pedido do dono).
FAQ = (
    ("Como eu recebo a planilha?",
     "No e-mail informado na compra, assim que o pagamento é aprovado. O envio é feito pela Kiwify."),
    ("Em qual programa a planilha funciona?",
     "No Excel e no LibreOffice."),
    ("Preciso entender de Excel?",
     "Não. Você escolhe nas listas e digita nos campos, e as fórmulas já vêm prontas. "
     "A aba Início explica o que fazer em cada aba, na ordem."),
    ("Serve para a minha Força e o meu posto ou graduação?",
     "A planilha traz os postos e as graduações do Exército, da Marinha e da Aeronáutica, "
     "do Soldado-Recruta ao General de Exército e os equivalentes nas outras Forças."),
    ("O valor que a planilha mostra é o do meu contracheque?",
     "É uma estimativa feita pela lei. Vale sempre o seu contracheque oficial: se algum valor for diferente, você digita por cima."),
    ("A planilha é oficial?",
     "Não. O Bizu da Tropa é independente e não tem ligação com as Forças Armadas."),
)

ESTILO = """<style id="css-planilha">
.pv{padding-bottom:0}.pv h2{font:700 clamp(1.7rem,6vw,2.3rem)/1.08 var(--display);margin:0 0 6px}.pv section{scroll-margin-top:12px}
.bz-hero.pv-hero{display:grid;gap:22px;padding-bottom:34px}.bz-hero.pv-hero h1{max-width:21ch;font-size:clamp(2rem,7.6vw,3rem)}.bz-hero.pv-hero p{max-width:46ch;text-wrap:pretty}
.bz-hero.pv-hero .pv-marca{grid-column:1/-1;display:flex;align-items:center;gap:10px;max-width:none;margin:0 0 2px;color:var(--brand-ink)}
.pv-marca img{flex:none;width:34px;height:32px}.pv-marca span{display:grid;gap:3px}.pv-marca b{font:700 1.4rem/1 var(--display);text-transform:uppercase}
.pv-marca small{font:500 .75rem/1.2 var(--body);color:var(--brand-muted)}
.pv-olho{margin:0 0 8px!important;font:600 .9375rem/1.3 var(--body);color:var(--gold)!important}
.pv-cta{display:flex;flex-wrap:wrap;align-items:center;gap:10px 16px;margin:20px 0 0!important}
.pv-btn{display:inline-flex;align-items:center;justify-content:center;min-height:54px;padding:12px 26px;border-radius:var(--r);background:var(--gold);color:#11261A;font:700 1.125rem/1.2 var(--body);text-decoration:none;box-shadow:0 2px 0 rgba(0,0,0,.25)}
.pv-btn:hover{background:#EBC47A}.pv-btn:focus-visible{outline:3px solid var(--brand-ink);outline-offset:3px}
.pv-preco{font:700 1.5rem/1.1 var(--display);color:var(--brand-ink)}.pv-preco small{display:block;font:400 .875rem/1.3 var(--body);color:var(--brand-muted)}
.pv-fmt{margin:14px 0 0!important;font-size:.9375rem!important}
.pv-foto{display:block;border-radius:var(--r-card);overflow:hidden;line-height:0;border:1px solid var(--line);background:var(--surface);box-shadow:var(--sombra)}
.pv-foto img{width:100%;height:auto}.pv-hero .pv-foto{border-color:rgba(221,176,90,.35);background:#11261A;box-shadow:none}
.pv-dor{display:grid;gap:10px;padding-block:26px 6px;list-style:none;margin:0 auto}
.pv-dor li{display:flex;align-items:center;gap:14px;background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);padding:14px 16px;font:600 1.0625rem/1.35 var(--body)}
.pv-dor svg{flex:none;width:28px;height:28px;color:var(--mark);fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.pv-dentro{padding-block:30px 8px}.pv-dentro>p{margin:0 0 18px;color:var(--muted);max-width:60ch}
.pv-aba{display:grid;gap:14px;background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);box-shadow:var(--sombra);padding:18px 16px;margin-bottom:14px}
.pv-aba h3{font:700 1.5rem/1.1 var(--display);margin:0 0 6px}.pv-aba p{margin:0;max-width:52ch}
.pv-num{display:inline-grid;place-items:center;width:30px;height:30px;margin-right:10px;border-radius:50%;background:var(--brand);color:var(--gold);font:700 1rem/1 var(--display);vertical-align:3px}
.pv ul.pv-pontos{list-style:none;margin:10px 0 0;padding:0}.pv-pontos li{position:relative;padding-left:24px;margin-bottom:6px;max-width:52ch}
.pv-pontos li::before{content:"";position:absolute;left:4px;top:.5em;width:9px;height:5px;border-left:2px solid var(--mark);border-bottom:2px solid var(--mark);transform:rotate(-45deg)}
.pv-trio{display:grid;gap:14px;margin-bottom:14px}.pv-trio .pv-aba{margin-bottom:0}
.pv-mil{background:var(--brand);color:var(--brand-ink);margin-top:20px;padding-block:32px 34px}.pv-mil h2{color:var(--brand-ink)}.pv-mil>.wrap>p{margin:0 0 18px;color:var(--brand-muted);max-width:60ch}
.pv-mil dl{display:grid;gap:12px;margin:0}.pv-mil dl>div{border:1px solid rgba(221,176,90,.35);border-radius:var(--r-card);padding:14px 16px}
.pv-mil dt{font:700 1.25rem/1.15 var(--display);color:var(--gold);margin-bottom:4px}.pv-mil dd{margin:0;color:var(--brand-ink)}
.pv-faq{padding-block:30px 10px}.pv-faq>div{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-card);box-shadow:var(--sombra);padding:6px 16px}
.pv-q{padding:14px 0;border-bottom:1px solid var(--line)}.pv-q:last-child{border-bottom:0}.pv-faq h3{font:700 1.2rem/1.2 var(--display);margin:0 0 4px}.pv-faq p{margin:0;max-width:70ch}
.pv-fim{background:var(--brand);color:var(--brand-ink);margin-top:22px;padding-block:36px 40px;text-align:center}.pv-fim h2{color:var(--brand-ink);margin-bottom:8px}
.pv-fim p{margin:0 auto;max-width:52ch;color:var(--brand-muted)}.pv-fim .pv-cta{justify-content:center}.pv-fim .pv-nota{margin-top:18px;font-size:.9375rem}
main.pv+footer{margin-top:0}
.pv ul.pv-ok{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:6px;color:var(--brand-muted);font-size:.9375rem;line-height:1.35}
.pv-ok li{position:relative;padding-left:24px}.pv-fim ul.pv-ok{display:inline-grid;text-align:left;margin-top:18px}
.pv-ok li::before{content:"";position:absolute;left:4px;top:.42em;width:9px;height:5px;border-left:2px solid var(--gold);border-bottom:2px solid var(--gold);transform:rotate(-45deg)}
.pv-como{padding-block:28px 4px}.pv ol.pv-passos{list-style:none;margin:12px 0 0;padding:0;counter-reset:passo}
.pv-passos li{counter-increment:passo;position:relative;padding:14px 0 14px 50px;border-top:1px solid var(--line)}
.pv-passos li::before{content:counter(passo);position:absolute;left:4px;top:10px;font:700 2.5rem/1 var(--display);color:var(--mark)}
.pv-passos b{display:block;font:700 1.35rem/1.15 var(--display)}.pv-passos span{display:block;margin-top:4px;max-width:52ch}
.pv ol.pv-passos{border-bottom:1px solid var(--line)}.pv-como>p{margin:12px 0 0;color:var(--muted);max-width:60ch}
.pv-meio{padding-block:10px 4px;text-align:center}.pv-meio p{margin:0 auto;max-width:48ch}.pv-meio .pv-cta,.pv-fim .pv-cta{max-width:none}.pv-meio .pv-cta{justify-content:center;margin-top:14px!important}
.pv-oferta{max-width:440px;margin:18px auto 0;padding:24px 20px 20px;border-radius:var(--r-card);background:var(--brand);color:var(--brand-ink);border:1px solid rgba(221,176,90,.6);box-shadow:var(--sombra);text-align:center}
.pv-oferta .pv-preco{display:block;font:700 3rem/1 var(--display);color:var(--brand-ink)}.pv-oferta .pv-preco small{margin-top:6px}
.pv .pv-oferta p.pv-oferta-x{margin:8px 0 0;color:var(--brand-muted);font-size:.9375rem}
.pv .pv-oferta p.pv-oferta-p{margin:4px 0 0;color:var(--brand-ink);font:600 1rem/1.35 var(--body)}
.pv .pv-oferta .pv-cta{margin-top:18px!important}.pv-oferta .pv-btn{width:100%}
.pv .pv-oferta p.pv-oferta-g{margin:12px 0 0;color:var(--brand-muted);font-size:.9375rem}
.pv-foto{position:relative}
.pv-lupa{position:absolute;right:8px;top:8px;display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:999px;background:rgba(17,38,26,.92);color:#F4F6EF;font:600 .875rem/1 var(--body);pointer-events:none}
.pv-lupa svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round}
.pv-zoom{width:100vw;max-width:100vw;height:100vh;height:100dvh;max-height:100dvh;margin:0;padding:0;border:0;background:#0C1A12;color:#F4F6EF;overflow:hidden}
.pv-zoom[open]{display:grid;grid-template-rows:auto minmax(0,1fr)}.pv-zoom::backdrop{background:#0C1A12}
.pv-zoom-t{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:6px 6px 6px 16px;font:500 .9375rem/1.3 var(--body);color:#B9C7B4}
.pv-zoom-x{flex:none;width:48px;height:48px;border:0;border-radius:var(--r);background:none;color:#F4F6EF;font:400 2rem/1 var(--body);cursor:pointer}
.pv-zoom-x:focus-visible{outline:3px solid var(--gold);outline-offset:-3px}
.pv-zoom-r{overflow:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain}.pv-zoom-r img{display:block;width:max(100%,1000px);max-width:1600px;height:auto;margin:0 auto}
.pv-fixo{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 16px calc(10px + env(safe-area-inset-bottom));background:var(--brand);border-top:1px solid rgba(221,176,90,.5);box-shadow:0 -6px 18px rgba(0,0,0,.22);transform:translateY(110%);visibility:hidden;transition:transform .2s ease,visibility .2s}
.pv-fixo.on{transform:none;visibility:visible}.pv-fixo-p{font:700 1.5rem/1 var(--display);color:var(--brand-ink);white-space:nowrap}
.pv-fixo .pv-btn{flex:1;min-height:48px;padding:10px 20px;font-size:1.0625rem;box-shadow:none}
/* Alinhamento (pedido do dono, 08/12/2026): títulos, botões, listas e blocos centralizados; parágrafos corridos
   justificados, com hifenização em português (a página é lang="pt-BR") e a última linha centralizada.
   Texto de uma linha só fica centralizado (a última linha é a única). Listas com ✓ ficam como bloco centralizado. */
.pv{text-align:center}.pv-zoom{text-align:left}
.bz-hero.pv-hero h1,.bz-hero.pv-hero p{margin-left:auto;margin-right:auto}.pv-olho{margin:0 auto 8px!important}
.bz-hero.pv-hero .pv-marca{justify-content:center}.pv-marca span{text-align:left}
.pv-cta{justify-content:center}
.pv ul.pv-ok,.pv ul.pv-pontos{width:fit-content;max-width:100%;margin-left:auto;margin-right:auto;text-align:left}
.pv-dor li{flex-direction:column;align-items:center;gap:8px;text-align:center}
.pv-dentro>p,.pv-aba p,.pv-mil>.wrap>p,.pv-faq p,.pv-passos span,.pv-como>p{margin-left:auto;margin-right:auto}
.pv-dentro>p,.pv-aba p,.pv-mil>.wrap>p,.pv-mil dd,.pv-faq p{text-align:justify;text-align-last:center;-webkit-hyphens:auto;hyphens:auto;hyphenate-limit-chars:6 3 2;-webkit-hyphenate-limit-before:3;-webkit-hyphenate-limit-after:2}
.pv-passos li{padding:16px 0}.pv-passos li::before{position:static;display:block;margin-bottom:4px}
.pv .pv-centro{text-align:center!important;text-align-last:auto!important}
@media (min-width:720px){.pv-fixo{display:none}
  .pv ol.pv-passos{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0 28px}}
@media (prefers-reduced-motion:reduce){.pv-fixo{transition:none}}
@media print{.pv-fixo,.pv-lupa{display:none}}
@media (min-width:720px){.pv-dor{grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
  .pv-trio{grid-template-columns:repeat(2,minmax(0,1fr))}.pv-mil dl{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (min-width:900px){.bz-hero.pv-hero{grid-template-columns:minmax(0,1fr) minmax(0,1.05fr);align-items:center;gap:36px;padding-block:40px 48px}
  .pv-aba.com-foto{grid-template-columns:minmax(0,5fr) minmax(0,7fr);align-items:center;gap:28px;padding:24px}
  .pv-aba.com-foto.inv .pv-foto{order:-1}.pv-aba.com-foto.inv{grid-template-columns:minmax(0,7fr) minmax(0,5fr)}}
</style>
"""

# Medição da origem (pedido de 08/12/2026: teste de textos da mensagem automática do Instagram). Nada visível muda.
# 1. Os parâmetros utm_* da URL da página passam para os botões que levam à Kiwify; sem utm, o link fica como está.
# 2. Com utm_content na URL (ex.: texto-a), conta uma visita e um clique no botão de compra por sessão do navegador,
#    em um contador simples (o mesmo serviço do contador de visitas do site): sem cookie, sem dado pessoal, só o nome do texto.
#    Ler: https://abacus.jasoncameron.dev/get/bizudatropa-planilha/visita-texto-a (e clique-texto-a). 404 = ainda zero.
# Quem chega sem utm_content não é contado e a página não chama o contador.
MEDIR_CONTADOR = "https://abacus.jasoncameron.dev/hit/bizudatropa-planilha/"
CLIQUE = ("<script>(function(){var q=null,par=[],texto='';try{q=new URLSearchParams(location.search)}catch(e){}"
          "if(q)['utm_source','utm_medium','utm_campaign','utm_content','utm_term'].forEach(function(k){"
          "var v=(q.get(k)||'').slice(0,80);if(v)par.push([k,v])});"
          "if(par.length)[].forEach.call(document.querySelectorAll('a[data-compra]'),function(a){"
          "var h=a.getAttribute('href')||'';if(h.indexOf('https://pay.kiwify.com.br/')!==0)return;"
          "try{var u=new URL(h);par.forEach(function(p){u.searchParams.set(p[0],p[1])});a.setAttribute('href',u.href)}catch(e){}});"
          "var t=q?(q.get('utm_content')||'').toLowerCase():'';if(/^[a-z0-9-]{1,30}$/.test(t))texto=t;"
          "var feito={};function conta(tipo){if(!texto)return;var k='bz_pl_'+tipo+'_'+texto;"
          "try{if(sessionStorage.getItem(k))return;sessionStorage.setItem(k,'1')}catch(e){if(feito[k])return;feito[k]=1}"
          "try{fetch('" + MEDIR_CONTADOR + "'+tipo+'-'+texto,{keepalive:true,credentials:'omit',referrerPolicy:'no-referrer'})"
          ".catch(function(){})}catch(e){}}"
          "conta('visita');"
          "document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-compra]');if(!a)return;"
          "conta('clique');if(window.gtag)gtag('event','planilha_botao',{local:a.getAttribute('data-compra'),texto:texto||'(sem)'});});"
          "})();</script>")


# Ampliar a imagem sem sair da página (no navegador de dentro do Instagram, abrir o arquivo da imagem tirava a pessoa
# da página). Sem JavaScript ou sem <dialog>, o link continua abrindo a imagem grande, como antes.
LUPA = ('<span class="pv-lupa" aria-hidden="true"><svg viewBox="0 0 24 24"><circle cx="10.5" cy="10.5" r="6.5"/>'
        '<path d="M15.5 15.5L21 21M10.5 8v5M8 10.5h5"/></svg>Ampliar</span>')
ZOOM = ('<dialog class="pv-zoom" id="pv-zoom" aria-label="Imagem ampliada"><div class="pv-zoom-t"><span>Versão de exemplo, com valores fictícios. '
        'Arraste para ver os detalhes.</span><button type="button" class="pv-zoom-x" aria-label="Fechar a imagem">&times;</button></div>'
        '<div class="pv-zoom-r"><img alt="" width="1600" height="1000"></div></dialog>')
# Barra de compra do celular: aparece só quando nenhum botão de compra está na tela, e some perto do fim e do rodapé.
EXTRAS = ("<script>(function(){var d=document,z=d.getElementById('pv-zoom');"
          "if(z&&z.showModal){var zi=z.querySelector('img'),zr=z.querySelector('.pv-zoom-r');"
          "d.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a.pv-foto');if(!a)return;"
          "var i=a.querySelector('img');e.preventDefault();zi.src=a.getAttribute('href');zi.alt=i?i.alt:'';"
          "if(i&&i.naturalWidth){zi.width=i.naturalWidth;zi.height=i.naturalHeight}"
          "z.showModal();zr.scrollTop=0;zr.scrollLeft=0;if(window.gtag)gtag('event','planilha_ampliar');});"
          "z.addEventListener('click',function(e){if(e.target===z||e.target.closest('.pv-zoom-x'))z.close();});}"
          "var f=d.getElementById('pv-fixo');if(f&&'IntersectionObserver' in window){var na={},n=0;"
          "var io=new IntersectionObserver(function(es){es.forEach(function(x){na[x.target.getAttribute('data-fx')]=x.isIntersecting});"
          "var algum=false;for(var k in na)if(na[k])algum=true;f.classList.toggle('on',!algum&&window.scrollY>200);});"
          "[].forEach.call(d.querySelectorAll('main.pv .pv-cta,main.pv+footer'),function(el){el.setAttribute('data-fx','b'+(n++));io.observe(el)});}"
          "})();</script>")

# Justificado sem buracos: o celular nem sempre hifeniza em português, e numa coluna estreita o justificado abre espaços
# grandes entre as palavras. Depois de desenhar (e de novo quando a letra carrega ou a largura muda), cada parágrafo
# justificado, e cada um de novo quando chega perto da tela, mede o maior espaço de cada linha (menos a última, que é centralizada); se passar de JUSTIFICA_LIMITE vezes
# o espaço normal da letra, o parágrafo fica centralizado (classe pv-centro). Centralizar não muda a quebra das linhas,
# então a página não pula. Sem JavaScript, fica o justificado com hifenização.
JUSTIFICADOS = ".pv-dentro>p,.pv-aba p,.pv-mil>.wrap>p,.pv-mil dd,.pv-faq p"
JUSTIFICA_LIMITE = 2.5
JUSTIFICA = ("<script>(function(){var d=document,c=d.createElement('canvas').getContext('2d'),L=%s,S='%s',w=0,t;"
             "function mede(el){el.classList.remove('pv-centro');var s=getComputedStyle(el);if(s.textAlign!=='justify')return;"
             "c.font=s.fontWeight+' '+s.fontSize+' '+s.fontFamily;var e=c.measureText(' ').width,g=[],tw=d.createTreeWalker(el,4),"
             "rg=d.createRange(),re=/\\S+/g,n,m,a=null,u=0;"
             "while((n=tw.nextNode())){re.lastIndex=0;while((m=re.exec(n.data))){rg.setStart(n,m.index);rg.setEnd(n,m.index+m[0].length);"
             "var r=[].filter.call(rg.getClientRects(),function(x){return x.width>0});if(!r.length)continue;if(a&&Math.abs(a.top-r[0].top)<3)g.push([r[0].top,r[0].left-a.right]);"
             "a=r[r.length-1];u=a.top}}"
             "for(var i=0;i<g.length;i++)if(Math.abs(g[i][0]-u)>=3&&g[i][1]>L*e){el.classList.add('pv-centro');return}}"
             "function todos(){w=innerWidth;[].forEach.call(d.querySelectorAll(S),mede)}"
             "todos();addEventListener('load',todos);if(d.fonts){if(d.fonts.ready)d.fonts.ready.then(todos);"
             "if(d.fonts.addEventListener)d.fonts.addEventListener('loadingdone',todos)}setTimeout(todos,1500);"
             "if(window.IntersectionObserver){var io=new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting)mede(x.target)})},"
             "{rootMargin:'300px 0px'});[].forEach.call(d.querySelectorAll(S),function(el){io.observe(el)})}"
             "addEventListener('resize',function(){if(innerWidth===w)return;clearTimeout(t);t=setTimeout(todos,150)});"
             "})();</script>") % (JUSTIFICA_LIMITE, JUSTIFICADOS)


def e(t):
    return str(t).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def carregar(arquivo=CONFIG):
    with io.open(arquivo, encoding="utf-8") as f:
        d = json.load(f)
    c = {"checkout": str(d.get("checkout") or "").strip(), "preco": str(d.get("preco") or "").strip(),
         "preco_nota": str(d.get("preco_nota") or "").strip(), "indexar": d.get("indexar") is True,
         "banner_inicio": d.get("banner_inicio") is True, "banner_dias": d.get("banner_dias", 7),
         "banner_preco": d.get("banner_preco") is True}
    for p in problemas(c):
        raise SystemExit("planilha: %s (bizu/planilha.json)" % p)
    return c


def problemas(c):
    """Regras do que pode ir na página. Devolve a lista do que está errado."""
    falhas = []
    link = c.get("checkout", "")
    if link and not re.match(r"https://(pay\.kiwify\.com\.br|kiwify\.app|pay\.kiwify\.com)/[\w./?=&%-]+$", link):
        falhas.append('"checkout" tem de ser um link https da Kiwify')
    preco = c.get("preco", "")
    if preco and not re.match(r"R\$ \d{1,3}(\.\d{3})*,\d{2}$", preco):
        falhas.append('"preco" tem de estar no formato "R$ 00,00"')
    if c.get("preco_nota") and not preco:
        falhas.append('"preco_nota" sem "preco"')
    if re.search(r"garant|reembols|devolu", c.get("preco_nota", ""), re.I):
        falhas.append('"preco_nota" fala de garantia: isso só entra com o ok do dono, e no texto da página')
    if c.get("indexar") and not link:
        falhas.append('"indexar" ligado sem link de checkout')
    if c.get("banner_inicio") and not link:
        falhas.append('"banner_inicio" ligado sem link de checkout')
    dias = c.get("banner_dias", 7)
    if not (isinstance(dias, int) and not isinstance(dias, bool) and 1 <= dias <= 60):
        falhas.append('"banner_dias" tem de ser um número inteiro de 1 a 60')
    return falhas


def pendencias(c):
    return [n for n, v in (("checkout", c["checkout"]), ("preco", c["preco"])) if not v]


def tamanho(nome):
    """Largura e altura da imagem maior, lidas do cabeçalho do WebP (sem depender de biblioteca)."""
    with open(os.path.join(IMG, "%s-%d.webp" % (nome, LARGURAS[0])), "rb") as f:
        b = f.read(40)
    if b[12:16] == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
    if b[12:16] == b"VP8L":
        n = int.from_bytes(b[21:25], "little")
        return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
    if b[12:16] == b"VP8X":
        return int.from_bytes(b[24:27], "little") + 1, int.from_bytes(b[27:30], "little") + 1
    raise SystemExit("planilha: %s não é WebP" % nome)


def foto(nome, alt, primeira=False):
    w, h = tamanho(nome)
    base = CAMINHO + "img/" + nome
    return ('<a class="pv-foto" href="%s-%d.webp" aria-label="Ampliar a imagem"><img src="%s-%d.webp" srcset="%s" sizes="%s" width="%d" height="%d" alt="%s"%s>%s</a>'
            % (base, LARGURAS[0], base, LARGURAS[1], ", ".join("%s-%d.webp %dw" % (base, x, x) for x in reversed(LARGURAS)),
               "(min-width:1040px) 560px, (min-width:900px) 55vw, 100vw", w, h, e(alt),
               ' fetchpriority="high" decoding="async"' if primeira else ' loading="lazy" decoding="async"', LUPA))


def botao(c, local):
    """Botão de compra, sem preço: o preço só aparece no bloco de oferta do meio (oferta())."""
    link = c["checkout"] or "#comprar"
    extra = ' rel="noopener"' if c["checkout"] else ' data-pendente="checkout"'
    return '<p class="pv-cta"><a class="pv-btn" href="%s" data-compra="%s"%s>%s</a></p>' % (e(link), local, extra, BOTAO)


def oferta(c):
    """Bloco de oferta do meio: preço, parcelamento, forma de pagamento, botão e garantia.
    Sem preço preenchido, mostra só o botão e a garantia."""
    preco = ""
    if c["preco"]:
        preco = ('<p class="pv-preco">%s%s</p><p class="pv-oferta-x">%s</p><p class="pv-oferta-p">%s</p>'
                 % (e(c["preco"]), "<small>%s</small>" % e(c["preco_nota"]) if c["preco_nota"] else "", e(PARCELAS), e(PAGAMENTO)))
    return ('<div class="pv-oferta" role="group" aria-label="Preço e formas de pagamento">%s%s<p class="pv-oferta-g">%s</p></div>'
            % (preco, botao(c, "meio"), e(GARANTIA)))


def principal(c):
    svg = '<svg viewBox="0 0 24 24" aria-hidden="true">%s</svg>'
    dores = "".join("<li>%s<span>%s</span></li>" % (svg % d, e(t)) for d, t in DORES)

    def cartao(i, aba):
        ident, titulo, texto, pontos, img = aba
        corpo = ('<div><h3 id="aba-%s"><span class="pv-num" aria-hidden="true">%d</span>%s</h3><p>%s</p><ul class="pv-pontos">%s</ul></div>'
                 % (ident, i, e(titulo), e(texto), "".join("<li>%s</li>" % e(p) for p in pontos)))
        classe = "pv-aba"
        if img:
            classe += " com-foto" + (" inv" if img[0] in ("contracheque", "desafio") else "")
            corpo += foto(*img)
        return '<article class="%s" aria-labelledby="aba-%s">%s</article>' % (classe, ident, corpo)

    cartoes, trio = [], []
    for i, aba in enumerate(ABAS, 1):
        if aba[4]:
            if trio:
                cartoes.append('<div class="pv-trio">%s</div>' % "".join(trio)); trio = []
            cartoes.append(cartao(i, aba))
        else:
            trio.append(cartao(i, aba))
    if trio:
        cartoes.append('<div class="pv-trio">%s</div>' % "".join(trio))

    militar = "".join("<div><dt>%s</dt><dd>%s</dd></div>" % (e(t), e(x)) for t, x in MILITAR)
    faq = "".join('<div class="pv-q"><h3>%s</h3><p>%s</p></div>' % (e(p), e(r)) for p, r in FAQ)
    certezas = "".join("<li>%s</li>" % e(t) for t in CERTEZAS)
    certezas_fim = "<li>%s</li>" % e(GARANTIA)
    passos = "".join("<li><b>%s</b><span>%s</span></li>" % (e(t), e(x)) for t, x in PASSOS)
    # barra de compra do celular: só com o checkout aberto (sem ele, o botão levaria ao fim da página, onde ela some)
    fixo = ""
    if c["checkout"]:
        fixo = ('<div class="pv-fixo" id="pv-fixo"><a class="pv-btn" href="%s" data-compra="fixo" rel="noopener">%s</a></div>'
                % (e(c["checkout"]), BOTAO))
    return "\n".join([
        '<main id="planilha" class="pv">',
        '<section class="bz-hero pv-hero"><p class="pv-marca"><img src="/logo-bizu.svg" width="30" height="28" alt=""><span><b>Bizu da Tropa</b>'
        '<small>Independente · não oficial</small></span></p><div><p class="pv-olho">%s</p><h1>%s</h1><p>%s</p>%s'
        '<ul class="pv-ok">%s</ul></div>%s</section>'
        % (PRODUTO, e(TITULO), e(SUBTITULO), botao(c, "topo"), certezas,
           foto("abertura", "Planilha Virada Financeira da Tropa, versão de exemplo: painel do mês no computador e no celular.", True)),
        '<ul class="wrap pv-dor" aria-label="O que a planilha ajuda a resolver">%s</ul>' % dores,
        '<section class="wrap pv-como" aria-labelledby="como"><h2 id="como">Como funciona</h2><ol class="pv-passos">%s</ol>'
        '<p>A aba Início da planilha traz esse passo a passo.</p></section>' % passos,
        '<section class="wrap pv-dentro" aria-labelledby="dentro"><h2 id="dentro">O que tem dentro</h2>'
        '<p>%s abas, uma para cada parte do seu dinheiro. As imagens são da versão de exemplo, com valores fictícios.</p>%s'
        '<div class="pv-meio"><p>As abas são ligadas: o que você escolhe no perfil aparece no contracheque e no painel.</p>%s</div></section>'
        % (NUMERO, "".join(cartoes), oferta(c)),
        '<section class="pv-mil" aria-labelledby="militar"><div class="wrap"><h2 id="militar">Feita para militar</h2>'
        '<p>Quem faz é o Bizu da Tropa, o site do Guia de Guarnições e das calculadoras para militares. '
        'Os números de partida saem da lei de remuneração dos militares.</p><dl>%s</dl></div></section>' % militar,
        '<section class="wrap pv-faq" aria-labelledby="perguntas"><h2 id="perguntas">Perguntas frequentes</h2><div>%s</div></section>' % faq,
        '<section class="pv-fim" id="comprar" aria-labelledby="comprar-t"><div class="wrap"><h2 id="comprar-t">Comece pelo seu perfil</h2>'
        '<p>Você recebe a planilha no e-mail, escolhe Força, posto ou graduação e turma e já vê a estimativa do seu contracheque.</p>%s'
        '<ul class="pv-ok">%s</ul>'
        '<p class="pv-nota">A planilha faz uma estimativa pela lei: vale o seu contracheque oficial. '
        'O Bizu da Tropa é independente e não tem ligação com as Forças Armadas.</p></div></section>' % (botao(c, "final"), certezas_fim),
        fixo + ZOOM + CLIQUE + EXTRAS + JUSTIFICA + "</main>"])


def pagina(g, base, c):
    """Usa a página de privacidade gerada como moldura (topo, estilo, rodapé e Analytics), sem os anúncios."""
    url = g.NOVO + CAMINHO
    titulo = "%s · %s" % (PRODUTO, g.MARCA)
    s = base
    s = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % e(titulo), s, count=1)
    for attr, valor in (('name="description"', DESCRICAO), ('property="og:description"', DESCRICAO), ('property="og:title"', titulo),
                        ('property="og:image:alt"', "%s: do Soldado ao General." % PRODUTO)):
        s, n = re.subn(r'<meta %s content="[^"]*">' % attr, lambda m: '<meta %s content="%s">' % (attr, e(valor)), s, count=1)
        if n != 1:
            raise SystemExit("planilha: a moldura mudou (privacidade.html, %s)" % attr)
    s = g.trocar(s, '<link rel="canonical" href="%s/privacidade">' % g.NOVO, '<link rel="canonical" href="%s">' % url, "privacidade.html")
    s = g.trocar(s, '<meta property="og:url" content="%s/privacidade">' % g.NOVO, '<meta property="og:url" content="%s">' % url, "privacidade.html")
    s = g.trocar(s, '<meta property="og:image" content="%s/og-bizu.png">' % g.NOVO, '<meta property="og:image" content="%simg/og.jpg">' % url, "privacidade.html")
    s = g.trocar(s, '<meta property="og:image:height" content="630">', '<meta property="og:image:height" content="855">', "privacidade.html")
    if not c["indexar"]:
        s = g.trocar(s, '<meta name="robots" content="index,follow,max-image-preview:large">', '<meta name="robots" content="noindex,follow">', "privacidade.html")
    s, n = re.subn(r'<script async src="https://pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^>]*></script>\r?\n?', "", s)
    if n != 1:
        raise SystemExit("planilha: script de anúncios não encontrado na moldura")
    s = re.sub(r'<script type="application/ld\+json">.*?</script>\s*', "", s, flags=re.S)
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": PRODUTO, "headline": TITULO, "description": DESCRICAO,
           "url": url, "inLanguage": "pt-BR", "dateModified": g.HOJE,
           "isPartOf": {"@type": "WebSite", "name": g.MARCA, "url": g.NOVO + "/"},
           "publisher": {"@type": "Organization", "name": g.MARCA, "url": g.NOVO + "/"}}]
    if c["indexar"]:
        ld.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": p, "acceptedAnswer": {"@type": "Answer", "text": r}} for p, r in FAQ]})
    cabeca = "".join('<script type="application/ld+json">%s</script>\n' % json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in ld)
    pend = pendencias(c)
    if pend:
        cabeca += '<meta name="bizu-pendente" content="%s">\n' % " ".join(pend)
    cabeca += ('<link rel="preload" as="image" href="%simg/abertura-%d.webp" imagesrcset="%s" imagesizes="(min-width:1040px) 560px, (min-width:900px) 55vw, 100vw" fetchpriority="high">\n'
               % (CAMINHO, LARGURAS[1], ", ".join("%simg/abertura-%d.webp %dw" % (CAMINHO, x, x) for x in reversed(LARGURAS))))
    s = g.trocar(s, "</head>", cabeca + ESTILO + "</head>", "privacidade.html")
    corpo = principal(c)
    s, n = re.subn(r"<main\b.*?</main>", lambda m: corpo, s, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("planilha: a moldura mudou (privacidade.html)")
    return s


def gerar(g, destino, modo="site"):
    if modo != "site":
        print("planilha: fora do app (página de vendas só existe no site)")
        return
    c = carregar()
    pasta = os.path.join(destino, CAMINHO.strip("/"))
    os.makedirs(os.path.join(pasta, "img"), exist_ok=True)
    nomes = sorted(n for n in os.listdir(IMG) if n.endswith((".webp", ".jpg")))
    faltam = [n for n in ["og.jpg"] + ["%s-%d.webp" % (nome, x) for _, nome in ORIGEM for x in LARGURAS] if n not in nomes]
    if faltam:
        raise SystemExit("planilha: faltam imagens em bizu/planilha/img: %s" % ", ".join(faltam))
    for n in nomes:
        shutil.copyfile(os.path.join(IMG, n), os.path.join(pasta, "img", n))
    g.gravar(os.path.join(pasta, "index.html"), pagina(g, g.ler(os.path.join(destino, "privacidade.html")), c))
    if c["indexar"]:
        mapa = os.path.join(destino, "sitemap.xml")
        s = g.ler(mapa)
        nl = "\r\n" if "\r\n" in s else "\n"
        linha = "  <url><loc>%s%s</loc><lastmod>%s</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>%s" % (g.NOVO, CAMINHO, g.HOJE, nl)
        g.gravar(mapa, g.trocar(s, "</urlset>", linha + "</urlset>", "sitemap.xml"))
    pend = pendencias(c)
    print("planilha: página em %s, %d imagens, %s, %s" % (
        CAMINHO, len(nomes), "no Google e no sitemap" if c["indexar"] else "noindex e fora do sitemap",
        "PENDENTE: %s (não publicar assim)" % " e ".join(pend) if pend else "checkout e preço preenchidos"))


def isolar(g, destino):
    """Tira da página o que é navegação do site. Roda no fim da geração, depois do tema e do rodapé
    (que contam com o topo em todas as páginas)."""
    arq = os.path.join(destino, CAMINHO.strip("/"), "index.html")
    s = g.ler(arq)
    for nome, padrao in (("o topo com o menu", r'<header class="top".*?</header>\s*'),
                         ("a faixa do app no iPhone", r'<meta name="apple-itunes-app"[^>]*>\s*'),
                         ("o estilo da barra de abas", r'<link rel="stylesheet" href="/abas\.css[^"]*">\s*'),
                         ("o contador de visitas", r'<script src="/contador\.js[^"]*"[^>]*></script>\s*'),
                         ("o script do menu", r'<script src="/menu\.js[^"]*"[^>]*></script>\s*'),
                         ("o script da barra de abas", r'<script src="/abas\.js[^"]*"[^>]*></script>\s*'),
                         ("a linha de visitas do rodapé", r'\s*<p class="eyebrow"[^>]*id="visitas-wrap">.*?</p>')):
        s, n = re.subn(padrao, "", s, count=1, flags=re.S)
        if n != 1:
            raise SystemExit("planilha: não achei %s para tirar da página (a moldura mudou)" % nome)
    g.gravar(arq, s)
    print("planilha: página isolada (sem topo, sem barra de abas, sem faixa do app, sem contador)")


FAIXA_CHAVE = "bz_faixa_planilha"   # no aparelho: até quando o aviso fica escondido (data em milissegundos)
FAIXA_LINK = CAMINHO + "?utm_source=site&amp;utm_medium=banner&amp;utm_campaign=planilha"
FAIXA_TITULO = PRODUTO
FAIXA_APOIO = "Seu contracheque estimado pela turma (com IR 2026), gastos, parcelas e dívidas num lugar só."
FAIXA_BOTAO = "Ver a planilha"
FAIXA_ESTILO = """<style id="css-faixa-planilha">
.pl-faixa{background:var(--brand);color:var(--brand-ink);padding:12px max(var(--gutter-l),calc((100% - 1008px)/2)) 0}
.pl-faixa-c{position:relative;display:grid;gap:6px;border:1px solid rgba(221,176,90,.6);border-radius:var(--r-card);background:#183223;padding:10px 14px 12px}
.pl-faixa p{margin:0}.pl-faixa-t{font:700 1.3rem/1.12 var(--display);padding-right:38px}
.pl-novo{display:inline-block;margin-right:8px;padding:2px 8px;border-radius:6px;background:var(--gold);color:#11261A;font:700 .75rem/1.4 var(--body);letter-spacing:.06em;text-transform:uppercase;vertical-align:3px}
.pl-faixa-s{color:var(--brand-muted);font-size:.9375rem;line-height:1.4;max-width:62ch}
.pl-faixa-a{display:flex;align-items:center;gap:12px;margin-top:2px!important}
.pl-faixa-btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:8px 18px;border-radius:var(--r);background:var(--gold);color:#11261A;font:700 1rem/1.2 var(--body);text-decoration:none;white-space:nowrap}
.pl-faixa-btn:hover{background:#EBC47A}.pl-faixa-btn:focus-visible,.pl-faixa-x:focus-visible{outline:3px solid var(--brand-ink);outline-offset:2px}
.pl-faixa-p{font:700 1.25rem/1 var(--display);white-space:nowrap}
.pl-faixa-x{position:absolute;top:2px;right:2px;width:44px;height:44px;display:grid;place-items:center;border:0;border-radius:var(--r);background:none;color:var(--brand-muted);font:400 1.6rem/1 var(--body);cursor:pointer}
.pl-faixa-x:hover{color:var(--brand-ink)}
.sem-faixa-planilha .pl-faixa,html.app .pl-faixa,html.nativo .pl-faixa{display:none}
@media (min-width:760px){.pl-faixa{padding-top:16px}.pl-faixa-c{grid-template-columns:minmax(0,1fr) auto;align-items:center;column-gap:24px;padding:14px 60px 14px 20px}.pl-faixa-t{padding-right:0}.pl-faixa-s{max-width:none}
  .pl-faixa-t,.pl-faixa-s{grid-column:1}.pl-faixa-a{grid-column:2;grid-row:1/span 2;margin-top:0!important}.pl-faixa-x{top:50%;right:8px;transform:translateY(-50%)}}
@media print{.pl-faixa{display:none}}
</style>
"""
# antes de a página aparecer: quem fechou há pouco, ou está dentro do app, não vê o aviso (e a página não dá salto)
FAIXA_CABECA = ("<script>try{if(window.GG_APP||(window.Capacitor&&Capacitor.isNativePlatform&&Capacitor.isNativePlatform())"
                "||+localStorage.getItem('%s')>Date.now())document.documentElement.classList.add('sem-faixa-planilha')}catch(e){}</script>\n" % FAIXA_CHAVE)
FAIXA_SCRIPT = ("<script>(function(){var f=document.getElementById('pl-faixa');if(!f)return;"
                "f.addEventListener('click',function(e){var t=e.target;"
                "if(t.closest('.pl-faixa-x')){try{localStorage.setItem('%s',String(Date.now()+%d*864e5))}catch(x){}"
                "document.documentElement.classList.add('sem-faixa-planilha');if(window.gtag)gtag('event','planilha_banner_fechar');}"
                "else if(t.closest('a')&&window.gtag)gtag('event','planilha_banner');});})();</script>")


def faixa(c):
    preco = c["preco"] if c.get("banner_preco") else ""
    preco = preco[:-3] if preco.endswith(",00") else preco
    return ('<aside class="pl-faixa" id="pl-faixa" aria-label="Novidade do Bizu da Tropa"><div class="pl-faixa-c">'
            '<p class="pl-faixa-t"><span class="pl-novo">Novo</span>%s</p><p class="pl-faixa-s">%s</p>'
            '<p class="pl-faixa-a"><a class="pl-faixa-btn" href="%s">%s</a>%s</p>'
            '<button class="pl-faixa-x" type="button" aria-label="Fechar o aviso da planilha">&times;</button></div></aside>\n'
            % (e(FAIXA_TITULO), e(FAIXA_APOIO), FAIXA_LINK, FAIXA_BOTAO,
               '<span class="pl-faixa-p">%s</span>' % e(preco) if preco else "")
            + FAIXA_SCRIPT % (FAIXA_CHAVE, c["banner_dias"]) + "\n")


def faixa_inicio(g, destino):
    """Aviso da planilha no alto da página inicial do site. Só no site: o app do iPhone não recebe o aviso
    (regra da Apple: nada de link de pagamento por fora dentro do app) e, por garantia, o estilo e o script o escondem lá."""
    c = carregar()
    if not c["banner_inicio"]:
        print("planilha: sem aviso na página inicial (banner_inicio desligado)")
        return
    arq = os.path.join(destino, "index.html")
    s = g.ler(arq)
    s = g.trocar(s, "</head>", FAIXA_ESTILO + FAIXA_CABECA + "</head>", "index.html")
    s = g.trocar(s, '<main id="inicio">', '<main id="inicio">\n' + faixa(c), "index.html")
    g.gravar(arq, s)
    print("planilha: aviso na página inicial do site (some por %d dias para quem fecha)" % c["banner_dias"])


def importar(origem):
    """Converte as imagens da Helena (PNG de 1600 px) para WebP em duas larguras e monta a imagem de compartilhamento."""
    from PIL import Image
    os.makedirs(IMG, exist_ok=True)
    arquivos = sorted(os.listdir(origem))
    for comeco, nome in ORIGEM:
        achados = [a for a in arquivos if a.startswith(comeco) and a.lower().endswith((".png", ".jpg", ".jpeg"))]
        if len(achados) != 1:
            raise SystemExit("planilha: esperava 1 arquivo começando com %s, achei %d" % (comeco, len(achados)))
        im = Image.open(os.path.join(origem, achados[0])).convert("RGB")
        if im.width < LARGURAS[0]:
            raise SystemExit("planilha: %s tem %d px de largura; o mínimo é %d" % (achados[0], im.width, LARGURAS[0]))
        for larg in LARGURAS:
            menor = im if im.width == larg else im.resize((larg, round(im.height * larg / im.width)), Image.LANCZOS)
            saida = os.path.join(IMG, "%s-%d.webp" % (nome, larg))
            menor.save(saida, "WEBP", quality=86, method=6)
            print("  %s  %dx%d  %d KB" % (os.path.basename(saida), menor.width, menor.height, os.path.getsize(saida) // 1024))
        if nome == "abertura":
            og = im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
            if og.size != (1200, 855):
                raise SystemExit("planilha: a imagem de abertura mudou de proporção (og %dx%d); ajuste og:image:height" % og.size)
            og.save(os.path.join(IMG, "og.jpg"), "JPEG", quality=86, optimize=True, progressive=True)
            print("  og.jpg  %dx%d  %d KB" % (og.width, og.height, os.path.getsize(os.path.join(IMG, "og.jpg")) // 1024))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "importar":
        importar(sys.argv[2])
    else:
        sys.exit(__doc__)
