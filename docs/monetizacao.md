# Monetização: afiliados e Kit da Movimentação

Ramo `monetizacao-afiliados-kit` (nov/2026). **Nada aqui foi publicado.** Enquanto houver `PLACEHOLDER`, não faça merge na `main`: cada merge publica o site e dispara uma build do iOS no Codemagic.

## O que existe

| Peça | Arquivo | O que faz |
|---|---|---|
| Dados dos parceiros | `dados/afiliados.json` | Links (com `PLACEHOLDER`), textos, UTM e liga/desliga cada parceiro |
| Afiliados | `afiliados.py` | Bloco "Hospedagem e carro em {cidade}" nas 171 fichas; bloco "Sem vaga nas datas?" em `/hoteis-de-transito` (abaixo da lista da DAP); link do QuintoAndar (Indica Aí) no guia da movimentação; parágrafos em `/sobre#publicidade` e `/privacidade#afiliados` |
| Kit | `kit.py` | Páginas `/kit-da-movimentacao` e `/termos-do-kit` (reembolso de 7 dias), chamada curta no Checklist e no guia da movimentação, parágrafos em `/sobre` e `/privacidade#kit`, sitemap |
| Conferência | `verificar_monetizacao.py` | Confere selo "Publicidade", `rel="sponsored noopener"`, UTM, Kit só dentro de marcadores, sitemap. `--merge` falha enquanto houver `PLACEHOLDER` |
| App | `app/scripts/build-www.mjs` | Tira do app tudo entre `<!--afil-->…<!--/afil-->` e `<!--kit-->…<!--/kit-->`, exclui as páginas do Kit e **falha o build** se sobrar afiliado, Kit, Kiwify ou `PLACEHOLDER` |
| CSS | `style.css` (+ `otimizar.py`) | Estilos `.afil-*` e `.cta-prod`, embutidos em todas as páginas |

Todos os scripts são idempotentes. Ordem para refazer tudo: `python3 afiliados.py`, `python3 kit.py`, `python3 otimizar.py` (só se mexer no `style.css`), `python3 verificar_monetizacao.py`.

## Regras que o código cumpre

- Todo link de afiliado fica sob o selo **Publicidade**, com `rel="sponsored noopener"`, `target="_blank"` e UTM (`utm_source=guiadeguarnicoes&utm_medium=afiliado&utm_campaign=…&utm_content=<ficha>`).
- A lista oficial de hotéis de trânsito (DAP) vem primeiro e não se mistura com publicidade.
- **Apple 3.1.1:** o Kit é produto digital. Nada dele pode estar no app (link, botão, preço, texto). O build do app remove os trechos marcados e quebra se sobrar algum.
- Sem AdSense nas páginas do Kit. GA4 registra `afiliado_clique` e `kit_clique`.
- Sem promessa de valor de indenização e sem símbolo do Exército.

## Como testar

```bash
python3 verificar_monetizacao.py                     # estrutura (deve passar)
python3 -m http.server 8791                          # abrir http://127.0.0.1:8791/kit-da-movimentacao.html
cd app && node scripts/build-www.mjs                 # deve terminar com "0 vazamentos de afiliado/Kit"
grep -ril -e kiwify -e data-afil -e kit-da-movimentacao app/www   # deve vir vazio
```

## O que falta do usuário antes de publicar

1. **IDs reais:** Booking (via CJ ou Travelpayouts), DiscoverCars e QuintoAndar Indica Aí. Conferir o formato de cada link no painel do programa e trocar os `PLACEHOLDER` em `dados/afiliados.json`.
2. **Kiwify:** criar a conta e o produto, passar o link de checkout (`KIWIFY` em `kit.py`) e confirmar o preço (R$ 29 é provisório).
3. **Vendedor:** nome ou razão social, CPF/CNPJ, endereço e e-mail em `VENDEDOR` (`kit.py`). A lei exige a identificação clara de quem vende.
4. **Textos jurídicos:** validar `/termos-do-kit`, `/privacidade` e o reembolso de 7 dias com um advogado.
5. Aprovar o momento de publicar (AdSense está em reavaliação; ver `estimativa-tecnica.md`).

## Como desfazer

`python3 afiliados.py --remover` apaga os blocos de afiliado; para o Kit, apague `kit-da-movimentacao.html`, `termos-do-kit.html`, os trechos `<!--kit-->…<!--/kit-->` e as duas linhas do `sitemap.xml`.
