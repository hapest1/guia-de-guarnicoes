<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Parcerias do jogo "Avante, Tropa!" (23/12/2026): dois pelotões (cidades) combinam uma meta conjunta da semana.
   Este arquivo só funciona chamado pelo api.php (api.php?a=parceria e a=parceria_...); aberto direto, responde 404.

   Regras (as do plano: "um comandante propõe, o outro aceita, e os dois ganham uma meta conjunta"):
   - A parceria é entre 2 pelotões (cidades), do mesmo estado ou de estados diferentes. Um pelotão, uma parceria.
   - Quem propõe, aceita, recusa e encerra: o comandante do pelotão (o militar de maior patente da cidade que jogou nos
     últimos 7 dias; quem chegou transferido há menos de 14 dias não comanda). A parceria é dos pelotões, não das
     pessoas: troca o comandante, a parceria continua.
   - Pedido: 1 pedido esperando resposta por pelotão; vale 7 dias. Ao aceitar um, os outros pedidos dos 2 pelotões somem.
   - Meta conjunta, em "dias de luta" (cada militar que lutou num dia conta 1), somando os 2 pelotões. Quem propõe
     escolhe a meta na lista; ela vale toda semana (a mesma da guerra) enquanto a parceria durar. Só contam as partidas
     terminadas depois de a parceria ser aceita. Domingo, das 15h às 20h, a conta fica parada, como nos pelotões.
   - Meta batida é só aparência: nunca patente, estrela nem vantagem na partida.
   - Sem texto livre: a tela só mostra cidade, estado, comandante (o nome que o ranking já mostra) e números.
   Alianças (api.php?a=alianca e a=alianca_...): as mesmas regras entre 2 exércitos (estados inteiros). Quem fala pelo
   exército é o militar de maior patente do estado que jogou nos últimos 7 dias; as metas são maiores; a lista é a do
   país inteiro (no máximo 13 alianças). Aliado continua sendo rival na guerra quando a tabela marca o duelo.
   Os 2 tipos de lado: 'c' (cidade, parceria) e 'e' (estado inteiro, aliança). */
require_once __DIR__ . '/pelotao.php';

const PARC_METAS = [20, 50, 100, 200];   // metas conjuntas da semana, em dias de luta (parceria)
const ALIA_METAS = [50, 100, 200, 500];  // as da aliança: o estado inteiro soma
const PARC_PEDIDO = 7;       // dias que um pedido espera resposta
const PARC_RECEBE = 10;      // pedidos esperando resposta que um pelotão guarda
const PARC_LISTA = 100;      // parcerias na lista do estado
const PARC_VOLTA = 8;        // semanas que a virada olha para trás
const PARC_ACOES = ['propor', 'aceitar', 'recusar', 'cancelar', 'encerrar'];

function parc_tabelas(): void
{
    static $ok = false;
    if ($ok || ($ok = meta('parc_tabelas') === '1')) {
        return;
    }
    // tipo: 'c' (2 cidades) ou 'e' (2 estados; cid_a e cid_b vazios). Lado a: quem propôs. estado: 'pedida' ou 'ativa'.
    // visto_seg: a última semana em que a virada passou por esta parceria
    db()->exec("CREATE TABLE IF NOT EXISTS parcerias(id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT NOT NULL DEFAULT 'c', uf_a TEXT NOT NULL, cid_a TEXT NOT NULL DEFAULT '',
        uf_b TEXT NOT NULL, cid_b TEXT NOT NULL DEFAULT '', meta INTEGER NOT NULL, estado TEXT NOT NULL DEFAULT 'pedida', criada INTEGER NOT NULL,
        aceita INTEGER NOT NULL DEFAULT 0, visto_seg TEXT NOT NULL DEFAULT '')");
    db()->exec('CREATE INDEX IF NOT EXISTS parcerias_a ON parcerias(tipo, uf_a, cid_a)');
    db()->exec('CREATE INDEX IF NOT EXISTS parcerias_b ON parcerias(tipo, uf_b, cid_b)');
    // as metas batidas: uma linha por parceria e semana
    db()->exec('CREATE TABLE IF NOT EXISTS parc_metas(parc_id INTEGER NOT NULL, seg TEXT NOT NULL, meta INTEGER NOT NULL, dias INTEGER NOT NULL, quando INTEGER NOT NULL, PRIMARY KEY(parc_id, seg))');
    meta('parc_tabelas', '1');
    $ok = true;
}
function parc_esquece(string $tipo, string ...$ufs): void
{
    foreach ($tipo === 'e' ? ['BR'] : array_unique($ufs) as $uf) {
        faz('DELETE FROM meta WHERE k=?', ['parc:' . $tipo . ':' . $uf]);
    }
}
// quem terminou partida nos últimos 7 dias (lido uma vez por pedido)
function parc_ativos(int $t): array
{
    static $r = [];
    return $r[$t] ?? ($r[$t] = pelotao_ativos($t));
}
// o comandante de um lado (cidade, ou o estado inteiro quando $cidade é ''): a linha de pelotao_contas(), ou null
function parc_cmd(string $uf, string $cidade, int $t): ?array
{
    static $r = [];
    $k = $uf . '|' . $cidade . '|' . $t;
    if (array_key_exists($k, $r)) {
        return $r[$k];
    }
    $ativos = parc_ativos($t);
    $chegou = $t - TRANSF_CMD * 86400;
    $cmd = null;
    foreach (pelotao_contas($uf, $cidade === '' ? null : $cidade) as $c) {
        if (isset($ativos[$c['id']]) && $c['transf'] <= $chegou && (!$cmd || pelotao_manda($c, $cmd))) {
            $cmd = $c;
        }
    }
    return $r[$k] = $cmd;
}
// os dias de luta de um lado numa semana, só das partidas terminadas depois de $de e antes de $ate
function parc_dias(string $seg, int $de, int $ate, string $uf, string $cidade): int
{
    $sql = "SELECT COUNT(*) n FROM (SELECT 1 FROM partidas WHERE dia>=? AND dia<=? AND uf=?";
    $p = [$seg, guerra_mais($seg, 6), $uf];
    if ($cidade !== '') {
        $sql .= ' AND cidade=?';
        $p[] = $cidade;
    } else {
        $sql .= " AND cidade<>''";
    }
    $p[] = $de;
    $p[] = $ate;
    return (int)(um($sql . ' AND prova>0 AND fim>? AND fim<? GROUP BY conta_id, dia)', $p)['n'] ?? 0);
}
// os dias de luta dos 2 lados de uma parceria numa semana: [lado a, lado b]
function parc_soma(array $P, string $seg, int $ate): array
{
    $de = max(0, (int)$P['aceita'] - 1);
    return [parc_dias($seg, $de, $ate, (string)$P['uf_a'], (string)$P['cid_a']), parc_dias($seg, $de, $ate, (string)$P['uf_b'], (string)$P['cid_b'])];
}
// marca a meta batida de uma parceria numa semana (uma vez só). Devolve se bateu
function parc_bate(int $id, string $seg, int $meta, int $dias, int $t): bool
{
    if ($meta < 1 || $dias < $meta) {
        return false;
    }
    faz('INSERT OR IGNORE INTO parc_metas(parc_id, seg, meta, dias, quando) VALUES(?,?,?,?,?)', [$id, $seg, $meta, $dias, $t]);
    return true;
}
// virada da semana: a meta batida nas semanas que passaram fica marcada, mesmo que ninguém tenha olhado depois;
// os pedidos vencidos somem
function parc_vira(array $S, int $t): void
{
    $velho = $t - PARC_PEDIDO * 86400;
    if (!um("SELECT id FROM parcerias WHERE (estado='ativa' AND visto_seg<>?) OR (estado='pedida' AND criada<=?) LIMIT 1", [$S['seg'], $velho])) {
        return;
    }
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();
    }
    $ufs = [];
    foreach (todos("SELECT tipo, uf_a, uf_b FROM parcerias WHERE estado='pedida' AND criada<=?", [$velho]) as $P) {
        $ufs[(string)$P['tipo']][] = (string)$P['uf_a'];
        $ufs[(string)$P['tipo']][] = (string)$P['uf_b'];
    }
    faz("DELETE FROM parcerias WHERE estado='pedida' AND criada<=?", [$velho]);
    // lida com a tranca: dois pedidos ao mesmo tempo não viram a semana duas vezes
    $piso = guerra_mais($S['seg'], -7 * PARC_VOLTA);
    foreach (todos("SELECT * FROM parcerias WHERE estado='ativa' AND visto_seg<>?", [$S['seg']]) as $P) {
        $seg = (string)$P['visto_seg'];
        if (preg_match('/^\d{4}-\d\d-\d\d$/', $seg) && $seg < $S['seg']) {
            for ($seg = max($seg, $piso); $seg < $S['seg']; $seg = guerra_mais($seg, 7)) {
                $d = parc_soma($P, $seg, guerra_hora(guerra_mais($seg, 6), GUERRA_FIM));
                parc_bate((int)$P['id'], $seg, (int)$P['meta'], $d[0] + $d[1], $t);
            }
        }
        faz('UPDATE parcerias SET visto_seg=? WHERE id=?', [$S['seg'], $P['id']]);
        $ufs[(string)$P['tipo']][] = (string)$P['uf_a'];
        $ufs[(string)$P['tipo']][] = (string)$P['uf_b'];
    }
    foreach ($ufs as $tipo => $l) {
        parc_esquece((string)$tipo, ...$l);
    }
    if ($minha) {
        solta();
    }
}
// a parceria ativa de um lado, ou null
function parc_de(string $tipo, string $uf, string $cidade): ?array
{
    return um("SELECT * FROM parcerias WHERE tipo=? AND estado='ativa' AND ((uf_a=? AND cid_a=?) OR (uf_b=? AND cid_b=?)) ORDER BY id LIMIT 1", [$tipo, $uf, $cidade, $uf, $cidade]);
}
// uma parceria como a tela mostra. $meu: o lado de quem pede ([uf, cidade]) ou null
function parc_mostra(array $P, array $S, int $t, ?array $meu = null): array
{
    $id = (int)$P['id'];
    $d = parc_soma($P, $S['seg'], $S['ate']);
    $dias = $d[0] + $d[1];
    $x = um('SELECT COUNT(*) n, SUM(seg=?) u FROM parc_metas WHERE parc_id=?', [$S['seg'], $id]);
    $quantas = (int)($x['n'] ?? 0);
    $bateu = (int)($x['u'] ?? 0) > 0;
    // só marca a meta de uma semana que já virou para esta parceria
    if (!$bateu && (string)$P['visto_seg'] === $S['seg'] && parc_bate($id, $S['seg'], (int)$P['meta'], $dias, $t)) {
        $bateu = true;
        $quantas++;
    }
    $r = ['a' => ['uf' => (string)$P['uf_a'], 'cidade' => (string)$P['cid_a'], 'dias' => $d[0]], 'b' => ['uf' => (string)$P['uf_b'], 'cidade' => (string)$P['cid_b'], 'dias' => $d[1]],
        'meta' => (int)$P['meta'], 'dias' => $dias, 'batida' => $bateu, 'metas' => $quantas, 'desde' => (int)$P['aceita'] * 1000];
    if ($meu !== null) {
        $r['minha'] = ((string)$P['uf_a'] === $meu[0] && (string)$P['cid_a'] === $meu[1]) || ((string)$P['uf_b'] === $meu[0] && (string)$P['cid_b'] === $meu[1]);
    }
    return $r;
}
// ordem da lista: mais dias de luta, meta batida, a mais antiga
function parc_antes(array $a, array $b): int
{
    return $b['dias'] <=> $a['dias'] ?: $b['metas'] <=> $a['metas'] ?: $a['desde'] <=> $b['desde'] ?: strcmp($a['a']['cidade'] . $a['a']['uf'], $b['a']['cidade'] . $b['a']['uf']);
}
// as parcerias ativas em que um dos lados é do estado, em ordem. Feita no máximo uma vez por minuto quando $guarda
function parc_lista(string $tipo, string $uf, array $S, int $t, bool $guarda, bool $refaz = false): array
{
    $k = 'parc:' . $tipo . ':' . $uf;
    if ($guarda && !$refaz) {
        $d = json_decode(meta($k), true);
        $q = is_array($d) && ($d['v'] ?? 0) === 1 ? (int)($d['t'] ?? 0) : 0;
        if ($q > time() - 60 && $q <= time() + 5 && ($d['seg'] ?? '') === $S['seg'] && (int)($d['ate'] ?? 0) === $S['ate'] && is_array($d['l'] ?? null)) {
            return $d['l'];
        }
    }
    $l = [];
    // aliança: a lista é uma só, a do país ($uf vem 'BR')
    foreach ($tipo === 'e' ? todos("SELECT * FROM parcerias WHERE tipo='e' AND estado='ativa'") : todos("SELECT * FROM parcerias WHERE tipo=? AND estado='ativa' AND (uf_a=? OR uf_b=?)", [$tipo, $uf, $uf]) as $P) {
        $l[] = parc_mostra($P, $S, $t);
    }
    usort($l, 'parc_antes');
    if ($guarda) {
        $j = json_encode(['v' => 1, 't' => time(), 'seg' => $S['seg'], 'ate' => $S['ate'], 'l' => $l], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($j !== false) {
            meta($k, $j);
        }
    }
    return $l;
}
// o lado de uma conta: [uf, cidade] ('' na cidade quando o tipo é estado), ou null quando a conta não tem lugar
function parc_lado(string $tipo, array $c): ?array
{
    [$cidade, $uf] = lugarDe($c);
    if ($cidade === '' || !in_array($uf, GUERRA_UFS, true)) {
        return null;
    }
    return [$uf, $tipo === 'c' ? $cidade : ''];
}
function parc_nomeLado(string $uf, string $cidade): string
{
    return $cidade !== '' ? $cidade . ', ' . $uf : $uf;
}
// um pedido como a tela mostra: o outro lado, o comandante dele e a meta
function parc_pedidoMostra(array $P, bool $recebido, int $t): array
{
    [$uf, $cid] = $recebido ? [(string)$P['uf_a'], (string)$P['cid_a']] : [(string)$P['uf_b'], (string)$P['cid_b']];
    $cmd = parc_cmd($uf, $cid, $t);
    return ['id' => (int)$P['id'], 'uf' => $uf, 'cidade' => $cid, 'cmd' => $cmd ? $cmd['nome'] : '', 'pat' => $cmd ? $cmd['patente'] : '', 'meta' => (int)$P['meta'],
        'expira' => ((int)$P['criada'] + PARC_PEDIDO * 86400) * 1000];
}
// a resposta de toda leitura e de toda ação que deu certo. $c: a conta de quem pede (null: visitante)
function parc_resposta(string $tipo, array $B, ?array $c): void
{
    global $TESTE;
    $t = agora();
    $S = pelotao_semana($t);
    parc_vira($S, $t);
    $meu = $c ? parc_lado($tipo, $c) : null;
    $uf = $tipo === 'e' ? 'BR' : (is_string($B['uf'] ?? null) && in_array($B['uf'], GUERRA_UFS, true) ? $B['uf'] : ($meu ? $meu[0] : pelotao_movimentado($S)));
    // no modo de teste a lista é refeita a cada pedido, a não ser que o pedido traga _cache:1
    $guarda = !$TESTE || !empty($B['_cache']);
    $L = parc_lista($tipo, $uf, $S, $t, $guarda);
    $eu = null;
    if ($c) {
        $eu = ['uf' => '', 'cidade' => ''];
        if ($meu) {
            $cmd = parc_cmd($meu[0], $meu[1], $t);
            $P = parc_de($tipo, $meu[0], $meu[1]);
            $par = null;
            if ($P) {
                $par = parc_mostra($P, $S, $t, $meu);
                $souA = (string)$P['uf_a'] === $meu[0] && (string)$P['cid_a'] === $meu[1];
                $o = $souA ? $par['b'] : $par['a'];
                $oc = parc_cmd($o['uf'], $o['cidade'], $t);
                $par = ['com' => ['uf' => $o['uf'], 'cidade' => $o['cidade'], 'cmd' => $oc ? $oc['nome'] : '', 'pat' => $oc ? $oc['patente'] : ''],
                    'meta' => $par['meta'], 'dias' => $par['dias'], 'meus' => $souA ? $par['a']['dias'] : $par['b']['dias'], 'deles' => $o['dias'],
                    'batida' => $par['batida'], 'metas' => $par['metas'], 'desde' => $par['desde']];
                if ($guarda && ($tipo === 'e' || (string)$P['uf_a'] === $uf || (string)$P['uf_b'] === $uf)) {
                    // a lista guardada (do estado de um dos dois lados) ainda sem os números de agora: refaz, para o cartão e a lista baterem
                    $igual = false;
                    foreach ($L as $x) {
                        if ($x['a']['uf'] === (string)$P['uf_a'] && $x['a']['cidade'] === (string)$P['cid_a'] && $x['b']['uf'] === (string)$P['uf_b'] && $x['b']['cidade'] === (string)$P['cid_b']) {
                            $igual = $x['dias'] === $par['dias'] && $x['batida'] === $par['batida'];
                        }
                    }
                    if (!$igual) {
                        $L = parc_lista($tipo, $uf, $S, $t, true, true);
                    }
                }
            }
            $recebidos = [];
            $enviado = null;
            if (!$P) {
                foreach (todos("SELECT * FROM parcerias WHERE tipo=? AND estado='pedida' AND uf_b=? AND cid_b=? ORDER BY criada, id", [$tipo, $meu[0], $meu[1]]) as $x) {
                    $recebidos[] = parc_pedidoMostra($x, true, $t);
                }
                $x = um("SELECT * FROM parcerias WHERE tipo=? AND estado='pedida' AND uf_a=? AND cid_a=? ORDER BY id LIMIT 1", [$tipo, $meu[0], $meu[1]]);
                $enviado = $x ? parc_pedidoMostra($x, false, $t) : null;
            }
            $eu = ['uf' => $meu[0], 'cidade' => $meu[1], 'comando' => $cmd && $cmd['id'] === (int)$c['id'], 'cmd' => $cmd ? $cmd['nome'] : '', 'pat' => $cmd ? $cmd['patente'] : '',
                'parceria' => $par, 'recebidos' => $recebidos, 'enviado' => $enviado];
        }
    }
    $lista = [];
    foreach ($L as $i => $x) {
        if ($i >= PARC_LISTA) {
            break;
        }
        $x['minha'] = $meu !== null && (($x['a']['uf'] === $meu[0] && $x['a']['cidade'] === $meu[1]) || ($x['b']['uf'] === $meu[0] && $x['b']['cidade'] === $meu[1]));
        $lista[] = ['pos' => $i + 1] + $x;
    }
    sai(['ok' => true, 'agora' => $t * 1000,
        'semana' => ['id' => $S['seg'], 'n' => guerra_numero($S['seg']), 'fim' => $S['fim'] * 1000, 'anuncio' => $S['anuncio'] * 1000, 'proxima' => $S['proxima'] * 1000,
            'aberta' => $S['aberta'], 'parado' => $S['parado']],
        'uf' => $uf, 'total' => count($L), 'parcerias' => $lista, 'opcoes' => ['metas' => $tipo === 'e' ? ALIA_METAS : PARC_METAS, 'dias' => PARC_PEDIDO], 'eu' => $eu]);
}
// $base: 'parceria' (entre cidades, $tipo 'c') ou 'alianca' (entre estados, $tipo 'e'). $a: a ação pedida ('parceria' ou 'parceria_...')
function parc_pedido(string $a, array $B, string $base = 'parceria', string $tipo = 'c'): void
{
    guerra_tabelas();
    parc_tabelas();
    $lim = $tipo === 'c' ? 'parc:' : 'alia:';
    if ($a === $base) {
        // a página aberta pede 1 vez por minuto; a folga é para muita gente atrás do mesmo endereço (rede de celular, quartel)
        limite($lim . ip(), 600, 600);
        parc_resposta($tipo, $B, guerra_conta($B));
    }
    $acao = substr($a, strlen($base) + 1);
    if (strncmp($a, $base . '_', strlen($base) + 1) !== 0 || !in_array($acao, PARC_ACOES, true)) {
        erro('pedido', 'Pedido desconhecido.');
    }
    $c = ativa();
    $id = (int)$c['id'];
    limite($lim . 'w' . $id, 30, 3600);
    $t = agora();
    $S = pelotao_semana($t);
    $oque = $tipo === 'c' ? 'pelotão' : 'exército';
    $pacto = $tipo === 'c' ? 'parceria' : 'aliança';
    tranca();
    // com a porta trancada: a conta lida de novo, o lado dela e o comando conferido na hora
    $c = um('SELECT * FROM contas WHERE id=?', [$id]);
    if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
        erro('sessao', 'Entre de novo na sua conta.');
    }
    $meu = parc_lado($tipo, $c);
    if (!$meu) {
        erro('parc_lugar', 'Escolha na conta a cidade onde você quer servir para ter um ' . $oque . '.');
    }
    parc_vira($S, $t);
    $cmd = parc_cmd($meu[0], $meu[1], $t);
    if (!$cmd || $cmd['id'] !== $id) {
        erro('parc_cmd', 'Só o comandante do ' . $oque . ' faz isso.' . ($cmd ? ' Hoje o comandante é ' . $cmd['nome'] . '.' : ' Jogue uma partida: comanda quem está jogando.'));
    }
    // o pedido que a ação aponta: tem de ser para o lado de quem pede
    $pedido = function () use ($B, $tipo, $meu, $t): array {
        $P = is_int($B['id'] ?? null) && $B['id'] > 0 ? um("SELECT * FROM parcerias WHERE id=? AND tipo=? AND estado='pedida'", [$B['id'], $tipo]) : null;
        if (!$P || (string)$P['uf_b'] !== $meu[0] || (string)$P['cid_b'] !== $meu[1] || (int)$P['criada'] <= $t - PARC_PEDIDO * 86400) {
            erro('parc_pedido', 'Esse pedido não existe mais.');
        }
        return $P;
    };
    switch ($acao) {
        case 'propor':
            $uf = is_string($B['uf'] ?? null) && in_array($B['uf'], GUERRA_UFS, true) ? $B['uf'] : '';
            $cid = $tipo === 'c' && is_string($B['cidade'] ?? null) && strlen($B['cidade']) <= 120 ? trim($B['cidade']) : '';
            if ($uf === '' || ($tipo === 'c' && $cid === '')) {
                erro('parc_alvo', 'Escolha o ' . $oque . ' ' . ($tipo === 'c' ? 'parceiro' : 'aliado') . '.');
            }
            if ($uf === $meu[0] && $cid === $meu[1]) {
                erro('parc_alvo', 'Escolha outro ' . $oque . ', não o seu.');
            }
            if (!is_int($B['meta'] ?? null) || !in_array($B['meta'], $tipo === 'e' ? ALIA_METAS : PARC_METAS, true)) {
                erro('parc_meta', 'Escolha uma das metas da lista.');
            }
            if (parc_de($tipo, $meu[0], $meu[1])) {
                erro('parc_ja', 'Seu ' . $oque . ' já tem ' . $pacto . '. Encerre-a antes de propor outra.');
            }
            if (um("SELECT id FROM parcerias WHERE tipo=? AND estado='pedida' AND uf_a=? AND cid_a=? LIMIT 1", [$tipo, $meu[0], $meu[1]])) {
                erro('parc_enviado', 'Seu ' . $oque . ' já tem um pedido esperando resposta. Cancele-o para fazer outro.');
            }
            if (!pelotao_contas($uf, $tipo === 'c' ? $cid : null)) {
                erro('parc_alvo', 'Esse ' . $oque . ' ainda não tem ninguém no jogo.');
            }
            if (!parc_cmd($uf, $cid, $t)) {
                erro('parc_sem_cmd', 'Esse ' . $oque . ' está sem comandante: ninguém de lá jogou nos últimos 7 dias.');
            }
            if (parc_de($tipo, $uf, $cid)) {
                erro('parc_ocupado', 'Esse ' . $oque . ' já tem ' . $pacto . '.');
            }
            if (um("SELECT id FROM parcerias WHERE tipo=? AND estado='pedida' AND uf_a=? AND cid_a=? AND uf_b=? AND cid_b=? LIMIT 1", [$tipo, $uf, $cid, $meu[0], $meu[1]])) {
                erro('parc_cruzado', 'Esse ' . $oque . ' já propôs ' . $pacto . ' ao seu. Responda ao pedido dele.');
            }
            if ((int)um("SELECT COUNT(*) n FROM parcerias WHERE tipo=? AND estado='pedida' AND uf_b=? AND cid_b=?", [$tipo, $uf, $cid])['n'] >= PARC_RECEBE) {
                erro('parc_cheio', 'Esse ' . $oque . ' já tem muitos pedidos esperando resposta. Tente outro.');
            }
            // até 6 pedidos por dia pela mesma conta (propor, cancelar e propor de novo)
            limite($lim . 'p' . $id, 6, 86400);
            faz("INSERT INTO parcerias(tipo, uf_a, cid_a, uf_b, cid_b, meta, estado, criada) VALUES(?,?,?,?,?,?,'pedida',?)", [$tipo, $meu[0], $meu[1], $uf, $cid, $B['meta'], $t]);
            break;

        case 'aceitar':
            $P = $pedido();
            if (parc_de($tipo, $meu[0], $meu[1])) {
                erro('parc_ja', 'Seu ' . $oque . ' já tem ' . $pacto . '. Encerre-a antes de aceitar outra.');
            }
            if (parc_de($tipo, (string)$P['uf_a'], (string)$P['cid_a'])) {
                faz('DELETE FROM parcerias WHERE id=?', [$P['id']]);
                solta();
                erro('parc_ocupado', 'Esse ' . $oque . ' já fechou ' . $pacto . ' com outro.');
            }
            faz("UPDATE parcerias SET estado='ativa', aceita=?, visto_seg=? WHERE id=?", [$t, $S['seg'], $P['id']]);
            // os outros pedidos dos 2 lados somem: cada um só tem uma parceria
            $ufs = [(string)$P['uf_a'], $meu[0]];
            foreach ([[(string)$P['uf_a'], (string)$P['cid_a']], $meu] as $l) {
                foreach (todos("SELECT uf_a, uf_b FROM parcerias WHERE tipo=? AND estado='pedida' AND ((uf_a=? AND cid_a=?) OR (uf_b=? AND cid_b=?))", [$tipo, $l[0], $l[1], $l[0], $l[1]]) as $x) {
                    $ufs[] = (string)$x['uf_a'];
                    $ufs[] = (string)$x['uf_b'];
                }
                faz("DELETE FROM parcerias WHERE tipo=? AND estado='pedida' AND ((uf_a=? AND cid_a=?) OR (uf_b=? AND cid_b=?))", [$tipo, $l[0], $l[1], $l[0], $l[1]]);
            }
            parc_esquece($tipo, ...$ufs);
            break;

        case 'recusar':
            $P = $pedido();
            faz('DELETE FROM parcerias WHERE id=?', [$P['id']]);
            break;

        case 'cancelar':
            faz("DELETE FROM parcerias WHERE tipo=? AND estado='pedida' AND uf_a=? AND cid_a=?", [$tipo, $meu[0], $meu[1]]);
            break;

        case 'encerrar':
            $P = parc_de($tipo, $meu[0], $meu[1]);
            if (!$P) {
                erro('parc_nao', 'Seu ' . $oque . ' não tem ' . $pacto . '.');
            }
            faz('DELETE FROM parc_metas WHERE parc_id=?', [$P['id']]);
            faz('DELETE FROM parcerias WHERE id=?', [$P['id']]);
            parc_esquece($tipo, (string)$P['uf_a'], (string)$P['uf_b']);
            break;
    }
    solta();
    // toda ação que deu certo responde a mesma leitura, já com o que mudou, no estado da conta
    unset($B['uf'], $B['cidade'], $B['id'], $B['meta']);
    parc_resposta($tipo, $B, um('SELECT * FROM contas WHERE id=?', [$id]));
}
