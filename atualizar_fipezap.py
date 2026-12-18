#!/usr/bin/env python3
"""Troca o aluguel do FipeZAP nas fichas, nos dados de origem (dados/) e no Comparar para o informe do mês.

Uso:  python atualizar_fipezap.py [--conferir]     (roda de novo sem mudar nada: pode repetir)
      python atualizar_fipezap.py --no-ar PASTA    (baixa as páginas de bizudatropa.com, guarda em PASTA/antes
                                                    e grava em PASTA/publicar só o que muda; não publica)

Todo mês (e suba VERSAO_BUSCA em bizu/gerar_bizu.py e o ?v= das páginas que usam comparar-dados.js ou busca-guarnicao.js): baixe o informe de locação residencial da Fipe, troque MES, MES_CURTO, PDF, NACIONAL e CIDADES
(preço médio e variação em 12 meses da tabela da página 2) e reveja FRASES e as tabelas de bairros.
A conta de 60 m² é o preço do m² x 60, arredondado para R$ 50. Não publica nada.
"""
import io, json, os, re, sys, urllib.request

RAIZ = os.path.dirname(os.path.abspath(__file__))
CONFERIR = "--conferir" in sys.argv
MES, MES_CURTO = "novembro de 2026", "nov/2026"
PDF = "https://downloads.fipe.org.br/indices/fipezap/fipezap-202611-residencial-locacao.pdf"
NOME = "FipeZAP (informe da Fipe, %s)" % MES_CURTO
NACIONAL = "55,19"  # média das 36 cidades do índice
# ficha: (cidade, R$/m², variação em 12 meses)
CIDADES = {
    "aracaju-se": ("Aracaju", "36,56", "+10,94%"), "barueri-sp": ("Barueri", "72,58", "+2,66%"),
    "belem-pa": ("Belém", "62,19", "+2,14%"), "belo-horizonte-mg": ("Belo Horizonte", "51,43", "+7,45%"),
    "brasilia-df": ("Brasília", "54,24", "+8,19%"), "campinas-sp": ("Campinas", "57,03", "+13,49%"),
    "campo-grande-ms": ("Campo Grande", "31,98", "+8,11%"), "cuiaba-mt": ("Cuiabá", "48,30", "+5,50%"),
    "curitiba-pr": ("Curitiba", "50,44", "+8,44%"), "florianopolis-sc": ("Florianópolis", "62,15", "+3,24%"),
    "fortaleza-ce": ("Fortaleza", "42,68", "+15,17%"), "goiania-go": ("Goiânia", "44,26", "+7,12%"),
    "joao-pessoa-pb": ("João Pessoa", "53,35", "+10,86%"), "joinville-sc": ("Joinville", "38,84", "+3,96%"),
    "maceio-al": ("Maceió", "58,07", "+8,25%"), "manaus-am": ("Manaus", "53,60", "+12,58%"),
    "natal-rn": ("Natal", "45,49", "+16,64%"), "niteroi-rj": ("Niterói", "42,90", "+18,03%"),
    "pelotas-rs": ("Pelotas", "21,32", "−3,38%"), "porto-alegre-rs": ("Porto Alegre", "47,41", "+8,94%"),
    "praia-grande-sp": ("Praia Grande", "47,91", "+11,47%"), "recife-pe": ("Recife", "65,62", "+8,06%"),
    "ribeirao-preto-sp": ("Ribeirão Preto", "35,66", "+12,67%"), "rio-de-janeiro-rj": ("Rio de Janeiro", "61,82", "+12,93%"),
    "salvador-ba": ("Salvador", "55,05", "+6,45%"), "sao-luis-ma": ("São Luís", "59,39", "+5,60%"),
    "sao-paulo-sp": ("São Paulo", "66,54", "+6,66%"), "teresina-pi": ("Teresina", "32,42", "+11,26%"),
}
# Frases que dependem do mês (antes, depois), aplicadas em dados/ e na ficha. Conferidas uma a uma no informe.
FRASES = {
    "brasilia-df": [
        ("No Sudoeste, no Lago Sul e nas Asas o valor costuma ficar acima disso; Guará e Águas Claras costumam ter mais oferta por preço menor.",
         "Muda muito de um lugar para outro: no mesmo informe, o Sudoeste pede R$ 91,50 por m², a Asa Norte R$ 66,80, Águas Claras R$ 52,90, a Asa Sul R$ 43,50 e Taguatinga Norte R$ 30,80. São médias de anúncios; Guará e Cruzeiro não aparecem no informe."),
        ("melhor custo-benefício, com metrô (Águas Claras) e acesso ao Plano",
         "metrô (Águas Claras) e acesso ao Plano; em Águas Claras, o aluguel fica perto da média da cidade"),
    ],
    "belo-horizonte-mg": [
        ("Na Centro-Sul o valor fica acima disso, e muita gente busca preço menor",
         "Em Santo Agostinho, Savassi, Lourdes, Belvedere e Funcionários o valor passa de R$ 64 por m², e muita gente busca preço menor"),
    ],
    "salvador-ba": [
        ("Na orla e em bairros como Graça e Caminho das Árvores o valor costuma ficar acima da média, e o condomínio",
         "Na Barra (R$ 69,60 por m²) e no Caminho das Árvores (R$ 57,10) o valor fica acima da média; na Graça (R$ 50,10) e na Pituba (R$ 47,80), abaixo. O condomínio"),
    ],
    "recife-pe": [
        ("em junho de 2026, o Recife teve o segundo maior preço médio de aluguel residencial entre as capitais, R$ 64,06 por m² pelo índice FipeZAP, com alta de 9,40% em 12 meses.",
         "em novembro de 2026, o Recife teve o segundo maior preço médio de aluguel residencial entre as capitais, R$ 65,62 por m² pelo índice FipeZAP, com alta de 8,06% em 12 meses."),
        ("Folha de Pernambuco, aluguel FipeZAP jun/2026", "Fipe, aluguel FipeZAP nov/2026"),
        ("https://www.folhape.com.br/economia/recife-segundo-aluguel-mais-caro-brasil/500781/", PDF),
        ("subiu mais de 9% em 12 meses", "subiu mais de 8% em 12 meses"),
    ],
    "cuiaba-mt": [('+" A alta foi uma das maiores entre as capitais."', ""), (" A alta foi uma das maiores entre as capitais.", "")],
    "campo-grande-ms": [(" É um dos aluguéis mais baixos entre as capitais do índice.", " É o aluguel mais baixo entre as capitais do índice.")],
    "sao-paulo-sp": [("mas também com o aluguel e a cesta básica mais caros do país e trânsito pesado", "mas também com o aluguel e a cesta básica mais caros entre as capitais e trânsito pesado")],
    "vila-velha-es": [("o aluguel médio era de R$ 54,16 por m² em fevereiro de 2026 pelo FipeZAP, com alta de quase 19% em 12 meses.",
                       "o aluguel médio era de R$ 55,39 por m² em novembro de 2026 pelo FipeZAP, com alta de 8,78% em 12 meses.")],
    "manaus-am": [
        ("praticamente igual à média nacional. Um apartamento", "um pouco abaixo da média nacional, de R$ 55,19 por m². Um apartamento"),
        ("A alta foi forte em 2026: mais de 10% só no primeiro trimestre.", "A alta foi forte: +12,58% em 12 meses."),
        ('<tr><td class="k">Adrianópolis</td><td class="num">66,90</td><td>Mais caro da cidade</td></tr>',
         '<tr><td class="k">N. Sra. das Graças</td><td class="num">66,80</td><td>Mais caro; +23,3% em 1 ano</td></tr>@NL@<tr><td class="k">Adrianópolis</td><td class="num">66,60</td><td>Entre os mais caros</td></tr>'),
        ('<td class="num">63,60</td><td>Alta de quase 20% em 12 meses</td>', '<td class="num">56,70</td><td>+12,7% em 1 ano</td>'),
        ('<td class="k">Ponta Negra</td><td class="num">55,90</td>', '<td class="k">Ponta Negra</td><td class="num">54,40</td>'),
        ('<td class="k">Centro</td><td class="num">41,30</td>', '<td class="k">Centro</td><td class="num">42,10</td>'),
        ('<td class="k">Flores</td><td class="num">40,30</td>', '<td class="k">Flores</td><td class="num">42,10</td>'),
        ('<a href="https://portas.com.br/dados-inteligencia/por-que-manaus-lidera-a-alta-do-aluguel-no-brasil-em-2026/">Portas / FipeZAP</a>',
         '<a href="%s">%s</a> · <a href="https://portas.com.br/dados-inteligencia/por-que-manaus-lidera-a-alta-do-aluguel-no-brasil-em-2026/">Portas (motivos da alta)</a>' % (PDF, NOME)),
        ('Portas (motivos da alta)</a> · <a href="https://www.dieese.org.br/analisecestabasica/2026/202611cestabasica.pdf">DIEESE</a> · conferido em out/2026; cesta, em dez/2026',
         'Portas (motivos da alta)</a> · <a href="https://www.dieese.org.br/analisecestabasica/2026/202611cestabasica.pdf">DIEESE</a> · conferido em dez/2026'),
    ],
}
MESES = r"(?:janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro) de 20\d\d"
CURTO = r"FipeZAP, [a-z]{3}/20\d\d"
mudou = {}


def ler(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


def gravar(rel, novo, antigo):
    if novo == antigo:
        return
    mudou[rel] = 1
    if not CONFERIR:
        io.open(os.path.join(RAIZ, rel), "w", encoding="utf-8", newline="").write(novo)


def mes60(m2):
    v = int(round(float(m2.replace(",", ".")) * 60 / 50.0)) * 50
    return "R$ " + "{:,}".format(v).replace(",", ".")


def frases(s, slug):
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in FRASES.get(slug, []):
        s = s.replace(a, b.replace("@NL@", nl))
    return s


def texto_comum(s, m2, var):
    """Trechos iguais na ficha e em dados/: cartão, conta de 60 m² e frase da média."""
    s = re.sub(r"R\$ [\d,]+/m² · " + CURTO, lambda m: "R$ %s/m² · FipeZAP, %s" % (m2, MES_CURTO), s)
    s = re.sub(r"(FipeZAP de )" + MESES + r"((?: citado nesta ficha)? \(R\$ )[\d,]+( por m²\), um apartamento de 60 m² sairia por cerca de )R\$ \d{1,3}(?:\.\d{3})?",
               lambda m: m.group(1) + MES + m.group(2) + m2 + m.group(3) + mes60(m2), s)
    s = re.sub(r"(custava em média <b class=\"num\">R\$ )[\d,]+( por m²</b> em )" + MESES + r"(, pelo índice FipeZAP, com variação de )[+−-][\d,]+% (?:em 12 meses|de janeiro a setembro de 2026)\. (?:Na mesma data|Em março), a média nacional era de R\$ [\d,]+ por m²\.",
               lambda m: m.group(1) + m2 + m.group(2) + MES + m.group(3) + var + " em 12 meses. Na mesma data, a média nacional era de R$ " + NACIONAL + " por m².", s)
    return s


def ficha(slug, m2, var):
    rel = slug + ".html"
    h = antigo = ler(rel)
    h = texto_comum(h, m2, var)
    r = mes60(m2)
    h = re.sub(r'(Aluguel 60 m², por mês</span><span class="rv num">)~R\$ \d{1,3}(?:\.\d{3})?', lambda m: m.group(1) + "~" + r, h)
    h = re.sub(r"(Na conta do m², um apartamento de 60 m² sairia por cerca de )R\$ \d{1,3}(?:\.\d{3})?", lambda m: m.group(1) + r, h)
    if slug == "manaus-am":
        h = re.sub(r'(Manaus custava em média <b class="num">R\$ )[\d,]+( por m²</b> em )' + MESES, lambda m: m.group(1) + m2 + m.group(2) + MES, h)
        h = re.sub(r"(Um apartamento de 60 m² sai por volta de )R\$ \d{1,3}(?:\.\d{3})?", lambda m: m.group(1) + r, h)
    h = frases(fontes(h), slug)
    gravar(rel, h, antigo)


def fontes(h):
    """Fonte do aluguel: link e nome do informe; onde só há FipeZAP, a conferência passa a ser a deste mês."""
    h = re.sub(r'<a href="https://downloads\.fipe\.org\.br/indices/fipezap/[^"]+"([^>]*)>FipeZAP[^<]*</a>(?: · <a [^>]*>Portas \(alta de janeiro a setembro\)</a>)?( · conferido em out/2026(?=</div>))?',
               lambda m: '<a href="%s"%s>%s</a>%s' % (PDF, m.group(1), NOME, " · conferido em dez/2026" if m.group(2) else ""), h)
    return h


def origem():
    for js in sorted(f for f in os.listdir(os.path.join(RAIZ, "dados")) if re.match(r"(base|bairros|cm[a-z]*)\.js$", f)):
        s = antigo = ler("dados/" + js)
        for slug, (cid, m2, var) in CIDADES.items():
            s = re.sub(r'TXT\.fipe\("%s","[\d,]+","[^"]+"\)' % re.escape(cid), 'TXT.fipe("%s","%s","%s")' % (cid, m2, var), s)
            s = re.sub(r'(CAP\("%s","[A-Z]{2}",")[\d,]+(",")[^"]+(")' % re.escape(cid), lambda m: m.group(1) + m2 + m.group(2) + var + m.group(3), s)
            s = re.sub(r'(cidade:"%s"(?:(?!\nS\(|\naddG\()[\s\S])*?\["Aluguel","~)R\$ \d{1,3}(?:\.\d{3})?(","60 m² · R\$ )[\d,]+/m² · %s' % (re.escape(cid), CURTO),
                       lambda m: m.group(1) + mes60(m2) + m.group(2) + m2 + "/m² · FipeZAP, " + MES_CURTO, s)
        if js == "base.js":
            s = re.sub(r'fipe:\["[^"]+","[^"]+"\]', 'fipe:["%s","%s"]' % (NOME, PDF), s)
            s = re.sub(r"(por m²</b> em )" + MESES + r"(, pelo índice FipeZAP.*?média nacional era de R\$ )[\d,]+", lambda m: m.group(1) + MES + m.group(2) + NACIONAL, s)
        if js == "cmo.js":   # Campo Grande passa a usar a mesma frase das outras capitais
            s = re.sub(r'`O aluguel residencial em Campo Grande[^`]*`', 'TXT.fipe("Campo Grande","%s","%s")' % CIDADES["campo-grande-ms"][1:], s)
            s = re.sub(r'\["FipeZAP","https://downloads[^"]+"\],\["Portas \(alta de janeiro a setembro\)","[^"]+"\]', "SRC.fipe", s)
        if js == "cma.js":
            m2 = CIDADES["manaus-am"][1]
            s = re.sub(r'r:"Aluguel", v:"R\$ [\d,]+/m²", s:"' + CURTO, 'r:"Aluguel", v:"R$ %s/m²", s:"FipeZAP, %s' % (m2, MES_CURTO), s)
            s = re.sub(r'(Manaus custava em média <b class="num">R\$ )[\d,]+( por m²</b> em )' + MESES, lambda m: m.group(1) + m2 + m.group(2) + MES, s)
            s = re.sub(r"(Um apartamento de 60 m² sai por volta de )R\$ \d{1,3}(?:\.\d{3})?", lambda m: m.group(1) + mes60(m2), s)
        for slug in FRASES:
            s = frases(s, slug)
        gravar("dados/" + js, s, antigo)
    for slug, (cid, m2, var) in CIDADES.items():
        rel = "dados/aprofundamento/%s.json" % slug
        if os.path.exists(os.path.join(RAIZ, rel)):
            s = ler(rel)
            n = frases(texto_comum(s, m2, var), slug)
            json.loads(n)
            gravar(rel, n, s)


def comparar():
    s = ler("comparar-dados.js")
    n = s
    for slug, (cid, m2, var) in CIDADES.items():
        n, q = re.subn(r'("s":"%s"(?:(?!"s":"[a-z-]+-[a-z]{2}")[\s\S])*?"alu":\{"v":"~)R\$ \d{1,3}(?:\.\d{3})?(","s":"60 m² · R\$ )[\d,]+/m² · %s' % (slug, CURTO),
                       lambda m: m.group(1) + mes60(m2) + m.group(2) + m2 + "/m² · FipeZAP, " + MES_CURTO, n)
        if q != 1:
            raise SystemExit("Comparar: %s trocado %d vez(es)" % (slug, q))
    gravar("comparar-dados.js", n, s)


def no_ar(pasta):
    """Parte das páginas publicadas: a troca entra só onde muda, sem mexer no resto do que está no site."""
    global RAIZ
    nomes = [c + ".html" for c in CIDADES] + ["vila-velha-es.html", "comparar-dados.js", "comparar.html", "anuncie.html", "calculadora-de-transferencia.html", "contribuir.html"]
    for n in nomes:
        url = "https://bizudatropa.com/" + (n + "?t=%d" % os.getpid() if n.endswith(".js") else n[:-5] + "/")
        for vez in range(5):   # a conexão às vezes para no meio: tenta de novo
            try:
                b = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15).read()
                break
            except OSError:
                if vez == 4:
                    raise
        for d in ("antes", "publicar"):
            os.makedirs(os.path.join(pasta, d), exist_ok=True)
            io.open(os.path.join(pasta, d, n), "wb").write(b)
    RAIZ = os.path.join(pasta, "publicar")
    for n in nomes:
        if n.endswith(".html"):   # o navegador guarda o .js por 7 dias: versão nova no endereço
            a = ler(n)
            gravar(n, re.sub(r"((?:comparar-dados|busca-guarnicao)\.js\?v=)(\d+)", lambda m: m.group(1) + str(int(m.group(2)) + 1), a), a)


if __name__ == "__main__":
    if "--no-ar" in sys.argv:
        no_ar(os.path.abspath(sys.argv[sys.argv.index("--no-ar") + 1]))
    for slug, (cid, m2, var) in CIDADES.items():
        ficha(slug, m2, var)
    h = ler("vila-velha-es.html")
    gravar("vila-velha-es.html", frases(fontes(h), "vila-velha-es"), h)
    if "--no-ar" not in sys.argv:
        origem()
    comparar()
    print("%s: %d arquivos: %s" % ("a mudar" if CONFERIR else "gravados", len(mudou), ", ".join(sorted(mudou)) or "nada"))
    sys.exit(1 if CONFERIR and mudou else 0)
