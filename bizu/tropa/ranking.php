<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Ranking do jogo "Avante, Tropa!" (22/12/2026): entre os estados, entre as cidades e entre todos os jogadores.
   Este arquivo só funciona chamado pelo api.php (api.php?a=ranking); aberto direto, responde 404 e não faz nada.
   Pontos: os mesmos que dão o nível (prog.pts da conta). Entra quem pode jogar: conta ativa e conta que espera a
   liberação do @. O estado vem da cidade. A resposta leva só o que aparece na tela: nunca e-mail, sessão ou código.
   A conta é feita no máximo uma vez por minuto e fica guardada em meta('ranking_cache'). */

// nome que os outros veem: a regra de nomeDe(); quem está na lista com "não mostrar" também aparece com o apelido
function ranking_nome(array $c): string
{
    if ($c['mostrar'] !== null && !(int)$c['mostrar']) {
        return apelidoDaConta($c);
    }
    return nomeDe($c);
}

// a conta de quem pede, pela sessão (a mesma leitura de logado()). Visitante ou sessão vencida: null, sem erro
function ranking_conta(array $B): ?array
{
    $t = is_string($B['tok'] ?? null) ? $B['tok'] : '';
    $s = preg_match('/^[a-f0-9]{64}$/', $t) ? um('SELECT * FROM sessoes WHERE tok=?', [hash('sha256', $t)]) : null;
    if (!$s || (int)$s['visto'] <= time() - 180 * 86400) {
        return null;
    }
    $c = um('SELECT c.id, c.arroba, c.apelido, c.estado, m.mostrar FROM contas c LEFT JOIN militares m ON m.id=c.militar_id WHERE c.id=?', [$s['conta_id']]);
    if (!$c || ($c['estado'] !== 'ativa' && $c['estado'] !== 'dono')) {
        return null;
    }
    if ((int)$s['visto'] < time() - 3600) {
        faz('UPDATE sessoes SET visto=? WHERE tok=?', [time(), $s['tok']]);
        faz('UPDATE contas SET visto=? WHERE id=?', [time(), $c['id']]);
    }
    return $c;
}

// faz a conta inteira: 2 consultas, sem depender das funções JSON do SQLite
function ranking_calcula(): array
{
    $l = todos("SELECT c.id, c.arroba, c.apelido, c.estado, c.prog, c.cidade, c.uf, m.cidade mcidade, m.uf muf, m.alist, m.mostrar
        FROM contas c LEFT JOIN militares m ON m.id=c.militar_id WHERE c.estado IN ('ativa','dono')");
    // lugar na fila das patentes (quantos têm alist>0 e alist <= o da pessoa), de todos de uma vez
    $fila = [];
    foreach ($l as $c) {
        if ((int)$c['alist'] > 0) {
            foreach (todos('SELECT alist FROM militares WHERE alist>0 ORDER BY alist') as $i => $m) {
                $fila[(int)$m['alist']] = $i + 1;
            }
            break;
        }
    }
    $gente = [];
    foreach ($l as $c) {
        $J = progLimpo(json_decode((string)$c['prog'], true));
        $doMilitar = (string)($c['mcidade'] ?? '') !== '';
        $cidade = $doMilitar ? (string)$c['mcidade'] : (string)$c['cidade'];
        $uf = $doMilitar ? (string)$c['muf'] : (string)$c['uf'];
        if ($cidade === '' || $uf === '') {
            $cidade = '';
            $uf = '';
        }
        $ordem = $fila[(int)$c['alist']] ?? 0;
        $gente[] = ['id' => (int)$c['id'], 'nome' => ranking_nome($c), 'uf' => $uf, 'cidade' => $cidade,
            'patente' => $ordem > 0 ? patente($ordem) : 'Soldado', 'nivel' => nivel($J['pts']), 'pts' => $J['pts']];
    }
    usort($gente, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: $a['id'] <=> $b['id'];
    });
    $est = [];
    $cid = [];
    foreach ($gente as $g) {
        if ($g['uf'] === '') {
            continue;
        }
        $k = $g['cidade'] . '|' . $g['uf'];
        $est[$g['uf']] = $est[$g['uf']] ?? ['uf' => $g['uf'], 'pts' => 0, 'n' => 0];
        $est[$g['uf']]['pts'] += $g['pts'];
        $est[$g['uf']]['n']++;
        $cid[$k] = $cid[$k] ?? ['nome' => $g['cidade'], 'uf' => $g['uf'], 'pts' => 0, 'n' => 0];
        $cid[$k]['pts'] += $g['pts'];
        $cid[$k]['n']++;
    }
    $est = array_values($est);
    usort($est, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: $b['n'] <=> $a['n'] ?: strcmp($a['uf'], $b['uf']);
    });
    uasort($cid, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: $b['n'] <=> $a['n'] ?: strcmp($a['nome'], $b['nome']) ?: strcmp($a['uf'], $b['uf']);
    });
    $lugar = array_flip(array_keys($cid));
    // a ordem completa: [conta, pontos, lugar da cidade na lista de cidades (-1 = sem cidade)], para achar a posição de qualquer conta
    $ordem = [];
    foreach ($gente as $g) {
        $ordem[] = [$g['id'], $g['pts'], $g['uf'] === '' ? -1 : $lugar[$g['cidade'] . '|' . $g['uf']]];
    }
    return ['v' => 1, 't' => time(), 'n' => count($gente), 'estados' => $est, 'cid' => array_values($cid), 'geral' => array_slice($gente, 0, 100), 'ordem' => $ordem];
}

// $guarda: usa a conta guardada (até 60 s) e guarda a nova. $refaz: não lê a guardada
function ranking_dados(bool $guarda, bool $refaz = false): array
{
    if ($guarda && !$refaz) {
        $d = json_decode(meta('ranking_cache'), true);
        $t = is_array($d) && ($d['v'] ?? 0) === 1 ? (int)($d['t'] ?? 0) : 0;
        if ($t > time() - 60 && $t <= time() + 5) {
            return $d;
        }
    }
    $d = ranking_calcula();
    if ($guarda) {
        $j = json_encode($d, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($j !== false) {
            meta('ranking_cache', $j);
        }
    }
    return $d;
}

// a posição de uma conta no geral, a do estado dela e a da cidade dela; null se a conta não está na lista
function ranking_eu(array $d, array $c): ?array
{
    $id = (int)$c['id'];
    foreach ($d['ordem'] as $i => $o) {
        if ((int)$o[0] !== $id) {
            continue;
        }
        $lugar = $d['cid'][(int)$o[2]] ?? null;
        $uf = $lugar ? (string)$lugar['uf'] : '';
        $posUf = 0;
        foreach ($d['estados'] as $k => $e) {
            if ($uf !== '' && $e['uf'] === $uf) {
                $posUf = $k + 1;
                break;
            }
        }
        return ['id' => $id, 'nome' => ranking_nome($c), 'pts' => (int)$o[1], 'nivel' => nivel((int)$o[1]), 'pos' => $i + 1,
            'uf' => $uf, 'posUf' => $posUf, 'cidade' => $lugar ? (string)$lugar['nome'] : '', 'posCidade' => $lugar ? (int)$o[2] + 1 : 0];
    }
    return null;
}

function ranking_pedido(array $B): void
{
    global $TESTE;
    limite('ranking:' . ip(), 240, 600);
    $c = ranking_conta($B);
    // no modo de teste a conta é refeita a cada pedido, a não ser que o pedido traga _cache:1
    $guarda = !$TESTE || !empty($B['_cache']);
    $d = ranking_dados($guarda);
    $eu = $c ? ranking_eu($d, $c) : null;
    if ($c && !$eu && $guarda) {
        // conta criada depois da última conta guardada: refaz agora, para a pessoa já se ver na lista
        $d = ranking_dados(true, true);
        $eu = ranking_eu($d, $c);
    }
    sai(['ok' => true, 'atualizado' => (int)$d['t'], 'jogadores' => (int)$d['n'], 'chat' => is_file(__DIR__ . '/chat.php'),
        'estados' => $d['estados'], 'cidades' => array_slice($d['cid'], 0, 100), 'geral' => $d['geral'], 'eu' => $eu]);
}
