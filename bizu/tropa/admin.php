<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Painel de admin (22/12/2026). Este arquivo só funciona chamado pelo api.php (/tropa/api.php?a=admin): sozinho responde 404.
   SÓ LEITURA: mostra números do jogo (contas, partidas, ranking, guerra, pelotões, tarefa, chat, lista da chamada) para a
   conta marcada como admin no banco (tabela admin_contas). Não há nenhuma ação que mude conta, partida, chat ou lista.
   O que este arquivo grava é só o registro de quem abriu o painel (admin_acessos) e a marca de admin (admin_marca).
   Quem é admin: a marca entra por um pedido ASSINADO pelo computador da equipe (a mesma chave do envio dos liberados:
   aqui fica só a chave pública, liberar.pub, na pasta privada). Sem assinatura certa ninguém vira admin; saber o endereço
   da página não adianta nada. A marca vale para a conta exata (id + data de criação): some com a conta apagada.
   Nunca sai daqui: senha, código de sessão, código de e-mail, código de dono, @ pedido à espera, texto de mensagem do chat.
   O e-mail sai sempre mascarado ("ab***@g***.com"). */

const ADMIN_DIAS = 14;      // dias das tabelas "por dia"
const ADMIN_ULTIMAS = 100;  // contas na tabela "Últimas contas"
const ADMIN_TOP = 20;       // linhas dos "top"
const ADMIN_REGISTRO = 500; // aberturas guardadas no registro de acessos
const ADMIN_NEGADOS = 200;  // recusas guardadas (à parte: uma enxurrada de recusas não apaga o resto do registro)
const ADMIN_JOGOS = ['def' => 'Defesa do Quartel', 'fre' => 'Linha de Frente'];

function admin_banco(): void
{
    if (meta('admin_v') === '1') {
        return;
    }
    $d = db();
    $d->exec('CREATE TABLE IF NOT EXISTS admin_contas(conta_id INTEGER PRIMARY KEY, criado INTEGER NOT NULL, desde INTEGER NOT NULL)');
    $d->exec('CREATE TABLE IF NOT EXISTS admin_acessos(id INTEGER PRIMARY KEY AUTOINCREMENT, conta_id INTEGER NOT NULL, nome TEXT NOT NULL, t INTEGER NOT NULL, acao TEXT NOT NULL)');
    meta('admin_v', '1');
}
// a conta é admin? A marca guarda a data de criação da conta: um id reaproveitado por outra conta não herda o acesso
function admin_e(array $c): bool
{
    if ($c['estado'] !== 'ativa' && $c['estado'] !== 'dono') {
        return false;
    }
    $a = um('SELECT criado FROM admin_contas WHERE conta_id=?', [$c['id']]);
    return $a !== null && (int)$a['criado'] === (int)$c['criado'];
}
// chamado quando a conta é apagada: a marca vai embora e o registro deixa de dizer o nome dela
function admin_apaga(int $conta): void
{
    if (meta('admin_v') !== '1') {
        return;
    }
    faz('DELETE FROM admin_contas WHERE conta_id=?', [$conta]);
    faz("DELETE FROM admin_acessos WHERE conta_id=? AND acao='negado'", [$conta]);
    faz("UPDATE admin_acessos SET nome='conta apagada', conta_id=0 WHERE conta_id=?", [$conta]);
}
function admin_registra(array $c, string $acao): void
{
    faz('INSERT INTO admin_acessos(conta_id,nome,t,acao) VALUES(?,?,?,?)', [(int)$c['id'], nomeDe($c), time(), $acao]);
    // a limpeza é por tipo, e "acesso dado" / "acesso tirado" nunca saem: é o histórico de quem já pôde ver o painel
    if (random_int(1, 20) === 1) {
        foreach (['abriu' => ADMIN_REGISTRO, 'negado' => ADMIN_NEGADOS] as $ac => $max) {
            faz('DELETE FROM admin_acessos WHERE acao=? AND id NOT IN (SELECT id FROM admin_acessos WHERE acao=? ORDER BY id DESC LIMIT ' . (int)$max . ')', [$ac, $ac]);
        }
    }
}
// "ab***@g***.com": dá para reconhecer o próprio e-mail, não para escrever para a pessoa
function admin_email(string $e): string
{
    $p = strrpos($e, '@');
    if ($p === false || $p < 1) {
        return '***';
    }
    $u = substr($e, 0, $p);
    $d = substr($e, $p + 1);
    $fim = strrpos($d, '.');
    $ini = mb_substr($u, 0, mb_strlen($u) > 2 ? 2 : 1);
    return $ini . '***@' . mb_substr($d, 0, 1) . '***' . ($fim !== false ? substr($d, $fim) : '');
}
// os últimos ADMIN_DIAS dias, do mais antigo ao de hoje
function admin_dias(): array
{
    $r = [];
    for ($i = ADMIN_DIAS - 1; $i >= 0; $i--) {
        $r[] = date('Y-m-d', strtotime('-' . $i . ' day'));
    }
    return $r;
}
// uma parte do painel que falha não derruba as outras: fica vazia e o erro vai para o registro do servidor
function admin_parte(string $nome, callable $f)
{
    try {
        return $f();
    } catch (Throwable $e) {
        anota('admin ' . $nome . ': ' . $e->getMessage());
        return null;
    }
}

function admin_contas_dados(array $dias): array
{
    $n = ['ativa' => 0, 'dono' => 0, 'codigo' => 0];
    $pedindo = 0;
    foreach (todos("SELECT estado, COUNT(*) n, SUM(CASE WHEN estado='dono' AND dono_arroba IS NOT NULL THEN 1 ELSE 0 END) p FROM contas GROUP BY estado") as $l) {
        $n[(string)$l['estado']] = (int)$l['n'];
        $pedindo += (int)$l['p'];
    }
    $pd = array_fill_keys($dias, 0);
    foreach (todos('SELECT criado FROM contas WHERE criado>=?', [strtotime($dias[0] . ' 00:00:00')]) as $l) {
        $d = date('Y-m-d', (int)$l['criado']);
        if (isset($pd[$d])) {
            $pd[$d]++;
        }
    }
    $porDia = [];
    foreach ($pd as $d => $q) {
        $porDia[] = ['dia' => $d, 'n' => $q];
    }
    $est = [];
    $cid = [];
    $lugar = "CASE WHEN m.cidade IS NOT NULL AND m.cidade<>'' THEN m.%s ELSE c.%s END";
    foreach (todos('SELECT ' . sprintf($lugar, 'cidade', 'cidade') . ' cidade, ' . sprintf($lugar, 'uf', 'uf') . " uf
        FROM contas c LEFT JOIN militares m ON m.id=c.militar_id WHERE c.estado IN ('ativa','dono')") as $l) {
        $u = (string)$l['uf'];
        $c = (string)$l['cidade'];
        $est[$u === '' ? '–' : $u] = ($est[$u === '' ? '–' : $u] ?? 0) + 1;
        if ($u === '' || $c === '') {
            continue;
        }
        $k = $c . '|' . $u;
        $cid[$k] = $cid[$k] ?? ['cidade' => $c, 'uf' => $u, 'n' => 0];
        $cid[$k]['n']++;
    }
    arsort($est);
    $estados = [];
    foreach ($est as $u => $q) {
        $estados[] = ['uf' => (string)$u, 'n' => $q];
    }
    usort($estados, function ($a, $b) {
        return $b['n'] <=> $a['n'] ?: strcmp($a['uf'], $b['uf']);
    });
    $cid = array_values($cid);
    usort($cid, function ($a, $b) {
        return $b['n'] <=> $a['n'] ?: strcmp($a['cidade'], $b['cidade']) ?: strcmp($a['uf'], $b['uf']);
    });
    $jogou = [];
    foreach (todos('SELECT conta_id, COUNT(*) n FROM partidas WHERE fim>0 GROUP BY conta_id') as $l) {
        $jogou[(int)$l['conta_id']] = (int)$l['n'];
    }
    $ult = [];
    foreach (todos('SELECT c.id, c.arroba, c.apelido, c.estado, c.email, c.prog, c.estrelas, c.criado, c.visto, ' . sprintf($lugar, 'cidade', 'cidade') . ' lcidade, ' . sprintf($lugar, 'uf', 'uf') . ' luf
        FROM contas c LEFT JOIN militares m ON m.id=c.militar_id ORDER BY c.criado DESC, c.id DESC LIMIT ' . ADMIN_ULTIMAS) as $l) {
        $J = progLimpo(json_decode((string)$l['prog'], true));
        $ult[] = ['id' => (int)$l['id'], 'nome' => nomeDe($l),
            'tipo' => $l['estado'] === 'ativa' ? '@ confirmado' : ($l['estado'] === 'dono' ? 'apelido' : 'e-mail a confirmar'),
            'cidade' => (string)$l['lcidade'], 'uf' => (string)$l['luf'], 'email' => admin_email((string)$l['email']),
            'criado' => (int)$l['criado'] * 1000, 'visto' => (int)$l['visto'] * 1000, 'estrelas' => (int)$l['estrelas'], 'pts' => (int)$J['pts'], 'partidas' => $jogou[(int)$l['id']] ?? 0];
    }
    $sem = 0;
    foreach (array_slice($porDia, -7) as $x) {
        $sem += $x['n'];
    }
    return ['total' => $n['ativa'] + $n['dono'] + $n['codigo'], 'ativas' => $n['ativa'], 'apelido' => $n['dono'], 'codigo' => $n['codigo'], 'pedindo' => $pedindo,
        'hoje' => $porDia[ADMIN_DIAS - 1]['n'], 'semana' => $sem, 'dias' => $porDia, 'estados' => $estados, 'cidades' => array_slice($cid, 0, ADMIN_TOP), 'ultimas' => $ult];
}

function admin_atividade(array $dias): array
{
    $hoje = $dias[ADMIN_DIAS - 1];
    $pd = [];
    foreach ($dias as $d) {
        $pd[$d] = ['dia' => $d, 'partidas' => 0, 'def' => 0, 'fre' => 0, 'jogadores' => 0, 'pontos' => 0];
    }
    foreach (todos('SELECT dia, jogo, COUNT(*) n, SUM(pontos) p FROM partidas WHERE fim>0 AND dia>=? GROUP BY dia, jogo', [$dias[0]]) as $l) {
        $d = (string)$l['dia'];
        if (!isset($pd[$d])) {
            continue;
        }
        $pd[$d]['partidas'] += (int)$l['n'];
        $pd[$d]['pontos'] += (int)$l['p'];
        if ($l['jogo'] === 'def' || $l['jogo'] === 'fre') {
            $pd[$d][$l['jogo']] += (int)$l['n'];
        }
    }
    foreach (todos('SELECT dia, COUNT(DISTINCT conta_id) j FROM partidas WHERE fim>0 AND dia>=? GROUP BY dia', [$dias[0]]) as $l) {
        if (isset($pd[(string)$l['dia']])) {
            $pd[(string)$l['dia']]['jogadores'] = (int)$l['j'];
        }
    }
    $jogos = [];
    $partidas = 0;
    $pontos = 0;
    foreach (todos('SELECT jogo, COUNT(*) n, COUNT(DISTINCT conta_id) j, SUM(pontos) p, MAX(pontos) m FROM partidas WHERE fim>0 GROUP BY jogo ORDER BY jogo') as $l) {
        $jogos[] = ['jogo' => ADMIN_JOGOS[(string)$l['jogo']] ?? (string)$l['jogo'], 'partidas' => (int)$l['n'], 'jogadores' => (int)$l['j'], 'pontos' => (int)$l['p'], 'melhor' => (int)$l['m']];
        $partidas += (int)$l['n'];
        $pontos += (int)$l['p'];
    }
    $sete = (int)um('SELECT COUNT(DISTINCT conta_id) n FROM partidas WHERE fim>0 AND dia>=?', [$dias[ADMIN_DIAS - 7]])['n'];
    return ['partidas' => $partidas, 'partidas_hoje' => $pd[$hoje]['partidas'], 'ativos_hoje' => $pd[$hoje]['jogadores'], 'ativos_7' => $sete,
        'pontos' => $pontos, 'pontos_hoje' => $pd[$hoje]['pontos'], 'dias' => array_values($pd), 'jogos' => $jogos];
}

function admin_ranking(): array
{
    if (!is_file(__DIR__ . '/ranking.php')) {
        return [];
    }
    require_once __DIR__ . '/ranking.php';
    $r = [];
    foreach (array_slice(ranking_dados(false)['geral'], 0, ADMIN_TOP) as $i => $g) {
        $r[] = ['pos' => $i + 1, 'nome' => (string)$g['nome'], 'cidade' => (string)$g['cidade'], 'uf' => (string)$g['uf'], 'patente' => (string)$g['patente'], 'nivel' => (int)$g['nivel'], 'pts' => (int)$g['pts']];
    }
    return $r;
}

function admin_guerra(int $t): ?array
{
    if (!is_file(__DIR__ . '/guerra.php')) {
        return null;
    }
    require_once __DIR__ . '/guerra.php';
    guerra_tabelas();
    // só leitura de verdade: quem abre a semana da guerra (fixa a ordem dos estados) é o jogo, nunca o painel
    if (meta('guerra:T:' . guerra_seg($t)) === '') {
        return null;
    }
    $E = guerra_estado($t);
    $placar = [];
    foreach ($E['placar'] as $x) {
        $placar[] = ['uf' => (string)$x['uf'], 'pts' => (int)$x['pts'], 'v' => (int)$x['v'], 'e' => (int)$x['e'], 'd' => (int)$x['d'], 'f' => (int)$x['f'], 'n' => (int)$x['n']];
    }
    return ['n' => (int)$E['n'], 'id' => (string)$E['seg'], 'fase' => (string)($E['fase'] ?? ''), 'fim' => (int)$E['fim'] * 1000, 'placar' => $placar];
}

function admin_pelotoes(int $t): array
{
    if (!is_file(__DIR__ . '/pelotao.php') || !is_file(__DIR__ . '/guerra.php')) {
        return [];
    }
    require_once __DIR__ . '/guerra.php';
    require_once __DIR__ . '/pelotao.php';
    guerra_tabelas();
    $S = pelotao_semana($t);
    $r = [];
    foreach (pelotao_soma($S['seg'], $S['ate']) as $uf => $cs) {
        foreach ($cs as $cidade => $x) {
            $r[] = ['cidade' => (string)$cidade, 'uf' => (string)$uf, 'pts' => (int)$x['pts'], 'n' => count($x['c'])];
        }
    }
    usort($r, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: $b['n'] <=> $a['n'] ?: strcmp($a['cidade'], $b['cidade']) ?: strcmp($a['uf'], $b['uf']);
    });
    return array_slice($r, 0, ADMIN_TOP);
}

// da tarefa sai só o que já aparece no jogo: nunca a senha do episódio (nem o resumo embaralhado dela)
function admin_tarefa(int $t): array
{
    $A = tarefaArq();
    $atual = null;
    $prox = [];
    foreach ($A['fila'] ?? [] as $T) {
        if ($t >= $T['ini'] && $t < $T['fim']) {
            $atual = ['ep' => (int)$T['ep'], 'tipo' => (string)$T['tipo'], 'meta' => (int)$T['meta'], 'jogo' => (string)$T['jogo'],
                'cumpriram' => (int)um('SELECT COUNT(*) n FROM tarefas WHERE episodio=?', [$T['ep']])['n'], 'coletiva' => (int)$T['coletiva'], 'ini' => $T['ini'] * 1000, 'fim' => $T['fim'] * 1000];
        } elseif ($T['ini'] > $t) {
            $prox[] = ['ep' => (int)$T['ep'], 'tipo' => (string)$T['tipo'], 'ini' => $T['ini'] * 1000, 'fim' => $T['fim'] * 1000];
        }
    }
    $feitas = [];
    foreach (todos('SELECT episodio ep, COUNT(*) n FROM tarefas GROUP BY episodio ORDER BY episodio DESC LIMIT 12') as $l) {
        $feitas[] = ['ep' => (int)$l['ep'], 'n' => (int)$l['n']];
    }
    return ['atual' => $atual, 'proximas' => $prox, 'feitas' => $feitas];
}

// do chat saem só contagens: nenhum texto de mensagem, nenhum nome de quem conversa com quem
function admin_chat(array $dias): ?array
{
    if (!is_file(__DIR__ . '/chat.php')) {
        return null;
    }
    require_once __DIR__ . '/chat.php';
    chat_banco();
    $salas = [];
    $ind = ['sala' => 'Individuais', 'n' => 0, 'ocultas' => 0];
    $total = 0;
    $ocultas = 0;
    foreach (todos('SELECT sala, COUNT(*) n, SUM(oculto) o FROM chat_msgs GROUP BY sala') as $l) {
        $k = (string)$l['sala'];
        $total += (int)$l['n'];
        $ocultas += (int)$l['o'];
        if (strncmp($k, 'p:', 2) === 0) {
            $ind['n'] += (int)$l['n'];
            $ind['ocultas'] += (int)$l['o'];
            continue;
        }
        $nome = $k === 'g' ? 'Geral' : (strncmp($k, 'e:', 2) === 0 ? 'Estado ' . substr($k, 2) : (strncmp($k, 'c:', 2) === 0 ? 'Cidade ' . str_replace('|', ', ', substr($k, 2)) : 'Outra'));
        $salas[] = ['sala' => $nome, 'n' => (int)$l['n'], 'ocultas' => (int)$l['o']];
    }
    usort($salas, function ($a, $b) {
        return $b['n'] <=> $a['n'] ?: strcmp($a['sala'], $b['sala']);
    });
    if (count($salas) > 40) {
        $resto = ['sala' => 'Outras salas', 'n' => 0, 'ocultas' => 0];
        foreach (array_slice($salas, 40) as $s) {
            $resto['n'] += $s['n'];
            $resto['ocultas'] += $s['ocultas'];
        }
        $salas = array_slice($salas, 0, 40);
        $salas[] = $resto;
    }
    if ($ind['n'] > 0) {
        $salas[] = $ind;
    }
    $pd = array_fill_keys($dias, 0);
    foreach (todos('SELECT t FROM chat_msgs WHERE t>=?', [strtotime($dias[0] . ' 00:00:00')]) as $l) {
        $d = date('Y-m-d', (int)$l['t']);
        if (isset($pd[$d])) {
            $pd[$d]++;
        }
    }
    $porDia = [];
    foreach ($pd as $d => $q) {
        $porDia[] = ['dia' => $d, 'n' => $q];
    }
    return ['mensagens' => $total, 'ocultas' => $ocultas, 'denuncias' => (int)um('SELECT COUNT(*) n FROM chat_den')['n'], 'bloqueios' => (int)um('SELECT COUNT(*) n FROM chat_bloq')['n'],
        'silenciados' => (int)um('SELECT COUNT(*) n FROM chat_gente WHERE silencio>?', [time()])['n'], 'conversas' => (int)um('SELECT COUNT(*) n FROM chat_conv')['n'], 'dias' => $porDia, 'salas' => $salas];
}

function admin_lista(): array
{
    $m = um("SELECT COUNT(*) total, SUM(CASE WHEN alist>0 THEN 1 ELSE 0 END) fila, SUM(CASE WHEN fonte='seguidor' THEN 1 ELSE 0 END) seg,
        SUM(CASE WHEN origem='jogo' THEN 1 ELSE 0 END) jogo, SUM(CASE WHEN mostrar=0 THEN 1 ELSE 0 END) esc FROM militares");
    $total = (int)$m['total'];
    $fila = (int)$m['fila'];
    $pat = [];
    for ($i = 1; $i <= $fila; $i++) {
        $p = patente($i);
        $pat[$p] = ($pat[$p] ?? 0) + 1;
    }
    $pat['Soldado'] = ($pat['Soldado'] ?? 0) + max(0, $total - $fila);
    $patentes = [];
    foreach ($pat as $p => $q) {
        $patentes[] = ['patente' => (string)$p, 'n' => $q];
    }
    $c = um("SELECT SUM(CASE WHEN estado='ativa' THEN 1 ELSE 0 END) lib, SUM(CASE WHEN estado='ativa' AND militar_id IS NOT NULL THEN 1 ELSE 0 END) com,
        SUM(CASE WHEN estado='dono' AND dono_arroba IS NOT NULL THEN 1 ELSE 0 END) ped FROM contas");
    return ['militares' => $total, 'fila' => $fila, 'coroneis' => $pat['Coronel'] ?? 0, 'seguidores' => (int)$m['seg'], 'do_jogo' => (int)$m['jogo'], 'com_conta' => (int)$c['com'],
        'liberados' => (int)$c['lib'], 'pedindo' => (int)$c['ped'], 'escondidos' => (int)$m['esc'], 'patentes' => $patentes];
}

function admin_painel(array $c): void
{
    $t = agora();
    $dias = admin_dias();
    // os 20 últimos: até 15 de aberturas e marcas + até 5 recusas (recusa em série não esconde o resto)
    $acessos = [];
    foreach (todos("SELECT nome, t, acao FROM (SELECT * FROM (SELECT id, nome, t, acao FROM admin_acessos WHERE acao<>'negado' ORDER BY id DESC LIMIT 15)
        UNION ALL SELECT * FROM (SELECT id, nome, t, acao FROM admin_acessos WHERE acao='negado' ORDER BY id DESC LIMIT 5)) ORDER BY id DESC") as $l) {
        $acessos[] = ['nome' => (string)$l['nome'], 't' => (int)$l['t'] * 1000, 'acao' => (string)$l['acao']];
    }
    // quem tem a marca de admin agora
    $admins = [];
    foreach (todos('SELECT c.arroba, c.apelido, c.estado, a.desde FROM admin_contas a JOIN contas c ON c.id=a.conta_id AND c.criado=a.criado ORDER BY a.desde, a.conta_id') as $l) {
        $admins[] = ['nome' => nomeDe($l), 'desde' => (int)$l['desde'] * 1000];
    }
    sai(['ok' => true, 'agora' => $t * 1000, 'hoje' => $dias[ADMIN_DIAS - 1], 'quem' => nomeDe($c),
        'contas' => admin_parte('contas', function () use ($dias) {
            return admin_contas_dados($dias);
        }),
        'atividade' => admin_parte('atividade', function () use ($dias) {
            return admin_atividade($dias);
        }),
        'ranking' => admin_parte('ranking', 'admin_ranking'),
        'guerra' => admin_parte('guerra', function () use ($t) {
            return admin_guerra($t);
        }),
        'pelotoes' => admin_parte('pelotoes', function () use ($t) {
            return admin_pelotoes($t);
        }),
        'tarefa' => admin_parte('tarefa', function () use ($t) {
            return admin_tarefa($t);
        }),
        'chat' => admin_parte('chat', function () use ($dias) {
            return admin_chat($dias);
        }),
        'lista' => admin_parte('lista', 'admin_lista'),
        'admins' => $admins, 'acessos' => $acessos]);
}

// a marca de admin: só com a assinatura do computador da equipe. $B: quem (apelido, ou @ com "@" na frente), tirar, quando, assinatura
function admin_marca(array $B): void
{
    global $PRIV;
    $quem = is_string($B['quem'] ?? null) ? trim($B['quem']) : '';
    $tirar = !empty($B['tirar']);
    $qd = is_int($B['quando'] ?? null) ? $B['quando'] : 0;
    $as = base64_decode(is_string($B['assinatura'] ?? null) ? $B['assinatura'] : '', true);
    $pub = (string)@file_get_contents($PRIV . '/liberar.pub');
    if ($pub === '' || !function_exists('openssl_verify') || !is_string($as) || $as === '' || $quem === '' || strlen($quem) > 80 || abs(time() - $qd) > 600
        || @openssl_verify("tropa-admin\n" . $qd . "\n" . ($tirar ? 'tirar' : 'marcar') . "\n" . $quem, $as, $pub, OPENSSL_ALGO_SHA256) !== 1) {
        limite('admin_marca:' . ip(), 30, 600);
        erro('admin', 'Pedido recusado.');
    }
    tranca();
    // um pedido só vale uma vez, e só se for mais novo que o último aceito
    if ($qd <= (int)meta('admin_quando')) {
        erro('admin', 'Pedido repetido.');
    }
    meta('admin_quando', (string)$qd);
    if ($quem[0] === '@') {
        $c = um("SELECT * FROM contas WHERE chave=? AND estado='ativa'", [mb_strtolower(substr($quem, 1))]);
    } else {
        $k = apelidoChave($quem);
        $c = $k === '' ? null : um("SELECT * FROM contas WHERE apelido_chave=? AND estado IN ('ativa','dono')", [$k]);
    }
    if (!$c) {
        solta();
        erro('ninguem', 'Não achei conta com esse nome.');
    }
    if ($tirar) {
        faz('DELETE FROM admin_contas WHERE conta_id=?', [$c['id']]);
    } else {
        faz('INSERT INTO admin_contas(conta_id,criado,desde) VALUES(?,?,?) ON CONFLICT(conta_id) DO UPDATE SET criado=excluded.criado, desde=excluded.desde', [$c['id'], (int)$c['criado'], time()]);
    }
    admin_registra($c, $tirar ? 'acesso tirado' : 'acesso dado');
    solta();
    sai(['ok' => true, 'nome' => nomeDe($c), 'admin' => !$tirar]);
}

function admin_pedido(string $a, array $B): void
{
    admin_banco();
    if ($a === 'admin_marca') {
        admin_marca($B);
    }
    // o limite por endereço conta só quem vai ser recusado (sem sessão ou sem a marca): assim ninguém que divide o
    // endereço com o admin consegue travar o painel dele. Quem decide o acesso continua sendo logado() + admin_e().
    $tok = is_string($B['tok'] ?? null) && preg_match('/^[a-f0-9]{64}$/', $B['tok']) ? $B['tok'] : '';
    $s = $tok !== '' ? um('SELECT conta_id FROM sessoes WHERE tok=?', [hash('sha256', $tok)]) : null;
    if (!$s || !um('SELECT 1 x FROM admin_contas WHERE conta_id=?', [$s['conta_id']])) {
        limite('admin_nao:' . ip(), 120, 600);
    }
    $c = logado();
    if (!admin_e($c)) {
        // recusa sempre igual, tenha a conta existido como admin ou não; fica no registro, no máximo 1 linha por conta a cada 10 min
        tranca();
        if (!um("SELECT 1 x FROM admin_acessos WHERE conta_id=? AND acao='negado' AND t>?", [$c['id'], time() - 600])) {
            admin_registra($c, 'negado');
        }
        solta();
        erro('proibido', 'Esta conta não tem acesso ao painel.');
    }
    limite('admin:c' . (int)$c['id'], 120, 600);
    // no registro, 1 linha por conta a cada minuto (o botão "Atualizar" não enche a lista)
    tranca();
    if (!um("SELECT 1 x FROM admin_acessos WHERE conta_id=? AND acao='abriu' AND t>?", [$c['id'], time() - 60])) {
        admin_registra($c, 'abriu');
    }
    solta();
    admin_painel($c);
}
