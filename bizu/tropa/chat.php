<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Chat da tropa (22/12/2026). Este arquivo só funciona chamado pelo api.php (/tropa/api.php?a=chat_...): sozinho responde 404.
   4 salas: geral, do estado, da cidade e individual (2 jogadores). Só para quem está logado. A sala do estado e a da cidade
   saem sempre do lugar da conta (lugarDe); o que o aparelho manda de estado ou cidade não vale nada.
   Moderação em todas as salas, sem ninguém da equipe olhando na hora: filtro de palavrão e de política, bloqueio de link,
   telefone, e-mail e CPF, 1 mensagem a cada 5 s, 300 caracteres, denúncia (3 escondem a mensagem; na individual, 1) e
   silêncio de 24 h para quem tem 3 mensagens escondidas em 24 h. Ficam só as últimas 200 mensagens de cada sala.
   As denúncias vão também para um arquivo fora do site (tropa-privado/relatorios/chat-denuncias.log), para a equipe olhar:
   cada linha fica no máximo 30 dias, e as de uma conta apagada saem na hora.
   Nada aqui devolve e-mail, código de sessão ou qualquer outro campo da conta: só o id e o nome que os outros veem (chat_nome).
   Nome: '@arroba' só de quem já teve o @ confirmado (conta 'ativa'); quem joga com o apelido aparece com o apelido, sem "@".
   O @ que a pessoa pediu e ainda espera a liberação (dono_arroba) e o código dela (dono_codigo) não entram em nenhuma
   consulta deste arquivo. O nome não fica guardado na mensagem: sai da conta na hora de ler, então quem troca o apelido
   ou tem o @ liberado passa a aparecer com o nome novo também nas mensagens antigas. */

const CHAT_TAM = 300;        // caracteres por mensagem
const CHAT_PAUSA = 5;        // segundos entre duas mensagens da mesma conta (em qualquer sala)
const CHAT_GUARDA = 200;     // mensagens guardadas por sala
const CHAT_DENUNCIAS = 3;    // denúncias de contas diferentes que escondem a mensagem (na individual basta 1)
const CHAT_DE_NOVO = 604800; // 7 dias para pedir de novo uma conversa recusada
const CHAT_DENUNCIA_DIAS = 30; // dias que uma mensagem denunciada fica no arquivo da moderação
const CHAT_NEUTRA = 'Você não pode conversar com este jogador.';
const CHAT_UF = ['AC' => ['Acre', 'do'], 'AL' => ['Alagoas', 'de'], 'AP' => ['Amapá', 'do'], 'AM' => ['Amazonas', 'do'], 'BA' => ['Bahia', 'da'], 'CE' => ['Ceará', 'do'],
    'DF' => ['Distrito Federal', 'do'], 'ES' => ['Espírito Santo', 'do'], 'GO' => ['Goiás', 'de'], 'MA' => ['Maranhão', 'do'], 'MT' => ['Mato Grosso', 'de'],
    'MS' => ['Mato Grosso do Sul', 'de'], 'MG' => ['Minas Gerais', 'de'], 'PA' => ['Pará', 'do'], 'PB' => ['Paraíba', 'da'], 'PR' => ['Paraná', 'do'], 'PE' => ['Pernambuco', 'de'],
    'PI' => ['Piauí', 'do'], 'RJ' => ['Rio de Janeiro', 'do'], 'RN' => ['Rio Grande do Norte', 'do'], 'RS' => ['Rio Grande do Sul', 'do'], 'RO' => ['Rondônia', 'de'],
    'RR' => ['Roraima', 'de'], 'SC' => ['Santa Catarina', 'de'], 'SP' => ['São Paulo', 'de'], 'SE' => ['Sergipe', 'de'], 'TO' => ['Tocantins', 'do']];

/* ---------- banco: tabelas próprias, criadas na primeira vez (marca em meta('chat_v')) ---------- */
function chat_banco(): void
{
    if (meta('chat_v') === '1') {
        return;
    }
    $d = db();
    // oculto: 1 = escondida por denúncia. AUTOINCREMENT: o número de uma mensagem apagada nunca volta a ser usado
    $d->exec('CREATE TABLE IF NOT EXISTS chat_msgs(id INTEGER PRIMARY KEY AUTOINCREMENT, sala TEXT NOT NULL, conta_id INTEGER NOT NULL, txt TEXT NOT NULL, t INTEGER NOT NULL, oculto INTEGER NOT NULL DEFAULT 0)');
    $d->exec('CREATE INDEX IF NOT EXISTS chat_msgs_sala ON chat_msgs(sala, id)');
    $d->exec('CREATE INDEX IF NOT EXISTS chat_msgs_conta ON chat_msgs(conta_id)');
    $d->exec('CREATE TABLE IF NOT EXISTS chat_den(msg_id INTEGER NOT NULL, conta_id INTEGER NOT NULL, PRIMARY KEY(msg_id, conta_id))');
    $d->exec('CREATE INDEX IF NOT EXISTS chat_den_conta ON chat_den(conta_id)');
    $d->exec('CREATE TABLE IF NOT EXISTS chat_bloq(quem INTEGER NOT NULL, alvo INTEGER NOT NULL, t INTEGER NOT NULL, PRIMARY KEY(quem, alvo))');
    $d->exec('CREATE INDEX IF NOT EXISTS chat_bloq_alvo ON chat_bloq(alvo)');
    // conversa individual: a < b; estado 'pedido' | 'aceita' | 'recusada'; de = quem pediu; mudou = última mudança ou mensagem
    $d->exec('CREATE TABLE IF NOT EXISTS chat_conv(a INTEGER NOT NULL, b INTEGER NOT NULL, estado TEXT NOT NULL, de INTEGER NOT NULL, criado INTEGER NOT NULL, mudou INTEGER NOT NULL, PRIMARY KEY(a, b))');
    $d->exec('CREATE INDEX IF NOT EXISTS chat_conv_b ON chat_conv(b)');
    $d->exec('CREATE TABLE IF NOT EXISTS chat_gente(conta_id INTEGER PRIMARY KEY, ult INTEGER NOT NULL DEFAULT 0, silencio INTEGER NOT NULL DEFAULT 0)');
    $d->exec('CREATE TABLE IF NOT EXISTS chat_lido(conta_id INTEGER NOT NULL, sala TEXT NOT NULL, ate INTEGER NOT NULL, PRIMARY KEY(conta_id, sala))');
    $d->exec('CREATE TABLE IF NOT EXISTS chat_sala(sala TEXT PRIMARY KEY, v INTEGER NOT NULL)');
    // cada mensagem escondida por denúncia: de quem era, quando, e quem denunciou (0 nas salas abertas); serve para o silêncio de 24 h
    $d->exec('CREATE TABLE IF NOT EXISTS chat_ocultas(conta_id INTEGER NOT NULL, t INTEGER NOT NULL, por INTEGER NOT NULL DEFAULT 0)');
    $d->exec('CREATE INDEX IF NOT EXISTS chat_ocultas_conta ON chat_ocultas(conta_id, t)');
    meta('chat_v', '1');
}

/* ---------- miúdos ---------- */
function chat_int($x): int
{
    if (is_int($x)) {
        return $x;
    }
    return is_string($x) && preg_match('/^-?\d{1,15}$/', $x) ? (int)$x : 0;
}
// no modo de teste a espera de 5 s fica desligada, a não ser que o pedido traga _limites:1 (a mesma convenção de limite())
function chat_folga(): bool
{
    global $TESTE, $CORPO;
    return $TESTE && empty($CORPO['_limites']);
}
// o que o nome precisa, lido junto com a linha (tabela contas com o nome "c"): estado, @, apelido e o "não mostrar" da lista
const CHAT_NOME = 'c.estado, c.arroba, c.apelido, (SELECT mostrar FROM militares WHERE id=c.militar_id) mostrar';
function chat_conta(int $id): ?array
{
    return $id > 0 ? um('SELECT c.id, ' . CHAT_NOME . " FROM contas c WHERE c.id=? AND c.estado IN ('ativa','dono')", [$id]) : null;
}
// nome que os outros veem: a regra de nomeDe() ('@arroba' só de conta 'ativa'; senão o apelido). Quem está na lista com
// "não mostrar" aparece com o apelido, como no ranking. O apelido vem na mesma consulta: nenhuma leitura a mais por nome
function chat_nome(array $l, string $id = 'conta_id'): string
{
    if (!isset($l['estado'])) {
        return 'Recruta';
    }
    $c = ['id' => (int)$l[$id], 'estado' => (string)$l['estado'], 'arroba' => (string)($l['arroba'] ?? ''), 'apelido' => (string)($l['apelido'] ?? '')];
    return ($l['mostrar'] ?? null) !== null && !(int)$l['mostrar'] ? apelidoDaConta($c) : nomeDe($c);
}
function chat_msg(array $m, int $eu): array
{
    return ['id' => (int)$m['id'], 'de' => (int)$m['conta_id'], 'nome' => chat_nome($m), 'eu' => (int)$m['conta_id'] === $eu, 't' => (int)$m['t'], 'txt' => (string)$m['txt']];
}
function chat_gente(int $id): array
{
    $g = um('SELECT ult, silencio FROM chat_gente WHERE conta_id=?', [$id]);
    return ['ult' => $g ? (int)$g['ult'] : 0, 'silencio' => $g ? (int)$g['silencio'] : 0];
}
function chat_versao(string $k): int
{
    $r = um('SELECT v FROM chat_sala WHERE sala=?', [$k]);
    return $r ? (int)$r['v'] : 0;
}
// a versão da sala sobe quando uma mensagem some: quem está na sala recebe a lista inteira de novo
function chat_sobe(string $k): void
{
    faz('INSERT INTO chat_sala(sala,v) VALUES(?,1) ON CONFLICT(sala) DO UPDATE SET v=v+1', [$k]);
}
function chat_bloqueio(int $eu, int $outro): array
{
    $l = todos('SELECT quem FROM chat_bloq WHERE (quem=:e AND alvo=:o) OR (quem=:o AND alvo=:e)', [':e' => $eu, ':o' => $outro]);
    $meu = false;
    foreach ($l as $x) {
        $meu = $meu || (int)$x['quem'] === $eu;
    }
    return [(bool)$l, $meu];
}

/* ---------- salas: a chave de verdade sai da conta, nunca do que o aparelho manda ---------- */
function chat_onde(array $c, $s): array
{
    $eu = (int)$c['id'];
    if ($s === 'geral') {
        return ['k' => 'g', 'tipo' => 'geral', 'sala' => 'geral', 'titulo' => 'Chat geral'];
    }
    if ($s === 'estado' || $s === 'cidade') {
        [$cid, $uf] = lugarDe($c);
        $e = CHAT_UF[$uf] ?? null;
        if (!$e || ($s === 'cidade' && $cid === '')) {
            return ['k' => '', 'tipo' => $s, 'sala' => $s, 'titulo' => $s === 'estado' ? 'Chat do estado' : 'Chat da cidade', 'sem' => true];
        }
        return $s === 'estado'
            ? ['k' => 'e:' . $uf, 'tipo' => 'estado', 'sala' => 'estado', 'titulo' => 'Chat ' . $e[1] . ' ' . $e[0]]
            : ['k' => 'c:' . $cid . '|' . $uf, 'tipo' => 'cidade', 'sala' => 'cidade', 'titulo' => 'Chat de ' . $cid . ', ' . $uf];
    }
    if (is_string($s) && preg_match('/^p:([1-9]\d{0,14})$/', $s, $m)) {
        $o = (int)$m[1];
        if ($o === $eu) {
            erro('eu', 'Você não pode conversar com você mesmo.');
        }
        $q = chat_conta($o);
        if (!$q) {
            erro('ninguem', 'Jogador não encontrado.');
        }
        $a = min($eu, $o);
        $b = max($eu, $o);
        return ['k' => 'p:' . $a . ':' . $b, 'tipo' => 'individual', 'sala' => 'p:' . $o, 'titulo' => chat_nome($q, 'id'), 'outro' => $o, 'a' => $a, 'b' => $b];
    }
    erro('sala', 'Sala inválida.');
    return [];
}
// a pessoa pode ler a sala desta chave? (para a denúncia)
function chat_minha(array $c, string $k): bool
{
    if ($k === 'g') {
        return true;
    }
    if (preg_match('/^p:(\d+):(\d+)$/', $k, $m)) {
        return (int)$m[1] === (int)$c['id'] || (int)$m[2] === (int)$c['id'];
    }
    foreach (['estado', 'cidade'] as $s) {
        $o = chat_onde($c, $s);
        if (empty($o['sem']) && $o['k'] === $k) {
            return true;
        }
    }
    return false;
}
// estado da conversa individual, como a pessoa vê
function chat_conv(int $eu, int $outro): array
{
    [$bloq, $meu] = chat_bloqueio($eu, $outro);
    if ($bloq) {
        return ['estado' => 'bloqueada', 'pedi' => false, 'bloqueei' => $meu];
    }
    $v = um('SELECT * FROM chat_conv WHERE a=? AND b=?', [min($eu, $outro), max($eu, $outro)]);
    if (!$v) {
        return ['estado' => 'nova', 'pedi' => false];
    }
    $pedi = (int)$v['de'] === $eu;
    if ($v['estado'] === 'recusada' && $pedi) {
        $ate = (int)$v['mudou'] + CHAT_DE_NOVO;
        return $ate > time() ? ['estado' => 'recusada', 'pedi' => true, 'denovo' => $ate] : ['estado' => 'nova', 'pedi' => false];
    }
    return ['estado' => (string)$v['estado'], 'pedi' => $pedi];
}
// pedidos de conversa esperando por mim e mensagens individuais que ainda não li (para a bolinha da aba)
function chat_avisos(int $eu): array
{
    $p = um("SELECT COUNT(*) n FROM chat_conv WHERE estado='pedido' AND de<>:e AND (a=:e OR b=:e) AND de NOT IN (SELECT alvo FROM chat_bloq WHERE quem=:e)", [':e' => $eu]);
    $n = um("SELECT COUNT(*) n FROM (SELECT a, b FROM chat_conv WHERE a=:e AND estado='aceita' UNION ALL SELECT a, b FROM chat_conv WHERE b=:e AND estado='aceita') v
        JOIN chat_msgs m ON m.sala='p:' || v.a || ':' || v.b
        LEFT JOIN chat_lido l ON l.conta_id=:e AND l.sala=m.sala
        WHERE m.conta_id<>:e AND m.oculto=0 AND m.id>COALESCE(l.ate,0)
          AND m.conta_id NOT IN (SELECT alvo FROM chat_bloq WHERE quem=:e)
          AND m.id NOT IN (SELECT msg_id FROM chat_den WHERE conta_id=:e)", [':e' => $eu]);
    return [(int)$p['n'], (int)$n['n']];
}

/* ---------- texto ---------- */
// tira caracteres de controle e invisíveis, junta espaços e quebras de linha num espaço só
function chat_limpa($x): string
{
    if (!is_string($x) || strlen($x) > 6000 || !mb_check_encoding($x, 'UTF-8')) {
        erro('texto', 'Mensagem inválida.');
    }
    $t = preg_replace('/[\s\p{Z}\x{0085}\x{3164}\x{115F}\x{1160}\x{2800}\x{FFA0}]+/u', ' ', $x);
    $t = preg_replace('/[\p{Cc}\p{Cs}\p{Co}]|(?!\x{200D})\p{Cf}/u', '', (string)$t);
    $t = preg_replace('/(\p{M}{3})\p{M}+/u', '$1', (string)$t);
    $t = trim((string)preg_replace('/ {2,}/', ' ', (string)$t));
    // só sinais invisíveis não é mensagem
    return preg_replace('/[\p{Cf}\p{M}\s]+/u', '', $t) === '' ? '' : $t;
}
// lista de palavras -> expressão. Cada letra pode vir repetida ("pooorra"); siglas de até 3 letras valem só exatas.
// modo 0 = em qualquer lugar da palavra; 1 = começo de palavra; 2 = palavra inteira. Item com "+" já vem pronto.
function chat_re(array $l, int $modo): string
{
    $alt = [];
    foreach ($l as $w) {
        if (strpos($w, '+') === false && strlen($w) > 3) {
            $w = preg_replace('/[a-z0-9]/', '$0+', $w);
        }
        $alt[] = $w;
    }
    return '/' . ($modo ? '(?<![a-z0-9])' : '') . '(?:' . implode('|', $alt) . ')' . ($modo === 2 ? '(?![a-z0-9])' : '') . '/';
}
// as formas em que o texto é conferido: como veio, com letras soltas juntadas ("p u t a", "p.u.t.a") e com número no lugar de letra ("p0rr4").
// Devolve [formas sem troca de número, todas as formas]
function chat_formas(string $s): array
{
    $s = trim((string)preg_replace('/[^a-z0-9]+/', ' ', $s));
    $junto = (string)preg_replace_callback('/(?<![a-z0-9])(?:[a-z0-9] ){2,}[a-z0-9](?![a-z0-9])/', function ($m) {
        return str_replace(' ', '', $m[0]);
    }, $s);
    $puras = array_values(array_unique([$s, $junto]));
    $f = [];
    foreach ($puras as $x) {
        $f[] = $x;
        foreach ([['0' => 'o', '1' => 'i', '3' => 'e', '4' => 'a', '5' => 's', '7' => 't'], ['0' => 'o', '1' => 'l', '3' => 'e', '4' => 'a', '5' => 's', '7' => 't']] as $mapa) {
            // só troca número por letra em palavra que mistura os dois: "9500" e "12" ficam como estão
            $f[] = (string)preg_replace_callback('/[a-z0-9]+/', function ($m) use ($mapa) {
                return preg_match('/[a-z]/', $m[0]) && preg_match('/[0-9]/', $m[0]) ? strtr($m[0], $mapa) : $m[0];
            }, $x);
        }
    }
    return [$puras, array_values(array_unique($f))];
}
/* O filtro: devolve null (pode mandar) ou [código, frase]. Confere, nesta ordem: link, e-mail, telefone/CPF, palavrão e política.
   Um @usuario sozinho passa. Palavra curta só vale como palavra inteira ("cu" não barra "curso"; "puta" não barra "computador"). */
function chat_filtro(string $txt): ?array
{
    static $R = null;
    $dados = ['dados', 'Mensagem não enviada: sem links, telefone, e-mail ou CPF.'];
    // cópia para conferir: minúsculas, sem acentos e sem sinais invisíveis
    $b = mb_strtolower($txt, 'UTF-8');
    $b = (string)preg_replace('/[\p{Cf}\p{M}]+/u', '', $b);
    // letras e números de largura cheia ("ｃｏｍ") viram os comuns
    $b = (string)preg_replace_callback('/[\x{FF01}-\x{FF5E}]/u', function ($m) {
        return chr(mb_ord($m[0], 'UTF-8') - 0xFEE0);
    }, $b);
    $b = mb_strtolower($b, 'UTF-8');
    $b = strtr($b, ['á' => 'a', 'à' => 'a', 'â' => 'a', 'ã' => 'a', 'ä' => 'a', 'å' => 'a', 'ª' => 'a', 'ç' => 'c', 'é' => 'e', 'è' => 'e', 'ê' => 'e', 'ë' => 'e',
        'í' => 'i', 'ì' => 'i', 'î' => 'i', 'ï' => 'i', 'ñ' => 'n', 'ó' => 'o', 'ò' => 'o', 'ô' => 'o', 'õ' => 'o', 'ö' => 'o', 'º' => 'o', 'ú' => 'u', 'ù' => 'u', 'û' => 'u', 'ü' => 'u',
        'ý' => 'y', 'ÿ' => 'y', '＠' => '@', '．' => '.', '。' => '.', '·' => '.', '•' => '.', '∙' => '.', '：' => ':', '／' => '/', '⁄' => '/',
        // letras de outros alfabetos com o mesmo desenho das nossas
        'а' => 'a', 'е' => 'e', 'о' => 'o', 'р' => 'p', 'с' => 'c', 'у' => 'y', 'х' => 'x', 'і' => 'i', 'ѕ' => 's', 'ј' => 'j', 'ο' => 'o', 'α' => 'a', 'ε' => 'e']);
    // "[.]", "(.)", "(ponto)" e "[dot]" são um ponto
    $b = (string)preg_replace('/[\[({]\s*(?:\.|dot|ponto)\s*[\])}]/', '.', $b);

    // (a) links
    $finais = 'com|net|org|br|io|me|ly|gg|tv|app|site|online|xyz|info|link|co|shop|store|dev|page|blog|club|live|bet|biz|click|vip|top|cc|tk|gov|edu|tech|art|us|uk|ru|cn|fun|pro|games|win|mobi|wiki|news|chat|world|today|digital|cloud|website|space|lol|icu|cfd|sbs|bio|gle|pw|ws';
    if (preg_match('~h(?:tt|xx)ps?\s*:\s*/|(?<![a-z0-9])www\d{0,2}\s*\.\s*[a-z0-9]|(?<![a-z0-9])[a-z0-9][a-z0-9\-]*(?:\.|\s+\.\s*)(?:' . $finais . ')(?![a-z0-9])'
        . '|(?<![a-z0-9])(?:bit\.ly|tinyurl|goo\.gl|is\.gd|cutt\.ly|linktr\.ee|linktree|encurtador|wa\.me|t\.me|youtu\.be|discord\.gg|chat\.whatsapp|api\.whatsapp)~', $b)) {
        return $dados;
    }
    // "ponto com": "ponto net", "ponto br" e parecidos nunca são conversa comum; "ponto com" só barra no fim da frase ou seguido de
    // "ponto br", "barra"... para "ganhei um ponto com o escudo" passar
    if (preg_match('~(?<![a-z0-9])(?:ponto|dot)\s+(?:(?:net|org|br|io|tv|ly|xyz)(?![a-z0-9])'
        . '|(?:com|me|co|gg|app|site|online|info|link|shop|store)(?:\s*$|\s*[.,;:!?/)\]]|\s+(?:ponto\s+)?br(?![a-z0-9])|\s+barra(?![a-z0-9])|\s+ponto(?![a-z0-9])))~', $b)) {
        return $dados;
    }
    // (b) e-mail: algo@algo.algo (também com espaços em volta do @), provedor conhecido depois do @ e "arroba ... ponto"
    $correios = '(?:gmail|hotmail|outlook|yahoo|icloud|live|bol|uol|proton|protonmail|msn|terra)';
    if (preg_match('~[a-z0-9._%+\-]+@[a-z0-9\-]+(?:\.[a-z0-9\-]+)+|[a-z0-9._%+\-]+\s+@\s+[a-z0-9\-]+\s*\.\s*[a-z]{2,}|[a-z0-9._%+\-]+\s*@\s*' . $correios . '(?![a-z0-9])'
        . '|(?<![a-z0-9])arroba(?![a-z0-9]).{0,40}?(?<![a-z0-9])ponto(?![a-z0-9])|(?<![a-z0-9])(?:arroba|at)\s+' . $correios . '(?![a-z0-9])|[a-z0-9]\s*[(\[{]\s*(?:at|arroba)\s*[)\]}]\s*[a-z0-9]~', $b)) {
        return $dados;
    }
    // (c) telefone e CPF: 8 ou mais algarismos seguidos, sem contar espaço, ponto, traço, barra, parênteses, vírgula, "*" e "_" entre eles.
    // Uma data escrita por inteiro ("15/01/2027") não entra na conta: a tropa fala de data de apresentação o tempo todo
    foreach ([$txt, $b] as $x) {
        $x = (string)preg_replace('~(?<![\d/])(?:0?[1-9]|[12]\d|3[01])/(?:0?[1-9]|1[0-2])/(?:19|20)\d\d(?![\d/])~', ' data ', $x);
        if (preg_match('/(?:\d[\s.\-\/()+*_,]*){8,}/u', $x)) {
            return $dados;
        }
    }

    if ($R === null) {
        $R = [
            // (d) palavrões
            'pal' => [
                chat_re(['caralh', 'karalh', 'bucet', 'buset', 'boceta', 'porra', 'arrombad', 'xoxota', 'xereca', 'xavasca', 'punhet', 'boquet', 'piroc', 'pirok', 'filhodaput', 'filhadaput',
                    'estupr', 'pedofil', 'vagabund', 'fodase', 'sefod', 'sefud', 'sifud', 'nigg', 'negger', 'retardad', 'siriric', 'fuck', 'putaquepariu', 'putaqueopariu'], 0),
                chat_re(['foda', 'fode', 'fodi', 'fodo', 'fude', 'fudi', 'merd', 'mierd', 'idiot', 'imbeci', 'escrot', 'desgracad', 'prostitut', 'porno', 'bitch', 'viadinh', 'viadao', 'viadagem', 'putinh', 'bostinh', 'cuzao', 'cuzona', 'cuzinh'], 1),
                chat_re(['cu+', 'cus+ao+', 'fdp', 'fdps', 'vsf', 'vtnc', 'vtmnc', 'tnc', 'tmnc', 'pnc', 'pqp', 'krl', 'krlh', 'crl', 'crlh', 'sfd', 'bct', 'ppk', 'puta', 'putas', 'puto', 'putos', 'putona', 'putaria', 'puteiro',
                    'bosta', 'bostas', 'bostao', 'cacete', 'cacetes', 'carai', 'karai', 'caraio', 'karaio', 'poha', 'viado', 'viados', 'veado', 'veados', 'bicha', 'bichas', 'bichona', 'boiola', 'baitola', 'traveco',
                    'sapatao', 'sapatona', 'marica', 'maricas', 'maricon', 'otario', 'otaria', 'otarios', 'otarias', 'babaca', 'babacas', 'babaquice', 'corno', 'corna', 'cornos', 'chifrudo', 'vadia', 'vadias', 'quenga',
                    'biscate', 'penis', 'vagina', 'sexo', 'nude', 'nudes', 'transar', 'tesao', 'tesudo', 'tesuda', 'pepeca', 'xota', 'broxa', 'cagar', 'cagou', 'caguei', 'cagada', 'cagao', 'cagando', 'mongoloide',
                    'lazarento', 'lazarenta', 'shit', 'bullshit', 'asshole', 'pussy', 'cunt', 'whore', 'slut', 'faggot', 'dick', 'pendejo', 'cabron'], 2),
            ],
            // (e) política: nomes, partidos e lemas claros. Ficam de fora palavras comuns: presidente, governo, novo, avante, podemos, moro, temer, direita, esquerda...
            'pol' => [
                chat_re(['bolsonar', 'bolsonet', 'bolsonaz', 'bolsomi', 'bozonar', 'bonoro', 'lulis', 'lulad', 'lulalivre', 'foralula', 'lulopet', 'petralha', 'comunis', 'socialis', 'esquerdis', 'esquerdopat', 'esquerdalha',
                    'direitis', 'direitopat', 'fascis', 'golpis', 'impeach', 'impich', 'hitler', 'mussolini', 'fazuel', 'elenao', 'pazuello', 'zambelli'], 0),
                chat_re(['petista', 'eleic', 'eleitor', 'reacionari'], 1),
                chat_re(['lula', 'lulinha', 'dilma', 'haddad', 'boulos', 'janja', 'xandao', 'damares', 'general mourao', 'hamilton mourao', 'carluxo', 'doria', 'aecio', 'collor', 'sarney', 'bozo', 'trump', 'biden', 'putin', 'milei', 'stalin',
                    'psdb', 'psol', 'pmdb', 'pstu', 'prtb', 'pcdob', 'mtst', 'deputado', 'deputada', 'deputados', 'senador', 'senadora', 'senadores', 'vereador', 'vereadora', 'vereadores',
                    'nazi', 'nazis', 'nazista', 'nazistas', 'nazismo', 'neonazi', 'neonazista', 'antifa', 'genocida', 'anistia', 'ditadura', 'politica', 'politicas', 'politico', 'politicos', 'politicagem', 'comicio', 'urnas',
                    'michel temer', 'sergio moro', 'ciro gomes', 'alexandre de moraes', 'gilmar mendes', 'flavio dino', 'pablo marcal', 'nikolas ferreira', 'tarcisio de freitas', 'braga netto', 'general heleno',
                    'nicolas maduro', 'pc do b', 'partido novo', 'partido politico', 'uniao brasil', 'fora (?:temer|moro|moraes|xandao|dino|tarcisio|governo|presidente|ministro)', 'brasil acima de tudo', 'deus acima de todos',
                    'deus patria (?:e )?familia', 'sem anistia', 'intervencao militar', 'intervencao federal', 'golpe militar', 'golpe de estado', 'extrema direita', 'extrema esquerda', 'faz o l', 'urna eletronica',
                    // "votem em Recife" é conversa do jogo (a cidade mais votada); voto em número de urna não é
                    'vot(?:a|e|o|em|ar|ei|ou|amos) (?:(?:em|no|na|nos|nas|pro|pra) )?(?:13|17|22)'], 2),
            ],
            // siglas curtas: só como foram escritas (sem trocar número por letra, para "p1" não virar "pl").
            // "pt" depois de número ("300 pt") é ponto do jogo e "deu pt" é perda total: esses dois passam
            'sig' => chat_re(['(?<![0-9] )(?<!deu )pt+', 'pl', 'mdb', 'pdt', 'psd', 'psb', 'psl', 'pco', 'ptb', 'stf', 'tse', 'mst', 'mbl', 'fhc', 'b17', 'b22', 'l13'], 2),
        ];
    }
    [$puras, $sem] = chat_formas($b);                            // o @ só separa palavras
    $com = chat_formas(strtr($b, ['@' => 'a', '$' => 's']))[1];  // "put@" e "merd@$": só para o palavrão
    foreach (array_unique(array_merge($sem, $com)) as $f) {
        foreach ($R['pal'] as $re) {
            if (preg_match($re, $f)) {
                return ['palavrao', 'Mensagem não enviada: sem palavrões.'];
            }
        }
    }
    $politica = ['politica', 'Mensagem não enviada: sem política.'];
    foreach ($sem as $f) {
        foreach ($R['pol'] as $re) {
            if (preg_match($re, $f)) {
                return $politica;
            }
        }
    }
    foreach ($puras as $f) {
        if (preg_match($R['sig'], $f)) {
            return $politica;
        }
    }
    return null;
}

/* ---------- pedidos ---------- */
function chat_pedido(string $a, array $B): void
{
    $c = ativa();
    chat_banco();
    if (meta('chat:poda') !== hoje()) {
        meta('chat:poda', hoje());
        chat_poda();
    }
    switch ($a) {
        case 'chat_ler':
            chat_ler($c, $B);
        case 'chat_enviar':
            chat_enviar($c, $B);
        case 'chat_denunciar':
            chat_denunciar($c, $B);
        case 'chat_bloquear':
            chat_bloquear($c, $B);
        case 'chat_bloqueados':
            chat_bloqueados($c);
        case 'chat_abrir':
            chat_abrir($c, $B);
        case 'chat_responder':
            chat_responder($c, $B);
        case 'chat_conversas':
            chat_conversas($c);
    }
    erro('pedido', 'Pedido inválido.');
}

function chat_ler(array $c, array $B): void
{
    $eu = (int)$c['id'];
    limite('chatl:c' . $eu, 900, 600);
    $o = chat_onde($c, $B['sala'] ?? null);
    $agora = time();
    $g = chat_gente($eu);
    [$pedidos, $novas] = chat_avisos($eu);
    $r = ['ok' => true, 'sala' => $o['sala'], 'titulo' => $o['titulo']];
    $fim = ['espera' => chat_folga() ? 0 : max(0, CHAT_PAUSA - ($agora - $g['ult'])), 'silencio' => $g['silencio'] > $agora ? $g['silencio'] : 0, 'pedidos' => $pedidos, 'novas' => $novas];
    if (!empty($o['sem'])) {
        sai($r + ['semCidade' => true] + $fim);
    }
    $desde = max(0, chat_int($B['desde'] ?? 0));
    $v = chat_versao($o['k']);
    $tudo = $desde === 0 || !array_key_exists('v', $B) || chat_int($B['v']) !== $v || !is_int($B['v']);
    $l = todos('SELECT m.id, m.conta_id, m.txt, m.t, ' . CHAT_NOME . ' FROM chat_msgs m LEFT JOIN contas c ON c.id=m.conta_id
        WHERE m.sala=:s AND m.id>:d AND m.oculto=0
          AND m.conta_id NOT IN (SELECT alvo FROM chat_bloq WHERE quem=:e)
          AND m.id NOT IN (SELECT msg_id FROM chat_den WHERE conta_id=:e)
        ORDER BY m.id DESC LIMIT ' . CHAT_GUARDA, [':s' => $o['k'], ':d' => $tudo ? 0 : $desde, ':e' => $eu]);
    $msgs = [];
    foreach (array_reverse($l) as $m) {
        $msgs[] = chat_msg($m, $eu);
    }
    $r += ['msgs' => $msgs, 'v' => $v, 'tudo' => $tudo] + $fim;
    if ($o['tipo'] === 'individual') {
        $r['com'] = ['id' => $o['outro'], 'nome' => $o['titulo']];
        $r['conv'] = chat_conv($eu, $o['outro']);
        // até onde eu li: só grava quando chega mensagem nova (uma consulta sem novidade não escreve nada no banco)
        if ($msgs) {
            $ate = $msgs[count($msgs) - 1]['id'];
            faz('INSERT INTO chat_lido(conta_id,sala,ate) VALUES(?,?,?) ON CONFLICT(conta_id,sala) DO UPDATE SET ate=excluded.ate WHERE excluded.ate>chat_lido.ate', [$eu, $o['k'], $ate]);
            [$r['pedidos'], $r['novas']] = chat_avisos($eu);
        }
    }
    sai($r);
}

function chat_enviar(array $c, array $B): void
{
    $eu = (int)$c['id'];
    limite('chate:c' . $eu, 150, 600);
    $o = chat_onde($c, $B['sala'] ?? null);
    if (!empty($o['sem'])) {
        erro('cidade', 'Escolha sua cidade para entrar.');
    }
    $txt = chat_limpa($B['txt'] ?? null);
    $n = mb_strlen($txt, 'UTF-8');
    if ($n < 1) {
        erro('vazio', 'Escreva a mensagem antes de enviar.');
    }
    if ($n > CHAT_TAM) {
        erro('grande', 'A mensagem pode ter até ' . CHAT_TAM . ' caracteres.');
    }
    $agora = time();
    $g = chat_gente($eu);
    if ($g['silencio'] > $agora) {
        erro('silencio', 'Você não pode mandar mensagens até ' . date('d/m', $g['silencio']) . ' às ' . date('H:i', $g['silencio']) . ', por causa de denúncias.', ['silencio' => $g['silencio']]);
    }
    $f = chat_filtro($txt);
    if ($f) {
        erro($f[0], $f[1]);
    }
    tranca();
    $g = chat_gente($eu);
    $falta = CHAT_PAUSA - ($agora - $g['ult']);
    if ($falta > 0 && !chat_folga()) {
        erro('calma', 'Espere ' . $falta . ' s para mandar outra mensagem.', ['espera' => $falta]);
    }
    $ult = um('SELECT txt, t FROM chat_msgs WHERE sala=? AND conta_id=? ORDER BY id DESC LIMIT 1', [$o['k'], $eu]);
    if ($ult && (int)$ult['t'] > $agora - 60 && mb_strtolower((string)$ult['txt'], 'UTF-8') === mb_strtolower($txt, 'UTF-8')) {
        erro('repetida', 'Você já mandou essa mensagem. Escreva outra.');
    }
    if ($o['tipo'] === 'individual') {
        if (chat_bloqueio($eu, $o['outro'])[0]) {
            erro('bloqueado', CHAT_NEUTRA);
        }
        $v = um('SELECT * FROM chat_conv WHERE a=? AND b=?', [$o['a'], $o['b']]);
        $pedi = $v && (int)$v['de'] === $eu;
        if ($v && $v['estado'] === 'pedido') {
            $pedi ? erro('espera', 'Espere a pessoa aceitar a conversa.') : erro('responda', 'Aceite ou recuse a conversa antes de responder.');
        }
        if ($v && $v['estado'] === 'recusada' && $pedi && (int)$v['mudou'] + CHAT_DE_NOVO > $agora) {
            erro('recusada', 'A pessoa recusou a conversa. Você pode pedir de novo depois de 7 dias.');
        }
        if (!$v || $v['estado'] === 'recusada') {
            // a primeira mensagem é o pedido de conversa: fica sozinha na sala até a outra pessoa responder
            limite('chatp:c' . $eu, 10, 86400);
            faz('DELETE FROM chat_den WHERE msg_id IN (SELECT id FROM chat_msgs WHERE sala=?)', [$o['k']]);
            faz('DELETE FROM chat_msgs WHERE sala=?', [$o['k']]);
            faz("INSERT INTO chat_conv(a,b,estado,de,criado,mudou) VALUES(?,?,'pedido',?,?,?) ON CONFLICT(a,b) DO UPDATE SET estado='pedido', de=excluded.de, criado=excluded.criado, mudou=excluded.mudou",
                [$o['a'], $o['b'], $eu, $agora, $agora]);
        } else {
            faz('UPDATE chat_conv SET mudou=? WHERE a=? AND b=?', [$agora, $o['a'], $o['b']]);
        }
    }
    faz('INSERT INTO chat_msgs(sala,conta_id,txt,t) VALUES(?,?,?,?)', [$o['k'], $eu, $txt, $agora]);
    $id = (int)db()->lastInsertId();
    faz('INSERT INTO chat_gente(conta_id,ult) VALUES(?,?) ON CONFLICT(conta_id) DO UPDATE SET ult=excluded.ult', [$eu, $agora]);
    // ficam só as últimas mensagens da sala (e as denúncias delas)
    $corte = um('SELECT id FROM chat_msgs WHERE sala=? ORDER BY id DESC LIMIT 1 OFFSET ' . CHAT_GUARDA, [$o['k']]);
    if ($corte) {
        faz('DELETE FROM chat_den WHERE msg_id IN (SELECT id FROM chat_msgs WHERE sala=? AND id<=?)', [$o['k'], $corte['id']]);
        faz('DELETE FROM chat_msgs WHERE sala=? AND id<=?', [$o['k'], $corte['id']]);
    }
    solta();
    $r = ['ok' => true, 'msg' => ['id' => $id, 'de' => $eu, 'nome' => chat_nome(chat_conta($eu) ?? [], 'id'), 'eu' => true, 't' => $agora, 'txt' => $txt], 'espera' => CHAT_PAUSA];
    if ($o['tipo'] === 'individual') {
        $r['conv'] = chat_conv($eu, $o['outro']);
    }
    sai($r);
}

// o arquivo da moderação não guarda linha com mais de 30 dias: as velhas saem a cada denúncia nova, uma vez por dia
// quando alguém usa o chat e toda vez que a lista da tropa é importada (api.php, 'importar'), mesmo sem denúncia nova
function chat_poda(): void
{
    global $PRIV;
    $arq = $PRIV . '/relatorios/chat-denuncias.log';
    $velho = substr(date('c', time() - CHAT_DENUNCIA_DIAS * 86400), 0, 19);
    $h = @fopen($arq, 'r');
    if (!$h) {
        return;
    }
    $primeira = (string)fgets($h);
    fclose($h);
    // as linhas entram em ordem de data: se a primeira ainda está no prazo, todas estão
    if ($primeira === '' || strcmp(substr($primeira, 0, 19), $velho) >= 0) {
        return;
    }
    $fica = [];
    foreach (explode("\n", (string)@file_get_contents($arq)) as $l) {
        if ($l !== '' && strcmp(substr($l, 0, 19), $velho) >= 0) {
            $fica[] = $l;
        }
    }
    @file_put_contents($arq, $fica ? implode("\n", $fica) . "\n" : '', LOCK_EX);
    clearstatcache(true, $arq);
}

// uma linha por denúncia, para a equipe: data, tipo de sala, id da mensagem, id do autor, id de quem denunciou e o texto
function chat_registra(string $tipo, array $m, int $quem): void
{
    global $PRIV;
    $arq = $PRIV . '/relatorios/chat-denuncias.log';
    if (!is_dir($PRIV . '/relatorios')) {
        @mkdir($PRIV . '/relatorios', 0700, true);
    }
    chat_poda();
    // o arquivo não passa de uns 500 KB: quando passa, a metade mais antiga sai
    if ((int)@filesize($arq) > 500000) {
        $tudo = (string)@file_get_contents($arq);
        $meio = strpos($tudo, "\n", intdiv(strlen($tudo), 2));
        @file_put_contents($arq, $meio === false ? '' : substr($tudo, $meio + 1), LOCK_EX);
        clearstatcache(true, $arq);
    }
    $linha = implode("\t", [date('c'), $tipo, 'msg ' . (int)$m['id'], 'autor ' . (int)$m['conta_id'], 'denunciou ' . $quem, str_replace(["\t", "\r", "\n"], ' ', (string)$m['txt'])]);
    if (@file_put_contents($arq, $linha . "\n", FILE_APPEND | LOCK_EX) === false) {
        anota('chat: a denúncia não foi para o arquivo');
    }
}

function chat_denunciar(array $c, array $B): void
{
    $eu = (int)$c['id'];
    limite('chatd:c' . $eu, 20, 3600);
    $m = um('SELECT * FROM chat_msgs WHERE id=?', [chat_int($B['id'] ?? 0)]);
    if (!$m || !chat_minha($c, (string)$m['sala'])) {
        erro('mensagem', 'Mensagem não encontrada.');
    }
    if ((int)$m['conta_id'] === $eu) {
        erro('propria', 'Você não pode denunciar a sua própria mensagem.');
    }
    $k = (string)$m['sala'];
    $individual = $k[0] === 'p';
    $tipo = $individual ? 'individual' : ($k === 'g' ? 'geral' : ($k[0] === 'e' ? 'estado' : 'cidade'));
    $agora = time();
    tranca();
    // com a porta trancada, lê a mensagem de novo: se duas denúncias chegam juntas, a que entra depois já vê a mensagem
    // escondida e não esconde (nem conta para o silêncio) outra vez
    $m = um('SELECT * FROM chat_msgs WHERE id=?', [$m['id']]);
    if (!$m) {
        erro('mensagem', 'Mensagem não encontrada.');
    }
    // uma denúncia por conta em cada mensagem: a segunda não conta
    if (!faz('INSERT OR IGNORE INTO chat_den(msg_id,conta_id) VALUES(?,?)', [$m['id'], $eu])) {
        solta();
        sai(['ok' => true, 'ja' => true, 'sumiu' => (bool)(int)$m['oculto']]);
    }
    chat_registra($tipo, $m, $eu);
    $sumiu = (bool)(int)$m['oculto'];
    $n = (int)um('SELECT COUNT(*) n FROM chat_den WHERE msg_id=?', [$m['id']])['n'];
    if (!$sumiu && $n >= ($individual ? 1 : CHAT_DENUNCIAS)) {
        $sumiu = true;
        $autor = (int)$m['conta_id'];
        faz('UPDATE chat_msgs SET oculto=1 WHERE id=?', [$m['id']]);
        chat_sobe($k);
        // 3 mensagens escondidas em 24 h: silêncio de 24 h. Na individual, as denúncias de uma mesma pessoa contam como uma só,
        // para ninguém calar outro jogador sozinho
        faz('DELETE FROM chat_ocultas WHERE t<?', [$agora - 86400]);
        faz('INSERT INTO chat_ocultas(conta_id,t,por) VALUES(?,?,?)', [$autor, $agora, $individual ? $eu : 0]);
        $q = um('SELECT (SELECT COUNT(*) FROM chat_ocultas WHERE conta_id=:a AND por=0) + (SELECT COUNT(DISTINCT por) FROM chat_ocultas WHERE conta_id=:a AND por<>0) n', [':a' => $autor]);
        if ((int)$q['n'] >= 3) {
            faz('INSERT INTO chat_gente(conta_id,ult,silencio) VALUES(?,0,?) ON CONFLICT(conta_id) DO UPDATE SET silencio=excluded.silencio', [$autor, $agora + 86400]);
            faz('DELETE FROM chat_ocultas WHERE conta_id=?', [$autor]);
        }
    }
    solta();
    sai(['ok' => true, 'sumiu' => $sumiu]);
}

function chat_bloquear(array $c, array $B): void
{
    $eu = (int)$c['id'];
    limite('chatb:c' . $eu, 60, 3600);
    $alvo = chat_int($B['quem'] ?? 0);
    if ($alvo === $eu) {
        erro('eu', 'Você não pode bloquear você mesmo.');
    }
    if (!empty($B['desfaz'])) {
        faz('DELETE FROM chat_bloq WHERE quem=? AND alvo=?', [$eu, $alvo]);
        sai(['ok' => true, 'bloqueado' => false]);
    }
    if (!chat_conta($alvo)) {
        erro('ninguem', 'Jogador não encontrado.');
    }
    if ((int)um('SELECT COUNT(*) n FROM chat_bloq WHERE quem=?', [$eu])['n'] >= 500) {
        erro('cheio', 'Sua lista de bloqueados está cheia. Desbloqueie alguém antes.');
    }
    faz('INSERT OR IGNORE INTO chat_bloq(quem,alvo,t) VALUES(?,?,?)', [$eu, $alvo, time()]);
    sai(['ok' => true, 'bloqueado' => true]);
}

function chat_bloqueados(array $c): void
{
    $l = [];
    foreach (todos('SELECT b.alvo, ' . CHAT_NOME . ' FROM chat_bloq b JOIN contas c ON c.id=b.alvo WHERE b.quem=? ORDER BY b.t DESC, b.alvo DESC', [$c['id']]) as $x) {
        $l[] = ['id' => (int)$x['alvo'], 'nome' => chat_nome($x, 'alvo')];
    }
    sai(['ok' => true, 'bloqueados' => $l]);
}

function chat_abrir(array $c, array $B): void
{
    $eu = (int)$c['id'];
    limite('chata:c' . $eu, 120, 600);
    if (is_string($B['arroba'] ?? null)) {
        // pelo nome só se acha o @ confirmado (conta 'ativa') e que a lista mostra. Apelido não se procura aqui, e o @ que a
        // pessoa pediu e ainda espera a liberação não é de ninguém: a resposta é a mesma de um @ que não existe
        $a = preg_replace('/^[@\x{FF20}]+/u', '', trim($B['arroba']));
        $q = is_string($a) && preg_match('/^[A-Za-z0-9._]{1,30}$/', $a)
            ? um('SELECT c.id, ' . CHAT_NOME . " FROM contas c WHERE c.chave=? AND c.estado='ativa' AND COALESCE((SELECT mostrar FROM militares WHERE id=c.militar_id),1)<>0", [mb_strtolower($a)]) : null;
    } else {
        $q = chat_conta(chat_int($B['com'] ?? 0));
    }
    if (!$q) {
        erro('ninguem', 'Jogador não encontrado.');
    }
    if ((int)$q['id'] === $eu) {
        erro('eu', 'Você não pode conversar com você mesmo.');
    }
    sai(['ok' => true, 'com' => ['id' => (int)$q['id'], 'nome' => chat_nome($q, 'id')], 'sala' => 'p:' . (int)$q['id']]);
}

function chat_responder(array $c, array $B): void
{
    $eu = (int)$c['id'];
    limite('chatr:c' . $eu, 60, 600);
    $o = chat_onde($c, $B['sala'] ?? null);
    if ($o['tipo'] !== 'individual' || !is_bool($B['aceita'] ?? null)) {
        erro('pedido', 'Pedido inválido.');
    }
    tranca();
    $v = um('SELECT * FROM chat_conv WHERE a=? AND b=?', [$o['a'], $o['b']]);
    if (!$v || $v['estado'] !== 'pedido' || (int)$v['de'] === $eu) {
        erro('sem_pedido', 'Não há pedido de conversa para responder.');
    }
    if ($B['aceita']) {
        if (chat_bloqueio($eu, $o['outro'])[0]) {
            erro('bloqueado', CHAT_NEUTRA);
        }
        faz("UPDATE chat_conv SET estado='aceita', mudou=? WHERE a=? AND b=?", [time(), $o['a'], $o['b']]);
    } else {
        // recusada: a mensagem do pedido é apagada
        faz("UPDATE chat_conv SET estado='recusada', mudou=? WHERE a=? AND b=?", [time(), $o['a'], $o['b']]);
        faz('DELETE FROM chat_den WHERE msg_id IN (SELECT id FROM chat_msgs WHERE sala=?)', [$o['k']]);
        faz('DELETE FROM chat_msgs WHERE sala=?', [$o['k']]);
        chat_sobe($o['k']);
    }
    solta();
    sai(['ok' => true, 'conv' => chat_conv($eu, $o['outro'])]);
}

function chat_conversas(array $c): void
{
    $eu = (int)$c['id'];
    limite('chatc:c' . $eu, 900, 600);
    $bloq = [];
    foreach (todos('SELECT quem, alvo FROM chat_bloq WHERE quem=:e OR alvo=:e', [':e' => $eu]) as $x) {
        $bloq[(int)$x['quem'] === $eu ? (int)$x['alvo'] : (int)$x['quem']][] = (int)$x['quem'] === $eu;
    }
    $l = [];
    $pedidos = 0;
    $total = 0;
    foreach (todos('SELECT * FROM (SELECT * FROM chat_conv WHERE a=:e UNION ALL SELECT * FROM chat_conv WHERE b=:e) ORDER BY mudou DESC LIMIT 100', [':e' => $eu]) as $v) {
        $outro = (int)$v['a'] === $eu ? (int)$v['b'] : (int)$v['a'];
        $pedi = (int)$v['de'] === $eu;
        $q = chat_conta($outro);
        // fora da lista: quem eu bloqueei (está na lista de bloqueados) e a conversa que eu mesmo recusei
        if (!$q || in_array(true, $bloq[$outro] ?? [], true) || ($v['estado'] === 'recusada' && !$pedi)) {
            continue;
        }
        $estado = isset($bloq[$outro]) ? 'bloqueada' : (string)$v['estado'];
        if ($estado === 'recusada' && (int)$v['mudou'] + CHAT_DE_NOVO <= time()) {
            continue;
        }
        $k = 'p:' . $v['a'] . ':' . $v['b'];
        $fora = ' AND oculto=0 AND id NOT IN (SELECT msg_id FROM chat_den WHERE conta_id=:e)';
        $u = um('SELECT txt, t FROM chat_msgs WHERE sala=:s' . $fora . ' ORDER BY id DESC LIMIT 1', [':s' => $k, ':e' => $eu]);
        $novas = 0;
        if ($estado === 'aceita') {
            $novas = (int)um('SELECT COUNT(*) n FROM chat_msgs WHERE sala=:s AND conta_id<>:e AND id>COALESCE((SELECT ate FROM chat_lido WHERE conta_id=:e AND sala=:s),0)' . $fora, [':s' => $k, ':e' => $eu])['n'];
        }
        $para_mim = $estado === 'pedido' && !$pedi;
        $pedidos += $para_mim ? 1 : 0;
        $total += $novas;
        $l[] = ['com' => ['id' => $outro, 'nome' => chat_nome($q, 'id')], 'estado' => $estado, 'pedi' => $pedi && $estado !== 'bloqueada',
            'ultima' => $u ? ['txt' => mb_substr((string)$u['txt'], 0, 60, 'UTF-8'), 't' => (int)$u['t']] : null, 'novas' => $novas, '_p' => $para_mim ? 0 : 1, '_t' => (int)$v['mudou']];
    }
    // pedidos esperando por mim primeiro; depois, a conversa mais recente
    usort($l, function ($x, $y) {
        return [$x['_p'], -$x['_t']] <=> [$y['_p'], -$y['_t']];
    });
    foreach ($l as &$x) {
        unset($x['_p'], $x['_t']);
    }
    unset($x);
    sai(['ok' => true, 'conversas' => $l, 'pedidos' => $pedidos, 'novas' => $total]);
}

/* ---------- conta apagada (chamada por apagaConta, dentro da transação dela): tudo o que é dela no chat vai embora ---------- */
function chat_apaga(int $id): void
{
    if (meta('chat_v') === '') {
        return;
    }
    // as conversas individuais dela somem inteiras, com as mensagens das duas pessoas
    foreach (todos('SELECT a, b FROM chat_conv WHERE a=:i UNION SELECT a, b FROM chat_conv WHERE b=:i', [':i' => $id]) as $v) {
        $k = 'p:' . $v['a'] . ':' . $v['b'];
        faz('DELETE FROM chat_den WHERE msg_id IN (SELECT id FROM chat_msgs WHERE sala=?)', [$k]);
        faz('DELETE FROM chat_msgs WHERE sala=?', [$k]);
        faz('DELETE FROM chat_lido WHERE sala=?', [$k]);
        faz('DELETE FROM chat_sala WHERE sala=?', [$k]);
    }
    $salas = todos('SELECT DISTINCT sala FROM chat_msgs WHERE conta_id=?', [$id]);
    faz('DELETE FROM chat_den WHERE conta_id=? OR msg_id IN (SELECT id FROM chat_msgs WHERE conta_id=?)', [$id, $id]);
    faz('DELETE FROM chat_msgs WHERE conta_id=?', [$id]);
    foreach ($salas as $s) {
        chat_sobe((string)$s['sala']);
    }
    faz('DELETE FROM chat_bloq WHERE quem=? OR alvo=?', [$id, $id]);
    faz('DELETE FROM chat_conv WHERE a=? OR b=?', [$id, $id]);
    faz('DELETE FROM chat_lido WHERE conta_id=?', [$id]);
    faz('DELETE FROM chat_gente WHERE conta_id=?', [$id]);
    faz('DELETE FROM chat_ocultas WHERE conta_id=? OR por=?', [$id, $id]);
    // no arquivo da moderação: as mensagens dela saem; nas denúncias que ela fez fica só "denunciou 0"
    global $PRIV;
    $arq = $PRIV . '/relatorios/chat-denuncias.log';
    if (is_file($arq)) {
        $fica = [];
        foreach (explode("\n", (string)@file_get_contents($arq)) as $l) {
            if ($l === '' || strpos($l, "\tautor " . $id . "\t") !== false) {
                continue;
            }
            $fica[] = str_replace("\tdenunciou " . $id . "\t", "\tdenunciou 0\t", $l);
        }
        @file_put_contents($arq, $fica ? implode("\n", $fica) . "\n" : '', LOCK_EX);
    }
}
