<?php
/* Conta do jogo "Avante, Tropa!" (PLANO-GERAL, etapa B, 21/12/2026). Um arquivo só: /tropa/api.php?a=<ação>.
   Pedido: POST com JSON no corpo (Content-Type text/plain, para não haver pré-consulta no app). Resposta: JSON, sempre 200;
   erro de uso vem como {ok:false, erro, msg}. A sessão é um código guardado no aparelho e mandado no corpo (tok), sem cookie.
   Dados: SQLite numa pasta FORA do site (../../tropa-privado), criada aqui. Não há chave nem senha neste arquivo: o segredo
   do servidor nasce de random_bytes e fica só no banco. Senha das contas: password_hash. Cobrança: não existe aqui.
   Cada militar (do Instagram ou do jogo) tem um lugar de chegada (seq). O número de alistamento e a patente vêm da fila das
   patentes (alist): só quem se alistou comentando a cidade. Quem só segue o perfil, quem comentou sem a cidade e quem criou
   conta sem estar na lista é soldado, sem número; a cidade a pessoa escolhe ao criar a conta do jogo.
   A cada mudança o servidor regrava /tropa/dados.json. */
declare(strict_types=1);
error_reporting(0);
ini_set('display_errors', '0');
ini_set('serialize_precision', '-1');
date_default_timezone_set('America/Sao_Paulo');

// modo de teste: só no servidor embutido do PHP, na máquina de quem testa, e só com a variável ligada
$TESTE = PHP_SAPI === 'cli-server' && getenv('TROPA_TESTE') === '1';
$PRIV = $TESTE ? (string)getenv('TROPA_PRIVADO') : dirname(__DIR__, 2) . '/tropa-privado';
$CORPO = [];
const DE_QUEM = 'conta@bizudatropa.com';
const PAT = ['Coronel', 'Tenente-coronel', 'Major', 'Capitão', '1º tenente', '2º tenente', 'Subtenente', '1º sargento', '2º sargento', '3º sargento', 'Cabo'];
const VANT = [[20, 60, 12, 40], [18, 50, 11, 35], [16, 42, 10, 30], [14, 35, 10, 25], [12, 28, 9, 20], [11, 22, 9, 17], [9, 16, 8, 14], [8, 12, 8, 11], [7, 9, 7, 8], [6, 7, 7, 6], [5, 5, 7, 3]];
const BOAS = [100, 80, 60, 50, 40, 35, 30, 25, 20, 15, 10];   // estrelas de boas-vindas, pela patente; soldado: 5
const MIS = ['chamada' => [10, 'apresentou'], 'reconhecimento' => [5, 'batedor'], 'bizu' => [5, 'leitor'], 'reforco' => [10, 'recrutador']];
const MEDALHAS = ['apresentou', 'boina', 'semana', 'moldura', 'batedor', 'leitor', 'recrutador', 'defensor', 'frente', 'cerco'];
const VALEM = 3;
const NIVEL_MAX = 30;
// tarefa do episódio: tipos aceitos e a meta de cada um [mínimo, máximo]; pontos de quem cumpre (uma missão do dia em dobro)
const EP_TIPOS = ['presente' => [1, 1], 'partida' => [1, 6], 'pontos' => [100, 20000], 'zumbis' => [1, 1500], 'frente' => [1, 10], 'senha' => [1, 1]];
const EP_PTS = 20;
// até quantas tarefas (uma por episódio) cabem no tarefa.json: a de hoje e as marcadas para os próximos dias
const EP_FILA = 8;
// transferência: 1 grátis a cada TRANSF_DIAS dias; antes disso custa TRANSF_PRECO estrelas. Depois de se transferir, a pessoa
// espera TRANSF_ESPERA segundos para se transferir de novo e fica TRANSF_CMD dias sem poder comandar o pelotão
const TRANSF_DIAS = 30;
const TRANSF_PRECO = 50;
const TRANSF_CMD = 14;
const TRANSF_ESPERA = 86400;

function sai(array $r): void
{
    http_response_code(200);
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    header('X-Robots-Tag: noindex');
    echo json_encode($r, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}
function erro(string $c, string $msg, array $mais = []): void
{
    if (!empty($GLOBALS['TRANCADO'])) {
        $GLOBALS['TRANCADO'] = false;
        try {
            $GLOBALS['BANCO']->exec('ROLLBACK');
        } catch (Throwable $e) {
        }
    }
    sai(['ok' => false, 'erro' => $c, 'msg' => $msg] + $mais);
}
function anota(string $t): void
{
    global $PRIV;
    @file_put_contents($PRIV . '/erros.log', date('c') . ' ' . $t . "\n", FILE_APPEND | LOCK_EX);
}
set_exception_handler(function (Throwable $e) {
    anota(get_class($e) . ': ' . $e->getMessage() . ' @' . basename($e->getFile()) . ':' . $e->getLine());
    erro('servidor', 'Algo deu errado do nosso lado. Tente de novo em instantes.');
});

/* ---------- origem do pedido ---------- */
$orig = $_SERVER['HTTP_ORIGIN'] ?? '';
if ($orig !== '' && (in_array($orig, ['https://bizudatropa.com', 'https://www.bizudatropa.com', 'capacitor://localhost', 'ionic://localhost'], true)
    || ($TESTE && preg_match('#^https?://(localhost|127\.0\.0\.1)(:\d+)?$#', $orig)))) {
    header('Access-Control-Allow-Origin: ' . $orig);
    header('Vary: Origin');
    header('Access-Control-Allow-Methods: POST, GET, OPTIONS');
    header('Access-Control-Allow-Headers: Content-Type');
    header('Access-Control-Max-Age: 86400');
}
if (($_SERVER['REQUEST_METHOD'] ?? '') === 'OPTIONS') {
    http_response_code(204);
    exit;
}

/* ---------- banco ---------- */
function db(): PDO
{
    global $PRIV, $BANCO;
    if ($BANCO instanceof PDO) {
        return $BANCO;
    }
    if ($PRIV === '') {
        throw new RuntimeException('sem pasta privada');
    }
    foreach ([$PRIV, $PRIV . '/entrada', $PRIV . '/relatorios'] as $p) {
        if (!is_dir($p)) {
            mkdir($p, 0700, true);
        }
    }
    if (!is_file($PRIV . '/.htaccess')) {
        file_put_contents($PRIV . '/.htaccess', "Require all denied\n");
    }
    $d = new PDO('sqlite:' . $PRIV . '/tropa.sqlite');
    $d->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $d->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);
    $d->exec('PRAGMA busy_timeout=5000');
    $d->exec('PRAGMA journal_mode=WAL');
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 1) {
        $d->exec('BEGIN IMMEDIATE');
        $d->exec("CREATE TABLE IF NOT EXISTS militares(id INTEGER PRIMARY KEY, arroba TEXT NOT NULL, chave TEXT NOT NULL UNIQUE, origem TEXT NOT NULL,
            cidade TEXT NOT NULL DEFAULT '', uf TEXT NOT NULL DEFAULT '', lat REAL, lon REAL, seq INTEGER NOT NULL UNIQUE, mostrar INTEGER NOT NULL DEFAULT 1, criado INTEGER NOT NULL)");
        $d->exec("CREATE TABLE IF NOT EXISTS contas(id INTEGER PRIMARY KEY, militar_id INTEGER, arroba TEXT, chave TEXT UNIQUE, email TEXT NOT NULL, email_chave TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL, estado TEXT NOT NULL, cod_hash TEXT, cod_exp INTEGER NOT NULL DEFAULT 0, cod_tent INTEGER NOT NULL DEFAULT 0, cod_tipo TEXT NOT NULL DEFAULT '',
            cod_envio INTEGER NOT NULL DEFAULT 0, dono_arroba TEXT, dono_codigo TEXT, cidade TEXT NOT NULL, uf TEXT NOT NULL, lat REAL, lon REAL, prog TEXT NOT NULL DEFAULT '{}',
            estrelas INTEGER NOT NULL DEFAULT 0, de TEXT NOT NULL DEFAULT '', criado INTEGER NOT NULL, visto INTEGER NOT NULL DEFAULT 0)");
        $d->exec('CREATE INDEX IF NOT EXISTS contas_militar ON contas(militar_id)');
        $d->exec('CREATE TABLE IF NOT EXISTS sessoes(tok TEXT PRIMARY KEY, conta_id INTEGER NOT NULL, criado INTEGER NOT NULL, visto INTEGER NOT NULL)');
        $d->exec('CREATE INDEX IF NOT EXISTS sessoes_conta ON sessoes(conta_id)');
        $d->exec("CREATE TABLE IF NOT EXISTS partidas(id INTEGER PRIMARY KEY, conta_id INTEGER NOT NULL, bilhete TEXT NOT NULL UNIQUE, inicio INTEGER NOT NULL, fim INTEGER NOT NULL DEFAULT 0,
            dia TEXT NOT NULL DEFAULT '', teto INTEGER NOT NULL DEFAULT 0, pontos INTEGER NOT NULL DEFAULT 0, venceu INTEGER NOT NULL DEFAULT 0, valeu INTEGER NOT NULL DEFAULT 0, uf TEXT NOT NULL DEFAULT '')");
        $d->exec('CREATE INDEX IF NOT EXISTS partidas_conta ON partidas(conta_id, dia)');
        $d->exec('CREATE TABLE IF NOT EXISTS limites(chave TEXT PRIMARY KEY, n INTEGER NOT NULL, ate INTEGER NOT NULL)');
        $d->exec('CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL)');
        $d->exec('PRAGMA user_version=1');
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 2) {
        // fonte: de onde veio o @ do Instagram ('comentario' ou 'seguidor'). Seguidor entra na lista sem cidade, como soldado.
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 2) {
            $d->exec("ALTER TABLE militares ADD COLUMN fonte TEXT NOT NULL DEFAULT ''");
            $d->exec('PRAGMA user_version=2');
        }
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 3) {
        // alist: lugar na fila das patentes (0 = fora dela). Só entra quem se alistou pelo comentário e tem cidade; ver fila().
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 3) {
            $d->exec('ALTER TABLE militares ADD COLUMN alist INTEGER NOT NULL DEFAULT 0');
            $d->exec('PRAGMA user_version=3');
        }
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 4) {
        // jogo: de qual minijogo é a partida ('def' = Defesa do Quartel, 'fre' = Linha de Frente)
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 4) {
            $d->exec("ALTER TABLE partidas ADD COLUMN jogo TEXT NOT NULL DEFAULT 'def'");
            $d->exec('PRAGMA user_version=4');
        }
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 5) {
        // apelido: o nome com que a conta joga enquanto não tem um @ confirmado (22/12/2026). apelido_chave: o apelido sem
        // acento, espaço nem pontuação, para dois apelidos iguais aos olhos não existirem. Quem já tinha conta ganha "Recruta NNNN".
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 5) {
            $d->exec('ALTER TABLE contas ADD COLUMN apelido TEXT');
            $d->exec('ALTER TABLE contas ADD COLUMN apelido_chave TEXT');
            $d->exec("UPDATE contas SET apelido='Recruta '||(1000+id), apelido_chave='recruta'||(1000+id)");
            $d->exec('CREATE UNIQUE INDEX IF NOT EXISTS contas_apelido ON contas(apelido_chave)');
            $d->exec('PRAGMA user_version=5');
        }
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 6) {
        // tarefas: quem cumpriu a tarefa de cada episódio (1 vez por conta). abates: zumbis espantados na partida (tarefa "zumbis");
        // prova: os pontos da partida que valem para a tarefa "pontos" (o que cabe no tempo que o servidor mediu)
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 6) {
            $d->exec('CREATE TABLE IF NOT EXISTS tarefas(episodio INTEGER NOT NULL, conta_id INTEGER NOT NULL, feito INTEGER NOT NULL, PRIMARY KEY(episodio, conta_id))');
            $d->exec('CREATE INDEX IF NOT EXISTS tarefas_conta ON tarefas(conta_id)');
            $d->exec('ALTER TABLE partidas ADD COLUMN abates INTEGER NOT NULL DEFAULT 0');
            $d->exec('ALTER TABLE partidas ADD COLUMN prova INTEGER NOT NULL DEFAULT 0');
            $d->exec('PRAGMA user_version=6');
        }
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 7) {
        // cidade: o pelotão (a cidade) em que a pessoa estava quando jogou a partida. As partidas antigas ganham a cidade
        // que a conta tem hoje, se o estado da partida é o mesmo; senão ficam sem cidade e não somam em pelotão nenhum
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 7) {
            $d->exec("ALTER TABLE partidas ADD COLUMN cidade TEXT NOT NULL DEFAULT ''");
            $d->exec("UPDATE partidas SET cidade=COALESCE((SELECT CASE WHEN m.cidade IS NOT NULL AND m.cidade<>'' THEN m.cidade ELSE c.cidade END
                FROM contas c LEFT JOIN militares m ON m.id=c.militar_id
                WHERE c.id=partidas.conta_id AND (CASE WHEN m.cidade IS NOT NULL AND m.cidade<>'' THEN m.uf ELSE c.uf END)=partidas.uf), '')");
            // o placar dos pelotões sai só deste índice, sem ler a tabela
            $d->exec('CREATE INDEX IF NOT EXISTS partidas_pelotao ON partidas(dia, uf, cidade, conta_id, prova, fim)');
            $d->exec('PRAGMA user_version=7');
        }
        $d->exec('COMMIT');
    }
    if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 8) {
        // transferência: quando a conta mudou de cidade pela última vez (transf) e quando usou a transferência grátis (transf_gratis)
        $d->exec('BEGIN IMMEDIATE');
        if ((int)$d->query('PRAGMA user_version')->fetchColumn() < 8) {
            $d->exec('ALTER TABLE contas ADD COLUMN transf INTEGER NOT NULL DEFAULT 0');
            $d->exec('ALTER TABLE contas ADD COLUMN transf_gratis INTEGER NOT NULL DEFAULT 0');
            $d->exec('PRAGMA user_version=8');
        }
        $d->exec('COMMIT');
    }
    return $BANCO = $d;
}
function um(string $sql, array $p = []): ?array
{
    $s = db()->prepare($sql);
    $s->execute($p);
    $r = $s->fetch();
    return $r === false ? null : $r;
}
function todos(string $sql, array $p = []): array
{
    $s = db()->prepare($sql);
    $s->execute($p);
    return $s->fetchAll();
}
function faz(string $sql, array $p = []): int
{
    $s = db()->prepare($sql);
    $s->execute($p);
    return $s->rowCount();
}
function meta(string $k, ?string $v = null): string
{
    if ($v !== null) {
        faz('INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v', [$k, $v]);
        return $v;
    }
    $r = um('SELECT v FROM meta WHERE k=?', [$k]);
    return $r ? (string)$r['v'] : '';
}
function segredo(): string
{
    static $s = '';
    if ($s === '') {
        $s = meta('segredo');
        if ($s === '') {
            faz('INSERT OR IGNORE INTO meta(k,v) VALUES(?,?)', ['segredo', bin2hex(random_bytes(32))]);
            $s = meta('segredo');
        }
    }
    return $s;
}
function tranca(): void
{
    db()->exec('BEGIN IMMEDIATE');
    $GLOBALS['TRANCADO'] = true;
}
function solta(): void
{
    db()->exec('COMMIT');
    $GLOBALS['TRANCADO'] = false;
}

/* ---------- limites de uso (por IP e por conta). O IP nunca é guardado: só um resumo embaralhado. ---------- */
function ip(): string
{
    return substr(hash_hmac('sha256', (string)($_SERVER['REMOTE_ADDR'] ?? ''), segredo()), 0, 20);
}
// os limites por endereço são folgados de propósito: no celular, muita gente sai para a internet pelo mesmo endereço da operadora
function limite(string $k, int $max, int $janela): void
{
    global $TESTE, $CORPO;
    if ($TESTE && empty($CORPO['_limites'])) {
        return;
    }
    $t = time();
    $r = um('SELECT n, ate FROM limites WHERE chave=?', [$k]);
    if (!$r || (int)$r['ate'] < $t) {
        faz('INSERT INTO limites(chave,n,ate) VALUES(?,1,?) ON CONFLICT(chave) DO UPDATE SET n=1, ate=excluded.ate', [$k, $t + $janela]);
        if (random_int(1, 50) === 1) {
            faz('DELETE FROM limites WHERE ate<?', [$t]);
        }
        return;
    }
    if ((int)$r['n'] >= $max) {
        erro('calma', 'Muitas tentativas. Espere um pouco e tente de novo.');
    }
    faz('UPDATE limites SET n=n+1 WHERE chave=?', [$k]);
}

/* ---------- regras do jogo (as mesmas de regras.js) ---------- */
function hoje(): string
{
    return date('Y-m-d');
}
function ontem(): string
{
    return date('Y-m-d', time() - 86400);
}
function patente(int $n): string
{
    return $n > 0 ? (PAT[intdiv($n - 1, 300)] ?? 'Soldado') : '';
}
function vantagem(int $n): array
{
    return $n > 0 ? (VANT[intdiv($n - 1, 300)] ?? [3, 3, 6, 0]) : [3, 3, 6, 0];
}
function limiar(int $n): int
{
    return 20 * ($n - 1) + 5 * ($n - 1) * ($n - 2);
}
function nivel(int $pts): int
{
    $n = 1;
    while ($n < NIVEL_MAX && $pts >= limiar($n + 1)) {
        $n++;
    }
    return $n;
}
// maior pontuação possível numa partida, para o perfil da pessoa (bônus em % e golpes do muro), com folga para arredondamento
// $q: o que o quartel da cidade dá, [golpes no muro, %] (quartel.php)
function teto(int $ordem, int $pts, array $q = [0, 0]): int
{
    $v = vantagem($ordem);
    $n = nivel($pts);
    $bonus = $v[3] + (int)round(($n - 1) * 20 / (NIVEL_MAX - 1)) + $q[1];
    $muro = $v[2] + intdiv(($n - 1) * 4, NIVEL_MAX - 1) + $q[0];
    return (int)ceil(10950 * (1 + $bonus / 100)) + $muro * 20 + 500;
}
// o mesmo para a Linha de Frente (frente-motor.js): até 110 pelotões rivais vencidos (30 cada), 6 golpes na bandeira rival (150 cada),
// vitória (1.000) e 50 por golpe que sobrou na bandeira da pessoa; tudo vezes o bônus, com folga para arredondamento
function tetoFrente(int $ordem, int $pts): int
{
    $v = vantagem($ordem);
    $n = nivel($pts);
    $bonus = $v[3] + (int)round(($n - 1) * 20 / (NIVEL_MAX - 1));
    $muro = $v[2] + intdiv(($n - 1) * 4, NIVEL_MAX - 1);
    return (int)ceil((110 * 30 + 6 * 150 + 1000 + $muro * 50) * (1 + $bonus / 100)) + 200;
}
function progLimpo($x): array
{
    $x = is_array($x) ? $x : [];
    $J = ['pts' => max(0, (int)($x['pts'] ?? 0)), 'seq' => max(0, (int)($x['seq'] ?? 0)), 'ult' => '', 'melhor' => max(0, (int)($x['melhor'] ?? 0)), 'med' => [], 'dia' => ['d' => hoje(), 'f' => []],
        'def' => ['rec' => 0, 'tot' => 0, 'n' => 0, 'd' => hoje()], 'fre' => ['rec' => 0, 'tot' => 0, 'n' => 0, 'd' => hoje(), 'vit' => 0], 'av' => []];
    $data = '/^\d{4}-\d\d-\d\d$/';
    if (is_string($x['ult'] ?? null) && preg_match($data, $x['ult'])) {
        $J['ult'] = $x['ult'];
    }
    foreach (MEDALHAS as $m) {
        if (isset($x['med'][$m]) && is_string($x['med'][$m]) && preg_match($data, $x['med'][$m])) {
            $J['med'][$m] = $x['med'][$m];
        }
    }
    if (is_array($x['dia'] ?? null) && ($x['dia']['d'] ?? '') === hoje() && is_array($x['dia']['f'] ?? null)) {
        foreach (array_keys(MIS) as $m) {
            if (in_array($m, $x['dia']['f'], true)) {
                $J['dia']['f'][] = $m;
            }
        }
    }
    if (is_array($x['def'] ?? null)) {
        $J['def']['rec'] = max(0, (int)($x['def']['rec'] ?? 0));
        $J['def']['tot'] = max(0, (int)($x['def']['tot'] ?? 0));
        if (($x['def']['d'] ?? '') === hoje()) {
            $J['def']['n'] = max(0, min(VALEM, (int)($x['def']['n'] ?? 0)));
        }
    }
    if (is_array($x['fre'] ?? null)) {
        $J['fre']['rec'] = max(0, (int)($x['fre']['rec'] ?? 0));
        $J['fre']['tot'] = max(0, (int)($x['fre']['tot'] ?? 0));
        $J['fre']['vit'] = max(0, min($J['fre']['tot'], (int)($x['fre']['vit'] ?? 0)));
        if (($x['fre']['d'] ?? '') === hoje()) {
            $J['fre']['n'] = max(0, min(VALEM, (int)($x['fre']['n'] ?? 0)));
        }
    }
    if (is_array($x['av'] ?? null)) {
        foreach (['p', 'c', 'f', 'b', 'm'] as $k) {
            if (is_string($x['av'][$k] ?? null) && preg_match('/^[a-z0-9]{1,8}$/', $x['av'][$k])) {
                $J['av'][$k] = $x['av'][$k];
            }
        }
    }
    return $J;
}
// o que a pessoa jogou no aparelho antes de existir conta entra junto, com teto (ninguém começa na frente por mexer no aparelho)
function progTrazido($x): array
{
    $J = progLimpo($x);
    $J['pts'] = min($J['pts'], 200);
    $J['seq'] = min($J['seq'], 3);
    $J['melhor'] = min($J['melhor'], 3);
    if ($J['ult'] !== hoje() && $J['ult'] !== ontem()) {
        $J['ult'] = '';
        $J['seq'] = 0;
    }
    unset($J['med']['semana'], $J['med']['moldura'], $J['med']['cerco']);
    $J['def']['rec'] = min($J['def']['rec'], teto(0, $J['pts']));
    $J['def']['tot'] = min($J['def']['tot'], 50);
    // a Linha de Frente só existe com conta: nada dela vem do aparelho
    $J['fre'] = ['rec' => 0, 'tot' => 0, 'n' => 0, 'd' => hoje(), 'vit' => 0];
    return $J;
}
function ganha(array &$J, string $m): void
{
    if (!isset($J['med'][$m])) {
        $J['med'][$m] = hoje();
    }
}
// tijolo para o quartel da cidade de quem jogou (quartel.php): 'pres' Presente!, 'part' partida que vale, 'mis' as missões do dia
// todas feitas, 'ep' tarefa do episódio. Chamar com o banco trancado. Devolve quantos tijolos entraram
function tijolo(array $c, string $tipo): int
{
    if (!is_file(__DIR__ . '/quartel.php')) {
        return 0;
    }
    require_once __DIR__ . '/quartel.php';
    return quartel_tijolo($c, $tipo);
}
function feito(array &$J, string $id): bool
{
    if (in_array($id, $J['dia']['f'], true)) {
        return false;
    }
    $J['dia']['f'][] = $id;
    $J['pts'] += MIS[$id][0];
    ganha($J, MIS[$id][1]);
    return true;
}

/* ---------- tarefa do episódio (entrada/tarefa.json) ----------
   O vídeo das 20h anuncia a tarefa. O arquivo chega à pasta privada pelo painel do servidor, antes da hora, e a tarefa entra
   sozinha às 20h do dia marcado; vale até as 19h59 do dia seguinte. Sem arquivo (ou com arquivo errado) não há tarefa.
   Formato: {"episodio":3,"dia":"2026-12-22","tipo":"senha","meta":1,"jogo":"","estrelas":1,"coletiva":100,"senha":{"sal":"..","voltas":20000,"hash":".."}}
   A senha do episódio nunca fica escrita aqui nem no arquivo: só o resumo embaralhado dela (PBKDF2), feito por bizu/tropa_tarefa.py.
   Quem cumpre ganha EP_PTS pontos, o carimbo "Episódio N" e até 2 estrelas; 1 vez por conta. Nunca patente nem vantagem na partida. */
function agora(): int
{
    global $TESTE, $CORPO;
    return time() + ($TESTE ? (int)($CORPO['_adianta'] ?? 0) : 0);
}
// uma tarefa do arquivo, conferida: a tarefa pronta ou null (não serve)
function tarefaUma($x): ?array
{
    if (!is_array($x)) {
        return null;
    }
    $tipo = is_string($x['tipo'] ?? null) ? $x['tipo'] : '';
    $dia = is_string($x['dia'] ?? null) ? $x['dia'] : '';
    $lim = EP_TIPOS[$tipo] ?? null;
    $jogo = $x['jogo'] ?? '';
    $estrelas = $x['estrelas'] ?? 0;
    $col = $x['coletiva'] ?? 0;
    $ok = $lim && is_int($x['episodio'] ?? null) && $x['episodio'] >= 1 && $x['episodio'] <= 9999
        && preg_match('/^(\d{4})-(\d\d)-(\d\d)\z/', $dia, $d) && checkdate((int)$d[2], (int)$d[3], (int)$d[1])
        && is_int($x['meta'] ?? null) && $x['meta'] >= $lim[0] && $x['meta'] <= $lim[1]
        && in_array($jogo, ['', 'def', 'fre'], true) && is_int($estrelas) && $estrelas >= 0 && $estrelas <= 2 && is_int($col) && $col >= 0 && $col <= 1000000;
    // partidas que valem pontos: 3 por minijogo e por dia; com o minijogo marcado, mais que 3 ficaria fora do alcance
    if ($ok && $tipo === 'partida' && $jogo !== '' && $x['meta'] > VALEM) {
        $ok = false;
    }
    $s = null;
    if ($ok && $tipo === 'senha') {
        $s = $x['senha'] ?? null;
        $ok = is_array($s) && is_string($s['sal'] ?? null) && preg_match('/^[a-f0-9]{16,64}\z/', $s['sal']) && strlen($s['sal']) % 2 === 0 && is_int($s['voltas'] ?? null) && $s['voltas'] >= 1000 && $s['voltas'] <= 200000
            && is_string($s['hash'] ?? null) && preg_match('/^[a-f0-9]{64}\z/', $s['hash']);
    }
    if (!$ok) {
        return null;
    }
    // pontos numa partida: sempre de um minijogo só (Defesa, se o arquivo não disser); zumbis só existem na Defesa e "frente" é a Linha de Frente
    $jogo = $tipo === 'pontos' ? ($jogo === 'fre' ? 'fre' : 'def') : ($tipo === 'zumbis' ? 'def' : ($tipo === 'frente' ? 'fre' : ($tipo === 'partida' ? $jogo : '')));
    $ini = (int)strtotime($dia . ' 20:00:00');
    return ['ep' => $x['episodio'], 'dia' => $dia, 'tipo' => $tipo, 'meta' => $x['meta'], 'jogo' => $jogo, 'estrelas' => $estrelas, 'coletiva' => $col,
        'ini' => $ini, 'fim' => (int)strtotime($dia . ' 20:00:00 +1 day'), 'senha' => $s ? ['sal' => $s['sal'], 'voltas' => $s['voltas'], 'hash' => $s['hash']] : null];
}
// o arquivo conferido: null (não há), ['ruim' => true] (não serve) ou ['fila' => tarefas em ordem de dia].
// O arquivo traz uma tarefa ou uma fila (a de hoje e as dos próximos dias): assim a de amanhã sobe sem apagar a que está valendo.
// Cada dia e cada episódio aparecem uma vez só; uma tarefa errada invalida o arquivo inteiro.
function tarefaArq(): ?array
{
    static $T = false;
    global $PRIV;
    if ($T !== false) {
        return $T;
    }
    $txt = (string)@file_get_contents($PRIV . '/entrada/tarefa.json', false, null, 0, 16001);
    if (trim($txt) === '') {
        return $T = null;
    }
    $x = json_decode($txt, true);
    $lista = is_array($x) && $x && array_keys($x) === range(0, count($x) - 1) ? $x : [$x];
    $fila = [];
    $eps = [];
    $ok = strlen($txt) <= 16000 && count($lista) <= EP_FILA;
    foreach ($ok ? $lista : [] as $um) {
        $t = tarefaUma($um);
        if (!$t || isset($fila[$t['dia']]) || isset($eps[$t['ep']])) {
            $ok = false;
            break;
        }
        $fila[$t['dia']] = $t;
        $eps[$t['ep']] = 1;
    }
    if (!$ok) {
        return $T = ['ruim' => true];
    }
    ksort($fila);
    return $T = ['fila' => array_values($fila)];
}
// a tarefa que está valendo agora (ou null)
function tarefa(): ?array
{
    $A = tarefaArq();
    foreach ($A['fila'] ?? [] as $T) {
        if (agora() >= $T['ini'] && agora() < $T['fim']) {
            return $T;
        }
    }
    return null;
}
// zumbis que nasceram na Defesa até o segundo $s da partida (defesa-motor.js: o primeiro com 1 s, depois um a cada 1,25 s
// no começo até um a cada 0,4 s no fim dos 90 s), com folga de 3
function zumbisAte(int $s): int
{
    $s = max(0, min(90, $s));
    return (int)ceil(90 / 0.85 * log(1.25 / (1.25 - 0.85 * $s / 90))) + 3;
}
function tarefaFeita(array $T, int $conta): bool
{
    return (bool)um('SELECT 1 x FROM tarefas WHERE episodio=? AND conta_id=?', [$T['ep'], $conta]);
}
// quanto a conta já andou na tarefa, conferido aqui: a chamada (data do último Presente!) e as partidas registradas dentro da janela
function tarefaAnda(array $T, array $c, array $J): int
{
    $p = [$c['id'], $T['ini'], $T['fim']];
    $onde = 'FROM partidas WHERE conta_id=? AND fim>=? AND fim<?';
    if ($T['jogo'] !== '') {
        $onde .= ' AND jogo=?';
        $p[] = $T['jogo'];
    }
    switch ($T['tipo']) {
        case 'presente':
            return $J['ult'] !== '' && $J['ult'] >= $T['dia'] ? 1 : 0;
        case 'partida':
            return (int)um('SELECT COUNT(*) n ' . $onde . ' AND valeu=1', $p)['n'];
        case 'pontos':
            return (int)um('SELECT COALESCE(MAX(prova),0) n ' . $onde, $p)['n'];
        case 'zumbis':
            return (int)um('SELECT COALESCE(SUM(abates),0) n ' . $onde, $p)['n'];
        case 'frente':
            return (int)um('SELECT COUNT(*) n ' . $onde . ' AND venceu=1', $p)['n'];
    }
    return 0;
}
// dá a recompensa, uma vez por conta e por episódio. Chamar com o banco trancado; quem chama guarda o $J
function tarefaCumpre(array $T, array $c, array &$J): bool
{
    if (tarefaFeita($T, (int)$c['id'])) {
        return false;
    }
    faz('INSERT INTO tarefas(episodio,conta_id,feito) VALUES(?,?,?)', [$T['ep'], $c['id'], time()]);
    $J['pts'] += EP_PTS;
    if ($T['estrelas'] > 0) {
        faz('UPDATE contas SET estrelas=estrelas+? WHERE id=?', [$T['estrelas'], $c['id']]);
    }
    tijolo($c, 'ep');
    return true;
}
// tarefa que o servidor confere sozinho (todas menos a senha): cumpriu, ganha. Chamar com o banco trancado
function tarefaAuto(array $c, array &$J): bool
{
    $T = tarefa();
    return $T && $T['tipo'] !== 'senha' && tarefaAnda($T, $c, $J) >= $T['meta'] && tarefaCumpre($T, $c, $J);
}
// a senha digitada, como é conferida: só letras sem acento e números, em maiúsculas
function senhaEp(string $s): string
{
    $s = strtr(mb_strtoupper($s), ['Á' => 'A', 'À' => 'A', 'Â' => 'A', 'Ã' => 'A', 'Ä' => 'A', 'É' => 'E', 'È' => 'E', 'Ê' => 'E', 'Ë' => 'E', 'Í' => 'I', 'Ì' => 'I', 'Î' => 'I', 'Ï' => 'I',
        'Ó' => 'O', 'Ò' => 'O', 'Ô' => 'O', 'Õ' => 'O', 'Ö' => 'O', 'Ú' => 'U', 'Ù' => 'U', 'Û' => 'U', 'Ü' => 'U', 'Ç' => 'C', 'Ñ' => 'N']);
    return (string)preg_replace('/[^A-Z0-9]/', '', $s);
}
// trava da senha: 5 erradas seguidas (em 10 minutos) fecham a tentativa por 10 minutos. Devolve os segundos que faltam (0 = livre)
function tarefaTrava(array $T, int $conta): int
{
    $r = um('SELECT n, ate FROM limites WHERE chave=?', ['ep' . $T['ep'] . ':c' . $conta]);
    return $r && (int)$r['n'] >= 5 && (int)$r['ate'] > agora() ? (int)$r['ate'] - agora() : 0;
}
// o que a página recebe da tarefa (nunca a senha nem o resumo dela)
function tarefaVe(array $T, array $c, array $J): array
{
    $feito = tarefaFeita($T, (int)$c['id']);
    $v = ['ep' => $T['ep'], 'tipo' => $T['tipo'], 'meta' => $T['meta'], 'jogo' => $T['jogo'], 'v' => $feito ? $T['meta'] : min($T['meta'], tarefaAnda($T, $c, $J)), 'feito' => $feito,
        'ate' => $T['fim'] * 1000, 'pts' => EP_PTS, 'estrelas' => $T['estrelas'], 'cumpriram' => (int)um('SELECT COUNT(*) n FROM tarefas WHERE episodio=?', [$T['ep']])['n'], 'coletiva' => $T['coletiva']];
    if ($T['tipo'] === 'senha' && !$feito && ($e = tarefaTrava($T, (int)$c['id'])) > 0) {
        $v['trava'] = $e;
    }
    return $v;
}

/* ---------- fila das patentes e dados.json ----------
   Regra do dono (22/12/2026): quem só segue o perfil é sempre soldado, e quem cria conta no jogo sem estar na lista do
   alistamento começa como soldado. Patente acima de soldado é só pela ordem de quem se alistou comentando a cidade.
   Por isso a fila das patentes (coluna alist) tem só quem veio do comentário e tem cidade. Quem comentou sem a cidade
   entra nela no dia em que escolhe a cidade na conta do jogo, no fim da fila. O número da pessoa é o lugar nessa fila;
   quem está fora dela não tem número (ordem 0) e é soldado. */
const NA_FILA = "origem='ig' AND fonte<>'seguidor' AND cidade<>''";
function ordemDe(?int $militar): int
{
    if (!$militar) {
        return 0;
    }
    $m = um('SELECT alist FROM militares WHERE id=?', [$militar]);
    if (!$m || (int)$m['alist'] < 1) {
        return 0;
    }
    return (int)um('SELECT COUNT(*) n FROM militares WHERE alist>0 AND alist<=?', [$m['alist']])['n'];
}
// acerta a fila das patentes: tira quem deixou de ter direito e põe no fim quem passou a ter. $doComentario: @ (minúsculo)
// cuja cidade veio do comentário; na importação esses entram antes de quem escolheu a cidade no jogo, na ordem da lista.
function fila(array $doComentario = []): void
{
    faz('UPDATE militares SET alist=0 WHERE alist<>0 AND NOT (' . NA_FILA . ')');
    $novos = todos('SELECT id, chave FROM militares WHERE alist=0 AND ' . NA_FILA . ' ORDER BY seq');
    if (!$novos) {
        return;
    }
    $jogo = [];
    $n = (int)um('SELECT COALESCE(MAX(alist),0) n FROM militares')['n'];
    foreach ($novos as $m) {
        if ($doComentario && !isset($doComentario[$m['chave']])) {
            $jogo[] = $m;
            continue;
        }
        faz('UPDATE militares SET alist=? WHERE id=?', [++$n, $m['id']]);
    }
    foreach ($jogo as $m) {
        faz('UPDATE militares SET alist=? WHERE id=?', [++$n, $m['id']]);
    }
}
function gera(): array
{
    global $TESTE;
    fila();
    // primeiro quem está na fila das patentes, na ordem dela (número 1, 2, 3...); depois os demais (número 0: soldado), na ordem de chegada
    $l = todos('SELECT arroba, cidade, uf, lat, lon, mostrar, alist FROM militares ORDER BY alist=0, alist, seq');
    $cid = [];
    $gente = [];
    $espera = [];
    $sc = [];
    $n = 0;
    $fila = 0;
    $vez = 0;
    foreach ($l as $m) {
        $vez++;
        $n = (int)$m['alist'] > 0 ? ++$fila : 0;
        // sem cidade: é soldado, sem número, e conta para o exército do estado, se disse o estado.
        // Fica fora das cidades e do mapa até escolher a cidade na conta do jogo. Vai em "aguardando": [@, uf, 0].
        if ($m['cidade'] === '') {
            if ($m['uf'] !== '') {
                $sc[$m['uf']] = ($sc[$m['uf']] ?? 0) + 1;
            }
            if ((int)$m['mostrar']) {
                $espera[] = [$m['arroba'], $m['uf'], $n];
            }
            continue;
        }
        $k = $m['cidade'] . '|' . $m['uf'] . '|' . $m['lat'] . '|' . $m['lon'];
        if (!isset($cid[$k])) {
            $cid[$k] = ['nome' => $m['cidade'], 'uf' => $m['uf'], 'lat' => (float)$m['lat'], 'lon' => (float)$m['lon'], 'n' => 0, 'pri' => $vez];
        }
        $cid[$k]['n']++;
        $gente[] = [$n, $m['arroba'], $k, (int)$m['mostrar']];
    }
    uasort($cid, function ($a, $b) {
        return $b['n'] <=> $a['n'] ?: $a['pri'] <=> $b['pri'];
    });
    $idx = array_flip(array_keys($cid));
    $membros = [];
    foreach ($gente as $g) {
        if ($g[3]) {
            $membros[] = [$g[0], $g[1], $idx[$g[2]]];
        }
    }
    $cidades = [];
    foreach ($cid as $c) {
        unset($c['pri']);
        $cidades[] = $c;
    }
    $jogo = (int)um("SELECT COUNT(*) n FROM militares WHERE origem='jogo'")['n'];
    // total = todos os militares (seguidores do perfil e contas do jogo); alistados = quem está na fila das patentes (comentou a cidade)
    $d = ['atualizado' => date('Y-m-d\TH:i') . ':00-03:00', 'total' => max((int)meta('ig_total') + $jogo, $vez), 'alistados' => $fila, 'cidades' => $cidades, 'membros' => $membros, 'aguardando' => $espera, 'sc' => $sc ?: new stdClass()];
    $prox = meta('proxima');
    if ($prox !== '') {
        $d['proxima'] = $prox;
    }
    $pasta = $TESTE && getenv('TROPA_PUBLICO') ? (string)getenv('TROPA_PUBLICO') : __DIR__;
    $tmp = $pasta . '/dados.json.' . bin2hex(random_bytes(4)) . '.novo';
    $ok = file_put_contents($tmp, json_encode($d, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)) !== false;
    // a troca é de uma vez só (rename). Onde o sistema não deixa trocar um arquivo que está sendo lido
    // (Windows, no servidor de teste), tenta de novo e, por último, escreve por cima.
    for ($k = 0, $posto = false; $ok && !$posto && $k < 3; $k++) {
        $posto = @rename($tmp, $pasta . '/dados.json');
        if (!$posto) {
            usleep(30000);
        }
    }
    if ($ok && !$posto) {
        $posto = @copy($tmp, $pasta . '/dados.json');
        @unlink($tmp);
    }
    if (!$ok || !$posto) {
        @unlink($tmp);
        throw new RuntimeException('dados.json não foi gravado');
    }
    return $d;
}

/* ---------- conta ---------- */
function correio(string $para, string $assunto, string $texto): bool
{
    global $TESTE, $PRIV;
    $texto .= "\n\nTropa do Bizu · bizudatropa.com/tropa\nSe não foi você, é só ignorar esta mensagem.";
    if ($TESTE) {
        return file_put_contents($PRIV . '/correio.log', json_encode(['de' => DE_QUEM, 'para' => $para, 'assunto' => $assunto, 'texto' => $texto], JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX) !== false;
    }
    $h = 'From: Tropa do Bizu <' . DE_QUEM . ">\r\nReply-To: " . DE_QUEM . "\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: 8bit";
    return (bool)@mail($para, '=?UTF-8?B?' . base64_encode($assunto) . '?=', str_replace("\n", "\r\n", $texto), $h, '-f' . DE_QUEM);
}
function codigoNovo(int $conta, string $tipo): string
{
    $c = str_pad((string)random_int(0, 999999), 6, '0', STR_PAD_LEFT);
    faz('UPDATE contas SET cod_hash=?, cod_exp=?, cod_tent=0, cod_tipo=?, cod_envio=? WHERE id=?', [hash_hmac('sha256', $c, segredo()), time() + 1800, $tipo, time(), $conta]);
    return $c;
}
function mandaCodigo(array $conta, string $tipo): bool
{
    $c = codigoNovo((int)$conta['id'], $tipo);
    return $tipo === 'senha'
        ? correio($conta['email'], 'Código para trocar a senha: ' . $c, "Seu código para trocar a senha da Tropa do Bizu é:\n\n" . $c . "\n\nEle vale por 30 minutos.")
        : correio($conta['email'], 'Seu código da Tropa do Bizu: ' . $c, "Seu código para confirmar a conta na Tropa do Bizu é:\n\n" . $c . "\n\nEle vale por 30 minutos.");
}
// confere o código de 6 números; 5 tentativas por código
function confere(array $conta, string $tipo, string $codigo): void
{
    if ($conta['cod_tipo'] !== $tipo || !$conta['cod_hash'] || (int)$conta['cod_exp'] < time()) {
        erro('codigo_velho', 'Esse código venceu. Peça um código novo.');
    }
    if ((int)$conta['cod_tent'] >= 5) {
        erro('codigo_velho', 'Muitas tentativas com esse código. Peça um código novo.');
    }
    if (!hash_equals((string)$conta['cod_hash'], hash_hmac('sha256', preg_replace('/\D/', '', $codigo), segredo()))) {
        faz('UPDATE contas SET cod_tent=cod_tent+1 WHERE id=?', [$conta['id']]);
        solta();
        erro('codigo', 'Código errado. Confira os 6 números e tente de novo.');
    }
}
function sessaoNova(int $conta): string
{
    $t = bin2hex(random_bytes(32));
    faz('INSERT INTO sessoes(tok,conta_id,criado,visto) VALUES(?,?,?,?)', [hash('sha256', $t), $conta, time(), time()]);
    return $t;
}
function logado(): array
{
    global $CORPO;
    $t = is_string($CORPO['tok'] ?? null) ? $CORPO['tok'] : '';
    $s = preg_match('/^[a-f0-9]{64}$/', $t) ? um('SELECT * FROM sessoes WHERE tok=?', [hash('sha256', $t)]) : null;
    $c = $s && (int)$s['visto'] > time() - 180 * 86400 ? um('SELECT * FROM contas WHERE id=?', [$s['conta_id']]) : null;
    if (!$c || $c['estado'] === 'codigo') {
        erro('sessao', 'Entre de novo na sua conta.');
    }
    if ((int)$s['visto'] < time() - 3600) {
        faz('UPDATE sessoes SET visto=? WHERE tok=?', [time(), $s['tok']]);
        faz('UPDATE contas SET visto=? WHERE id=?', [time(), $c['id']]);
    }
    return $c;
}
// quem pode jogar: toda conta com o e-mail confirmado. Estado 'dono' = joga com o apelido (com ou sem pedido de @ à espera
// do direct): soldado, sem número e fora da lista dos @; os pontos ficam na conta e seguem com ela quando o @ é liberado.
// Estado 'ativa' = o @ foi confirmado e a conta é um militar da lista.
function ativa(): array
{
    $c = logado();
    if ($c['estado'] !== 'ativa' && $c['estado'] !== 'dono') {
        erro('dono', 'Falta confirmar o seu @ para jogar.');
    }
    return $c;
}
function progDe(array $c): array
{
    return progLimpo(json_decode((string)$c['prog'], true));
}
function guardaProg(int $conta, array $J): void
{
    faz('UPDATE contas SET prog=? WHERE id=?', [json_encode($J, JSON_UNESCAPED_UNICODE), $conta]);
}
// o que a página recebe sobre a conta (nunca a senha; o e-mail vai só para a própria pessoa)
function ve(array $c): array
{
    $c = um('SELECT * FROM contas WHERE id=?', [$c['id']]);
    $m = $c['militar_id'] ? um('SELECT * FROM militares WHERE id=?', [$c['militar_id']]) : null;
    $o = ordemDe($c['militar_id'] ? (int)$c['militar_id'] : null);
    $J = progDe($c);
    if (!$J['med']) {
        $J['med'] = new stdClass();
    }
    if (!$J['av']) {
        $J['av'] = new stdClass();
    }
    $v = ['estado' => $c['estado'], 'arroba' => (string)($c['arroba'] ?? ''), 'apelido' => (string)($c['apelido'] ?? ''), 'nome' => nomeDe($c), 'email' => $c['email'], 'cidade' => $m && $m['cidade'] !== '' ? $m['cidade'] : $c['cidade'], 'uf' => $m && $m['cidade'] !== '' ? $m['uf'] : $c['uf'],
        'ordem' => $o, 'patente' => $m ? ($o > 0 ? patente($o) : 'Soldado') : ($c['estado'] === 'dono' ? 'Soldado' : ''), 'estrelas' => (int)$c['estrelas'], 'prog' => $J, 'hoje' => hoje(), 'agora' => (int)round(microtime(true) * 1000) + (agora() - time()) * 1000];
    if ($c['estado'] === 'dono' && (string)$c['dono_arroba'] !== '' && (string)$c['dono_codigo'] !== '') {
        // pediu um @: o código fica à vista até a equipe conferir o direct. "tomado" = outra pessoa confirmou esse @ antes
        $v['dono'] = ['arroba' => (string)$c['dono_arroba'], 'codigo' => (string)$c['dono_codigo'], 'tomado' => arrobaTomado((string)$c['dono_arroba'])];
    } elseif ($c['estado'] === 'ativa' && (string)$c['dono_codigo'] !== '' && (string)$c['dono_arroba'] !== '') {
        // conta do jogo cujo @ apareceu depois na lista do Instagram: joga normalmente e prova por direct que o @ é dela
        $v['dono'] = ['arroba' => (string)$c['dono_arroba'], 'codigo' => (string)$c['dono_codigo'], 'tomado' => false, 'conflito' => true];
    }
    if (in_array($c['estado'], ['ativa', 'dono'], true)) {
        $v['transf'] = transfDe($c);
        // carimbos "Episódio N" (os mais novos primeiro) e a tarefa que está valendo
        $v['eps'] = array_map('intval', array_column(todos('SELECT episodio FROM tarefas WHERE conta_id=? ORDER BY episodio DESC LIMIT 60', [$c['id']]), 'episodio'));
        $T = tarefa();
        if ($T) {
            $v['tarefa'] = tarefaVe($T, $c, $J);
        }
        // o quartel de pé da cidade: o bônus na Defesa, o nome do portão e a bandeira do clã da casa
        if (is_file(__DIR__ . '/quartel.php')) {
            require_once __DIR__ . '/quartel.php';
            $q = quartel_ve($c);
            if ($q) {
                $v['quartel'] = $q;
            }
        }
    }
    return $v;
}
// nomes que não entram: equipe, páginas oficiais, política e palavrão (pedido do dono: lista fixa, sem moderação à mão).
// "oficial" sozinho no @ é marca pessoal e entra (21/12/2026); fica de fora só quem imita o @bizudatropa ou a Tropa
function nomeRuim(string $a): bool
{
    $n = strtr(mb_strtolower($a), ['0' => 'o', '1' => 'i', '3' => 'e', '4' => 'a', '5' => 's', '7' => 't', '.' => '', '_' => '']);
    foreach (['bizudatropa', 'tropadobizu', 'guiadeguarnic', 'admin', 'suporte', 'moderador', 'bizuoficial', 'tropaoficial', 'oficialdobizu', 'oficialdatropa', 'avantetropa', 'exercitobrasileiro', 'exercitobr', 'marinhadobrasil', 'forcaaerea', 'ministeriodadefesa', 'comandodoexercito',
        'bolsonaro', 'bolsomito', 'lulalivre', 'foralula', 'lulaladrao', 'petista', 'porra', 'caralh', 'bucet', 'viado', 'viadinho', 'cuzao', 'cusao', 'foder', 'fodase', 'fodas', 'merda', 'bosta', 'piroca', 'piroka',
        'penis', 'vagina', 'xoxota', 'xereca', 'punheta', 'boquete', 'arrombad', 'nazi', 'hitler', 'nigg', 'negger', 'estupr', 'pedofil', 'putaria', 'porno', 'vagabund', 'retardad', 'otario', 'babaca', 'cacete', 'filhodaput', 'putinha'] as $p) {
        if (strpos($n, $p) !== false) {
            return true;
        }
    }
    return in_array($n, ['oficial', 'cu', 'fdp', 'vsf', 'tnc', 'pqp', 'lula', 'pt', 'sexo', 'pau', 'puta', 'putas', 'rola', 'rolas'], true);
}
function arrobaDe($x): string
{
    $a = preg_replace('/^[@\x{FF20}]+/u', '', trim(is_string($x) ? $x : ''));
    if (!preg_match('/^[A-Za-z0-9._]{3,30}$/', $a)) {
        erro('arroba', 'O @ precisa ter de 3 a 30 letras, números, ponto ou sublinhado.');
    }
    if (nomeRuim($a)) {
        erro('arroba', 'Esse @ não pode ser usado. Escolha outro.');
    }
    return $a;
}
// ---- apelido de jogador ----
// chave do apelido: minúsculo, sem acento, só letras e números ("João_Silva 7" e "joao silva7" são o mesmo apelido)
function apelidoChave(string $a): string
{
    $n = strtr(mb_strtolower($a), ['á' => 'a', 'à' => 'a', 'â' => 'a', 'ã' => 'a', 'ä' => 'a', 'å' => 'a', 'é' => 'e', 'è' => 'e', 'ê' => 'e', 'ë' => 'e', 'í' => 'i', 'ì' => 'i', 'î' => 'i', 'ï' => 'i',
        'ó' => 'o', 'ò' => 'o', 'ô' => 'o', 'õ' => 'o', 'ö' => 'o', 'ø' => 'o', 'ú' => 'u', 'ù' => 'u', 'û' => 'u', 'ü' => 'u', 'ç' => 'c', 'ñ' => 'n', 'ý' => 'y', 'ÿ' => 'y']);
    return (string)preg_replace('/[^a-z0-9]/', '', $n);
}
// para comparar com os @: além da chave, os números que imitam letras viram a letra ("j0a0" imita "joao")
function apelidoCara(string $a): string
{
    return strtr(apelidoChave($a), ['0' => 'o', '1' => 'i', '3' => 'e', '4' => 'a', '5' => 's', '7' => 't']);
}
// por que o apelido não serve ('' = serve). Não pode: nome da lista fixa (equipe, marca, política, palavrão), a marca Bizu,
// imitar um @ que está na lista da tropa ou que já é de uma conta, nem repetir o apelido de outra conta.
function apelidoProblema(string $a, int $menos = 0): string
{
    if (mb_strlen($a) < 3 || mb_strlen($a) > 20 || !preg_match('/^[A-Za-zÀ-ÖØ-öø-ÿ0-9](?:[A-Za-zÀ-ÖØ-öø-ÿ0-9]|[ ._](?![ ._]))*$/u', $a) || preg_match('/[ ._]$/', $a) || strlen(apelidoChave($a)) < 3) {
        return 'O apelido precisa ter de 3 a 20 letras ou números. Pode ter espaço, ponto ou sublinhado no meio.';
    }
    $k = apelidoChave($a);
    if (nomeRuim($k) || strpos(apelidoCara($a), 'bizu') !== false) {
        return 'Esse apelido não pode ser usado. Escolha outro.';
    }
    $cara = apelidoCara($a);
    foreach (todos('SELECT chave FROM militares UNION SELECT chave FROM contas WHERE chave IS NOT NULL') as $m) {
        if (apelidoCara((string)$m['chave']) === $cara) {
            return 'Esse apelido imita um @. Escolha outro. Se o @ for seu, peça o seu @ depois, dentro do jogo.';
        }
    }
    if (um('SELECT id FROM contas WHERE apelido_chave=? AND id<>?', [$k, $menos])) {
        return 'Esse apelido já está em uso. Escolha outro.';
    }
    return '';
}
function apelidoDe($x, int $menos = 0): string
{
    $a = trim((string)preg_replace('/\s+/u', ' ', is_string($x) ? $x : ''));
    $p = apelidoProblema($a, $menos);
    if ($p !== '') {
        erro('apelido', $p);
    }
    return $a;
}
// apelido que o sistema sugere: "Recruta" e 4 números, ainda livre
function apelidoNovo(): string
{
    for ($i = 0; $i < 60; $i++) {
        $a = 'Recruta ' . ($i < 40 ? random_int(1000, 9999) : random_int(10000, 999999));
        if (apelidoProblema($a) === '') {
            return $a;
        }
    }
    throw new RuntimeException('sem apelido livre');
}
// esse @ já tem dono confirmado (ou está fora de uso na lista)? Então ninguém mais consegue jogar com ele
function arrobaTomado(string $a): bool
{
    $k = mb_strtolower($a);
    if (um('SELECT id FROM contas WHERE chave=?', [$k])) {
        return true;
    }
    $m = um('SELECT * FROM militares WHERE chave=?', [$k]);
    return $m && ($m['origem'] !== 'ig' || !(int)$m['mostrar'] || um("SELECT id FROM contas WHERE militar_id=? AND estado='ativa'", [$m['id']]));
}
function senhaDe($x): string
{
    $s = is_string($x) ? $x : '';
    if (strlen($s) < 8 || strlen($s) > 200) {
        erro('senha', 'A senha precisa ter pelo menos 8 caracteres.');
    }
    return $s;
}
function emailDe($x): string
{
    $e = trim(is_string($x) ? $x : '');
    if (strlen($e) > 120 || !filter_var($e, FILTER_VALIDATE_EMAIL)) {
        erro('email', 'Confira o e-mail.');
    }
    return $e;
}
function cidadeDe($nome, $uf): array
{
    $l = json_decode((string)@file_get_contents(__DIR__ . '/cidades.json'), true);
    if (!is_array($l)) {
        throw new RuntimeException('cidades.json não abriu');
    }
    foreach ($l as $c) {
        if ($c[0] === $nome && $c[1] === $uf) {
            return $c;
        }
    }
    erro('cidade', 'Escolha a cidade na lista.');
    return [];
}
// o @ está livre, é de alguém ou está reservado para quem comenta no Instagram? Devolve '' (livre) ou o @ reservado, como está na lista.
function reservado(string $a, int $menos = 0): string
{
    $k = mb_strtolower($a);
    $usado = 'Esse @ já está em uso. Escolha outro.';
    $m = um('SELECT * FROM militares WHERE chave=?', [$k]);
    if (um('SELECT id FROM contas WHERE chave=? AND id<>?', [$k, $menos])) {
        erro('arroba', $usado);
    }
    if (!$m) {
        return '';
    }
    if ($m['origem'] !== 'ig' || !(int)$m['mostrar'] || um("SELECT id FROM contas WHERE militar_id=? AND estado='ativa'", [$m['id']])) {
        erro('arroba', $usado);
    }
    return (string)$m['arroba'];
}
function donoCodigo(): string
{
    $l = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    $c = '';
    for ($i = 0; $i < 6; $i++) {
        $c .= $l[random_int(0, 31)];
    }
    return 'BIZU-' . $c;
}
// conta confirmada vira militar e aparece na lista. Quem não está na lista do alistamento (ou só segue o perfil) entra como
// soldado; quem comentou sem a cidade entra agora no fim da fila das patentes, com a cidade da conta. Ganha as estrelas da patente.
function alista(array $c, string $arroba, ?array $ig = null): void
{
    if ($ig) {
        $id = (int)$ig['id'];
        // sem cidade na lista do Instagram, vale a da conta; quem já pediu transferência leva a cidade nova junto
        if ($ig['cidade'] === '' || (int)($c['transf'] ?? 0) > 0) {
            faz('UPDATE militares SET cidade=?, uf=?, lat=?, lon=? WHERE id=?', [$c['cidade'], $c['uf'], $c['lat'], $c['lon'], $id]);
        }
    } else {
        $seq = (int)um('SELECT COALESCE(MAX(seq),0)+1 n FROM militares')['n'];
        faz("INSERT INTO militares(arroba,chave,origem,cidade,uf,lat,lon,seq,mostrar,criado) VALUES(?,?,'jogo',?,?,?,?,?,1,?)", [$arroba, mb_strtolower($arroba), $c['cidade'], $c['uf'], $c['lat'], $c['lon'], $seq, time()]);
        $id = (int)db()->lastInsertId();
    }
    fila();
    $o = ordemDe($id);
    $boas = $o > 0 ? (BOAS[intdiv($o - 1, 300)] ?? 5) : 5;
    // quem já jogava com o apelido recebeu as 5 de soldado ao criar a conta: agora vem só a diferença
    $ja = (int)meta('boas:' . $c['id']);
    faz("UPDATE contas SET estado='ativa', militar_id=?, arroba=?, chave=?, dono_arroba=NULL, dono_codigo=NULL, cod_hash=NULL, estrelas=estrelas+? WHERE id=?",
        [$id, $arroba, mb_strtolower($arroba), max(0, $boas - $ja), $c['id']]);
    meta('boas:' . $c['id'], (string)max($boas, $ja));
    gera();
}
function apagaConta(array $c): void
{
    // as mensagens, conversas, bloqueios e denúncias do chat vão embora junto com a conta
    if (is_file(__DIR__ . '/chat.php')) {
        require_once __DIR__ . '/chat.php';
        chat_apaga((int)$c['id']);
    }
    // guerra semanal: os dias que já acabaram ficam guardados antes de as partidas da conta sumirem
    if (is_file(__DIR__ . '/guerra.php')) {
        require_once __DIR__ . '/guerra.php';
        guerra_guarda();
        guerra_apaga((int)$c['id']);
    }
    if (is_file(__DIR__ . '/pelotao.php')) {
        require_once __DIR__ . '/pelotao.php';
        pelotao_guarda();
    }
    // quem está em clã sai dele (o líder passa a liderança; o último a sair acaba com o clã)
    if (is_file(__DIR__ . '/cla.php')) {
        require_once __DIR__ . '/cla.php';
        cla_apaga((int)$c['id']);
    }
    // os tijolos que a pessoa pôs ficam no quartel; a lista de quem pôs perde a pessoa
    if (is_file(__DIR__ . '/quartel.php')) {
        require_once __DIR__ . '/quartel.php';
        quartel_apaga((int)$c['id']);
    }
    // os recados e as reações do mural vão embora junto
    if (is_file(__DIR__ . '/mural.php')) {
        require_once __DIR__ . '/mural.php';
        mural_apaga((int)$c['id']);
    }
    // o quartel do modo base, os bilhetes e as lutas em que a pessoa esteve
    if (is_file(__DIR__ . '/base.php')) {
        require_once __DIR__ . '/base.php';
        base_apaga((int)$c['id']);
    }
    // a marca de admin (se a conta tinha) vai embora junto
    if (is_file(__DIR__ . '/admin.php')) {
        require_once __DIR__ . '/admin.php';
        admin_apaga((int)$c['id']);
    }
    faz('DELETE FROM sessoes WHERE conta_id=?', [$c['id']]);
    faz('DELETE FROM partidas WHERE conta_id=?', [$c['id']]);
    faz('DELETE FROM tarefas WHERE conta_id=?', [$c['id']]);
    faz("DELETE FROM limites WHERE chave LIKE 'ep%:c' || ?", [$c['id']]);
    faz('DELETE FROM contas WHERE id=?', [$c['id']]);
    if ($c['militar_id'] && faz("DELETE FROM militares WHERE id=? AND origem='jogo'", [$c['militar_id']])) {
        gera();
    }
}

// transferência: o que vale agora para a conta. preco: 0 (grátis) ou TRANSF_PRECO; gratis_em: quando volta a ser grátis;
// pode_em: quando pode se transferir de novo; comando_em: até quando fica sem comandar. Horas em milissegundos; 0 = já vale
function transfDe(array $c): array
{
    $t = agora();
    $g = (int)($c['transf_gratis'] ?? 0);
    $u = (int)($c['transf'] ?? 0);
    $gratis = $g <= 0 || $t >= $g + TRANSF_DIAS * 86400;
    return ['preco' => $gratis ? 0 : TRANSF_PRECO, 'gratis_em' => $gratis ? 0 : ($g + TRANSF_DIAS * 86400) * 1000,
        'pode_em' => $u > 0 && $t < $u + TRANSF_ESPERA ? ($u + TRANSF_ESPERA) * 1000 : 0,
        'comando_em' => $u > 0 && $t < $u + TRANSF_CMD * 86400 ? ($u + TRANSF_CMD * 86400) * 1000 : 0];
}
// onde a pessoa está (cidade e estado): o lugar do militar, se ele tem cidade; senão, o da conta
function lugarDe(array $c): array
{
    $m = $c['militar_id'] ? um('SELECT cidade, uf FROM militares WHERE id=?', [$c['militar_id']]) : null;
    return $m && $m['cidade'] !== '' ? [(string)$m['cidade'], (string)$m['uf']] : [(string)$c['cidade'], (string)$c['uf']];
}
// nome que os outros jogadores veem (ranking e chat): o @ só de quem já teve o @ confirmado. Os outros aparecem com o
// apelido, sem @, para ninguém se passar por dono de um @ que ainda não provou ser dele
function apelidoDaConta(array $c): string
{
    static $visto = [];
    $id = (int)$c['id'];
    if (array_key_exists('apelido', $c)) {
        $ap = (string)$c['apelido'];
    } else {
        // quem chama sem a coluna do apelido (uma lista do chat, por exemplo): lê uma vez só por conta
        if (!isset($visto[$id])) {
            $visto[$id] = (string)(um('SELECT apelido FROM contas WHERE id=?', [$id])['apelido'] ?? '');
        }
        $ap = $visto[$id];
    }
    return $ap !== '' ? $ap : 'Recruta ' . (1000 + $id);
}
function nomeDe(array $c): string
{
    return $c['estado'] === 'ativa' && (string)($c['arroba'] ?? '') !== '' ? '@' . $c['arroba'] : apelidoDaConta($c);
}

/* ---------- pedido ---------- */
$a = is_string($_GET['a'] ?? null) ? $_GET['a'] : '';
$maximo = $a === 'liberar' ? 400000 : 20000;
$bruto = (string)file_get_contents('php://input', false, null, 0, $maximo + 1);
if (strlen($bruto) > $maximo) {
    erro('grande', 'Pedido grande demais.');
}
if ($bruto !== '') {
    $CORPO = json_decode($bruto, true);
    if (!is_array($CORPO)) {
        erro('pedido', 'Pedido inválido.');
    }
}
$B = $CORPO;
if ($a !== 'importar' && $a !== 'tarefa' && ($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
    erro('pedido', 'Pedido inválido.');
}
db();
// o ataque de quarta-feira aos quartéis: a primeira visita a partir da 0h da quinta fecha a conta (quartel.php). Nos outros dias, só esta leitura
if (is_file(__DIR__ . '/quartel.php')) {
    $q = meta('quartel_ataque');
    if ($q === '' || agora() >= strtotime($q . ' +8 days')) {
        require_once __DIR__ . '/quartel.php';
        quartel_apura(agora());
    }
}

// o ranking e o chat moram em arquivos próprios (ranking.php e chat.php), que só funcionam chamados daqui
if ($a === 'ranking' && is_file(__DIR__ . '/ranking.php')) {
    require_once __DIR__ . '/ranking.php';
    ranking_pedido($B);
}
if (strncmp($a, 'chat_', 5) === 0 && is_file(__DIR__ . '/chat.php')) {
    require_once __DIR__ . '/chat.php';
    chat_pedido($a, $B);
}
// a guerra semanal entre os estados também (guerra.php)
if (($a === 'guerra' || $a === 'guerra_apura' || $a === 'guerra_desafio') && is_file(__DIR__ . '/guerra.php')) {
    require_once __DIR__ . '/guerra.php';
    guerra_pedido($a, $B);
}
// e os pelotões, cada cidade um (pelotao.php)
if ($a === 'pelotao' && is_file(__DIR__ . '/pelotao.php')) {
    require_once __DIR__ . '/pelotao.php';
    pelotao_pedido($B);
}
// e os clãs, criados pelos jogadores (cla.php)
if (($a === 'cla' || strncmp($a, 'cla_', 4) === 0) && is_file(__DIR__ . '/cla.php')) {
    require_once __DIR__ . '/cla.php';
    cla_pedido($a, $B);
}
// e as parcerias entre pelotões (parceria.php)
if (($a === 'parceria' || strncmp($a, 'parceria_', 9) === 0) && is_file(__DIR__ . '/parceria.php')) {
    require_once __DIR__ . '/parceria.php';
    parc_pedido($a, $B);
}
// e as alianças entre os exércitos dos estados (o mesmo arquivo, com o estado inteiro de cada lado)
if (($a === 'alianca' || strncmp($a, 'alianca_', 8) === 0) && is_file(__DIR__ . '/parceria.php')) {
    require_once __DIR__ . '/parceria.php';
    parc_pedido($a, $B, 'alianca', 'e');
}
// e os quartéis das cidades, erguidos com tijolos (quartel.php)
if (($a === 'quartel' || strncmp($a, 'quartel_', 8) === 0) && is_file(__DIR__ . '/quartel.php')) {
    require_once __DIR__ . '/quartel.php';
    quartel_pedido($a, $B);
}
// e o modo base: cada militar com o seu quartel (base.php)
if (strncmp($a, 'base_', 5) === 0 && is_file(__DIR__ . '/base.php')) {
    require_once __DIR__ . '/base.php';
    base_pedido($a, $B);
}
// e o mural de frases prontas, com reações e o grito de guerra do pelotão (mural.php)
if (($a === 'mural' || strncmp($a, 'mural_', 6) === 0) && is_file(__DIR__ . '/mural.php')) {
    require_once __DIR__ . '/mural.php';
    mural_pedido($a, $B);
}

// o painel de admin, só leitura (admin.php): só para a conta marcada como admin
if (($a === 'admin' || $a === 'admin_marca') && is_file(__DIR__ . '/admin.php')) {
    require_once __DIR__ . '/admin.php';
    admin_pedido($a, $B);
}

switch ($a) {
    case 'apelido_sugere':
        // o botão "Sugerir" do cadastro: um "Recruta NNNN" que ainda está livre
        limite('sugere:' . ip(), 120, 600);
        sai(['ok' => true, 'apelido' => apelidoNovo()]);

    case 'criar':
        // conta nova: joga na hora com um apelido (o que a pessoa escolheu ou um "Recruta NNNN"). O @ do Instagram é
        // pedido depois, dentro do jogo, e só vale com o código conferido no direct.
        $quer = trim(is_string($B['apelido'] ?? null) ? $B['apelido'] : '');
        // página aberta antes da troca ainda manda o @ no cadastro (e não manda apelido): vale como pedido de @, com código
        $velho = !array_key_exists('apelido', $B) && is_string($B['arroba'] ?? null) && trim($B['arroba']) !== '' ? arrobaDe($B['arroba']) : '';
        $email = emailDe($B['email'] ?? '');
        if ($quer !== '') {
            // o cadastro da própria pessoa que ficou a meio caminho não segura o apelido contra ela
            $meio = um("SELECT id FROM contas WHERE email_chave=? AND estado='codigo'", [mb_strtolower($email)]);
            apelidoDe($quer, $meio ? (int)$meio['id'] : 0);
        }
        $senha = senhaDe($B['senha'] ?? '');
        $cid = cidadeDe($B['cidade'] ?? '', $B['uf'] ?? '');
        limite('criar:' . ip(), 40, 3600);
        tranca();
        faz("DELETE FROM contas WHERE estado='codigo' AND criado<?", [time() - 86400]);
        $ek = mb_strtolower($email);
        $ja = um('SELECT * FROM contas WHERE email_chave=?', [$ek]);
        if ($ja && $ja['estado'] !== 'codigo') {
            erro('email', 'Esse e-mail já tem conta. Toque em "Já tenho conta" para entrar.');
        }
        if ($ja) {
            faz('DELETE FROM contas WHERE id=?', [$ja['id']]);
        }
        // conferido de novo com a porta trancada: dois cadastros ao mesmo tempo não ficam com o mesmo apelido
        $apelido = $quer !== '' ? apelidoDe($quer) : apelidoNovo();
        $pede = null;
        if ($velho !== '') {
            $res = reservado($velho);
            $pede = $res !== '' ? $res : $velho;
        }
        $de = is_string($B['de'] ?? null) && preg_match('/^[A-Za-z0-9._]{1,30}$/', $B['de']) && um('SELECT id FROM militares WHERE chave=?', [mb_strtolower($B['de'])]) ? $B['de'] : '';
        faz("INSERT INTO contas(apelido,apelido_chave,email,email_chave,senha,estado,dono_arroba,cidade,uf,lat,lon,prog,de,criado) VALUES(?,?,?,?,?,'codigo',?,?,?,?,?,?,?,?)",
            [$apelido, apelidoChave($apelido), $email, $ek, password_hash($senha, PASSWORD_DEFAULT), $pede,
                $cid[0], $cid[1], $cid[2], $cid[3], json_encode(progTrazido($B['prog'] ?? null), JSON_UNESCAPED_UNICODE), $de, time()]);
        $c = um('SELECT * FROM contas WHERE email_chave=?', [$ek]);
        $foi = mandaCodigo($c, 'conta');
        solta();
        if (!$foi) {
            anota('correio falhou (criar)');
            erro('correio', 'Não conseguimos mandar o código agora. Tente de novo em alguns minutos.');
        }
        sai(['ok' => true, 'etapa' => 'codigo', 'email' => $email, 'apelido' => $apelido]);

    case 'reenviar':
        $email = emailDe($B['email'] ?? '');
        limite('reenviar:' . ip(), 40, 3600);
        tranca();
        $c = um("SELECT * FROM contas WHERE email_chave=? AND estado='codigo'", [mb_strtolower($email)]);
        if ($c && (int)$c['cod_envio'] > time() - 60 && !($TESTE && empty($B['_limites']))) {
            erro('calma', 'Acabamos de mandar um código. Espere 1 minuto para pedir outro.');
        }
        if ($c) {
            limite('reenviar:c' . $c['id'], 4, 3600);
            mandaCodigo($c, 'conta');
        }
        solta();
        sai(['ok' => true]);

    case 'confirmar':
        $email = emailDe($B['email'] ?? '');
        limite('confirmar:' . ip(), 120, 900);
        tranca();
        $c = um("SELECT * FROM contas WHERE email_chave=? AND estado='codigo'", [mb_strtolower($email)]);
        if (!$c) {
            erro('codigo_velho', 'Esse cadastro venceu. Crie a conta de novo.');
        }
        confere($c, 'conta', is_string($B['codigo'] ?? null) ? $B['codigo'] : '');
        // e-mail confirmado: a conta já joga, com o apelido, como soldado, e recebe as 5 estrelas de boas-vindas do soldado.
        // (cadastro antigo que ficou a meio caminho com um @ pedido: o pedido continua, com o código para o direct)
        $pediu = (string)($c['dono_arroba'] ?? '') !== '' ? (string)$c['dono_arroba'] : (string)($c['arroba'] ?? '');
        faz("UPDATE contas SET estado='dono', arroba=NULL, chave=NULL, dono_arroba=?, dono_codigo=?, cod_hash=NULL, estrelas=estrelas+5 WHERE id=?",
            [$pediu !== '' ? $pediu : null, $pediu !== '' ? donoCodigo() : null, $c['id']]);
        meta('boas:' . $c['id'], '5');
        $t = sessaoNova((int)$c['id']);
        $v = ve($c);
        solta();
        sai(['ok' => true, 'tok' => $t, 'conta' => $v]);

    case 'entrar':
        $quem = trim(is_string($B['quem'] ?? null) ? $B['quem'] : '');
        $senha = is_string($B['senha'] ?? null) ? $B['senha'] : '';
        limite('entrar:' . ip(), 120, 900);
        $k = mb_strtolower(preg_replace('/^[@\x{FF20}]+/u', '', $quem));
        $c = strpos($k, '@') !== false ? um('SELECT * FROM contas WHERE email_chave=?', [$k]) : um('SELECT * FROM contas WHERE chave=?', [$k]);
        if (!$c && strpos($k, '@') === false && apelidoChave($quem) !== '') {
            // quem ainda joga com o apelido também entra por ele
            $c = um('SELECT * FROM contas WHERE apelido_chave=? AND chave IS NULL', [apelidoChave($quem)]);
        }
        if ($c) {
            limite('entrar:c' . $c['id'], 10, 900);
        }
        // sem conta, confere contra uma senha qualquer, para a resposta demorar o mesmo
        $falsa = meta('falsa');
        if ($falsa === '') {
            $falsa = meta('falsa', password_hash(bin2hex(random_bytes(16)), PASSWORD_DEFAULT));
        }
        if (!password_verify($senha, $c ? $c['senha'] : $falsa) || !$c) {
            erro('entrar', 'E-mail (ou apelido) e senha não conferem.');
        }
        if ($c['estado'] === 'codigo') {
            erro('confirmar', 'Falta confirmar o e-mail. Digite o código que mandamos.', ['email' => $c['email']]);
        }
        tranca();
        $t = sessaoNova((int)$c['id']);
        $v = ve($c);
        solta();
        sai(['ok' => true, 'tok' => $t, 'conta' => $v]);

    case 'estado':
        $c = logado();
        // tarefa do episódio que o servidor confere sozinho: quem já cumpriu (a chamada de hoje, por exemplo) ganha ao abrir a página
        $T = in_array($c['estado'], ['ativa', 'dono'], true) ? tarefa() : null;
        if ($T && $T['tipo'] !== 'senha' && !tarefaFeita($T, (int)$c['id']) && tarefaAnda($T, $c, progDe($c)) >= $T['meta']) {
            tranca();
            $J = progDe(um('SELECT * FROM contas WHERE id=?', [$c['id']]));
            if (tarefaAuto($c, $J)) {
                guardaProg((int)$c['id'], $J);
            }
            solta();
        }
        sai(['ok' => true, 'conta' => ve($c)]);

    case 'sair':
        $t = is_string($B['tok'] ?? null) ? $B['tok'] : '';
        faz('DELETE FROM sessoes WHERE tok=?', [hash('sha256', $t)]);
        sai(['ok' => true]);

    case 'trocar_apelido':
        // só enquanto joga com o apelido: depois de confirmado o @, o nome da conta é o @
        $c = logado();
        if ($c['estado'] !== 'dono') {
            erro('pedido', 'Você já joga com o seu @.');
        }
        apelidoDe($B['apelido'] ?? '', (int)$c['id']);
        if (!($TESTE && empty($B['_limites']))) {
            limite('apelido:c' . $c['id'], 5, 86400);
        }
        tranca();
        $ap = apelidoDe($B['apelido'] ?? '', (int)$c['id']);
        faz('UPDATE contas SET apelido=?, apelido_chave=? WHERE id=?', [$ap, apelidoChave($ap), $c['id']]);
        meta('ranking_cache', '');
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v]);

    case 'trocar_arroba':
        // pedir o @ do Instagram (ou trocar o @ pedido, ou desistir do pedido com arroba vazio). Todo @ passa pela prova
        // de dono: a pessoa manda o código por direct daquele perfil e a equipe confere. Até lá, joga com o apelido.
        $c = logado();
        if ($c['estado'] !== 'dono') {
            erro('pedido', 'O seu @ já está confirmado.');
        }
        if (trim(is_string($B['arroba'] ?? null) ? $B['arroba'] : '') === '') {
            faz("UPDATE contas SET dono_arroba=NULL, dono_codigo=NULL WHERE id=? AND estado='dono'", [$c['id']]);
            sai(['ok' => true, 'conta' => ve($c)]);
        }
        $arroba = arrobaDe($B['arroba'] ?? '');
        limite('arroba:c' . $c['id'], 10, 3600);
        tranca();
        // lê de novo com a porta trancada: dois pedidos ao mesmo tempo não alistam a mesma conta duas vezes
        $c = um('SELECT * FROM contas WHERE id=?', [$c['id']]);
        if (!$c || $c['estado'] !== 'dono') {
            erro('pedido', 'O seu @ já está confirmado.');
        }
        $res = reservado($arroba, (int)$c['id']);
        $alvo = $res !== '' ? $res : $arroba;
        // pediu de novo o mesmo @: o código não muda (a pessoa pode já ter mandado o primeiro por direct)
        if (mb_strtolower($alvo) !== mb_strtolower((string)$c['dono_arroba']) || (string)$c['dono_codigo'] === '') {
            faz('UPDATE contas SET dono_arroba=?, dono_codigo=? WHERE id=?', [$alvo, donoCodigo(), $c['id']]);
        }
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v]);

    case 'transferir':
        // transferência: a conta muda de cidade (e de estado, se a cidade for de outro). Leva patente, nível, estrelas e itens.
        // Os pontos já dados na semana ficam com o pelotão e o estado antigos (cada partida guarda onde foi jogada); no lugar
        // novo a contribuição da semana começa do zero, e a pessoa fica TRANSF_CMD dias sem comandar (pelotao.php)
        $c = ativa();
        $nova = cidadeDe($B['cidade'] ?? '', $B['uf'] ?? '');
        limite('transf:c' . $c['id'], 20, 3600);
        tranca();
        // lê de novo com a porta trancada: dois pedidos ao mesmo tempo não cobram duas vezes
        $c = um('SELECT * FROM contas WHERE id=?', [$c['id']]);
        if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
            erro('sessao', 'Entre de novo na sua conta.');
        }
        [$cv, $uv] = lugarDe($c);
        if ($cv === $nova[0] && $uv === $nova[1]) {
            erro('transf_igual', 'Você já serve nessa cidade.');
        }
        $T = transfDe($c);
        if ($T['pode_em'] > 0) {
            erro('transf_espera', 'Você acabou de se transferir. Veja acima quando libera a próxima.', ['transf' => $T]);
        }
        // o preço que a pessoa viu na tela: se ficou mais caro (outra aba, relógio do aparelho), o servidor não cobra de surpresa
        if (!is_int($B['preco'] ?? null) || $B['preco'] < $T['preco']) {
            erro('transf_preco', 'O preço da transferência mudou. Confira e confirme de novo.', ['transf' => $T]);
        }
        if ((int)$c['estrelas'] < $T['preco']) {
            erro('estrelas', 'A transferência custa ' . $T['preco'] . ' estrelas e você tem ' . (int)$c['estrelas'] . '.', ['transf' => $T]);
        }
        $t = agora();
        faz('UPDATE contas SET cidade=?, uf=?, lat=?, lon=?, estrelas=estrelas-?, transf=?, transf_gratis=? WHERE id=?',
            [$nova[0], $nova[1], $nova[2], $nova[3], $T['preco'], $t, $T['preco'] === 0 ? $t : (int)$c['transf_gratis'], $c['id']]);
        if ($c['militar_id']) {
            // o lugar do militar é o que vale no jogo e na lista da tropa: muda junto (e a lista do Instagram não desfaz: importa())
            faz('UPDATE militares SET cidade=?, uf=?, lat=?, lon=? WHERE id=?', [$nova[0], $nova[1], $nova[2], $nova[3], $c['militar_id']]);
            gera();
        }
        // as listas de pelotões guardadas dos 2 estados são refeitas no próximo pedido
        faz('DELETE FROM meta WHERE k IN (?,?)', ['pelotao:C:' . $uv, 'pelotao:C:' . $nova[1]]);
        meta('ranking_cache', '');
        // o clã é do estado: quem vai para outro estado sai dele (cla.php)
        if ($uv !== $nova[1] && is_file(__DIR__ . '/cla.php')) {
            require_once __DIR__ . '/cla.php';
            cla_apaga((int)$c['id']);
        }
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v, 'de' => ['cidade' => $cv, 'uf' => $uv], 'pagou' => $T['preco']]);

    case 'liberar':
        // A lista dos @ liberados (contagem/liberados.csv) chega sozinha do computador da equipe, assinada. Aqui fica só a
        // chave PÚBLICA, que confere a assinatura (pasta privada, liberar.pub); a chave que assina nunca sai daquele computador.
        // Sem assinatura certa, nada é gravado: quem só conhece o próprio código não consegue liberar a si mesmo.
        $csv = is_string($B['csv'] ?? null) ? $B['csv'] : '';
        $qd = is_int($B['quando'] ?? null) ? $B['quando'] : 0;
        $as = base64_decode(is_string($B['assinatura'] ?? null) ? $B['assinatura'] : '', true);
        $pub = (string)@file_get_contents($PRIV . '/liberar.pub');
        if ($pub === '' || !function_exists('openssl_verify')) {
            limite('liberar:' . ip(), 30, 600);
            erro('liberar', 'O envio automático está desligado.');
        }
        if (!is_string($as) || $as === '' || abs(time() - $qd) > 600 || @openssl_verify("tropa-liberar\n" . $qd . "\n" . $csv, $as, $pub, OPENSSL_ALGO_SHA256) !== 1) {
            // o limite por endereço só conta envio recusado: quem assina certo não fica preso atrás das tentativas de estranhos
            limite('liberar:' . ip(), 30, 600);
            erro('liberar', 'Envio recusado.');
        }
        foreach (preg_split('/\R/', $csv) as $l) {
            if ($l !== '' && !preg_match('/^[@A-Za-z0-9._ ;,-]{1,80}$/', $l)) {
                erro('liberar', 'A lista tem uma linha errada.');
            }
        }
        // um envio só vale uma vez, e só se for mais novo que o último aceito
        tranca();
        if ($qd <= (int)meta('liberar_quando')) {
            erro('liberar', 'Envio repetido.');
        }
        meta('liberar_quando', (string)$qd);
        // grava com a porta ainda trancada: dois envios ao mesmo tempo não deixam a lista mais velha no lugar
        $arq = $PRIV . '/entrada/liberados.csv';
        if (@file_put_contents($arq . '.novo', $csv, LOCK_EX) !== strlen($csv) || !@rename($arq . '.novo', $arq)) {
            anota('liberar: não gravou a lista');
            erro('servidor', 'Algo deu errado do nosso lado. Tente de novo em instantes.');
        }
        solta();
        importa(true);

    case 'presente':
        $c = ativa();
        tranca();
        $J = progDe(um('SELECT * FROM contas WHERE id=?', [$c['id']]));
        $mudou = false;
        if ($J['ult'] !== hoje()) {
            $J['seq'] = $J['ult'] === ontem() ? $J['seq'] + 1 : 1;
            $J['ult'] = hoje();
            $J['melhor'] = max($J['melhor'], $J['seq']);
            if ($J['seq'] >= 3) {
                ganha($J, 'boina');
            }
            if ($J['seq'] >= 7) {
                ganha($J, 'semana');
                ganha($J, 'moldura');
            }
            feito($J, 'chamada');
            $mudou = true;
            $tij = tijolo($c, 'pres') + (count($J['dia']['f']) >= count(MIS) ? tijolo($c, 'mis') : 0);
        }
        if (tarefaAuto($c, $J) || $mudou) {
            guardaProg((int)$c['id'], $J);
        }
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v, 'tijolos' => $tij ?? 0]);

    case 'missao':
        $c = ativa();
        $id = is_string($B['id'] ?? null) ? $B['id'] : '';
        if (!isset(MIS[$id]) || $id === 'chamada') {
            erro('pedido', 'Missão desconhecida.');
        }
        tranca();
        $J = progDe(um('SELECT * FROM contas WHERE id=?', [$c['id']]));
        $tij = 0;
        if (feito($J, $id)) {
            guardaProg((int)$c['id'], $J);
            $tij = count($J['dia']['f']) >= count(MIS) ? tijolo($c, 'mis') : 0;
        }
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v, 'tijolos' => $tij]);

    case 'avatar':
        $c = ativa();
        tranca();
        $J = progDe(um('SELECT * FROM contas WHERE id=?', [$c['id']]));
        $J['av'] = progLimpo(['av' => $B['av'] ?? null])['av'];
        guardaProg((int)$c['id'], $J);
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v]);

    case 'partida_inicio':
        $c = ativa();
        limite('partida:c' . $c['id'], 120, 3600);
        tranca();
        faz('DELETE FROM partidas WHERE fim=0 AND inicio<?', [time() - 3600]);
        $b = bin2hex(random_bytes(16));
        [$cidade, $uf] = lugarDe($c);
        $jogo = ($B['jogo'] ?? '') === 'fre' ? 'fre' : 'def';
        $ordem = ordemDe($c['militar_id'] ? (int)$c['militar_id'] : null);
        $pts = progDe($c)['pts'];
        // o quartel da cidade sobe o teto da Defesa; vale o nível de agora, o do começo da partida
        $q = [0, 0];
        if ($jogo === 'def' && is_file(__DIR__ . '/quartel.php')) {
            require_once __DIR__ . '/quartel.php';
            $q = quartel_teto($uf, $cidade);
        }
        faz('INSERT INTO partidas(conta_id,bilhete,inicio,teto,uf,jogo,cidade) VALUES(?,?,?,?,?,?,?)', [$c['id'], $b, time(), $jogo === 'fre' ? tetoFrente($ordem, $pts) : teto($ordem, $pts, $q), $uf, $jogo, $cidade]);
        solta();
        sai(['ok' => true, 'bilhete' => $b]);

    case 'partida':
        $c = ativa();
        $pontos = $B['pontos'] ?? null;
        $venceu = !empty($B['venceu']);
        tranca();
        $p = um('SELECT * FROM partidas WHERE bilhete=? AND conta_id=?', [is_string($B['bilhete'] ?? null) ? $B['bilhete'] : '', $c['id']]);
        if (!$p || (int)$p['fim'] > 0) {
            erro('partida', 'Esta partida não foi registrada. Comece outra.');
        }
        $durou = time() - (int)$p['inicio'];
        $relogio = !($TESTE && empty($B['_tempo']));
        // k: o minijogo do bilhete. Tempo mínimo de uma partida de verdade: Defesa 75 s para vencer (6 s para perder);
        // Linha de Frente 3 s para vencer (a bandeira rival pode cair cedo) e 7 s para perder ou empatar
        $k = ($p['jogo'] ?? 'def') === 'fre' ? 'fre' : 'def';
        $minimo = $k === 'fre' ? ($venceu ? 3 : 7) : ($venceu ? 75 : 6);
        if (!is_int($pontos) || $pontos < 0 || $pontos > (int)$p['teto'] || $durou > 1800 || ($relogio && $durou < $minimo)) {
            faz('DELETE FROM partidas WHERE id=?', [$p['id']]);
            solta();
            anota('partida recusada (' . $k . '): conta ' . $c['id'] . ', pontos ' . json_encode($pontos) . ', teto ' . $p['teto'] . ', durou ' . $durou . ' s');
            erro('partida', 'Esta partida não foi registrada. Comece outra.');
        }
        $J = progDe(um('SELECT * FROM contas WHERE id=?', [$c['id']]));
        // cada minijogo tem as suas 3 partidas do dia que valem pontos (5 por jogar + 5 por vencer), o seu recorde e a sua medalha
        $r = ['jogo' => $k, 'valeu' => false, 'ganhou' => 0, 'recorde' => false, 'medalha' => false, 'tarefa' => false];
        // zumbis espantados (só na Defesa): no máximo os que cabem numa partida e nos pontos dela (cada um vale 10 ou mais)
        // e os que nasceram no tempo que o servidor mediu (o aparelho não manda mais zumbis do que a partida teve)
        $cabem = $relogio ? zumbisAte($durou) : 130;
        $abates = $k === 'def' && is_int($B['abates'] ?? null) ? max(0, min(130, $cabem, intdiv($pontos, 10), $B['abates'])) : 0;
        // pontos que valem para a tarefa "pontos" e para a guerra semanal: só o que cabe no tempo que o servidor mediu.
        // Defesa perdida cedo: a parte do teto dos zumbis que já tinham nascido. Linha de Frente (75 s): os pontos de bandeira e
        // de vitória (até 45% do teto) podem vir cedo; os dos encontros (55% ou mais) crescem com o tempo da partida
        if ($k === 'fre') {
            $prova = min($pontos, intdiv((int)$p['teto'] * (45 * 75 + 55 * ($relogio ? min(75, $durou + 2) : 75)), 7500));
        } else {
            $prova = !$venceu ? min($pontos, intdiv((int)$p['teto'] * min(121, $cabem), 121)) : $pontos;
        }
        $J[$k]['tot']++;
        if ($k === 'fre' && $venceu) {
            $J['fre']['vit']++;
        }
        if ($J[$k]['n'] < VALEM) {
            $J[$k]['n']++;
            $r['valeu'] = true;
            $r['ganhou'] = 5 + ($venceu ? 5 : 0);
            $J['pts'] += $r['ganhou'];
        }
        if ($pontos > $J[$k]['rec']) {
            $J[$k]['rec'] = $pontos;
            $r['recorde'] = true;
        }
        $med = $k === 'fre' ? 'frente' : 'defensor';
        if ($venceu && !isset($J['med'][$med])) {
            ganha($J, $med);
            $r['medalha'] = true;
        }
        faz('UPDATE partidas SET fim=?, dia=?, pontos=?, venceu=?, valeu=?, abates=?, prova=? WHERE id=?', [time(), hoje(), $pontos, $venceu ? 1 : 0, $r['valeu'] ? 1 : 0, $abates, $prova, $p['id']]);
        $r['tijolos'] = $r['valeu'] ? tijolo($c, 'part') : 0;
        $r['tarefa'] = tarefaAuto($c, $J);
        guardaProg((int)$c['id'], $J);
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v, 'partida' => $r]);

    case 'tarefa_senha':
        // senha do episódio: vale 1 vez por conta; 5 erradas travam por 10 minutos
        $c = ativa();
        limite('ep:' . ip(), 600, 600);
        $T = tarefa();
        if (!$T || $T['tipo'] !== 'senha') {
            erro('tarefa', 'Esta tarefa já terminou.');
        }
        if (tarefaFeita($T, (int)$c['id'])) {
            sai(['ok' => true, 'conta' => ve($c)]);
        }
        $dig = senhaEp(is_string($B['senha'] ?? null) ? $B['senha'] : '');
        if (strlen($dig) < 3 || strlen($dig) > 30) {
            erro('senha_ep', 'Digite a senha do vídeo.');
        }
        // a tentativa é anotada ANTES de conferir, com o banco trancado: pedidos ao mesmo tempo não passam de 5 palpites
        $ch = 'ep' . $T['ep'] . ':c' . $c['id'];
        tranca();
        $t = agora();
        $l = um('SELECT n, ate FROM limites WHERE chave=?', [$ch]);
        $viva = $l && (int)$l['ate'] > $t;
        if ($viva && (int)$l['n'] >= 5) {
            solta();
            $e = (int)$l['ate'] - $t;
            erro('trava', 'Muitas tentativas erradas. Tente de novo em ' . (int)ceil($e / 60) . ' min.', ['espera' => $e]);
        }
        $n = $viva ? (int)$l['n'] + 1 : 1;
        faz('INSERT INTO limites(chave,n,ate) VALUES(?,?,?) ON CONFLICT(chave) DO UPDATE SET n=excluded.n, ate=excluded.ate', [$ch, $n, $n === 1 || $n >= 5 ? $t + 600 : (int)$l['ate']]);
        solta();
        if (!hash_equals($T['senha']['hash'], hash_pbkdf2('sha256', $dig, (string)hex2bin($T['senha']['sal']), $T['senha']['voltas'], 64))) {
            $resta = max(0, 5 - $n);
            erro('senha_ep', 'Senha errada. ' . ($resta > 1 ? 'Confira no vídeo: restam ' . $resta . ' tentativas.' : ($resta === 1 ? 'Confira no vídeo: resta 1 tentativa.' : 'Tente de novo em 10 min.')), ['resta' => $resta] + ($resta ? [] : ['espera' => 600]));
        }
        tranca();
        faz('DELETE FROM limites WHERE chave=?', [$ch]);
        $J = progDe(um('SELECT * FROM contas WHERE id=?', [$c['id']]));
        if (tarefaCumpre($T, $c, $J)) {
            guardaProg((int)$c['id'], $J);
        }
        $v = ve($c);
        solta();
        sai(['ok' => true, 'conta' => $v]);

    case 'tarefa':
        // consulta aberta (sem conta): só números. Antes das 20h não diz qual é a tarefa, só que há uma marcada
        limite('tarefa:' . ip(), 300, 600);
        $A = tarefaArq();
        if (!$A) {
            sai(['ok' => true, 'tarefa' => null]);
        }
        if (!empty($A['ruim'])) {
            sai(['ok' => true, 'tarefa' => null, 'arquivo' => 'erro']);
        }
        $T = tarefa();
        $prox = null;
        $ult = null;
        foreach ($A['fila'] as $x) {
            if ($x['ini'] > agora()) {
                $prox = $prox ?: $x;
            } elseif ($x['fim'] <= agora()) {
                $ult = $x;
            }
        }
        // a próxima marcada: só o episódio e o dia, nunca o tipo
        $marcada = $prox ? ['arquivo' => 'marcada', 'ep' => $prox['ep'], 'dia' => $prox['dia']] : [];
        $T = $T ?: ($prox ? null : $ult);
        if (!$T) {
            sai(['ok' => true, 'tarefa' => null] + $marcada);
        }
        sai(['ok' => true, 'tarefa' => ['ep' => $T['ep'], 'dia' => $T['dia'], 'tipo' => $T['tipo'], 'meta' => $T['meta'], 'jogo' => $T['jogo'], 'aberta' => agora() < $T['fim'], 'ate' => $T['fim'] * 1000,
            'cumpriram' => (int)um('SELECT COUNT(*) n FROM tarefas WHERE episodio=?', [$T['ep']])['n'], 'coletiva' => $T['coletiva']]] + $marcada);

    case 'esqueci':
        $email = emailDe($B['email'] ?? '');
        limite('esqueci:' . ip(), 30, 3600);
        tranca();
        $c = um("SELECT * FROM contas WHERE email_chave=? AND estado<>'codigo'", [mb_strtolower($email)]);
        if ($c && ((int)$c['cod_envio'] <= time() - 60 || ($TESTE && empty($B['_limites'])))) {
            limite('esqueci:c' . $c['id'], 4, 3600);
            mandaCodigo($c, 'senha');
        }
        solta();
        // a resposta é a mesma com ou sem conta, para ninguém descobrir quem tem cadastro
        sai(['ok' => true]);

    case 'nova_senha':
        $email = emailDe($B['email'] ?? '');
        $senha = senhaDe($B['senha'] ?? '');
        limite('nova:' . ip(), 120, 900);
        tranca();
        $c = um("SELECT * FROM contas WHERE email_chave=? AND estado<>'codigo'", [mb_strtolower($email)]);
        if (!$c) {
            erro('codigo_velho', 'Esse código venceu. Peça um código novo.');
        }
        confere($c, 'senha', is_string($B['codigo'] ?? null) ? $B['codigo'] : '');
        faz('UPDATE contas SET senha=?, cod_hash=NULL WHERE id=?', [password_hash($senha, PASSWORD_DEFAULT), $c['id']]);
        faz('DELETE FROM sessoes WHERE conta_id=?', [$c['id']]);
        $t = sessaoNova((int)$c['id']);
        $v = ve($c);
        solta();
        correio($c['email'], 'Sua senha da Tropa do Bizu foi trocada', 'A senha da sua conta na Tropa do Bizu foi trocada agora. Se não foi você, toque em "Esqueci a senha" na página e crie outra.');
        sai(['ok' => true, 'tok' => $t, 'conta' => $v]);

    case 'trocar_senha':
        $c = logado();
        limite('senha:c' . $c['id'], 10, 900);
        if (!password_verify(is_string($B['senha'] ?? null) ? $B['senha'] : '', $c['senha'])) {
            erro('senha_atual', 'A senha atual não confere.');
        }
        $nova = senhaDe($B['nova'] ?? '');
        tranca();
        faz('UPDATE contas SET senha=? WHERE id=?', [password_hash($nova, PASSWORD_DEFAULT), $c['id']]);
        faz('DELETE FROM sessoes WHERE conta_id=? AND tok<>?', [$c['id'], hash('sha256', (string)$B['tok'])]);
        solta();
        correio($c['email'], 'Sua senha da Tropa do Bizu foi trocada', 'A senha da sua conta na Tropa do Bizu foi trocada agora. Se não foi você, toque em "Esqueci a senha" na página e crie outra.');
        sai(['ok' => true]);

    case 'apagar':
        $c = logado();
        limite('apagar:c' . $c['id'], 10, 900);
        if (!password_verify(is_string($B['senha'] ?? null) ? $B['senha'] : '', $c['senha'])) {
            erro('senha_atual', 'A senha não confere.');
        }
        tranca();
        apagaConta($c);
        solta();
        sai(['ok' => true]);

    case 'importar':
        // o arquivo da moderação do chat não guarda linha com mais de 30 dias, mesmo sem denúncia nova (chat.php)
        if (is_file(__DIR__ . '/chat.php')) {
            require_once __DIR__ . '/chat.php';
            chat_poda();
        }
        importa();

    case 'teste_correio':
        // só no modo de teste: a última mensagem que "saiu" para um e-mail
        if (!$TESTE) {
            break;
        }
        $ult = null;
        foreach (@file($PRIV . '/correio.log', FILE_IGNORE_NEW_LINES) ?: [] as $l) {
            $m = json_decode($l, true);
            if ($m && mb_strtolower($m['para']) === mb_strtolower((string)($B['email'] ?? ''))) {
                $ult = $m;
            }
        }
        sai(['ok' => (bool)$ult, 'correio' => $ult]);

    case 'teste_prog':
        // só no modo de teste: põe o progresso da conta num ponto conhecido
        if (!$TESTE) {
            break;
        }
        $c = logado();
        guardaProg((int)$c['id'], progLimpo($B['prog'] ?? null));
        sai(['ok' => true, 'conta' => ve($c)]);
}
erro('pedido', 'Pedido inválido.');

/* ---------- lista do Instagram (entrada/instagram.json) e @ liberados (entrada/liberados.csv) ----------
   A lista do Instagram chega à pasta privada pelo painel do servidor; a dos liberados chega pelo painel ou sozinha, assinada
   (?a=liberar). Qualquer um pode chamar ?a=importar: ela só lê esses arquivos, não aceita dado nenhum de fora e responde só
   com números. O relato com os @ fica na pasta privada. */
function importa(bool $assinado = false): void
{
    global $PRIV;
    if (!$assinado) {
        limite('importar:' . ip(), 20, 600);
    }
    $arq = $PRIV . '/entrada/instagram.json';
    $lib = $PRIV . '/entrada/liberados.csv';
    $txt = (string)@file_get_contents($arq);
    $ltx = (string)@file_get_contents($lib);
    if ($txt === '') {
        erro('importar', 'Não há lista para importar.');
    }
    // a marca leva a versão da regra da fila: trocou a regra, a mesma lista é importada de novo
    $marca = hash('sha256', "fila3\0" . $txt . "\0" . $ltx);
    if (meta('importado') === $marca) {
        sai(['ok' => true, 'nada' => true]);
    }
    $in = json_decode($txt, true);
    if (!is_array($in) || !is_int($in['total'] ?? null) || !is_array($in['linhas'] ?? null) || !$in['linhas']) {
        erro('importar', 'A lista não abriu.');
    }
    $linhas = $in['linhas'];
    $vistos = [];
    foreach ($linhas as $l) {
        if (!is_array($l) || (count($l) !== 7 && (count($l) !== 8 || !in_array($l[7], ['comentario', 'seguidor'], true))) || !is_int($l[0]) || !is_string($l[1]) || !preg_match('/^[A-Za-z0-9._]{1,30}$/', $l[1]) || !is_string($l[2]) || !is_string($l[3]) || !preg_match($l[2] === '' ? '/^([A-Z]{2})?$/' : '/^[A-Z]{2}$/', $l[3])
            || ($l[2] !== '' && (!is_numeric($l[4]) || !is_numeric($l[5]))) || isset($vistos[mb_strtolower($l[1])])) {
            erro('importar', 'A lista tem uma linha errada.');
        }
        $vistos[mb_strtolower($l[1])] = true;
    }
    usort($linhas, function ($a, $b) {
        return $a[0] <=> $b[0];
    });
    tranca();
    $antes = (int)um("SELECT COUNT(*) n FROM militares WHERE origem='ig'")['n'];
    if ($antes > 0 && count($linhas) < $antes - max(5, (int)floor($antes * .2))) {
        erro('importar', 'A lista encolheu demais. Nada foi mudado.');
    }
    $r = ['novos' => 0, 'mudados' => 0, 'saidos' => 0, 'conflitos' => 0, 'liberados' => 0, 'recusados' => 0];
    $subiu = [];
    $pede = [];
    // quem já entrou pela lista do Instagram antes de existir esta anotação: fica anotado o que recebeu de boas-vindas
    foreach (todos("SELECT c.id, c.militar_id FROM contas c JOIN militares m ON m.id=c.militar_id LEFT JOIN meta t ON t.k='boas:'||c.id WHERE c.estado='ativa' AND m.origem='ig' AND t.k IS NULL") as $c) {
        $o = ordemDe((int)$c['militar_id']);
        meta('boas:' . $c['id'], (string)($o > 0 ? (BOAS[intdiv($o - 1, 300)] ?? 5) : 5));
    }
    // os códigos que a equipe conferiu no direct: @ (minúsculo) => códigos
    $provou = [];
    foreach (preg_split('/\R/', $ltx) as $l) {
        $p = array_map('trim', explode(';', str_replace(',', ';', $l)));
        if (count($p) >= 2 && preg_match('/^BIZU-[A-Z0-9]{6}$/', strtoupper($p[1]))) {
            $provou[mb_strtolower(ltrim($p[0], '@'))][] = strtoupper($p[1]);
        }
    }
    $rel = ['Importação de ' . date('d/m/Y H:i:s'), 'Lista: ' . count($linhas) . ' linhas, total de seguidores ' . $in['total']];
    foreach ($linhas as $l) {
        [$o, $arroba, $cidade, $uf, $lat, $lon, $mostrar] = $l;
        $fonte = (string)($l[7] ?? '');
        $k = mb_strtolower($arroba);
        $m = um('SELECT * FROM militares WHERE chave=?', [$k]);
        if ($m && $m['origem'] === 'jogo') {
            // o @ já é de uma conta do jogo. A pessoa vê um código na tela e manda por direct; conferido, a linha dela passa
            // a ser a do Instagram e ela entra na fila pelo comentário. Até lá, fica como está.
            $cc = um("SELECT * FROM contas WHERE militar_id=? AND estado='ativa'", [$m['id']]);
            if ($cc && (((string)$cc['dono_codigo'] !== '' && in_array((string)$cc['dono_codigo'], $provou[$k] ?? [], true)) || meta('provou:' . $cc['id']) === $k)) {
                faz("UPDATE militares SET origem='ig' WHERE id=?", [$m['id']]);
                faz('UPDATE contas SET dono_arroba=NULL, dono_codigo=NULL WHERE id=?', [$cc['id']]);
                $m['origem'] = 'ig';
                $subiu[] = [(int)$cc['id'], (int)$m['id']];
                $r['liberados']++;
                $rel[] = 'LIBERADO: @' . $arroba . ' (conta do jogo que provou ser dona do @)';
            } else {
                if ($fonte === 'seguidor') {
                    // só segue o perfil: é soldado do mesmo jeito, não há o que provar
                    continue;
                }
                if ($cc) {
                    // o código, uma vez dado, não muda (a pessoa pode já ter mandado por direct)
                    if ((string)$cc['dono_codigo'] === '' || (string)$cc['dono_arroba'] === '') {
                        $cc['dono_codigo'] = (string)$cc['dono_codigo'] !== '' ? (string)$cc['dono_codigo'] : donoCodigo();
                        faz('UPDATE contas SET dono_arroba=?, dono_codigo=? WHERE id=?', [$arroba, $cc['dono_codigo'], $cc['id']]);
                    }
                    $pede[(int)$cc['id']] = true;
                }
                $r['conflitos']++;
                $rel[] = 'CONFLITO: @' . $arroba . ' comentou no Instagram, mas esse @ já é de uma conta do jogo. ' . ($cc ? 'Deve mandar ' . $cc['dono_codigo'] . ' por direct.' : 'Ficou como está.');
                continue;
            }
        }
        $tem = $cidade !== '';
        if ($m) {
            // sem cidade no Instagram, mas a pessoa já disse a cidade na conta do jogo: vale a da conta
            // e quem se transferiu pelo jogo fica onde escolheu: o comentário antigo no Instagram não desfaz a transferência
            $ct = $m['cidade'] !== '' ? um("SELECT transf FROM contas WHERE militar_id=? AND estado='ativa'", [$m['id']]) : null;
            if ($ct && (!$tem || (int)$ct['transf'] > 0)) {
                $cidade = $m['cidade'];
                $uf = $m['uf'];
                $lat = $m['lat'];
                $lon = $m['lon'];
                $tem = true;
            }
            $igual = $m['arroba'] === $arroba && ($fonte === '' || $m['fonte'] === $fonte) && $m['cidade'] === $cidade && $m['uf'] === $uf && (int)$m['mostrar'] === ($mostrar ? 1 : 0) && (!$tem || ((float)$m['lat'] === (float)$lat && (float)$m['lon'] === (float)$lon));
            if (!$igual) {
                faz('UPDATE militares SET arroba=?, cidade=?, uf=?, lat=?, lon=?, mostrar=?, fonte=? WHERE id=?', [$arroba, $cidade, $uf, $tem ? (float)$lat : null, $tem ? (float)$lon : null, $mostrar ? 1 : 0, $fonte !== '' ? $fonte : $m['fonte'], $m['id']]);
                $r['mudados']++;
            }
            continue;
        }
        // cadastro ainda sem confirmar o e-mail que tinha pego este nome: passa a ter de provar que é dono
        faz("UPDATE contas SET dono_arroba=?, arroba=NULL, chave=NULL WHERE chave=? AND estado='codigo'", [$arroba, $k]);
        $seq = (int)um('SELECT COALESCE(MAX(seq),0)+1 n FROM militares')['n'];
        faz("INSERT INTO militares(arroba,chave,origem,cidade,uf,lat,lon,seq,mostrar,criado,fonte) VALUES(?,?,'ig',?,?,?,?,?,?,?,?)", [$arroba, $k, $cidade, $uf, $tem ? (float)$lat : null, $tem ? (float)$lon : null, $seq, $mostrar ? 1 : 0, time(), $fonte]);
        $r['novos']++;
    }
    // código de dono que não serve mais (o @ saiu da lista ou agora só segue o perfil): some da tela da conta, mas fica guardado
    foreach (todos("SELECT id FROM contas WHERE estado='ativa' AND dono_arroba IS NOT NULL AND dono_codigo IS NOT NULL") as $c) {
        if (!isset($pede[(int)$c['id']])) {
            faz('UPDATE contas SET dono_arroba=NULL WHERE id=?', [$c['id']]);
        }
    }
    // quem saiu da lista do Instagram: sai daqui também; se tem conta, continua como militar do jogo
    foreach (todos("SELECT * FROM militares WHERE origem='ig'") as $m) {
        if (isset($vistos[$m['chave']])) {
            continue;
        }
        $c = um("SELECT * FROM contas WHERE militar_id=? AND estado='ativa'", [$m['id']]);
        if ($c) {
            faz("UPDATE militares SET origem='jogo', mostrar=1, cidade=?, uf=?, lat=?, lon=? WHERE id=?", $m['cidade'] !== '' ? [$m['cidade'], $m['uf'], $m['lat'], $m['lon'], $m['id']] : [$c['cidade'], $c['uf'], $c['lat'], $c['lon'], $m['id']]);
        } else {
            faz('DELETE FROM militares WHERE id=?', [$m['id']]);
        }
        $r['saidos']++;
        $rel[] = 'SAIU: @' . $m['arroba'] . ($c ? ' (tem conta: continua como militar do jogo)' : '');
    }
    // o número de quem já entrou não muda: gente nova vai para o fim da fila. Só quando a lista pede ("reordenar": true)
    // os @ do Instagram são postos na ordem da coluna ordem (a do comentário); as contas do jogo ficam onde entraram.
    $ig = ($in['reordenar'] ?? false) === true ? todos("SELECT id, chave, seq FROM militares WHERE origem='ig' ORDER BY seq") : [];
    $vagas = array_column($ig, 'seq');
    $pos = [];
    foreach ($linhas as $i => $l) {
        $pos[mb_strtolower($l[1])] = $i;
    }
    usort($ig, function ($a, $b) use ($pos) {
        return ($pos[$a['chave']] ?? PHP_INT_MAX) <=> ($pos[$b['chave']] ?? PHP_INT_MAX) ?: $a['seq'] <=> $b['seq'];
    });
    $muda = [];
    foreach ($ig as $i => $m) {
        if ((int)$m['seq'] !== (int)$vagas[$i]) {
            $muda[(int)$m['id']] = (int)$vagas[$i];
        }
    }
    foreach ($muda as $id => $s) {
        faz('UPDATE militares SET seq=? WHERE id=?', [-$id, $id]);
    }
    foreach ($muda as $id => $s) {
        faz('UPDATE militares SET seq=? WHERE id=?', [$s, $id]);
    }
    $r['reordenados'] = count($muda);
    // fila das patentes: entra quem passou a ter direito (primeiro os da lista com cidade, na ordem dela). Com "reordenar",
    // os que têm a cidade no comentário trocam de lugar entre si para ficar na ordem da lista; quem escolheu a cidade no jogo
    // fica no lugar em que entrou (o fim da fila naquele dia).
    $doCom = [];
    foreach ($linhas as $l) {
        if ($l[2] !== '') {
            $doCom[mb_strtolower($l[1])] = true;
        }
    }
    fila($doCom);
    if (($in['reordenar'] ?? false) === true) {
        $fl = array_values(array_filter(todos('SELECT id, chave, alist FROM militares WHERE alist>0 ORDER BY alist'), function ($m) use ($doCom) {
            return isset($doCom[$m['chave']]);
        }));
        $vagas = array_column($fl, 'alist');
        usort($fl, function ($a, $b) use ($pos) {
            return $pos[$a['chave']] <=> $pos[$b['chave']];
        });
        foreach ($fl as $i => $m) {
            if ((int)$m['alist'] !== (int)$vagas[$i]) {
                faz('UPDATE militares SET alist=? WHERE id=?', [(int)$vagas[$i], $m['id']]);
                $r['reordenados']++;
            }
        }
    }
    // conta do jogo que provou ser dona do @ e ganhou número: recebe a diferença das estrelas de boas-vindas (já tinha as 5 de soldado)
    foreach ($subiu as [$cid, $mid]) {
        $o = ordemDe($mid);
        $alvo = $o > 0 ? (BOAS[intdiv($o - 1, 300)] ?? 5) : 5;
        $ja = max(5, (int)meta('boas:' . $cid));   // o que a conta já recebeu de boas-vindas: sair da lista e voltar não paga de novo
        if ($alvo > $ja) {
            faz('UPDATE contas SET estrelas=estrelas+? WHERE id=?', [$alvo - $ja, $cid]);
            meta('boas:' . $cid, (string)$alvo);
        }
    }
    // @ liberados pela equipe: "arroba;codigo" (o código que a pessoa mandou por direct)
    foreach (preg_split('/\R/', $ltx) as $l) {
        $p = array_map('trim', explode(';', str_replace(',', ';', $l)));
        if (count($p) < 2 || !preg_match('/^BIZU-[A-Z0-9]{6}$/', strtoupper($p[1]))) {
            continue;
        }
        $arroba = ltrim($p[0], '@');
        $c = um("SELECT * FROM contas WHERE estado='dono' AND dono_codigo=? AND lower(dono_arroba)=?", [strtoupper($p[1]), mb_strtolower($arroba)]);
        if (!$c) {
            continue;
        }
        $m = um('SELECT * FROM militares WHERE chave=?', [mb_strtolower($arroba)]);
        if (arrobaTomado($arroba)) {
            $r['recusados']++;
            $rel[] = 'NÃO LIBERADO: @' . $arroba . ' (já tem dono ou está fora de uso na lista)';
            continue;
        }
        if ($m) {
            alista($c, (string)$m['arroba'], $m);
        } else {
            // o @ não está na lista do Instagram: a pessoa provou pelo direct que é dona e entra como militar do jogo (soldado).
            // Fica anotado que provou: se o @ aparecer depois na lista, a linha dela passa a ser a do Instagram sem novo código
            alista($c, (string)$c['dono_arroba']);
            meta('provou:' . $c['id'], mb_strtolower($arroba));
        }
        $r['liberados']++;
        $rel[] = 'LIBERADO: @' . ($m ? $m['arroba'] : $c['dono_arroba'] . ' (fora da lista: entra como militar do jogo)');
    }
    meta('ig_total', (string)$in['total']);
    meta('proxima', is_string($in['proxima'] ?? null) && preg_match('/^\d{4}-\d\d-\d\dT\d\d:\d\d:00-03:00$/', $in['proxima']) ? $in['proxima'] : '');
    meta('importado', $marca);
    $d = gera();
    $r['pedindo'] = (int)um("SELECT COUNT(*) n FROM contas WHERE estado='dono' AND dono_arroba IS NOT NULL AND dono_codigo IS NOT NULL")['n'];
    foreach (todos("SELECT dono_arroba, dono_codigo FROM contas WHERE estado='dono' AND dono_arroba IS NOT NULL AND dono_codigo IS NOT NULL ORDER BY id") as $c) {
        $rel[] = 'PEDINDO O @: @' . $c['dono_arroba'] . ' deve mandar ' . $c['dono_codigo'] . ' por direct';
    }
    solta();
    $rel[] = 'Resultado: ' . json_encode($r);
    @file_put_contents($PRIV . '/relatorios/importar-' . date('Ymd-His') . '.txt', implode("\n", $rel) . "\n");
    @file_put_contents($PRIV . '/relatorios/ultimo.txt', implode("\n", $rel) . "\n");
    sai(['ok' => true] + $r + ['total' => $d['total'], 'alistados' => $d['alistados'], 'atualizado' => $d['atualizado']]);
}
