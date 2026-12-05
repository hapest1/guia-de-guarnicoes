# Bizu da Tropa: como publicar

No ar desde 04/12/2026: https://bizudatropa.com (Hostinger). guiadeguarnicoes.com redireciona (301) página por página.

**Atenção:** o conteúdo continua sendo editado na raiz do repositório, mas **não envie a raiz para guiadeguarnicoes.com**:
o `.htaccess` da raiz é o antigo e desligaria o redirecionamento.

## Site
```bash
python bizu/gerar_bizu.py site --descontos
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
`python bizu/gerar_bizu.py app --descontos` e depois o build em `app/` (o Codemagic faz isso a cada envio para a `main`,
só até o TestFlight). Envio à Apple só com aprovação do usuário. Quando a versão 1.1 estiver na loja, apagar
`nota_app` em `gerar_bizu.py` (o aviso ao lado do selo da App Store).

## Descontos
Dados em `bizu/descontos.json`. `publicar: false` esconde (fonte não aberta); `validade` tira o item depois da data;
sem conferência há mais de 90 dias aparece um aviso, e com mais de 180 dias o item sai (na próxima geração).

## Visual (só no site)
`bizu/tema.css` é embutido no fim do `<head>` de cada página por `tema()` em `gerar_bizu.py`, que também junta Comparar,
Planejamento de Rota e Checklist no menu "Ferramentas" e põe ícone e linha de resumo nos três blocos da tela inicial.
Endereços, títulos, textos, AdSense e scripts não mudam. O app do iPhone não usa o tema. Para voltar ao visual
anterior, tirar a chamada `tema(destino)`.

Ícones dos descontos: `bizu/icones/` (origem de cada um em `bizu/icones/ORIGEM.md`).
