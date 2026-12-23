<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Pelotões do jogo "Avante, Tropa!" (22/12/2026): cada cidade é um pelotão do exército do estado.
   Este arquivo só funciona chamado pelo api.php (api.php?a=pelotao); aberto direto, responde 404 e não faz nada.

   Regras (as do plano: "cada cidade é um pelotão; placar dos pelotões dentro do exército; sem moderação"):
   - Automático: a cidade da conta é o pelotão da pessoa. Ninguém cria, escolhe nome nem aceita ninguém.
   - Semana: a mesma da guerra, de segunda, 0h, a domingo, 18h.
   - Pontos do pelotão na semana: a soma, dia a dia, da melhor partida de cada militar da cidade (a mesma partida
     que vale na guerra: a coluna "prova", registrada pelo servidor). Jogar 2 vezes no dia não soma 2 vezes.
   - A partida fica com a cidade em que a pessoa estava quando jogou (coluna "cidade" da partida).
   - Comandante do pelotão: o militar de maior patente da cidade que jogou nos últimos 7 dias; no empate, o mais
     antigo na fila das patentes. Sem ninguém jogando, o pelotão fica sem comandante. É só um título.
   - Domingo, das 15h às 20h: o placar fica parado nas 15h. Os pontos do domingo dariam pista do placar da final,
     que a guerra esconde até o episódio.
   - Sem prêmio nesta etapa: nunca patente, estrela nem vantagem na partida.
   A resposta leva só o que aparece na tela: o nome que os outros já veem no ranking, a patente e os pontos.
   A lista de militares só sai para quem é do pelotão. O pódio de cada semana fica guardado em meta('pelotao:S:<segunda>'). */
require_once __DIR__ . '/guerra.php';

const PELOTAO_LISTA = 100;   // pelotões na lista do estado
const PELOTAO_GENTE = 30;    // militares na lista do pelotão
const PELOTAO_ATIVO = 7;     // dias: quem jogou neste prazo pode comandar
const PELOTAO_PODIO = 3;     // pelotões guardados de cada estado quando a semana fecha

// a semana do placar vista em $t. "ate": só vale partida terminada antes desta hora
function pelotao_semana(int $t): array
{
    $seg = guerra_seg($t);
    $dom = guerra_mais($seg, 6);
    $fim = guerra_hora($dom, GUERRA_FIM);
    $esc = guerra_hora($dom, GUERRA_ESCONDE);
    $anu = guerra_hora($dom, GUERRA_ANUNCIO);
    $parado = $t >= $esc && $t < $anu;
    return ['seg' => $seg, 'dom' => $dom, 'fim' => $fim, 'anuncio' => $anu, 'proxima' => guerra_hora(guerra_mais($seg, 7), 0),
        'parado' => $parado, 'ate' => $parado ? $esc : $fim, 'aberta' => $t < $fim];
}
// os pontos de uma semana: [uf][cidade] => ['pts' => soma, 'c' => [conta => [pontos, dias em que lutou]]]
function pelotao_soma(string $seg, int $ate, ?string $uf = null, ?string $cidade = null): array
{
    $sql = "SELECT uf, cidade, conta_id, dia, MAX(prova) p FROM partidas WHERE dia>=? AND dia<=? AND fim>0 AND fim<? AND prova>0 AND cidade<>''";
    $p = [$seg, guerra_mais($seg, 6), $ate];
    if ($uf !== null) {
        $sql .= ' AND uf=?';
        $p[] = $uf;
    }
    if ($cidade !== null) {
        $sql .= ' AND cidade=?';
        $p[] = $cidade;
    }
    $r = [];
    foreach (todos($sql . ' GROUP BY uf, cidade, conta_id, dia', $p) as $x) {
        $u = (string)$x['uf'];
        $c = (string)$x['cidade'];
        $id = (int)$x['conta_id'];
        if (!in_array($u, GUERRA_UFS, true)) {
            continue;
        }
        if (!isset($r[$u][$c])) {
            $r[$u][$c] = ['pts' => 0, 'c' => []];
        }
        if (!isset($r[$u][$c]['c'][$id])) {
            $r[$u][$c]['c'][$id] = [0, 0];
        }
        $r[$u][$c]['pts'] += (int)$x['p'];
        $r[$u][$c]['c'][$id][0] += (int)$x['p'];
        $r[$u][$c]['c'][$id][1]++;
    }
    return $r;
}
// lugar de cada um na fila das patentes: alist => lugar (lido uma vez por pedido)
function pelotao_fila(): array
{
    static $f = null;
    if ($f === null) {
        $f = [];
        foreach (todos('SELECT alist FROM militares WHERE alist>0 ORDER BY alist') as $i => $m) {
            $f[(int)$m['alist']] = $i + 1;
        }
    }
    return $f;
}
// as contas que jogam e estão num estado (ou numa cidade dele): [id, nome que os outros veem, cidade, lugar na fila, patente]
function pelotao_contas(string $uf, ?string $cidade = null): array
{
    $sql = "SELECT c.id, c.arroba, c.apelido, c.estado, c.cidade, c.uf, c.transf, m.cidade mcidade, m.uf muf, m.alist, m.mostrar
        FROM contas c LEFT JOIN militares m ON m.id=c.militar_id WHERE c.estado IN ('ativa','dono') AND (c.uf=? OR m.uf=?)";
    $p = [$uf, $uf];
    if ($cidade !== null) {
        $sql .= ' AND (c.cidade=? OR m.cidade=?)';
        $p[] = $cidade;
        $p[] = $cidade;
    }
    $l = todos($sql, $p);
    $fila = [];
    foreach ($l as $c) {
        if ((int)$c['alist'] > 0) {
            $fila = pelotao_fila();
            break;
        }
    }
    $r = [];
    foreach ($l as $c) {
        // o lugar da pessoa: o do militar, se ele tem cidade; senão, o da conta (a regra de lugarDe())
        $doMilitar = (string)($c['mcidade'] ?? '') !== '';
        $cid = $doMilitar ? (string)$c['mcidade'] : (string)$c['cidade'];
        $u = $doMilitar ? (string)$c['muf'] : (string)$c['uf'];
        if ($u !== $uf || $cid === '' || ($cidade !== null && $cid !== $cidade)) {
            continue;
        }
        $ordem = $fila[(int)$c['alist']] ?? 0;
        // quem está na lista com "não mostrar" aparece com o apelido, como no ranking
        $nome = $c['mostrar'] !== null && !(int)$c['mostrar'] ? apelidoDaConta($c) : nomeDe($c);
        $r[] = ['id' => (int)$c['id'], 'nome' => $nome, 'cidade' => $cid, 'ordem' => $ordem, 'patente' => $ordem > 0 ? patente($ordem) : 'Soldado', 'transf' => (int)$c['transf']];
    }
    return $r;
}
// quem terminou alguma partida nos últimos PELOTAO_ATIVO dias: conta => true
function pelotao_ativos(int $t): array
{
    $de = $t - PELOTAO_ATIVO * 86400;
    $r = [];
    foreach (todos('SELECT DISTINCT conta_id FROM partidas WHERE dia>=? AND fim>? AND fim<=?', [date('Y-m-d', $de), $de, $t]) as $x) {
        $r[(int)$x['conta_id']] = true;
    }
    return $r;
}
// quem manda entre 2 militares: o de lugar mais antigo na fila; quem não tem lugar (soldado) vem depois; no empate, a conta mais antiga
function pelotao_manda(array $a, array $b): bool
{
    $oa = $a['ordem'] > 0 ? $a['ordem'] : PHP_INT_MAX;
    $ob = $b['ordem'] > 0 ? $b['ordem'] : PHP_INT_MAX;
    return $oa !== $ob ? $oa < $ob : $a['id'] < $b['id'];
}
// ordem do placar: mais pontos, depois mais gente que lutou; sem ponto nenhum, mais gente no jogo; por fim, o nome
function pelotao_antes(array $a, array $b): int
{
    return $b['pts'] <=> $a['pts'] ?: $b['lutaram'] <=> $a['lutaram'] ?: ($a['pts'] > 0 ? 0 : $b['n'] <=> $a['n']) ?: strcmp($a['cidade'], $b['cidade']);
}
// todos os pelotões de um estado, em ordem: cidade, pontos da semana, contas no jogo, quantos lutaram e o comandante
function pelotao_calcula(string $uf, array $S, int $t): array
{
    $soma = pelotao_soma($S['seg'], $S['ate'], $uf)[$uf] ?? [];
    $ativos = pelotao_ativos($S['parado'] ? $S['ate'] : $t);
    $P = [];
    $cmd = [];
    $novo = function (string $cid): array {
        return ['cidade' => $cid, 'pts' => 0, 'n' => 0, 'lutaram' => 0, 'cmd' => '', 'pat' => '', 'cid' => 0];
    };
    // quem chegou transferido há menos de TRANSF_CMD dias ainda não comanda
    $chegou = ($S['parado'] ? $S['ate'] : $t) - TRANSF_CMD * 86400;
    foreach (pelotao_contas($uf) as $c) {
        $k = $c['cidade'];
        if (!isset($P[$k])) {
            $P[$k] = $novo($k);
        }
        $P[$k]['n']++;
        if (isset($ativos[$c['id']]) && $c['transf'] <= $chegou && (!isset($cmd[$k]) || pelotao_manda($c, $cmd[$k]))) {
            $cmd[$k] = $c;
        }
    }
    foreach ($soma as $k => $x) {
        $k = (string)$k;
        if (!isset($P[$k])) {
            $P[$k] = $novo($k);
        }
        $P[$k]['pts'] = (int)$x['pts'];
        $P[$k]['lutaram'] = count($x['c']);
    }
    foreach ($cmd as $k => $c) {
        $P[$k]['cmd'] = $c['nome'];
        $P[$k]['pat'] = $c['patente'];
        $P[$k]['cid'] = $c['id'];
    }
    $P = array_values($P);
    usort($P, 'pelotao_antes');
    return $P;
}
// a lista do estado, feita no máximo uma vez por minuto (guardada em meta). $guarda: usa e grava a guardada; $refaz: não lê
function pelotao_lista(string $uf, array $S, int $t, bool $guarda, bool $refaz = false): array
{
    $k = 'pelotao:C:' . $uf;
    if ($guarda && !$refaz) {
        $d = json_decode(meta($k), true);
        $q = is_array($d) && ($d['v'] ?? 0) === 1 ? (int)($d['t'] ?? 0) : 0;
        if ($q > time() - 60 && $q <= time() + 5 && ($d['seg'] ?? '') === $S['seg'] && (int)($d['ate'] ?? 0) === $S['ate'] && is_array($d['l'] ?? null)) {
            return $d['l'];
        }
    }
    $l = pelotao_calcula($uf, $S, $t);
    if ($guarda) {
        $j = json_encode(['v' => 1, 't' => time(), 'seg' => $S['seg'], 'ate' => $S['ate'], 'l' => $l], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($j !== false) {
            meta($k, $j);
        }
    }
    return $l;
}
// o pódio dos pelotões de cada estado numa semana que já fechou: uf => [[cidade, pontos, quantos lutaram], ...].
// Feito uma vez e guardado: conta apagada depois não muda o que já foi decidido. Semana ainda aberta: null
function pelotao_fechada(string $seg, int $t): ?array
{
    $k = 'pelotao:S:' . $seg;
    $x = json_decode(meta($k), true);
    if (is_array($x) && ($x['v'] ?? 0) === 1 && is_array($x['e'] ?? null)) {
        return $x['e'];
    }
    $fim = guerra_hora(guerra_mais($seg, 6), GUERRA_FIM);
    if ($t < $fim + 60) {
        return null;
    }
    $e = [];
    foreach (pelotao_soma($seg, $fim) as $uf => $cs) {
        $l = [];
        foreach ($cs as $cid => $c) {
            $l[] = ['cidade' => (string)$cid, 'pts' => (int)$c['pts'], 'lutaram' => count($c['c']), 'n' => 0];
        }
        usort($l, 'pelotao_antes');
        foreach (array_slice($l, 0, PELOTAO_PODIO) as $p) {
            $e[$uf][] = [$p['cidade'], $p['pts'], $p['lutaram']];
        }
    }
    faz('INSERT OR IGNORE INTO meta(k,v) VALUES(?,?)', [$k, json_encode(['v' => 1, 'e' => $e ?: new stdClass()], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES)]);
    $x = json_decode(meta($k), true);
    return is_array($x) && is_array($x['e'] ?? null) ? $x['e'] : $e;
}
// antes de as partidas de uma conta sumirem (api.php, apagaConta): guarda o pódio das semanas que já fecharam
function pelotao_guarda(): void
{
    $t = agora();
    $seg = guerra_seg($t);
    // + 60: a folga de 1 minuto de pelotao_fechada() não vale aqui. O apagar roda com a tranca: toda partida terminada antes das 18h já está gravada
    pelotao_fechada($seg, $t + 60);
    pelotao_fechada(guerra_mais($seg, -7), $t + 60);
}
// visitante que não escolheu estado: o estado em que mais gente lutou na semana (sem ninguém, São Paulo)
function pelotao_movimentado(array $S): string
{
    $x = um("SELECT uf FROM partidas WHERE dia>=? AND dia<=? AND fim>0 AND fim<? AND prova>0 AND cidade<>'' GROUP BY uf ORDER BY COUNT(DISTINCT conta_id) DESC, uf LIMIT 1", [$S['seg'], $S['dom'], $S['ate']]);
    return $x && in_array($x['uf'], GUERRA_UFS, true) ? (string)$x['uf'] : 'SP';
}
// o pelotão de quem pede: lugar no placar do estado, o comandante e os militares (só para quem é do pelotão)
function pelotao_eu(array $c, string $cidade, string $uf, array $L, array $S): ?array
{
    $pos = 0;
    $P = null;
    foreach ($L as $i => $x) {
        if ($x['cidade'] === $cidade) {
            $pos = $i + 1;
            $P = $x;
            break;
        }
    }
    if (!$P) {
        return null;
    }
    $id = (int)$c['id'];
    $soma = pelotao_soma($S['seg'], $S['ate'], $uf, $cidade)[$uf][$cidade] ?? ['pts' => 0, 'c' => []];
    $pts = $soma['c'];
    $g = [];
    foreach (pelotao_contas($uf, $cidade) as $m) {
        $m['pts'] = (int)($pts[$m['id']][0] ?? 0);
        $m['dias'] = (int)($pts[$m['id']][1] ?? 0);
        $g[] = $m;
    }
    usort($g, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: ($a['ordem'] > 0 ? $a['ordem'] : PHP_INT_MAX) <=> ($b['ordem'] > 0 ? $b['ordem'] : PHP_INT_MAX) ?: $a['id'] <=> $b['id'];
    });
    $gente = [];
    $meus = ['pts' => 0, 'dias' => 0, 'pos' => 0];
    foreach ($g as $i => $m) {
        $sou = $m['id'] === $id;
        if ($sou) {
            $meus = ['pts' => $m['pts'], 'dias' => $m['dias'], 'pos' => $i + 1];
        }
        if ($i < PELOTAO_GENTE || $sou) {
            $gente[] = ['pos' => $i + 1, 'nome' => $m['nome'], 'patente' => $m['patente'], 'pts' => $m['pts'], 'dias' => $m['dias'], 'eu' => $sou, 'cmd' => $m['id'] === (int)$P['cid']];
        }
    }
    // "velha": a lista guardada do estado ainda não tem os pontos de agora (alguém do pelotão acabou de jogar)
    return ['uf' => $uf, 'cidade' => $cidade, 'pos' => $pos, 'total' => count($L), 'pts' => (int)$soma['pts'], 'n' => (int)$P['n'], 'lutaram' => count($soma['c']),
        'cmd' => (string)$P['cmd'], 'pat' => (string)$P['pat'], 'comando' => (int)$P['cid'] === $id, 'meus' => $meus, 'gente' => $gente, 'militares' => count($g),
        'velha' => (int)$soma['pts'] !== (int)$P['pts'] || count($soma['c']) !== (int)$P['lutaram']];
}
function pelotao_pedido(array $B): void
{
    global $TESTE;
    // a página aberta pede 1 vez por minuto; a folga é para muita gente atrás do mesmo endereço (rede de celular, quartel)
    limite('pelotao:' . ip(), 600, 600);
    guerra_tabelas();
    $t = agora();
    $S = pelotao_semana($t);
    $c = guerra_conta($B);
    [$cidade, $meuUf] = $c ? lugarDe($c) : ['', ''];
    if ($cidade === '' || !in_array($meuUf, GUERRA_UFS, true)) {
        $cidade = '';
        $meuUf = '';
    }
    $uf = is_string($B['uf'] ?? null) && in_array($B['uf'], GUERRA_UFS, true) ? $B['uf'] : ($meuUf !== '' ? $meuUf : pelotao_movimentado($S));
    // no modo de teste a lista é refeita a cada pedido, a não ser que o pedido traga _cache:1
    $guarda = !$TESTE || !empty($B['_cache']);
    $L = pelotao_lista($uf, $S, $t, $guarda);
    $eu = null;
    if ($c) {
        $eu = ['uf' => '', 'cidade' => ''];
        if ($meuUf !== '') {
            $M = $meuUf === $uf ? $L : pelotao_lista($meuUf, $S, $t, $guarda);
            $eu = pelotao_eu($c, $cidade, $meuUf, $M, $S);
            if ((!$eu || $eu['velha']) && $guarda) {
                // conta criada (ou cidade mudada) depois da última lista guardada, ou partida nova no pelotão: refaz agora,
                // para a pessoa já ver o seu pelotão com os mesmos pontos no cartão e na lista do estado
                $M = pelotao_lista($meuUf, $S, $t, true, true);
                if ($meuUf === $uf) {
                    $L = $M;
                }
                $eu = pelotao_eu($c, $cidade, $meuUf, $M, $S);
            }
            unset($eu['velha']);
            $eu = $eu ?: ['uf' => $meuUf, 'cidade' => $cidade];
        }
    }
    // o pódio da semana passada (e o desta, quando ela fecha: fica guardado para a semana que vem)
    pelotao_fechada($S['seg'], $t);
    $ant = guerra_mais($S['seg'], -7);
    $podio = [];
    foreach ((pelotao_fechada($ant, $t) ?? [])[$uf] ?? [] as $p) {
        $podio[] = ['cidade' => (string)$p[0], 'pts' => (int)$p[1], 'lutaram' => (int)$p[2]];
    }
    $lutaram = 0;
    $lista = [];
    foreach ($L as $i => $x) {
        $lutaram += (int)$x['lutaram'];
        if ($i < PELOTAO_LISTA) {
            unset($x['cid']);
            $lista[] = $x;
        }
    }
    sai(['ok' => true, 'agora' => $t * 1000,
        'semana' => ['id' => $S['seg'], 'n' => guerra_numero($S['seg']), 'fim' => $S['fim'] * 1000, 'anuncio' => $S['anuncio'] * 1000, 'proxima' => $S['proxima'] * 1000,
            'aberta' => $S['aberta'], 'parado' => $S['parado']],
        'uf' => $uf, 'total' => count($L), 'lutaram' => $lutaram, 'pelotoes' => $lista,
        'anterior' => $podio ? ['id' => $ant, 'podio' => $podio] : null, 'eu' => $eu]);
}
