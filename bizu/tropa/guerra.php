<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Guerra semanal entre os exércitos dos estados do jogo "Avante, Tropa!" (22/12/2026).
   Este arquivo só funciona chamado pelo api.php (api.php?a=guerra); aberto direto, responde 404 e não faz nada.

   Regras (as do plano):
   - Temporada: de segunda, 0h, a domingo, 18h. O campeão aparece no domingo às 20h (hora do episódio).
   - Segunda a sexta: os 27 estados, em ordem de alistados, formam 5 chaves (6, 6, 5, 5 e 5). Na chave, cada dia
     tem um rival diferente e ninguém se repete. Vitória 3 pontos, empate 1. Na chave de 5, cada estado folga 1 dia.
   - Sábado: dia de desafio, valendo o dobro (6 e 2). De segunda a sexta, o comandante do estado (o militar de maior
     patente que jogou nos últimos 7 dias, se for coronel ou tenente-coronel) escolhe o rival: qualquer estado que esteja
     na frente do seu no placar da hora, ou até 3 posições atrás. No sábado, os desafios valem na ordem do placar de sexta:
     quem está melhor colocado escolhe primeiro; se o rival já foi levado, o desafio cai. Quem ficou sem par enfrenta o
     vizinho de placar (1º x 2º, 3º x 4º...), e o último folga.
   - Domingo, até 18h: final entre os 2 primeiros do placar. Empate na final: fica com quem estava na frente.
   - Força do estado no dia: soma das 10 melhores partidas do dia (de cada conta vale só a melhor) + 1% por conta
     que lutou, até +20%, + 2% por quartel de pé no estado, até +10% (quartel.php). Sem ninguém lutando, a força é 0 e não há ponto: quem não luta não ganha nada.
   - Folga de segunda a sexta: vale os pontos de uma vitória (3) se alguém do estado lutou no dia. Assim todo estado
     pode chegar aos mesmos 15 pontos, na chave de 6 ou na de 5. Folga de sábado (o último do placar): 2 pontos se
     alguém lutou; ali a folga não é da tabela, e uma vitória de graça em dobro pesaria demais no placar.
   - Só vale partida registrada pelo servidor, e dela vale a coluna "prova": os pontos que cabem no tempo que o
     servidor mediu (api.php, pedido "partida"). Pontuação alta mandada cedo demais não soma na guerra.
   - Prêmios (só em temporada numerada, de GUERRA_T1 em diante; antes disso é treino): 10 estrelas e a insígnia para
     quem lutou 3 dias ou mais pelo campeão; 5 estrelas para o 2º e o 3º; medalha para o destaque de cada estado.
     Quem se transferiu e lutou 3 dias por 2 estados do pódio leva um prêmio só: o maior.
     Tudo de aparência: nunca patente nem vantagem na partida.
   Os dias fechados ficam guardados em meta('guerra:D:<dia>'): conta apagada depois não muda o que já foi decidido. */

const GUERRA_UFS = ['AC', 'AL', 'AP', 'AM', 'BA', 'CE', 'DF', 'ES', 'GO', 'MA', 'MT', 'MS', 'MG', 'PA', 'PB', 'PR', 'PE', 'PI', 'RJ', 'RN', 'RS', 'RO', 'RR', 'SC', 'SP', 'SE', 'TO'];
const GUERRA_T1 = '2026-12-28';// segunda-feira (AAAA-MM-DD) em que começa a Temporada 1. Vazio: semanas de treino, sem prêmio
const GUERRA_CHAVE = 6;        // máximo de estados por chave (27 estados: 5 chaves de 6, 6, 5, 5 e 5)
const GUERRA_MELHORES = 10;    // partidas que somam na força do dia
const GUERRA_ESCONDE = 15;     // domingo: hora em que o placar da final some
const GUERRA_FIM = 18;         // domingo: hora em que a final acaba
const GUERRA_ANUNCIO = 20;     // domingo: hora em que o campeão aparece
const GUERRA_ATRAS = 3;        // desafio de sábado: quantas posições atrás da sua o comandante pode escolher
const GUERRA_DESAFIA = 600;    // só coronel (1 a 300) e tenente-coronel (301 a 600) lançam o desafio
const GUERRA_PROVA_DESDE = 1797984660;   // 22/12/2026 21h11: desde aí toda partida já guarda a "prova" (os pontos que valem)

function guerra_tabelas(): void
{
    static $ok = false;
    if ($ok || ($ok = meta('guerra_tabelas') === '3')) {
        return;
    }
    db()->exec('CREATE TABLE IF NOT EXISTS guerra_premios(temporada TEXT NOT NULL, conta_id INTEGER NOT NULL, tipo TEXT NOT NULL, uf TEXT NOT NULL,
        estrelas INTEGER NOT NULL DEFAULT 0, criado INTEGER NOT NULL, PRIMARY KEY(temporada, conta_id, tipo))');
    db()->exec('CREATE INDEX IF NOT EXISTS guerra_premios_conta ON guerra_premios(conta_id, temporada)');
    // a força do dia e a melhor partida de cada conta saem só deste índice, sem ler a tabela
    db()->exec('CREATE INDEX IF NOT EXISTS partidas_guerra ON partidas(dia, uf, conta_id, prova, fim)');
    // o desafio de sábado: um por estado e semana
    db()->exec('CREATE TABLE IF NOT EXISTS guerra_desafios(seg TEXT NOT NULL, uf TEXT NOT NULL, rival TEXT NOT NULL, criado INTEGER NOT NULL, PRIMARY KEY(seg, uf))');
    if (meta('guerra_tabelas') === '2') {
        meta('guerra_tabelas', '3');       // banco que já tinha a guerra: só faltava a tabela dos desafios
        $ok = true;
        return;
    }
    // roda uma vez só. Partidas de antes da coluna "prova" existir: valem os pontos registrados...
    db()->exec('UPDATE partidas SET prova=pontos WHERE prova=0 AND pontos>0 AND fim>0 AND fim<' . GUERRA_PROVA_DESDE);
    // ...e as da Linha de Frente de antes da guerra ganham o mesmo teto de tempo das novas (a mesma conta do api.php)
    db()->exec("UPDATE partidas SET prova=MIN(prova, teto*(3375+55*MIN(75, MAX(0, fim-inicio)+2))/7500) WHERE jogo='fre' AND fim>0 AND prova>0");
    meta('guerra_tabelas', '3');
    $ok = true;
}
// chamada pelo api.php ANTES de apagar as partidas de uma conta: os dias que já acabaram ficam guardados como foram
// (sem isto, um dia que ninguém consultou depois de acabar mudaria de resultado com a conta apagada)
function guerra_guarda(): void
{
    $t = agora();
    $seg = guerra_seg($t);
    $i = (int)date('N', $t) - 1;
    for ($d = 0; $d < min($i, 6); $d++) {
        guerra_fechado(guerra_mais($seg, $d), $t + 60);
    }
    $fim = guerra_hora(guerra_mais($seg, 6), GUERRA_FIM);
    if ($i === 6 && $t >= $fim) {
        guerra_fechado(guerra_mais($seg, 6), $t + 60, $fim);
    }
    // a semana passada, se a guerra abriu nela e ainda não foi fechada (segunda cedo, antes de alguém abrir a página)
    $ant = guerra_mais($seg, -7);
    if (meta('guerra:T:' . $ant) !== '' && meta('guerra:F:' . $ant) === '') {
        for ($d = 0; $d < 6; $d++) {
            guerra_fechado(guerra_mais($ant, $d), $t);
        }
        guerra_fechado(guerra_mais($ant, 6), $t, guerra_hora(guerra_mais($ant, 6), GUERRA_FIM));
    }
}
// chamada pelo api.php quando uma conta é apagada: as condecorações vão embora junto
function guerra_apaga(int $conta): void
{
    guerra_tabelas();
    faz('DELETE FROM guerra_premios WHERE conta_id=?', [$conta]);
}

/* ---------- calendário ---------- */
function guerra_t1(): string
{
    global $TESTE, $CORPO;
    $t = $TESTE && is_string($CORPO['_t1'] ?? null) ? $CORPO['_t1'] : GUERRA_T1;
    return preg_match('/^\d{4}-\d\d-\d\d$/', $t) ? $t : '';
}
// a segunda-feira da semana de $t
function guerra_seg(int $t): string
{
    return date('Y-m-d', strtotime(date('Y-m-d', $t) . ' 12:00:00') - ((int)date('N', $t) - 1) * 86400);
}
function guerra_mais(string $dia, int $n): string
{
    return date('Y-m-d', strtotime($dia . ' 12:00:00') + $n * 86400);
}
function guerra_hora(string $dia, int $h): int
{
    return (int)strtotime($dia . sprintf(' %02d:00:00', $h));
}
// 0 = treino; 1 em diante = temporada numerada
function guerra_numero(string $seg): int
{
    $t1 = guerra_t1();
    if ($t1 === '' || $seg < $t1) {
        return 0;
    }
    return intdiv((int)round((strtotime($seg . ' 12:00:00') - strtotime($t1 . ' 12:00:00')) / 86400), 7) + 1;
}

/* ---------- temporada: a ordem dos estados (por alistados) fica fixa na primeira consulta da semana ---------- */
function guerra_temporada(string $seg): array
{
    $k = 'guerra:T:' . $seg;
    for ($i = 0; $i < 2; $i++) {
        $x = json_decode(meta($k), true);
        if (is_array($x) && ($x['v'] ?? 0) === 1 && is_array($x['ufs'] ?? null) && count($x['ufs']) === count(GUERRA_UFS)) {
            return $x;
        }
        $n = array_fill_keys(GUERRA_UFS, 0);
        foreach (todos("SELECT uf, COUNT(*) n FROM militares WHERE alist>0 AND cidade<>'' GROUP BY uf") as $r) {
            if (isset($n[$r['uf']])) {
                $n[$r['uf']] = (int)$r['n'];
            }
        }
        $ufs = [];
        foreach (GUERRA_UFS as $u) {
            $ufs[] = [$u, $n[$u]];
        }
        usort($ufs, function ($a, $b) {
            return $b[1] <=> $a[1] ?: strcmp($a[0], $b[0]);
        });
        // se dois pedidos chegam juntos, vale o primeiro que gravou
        faz('INSERT OR IGNORE INTO meta(k,v) VALUES(?,?)', [$k, json_encode(['v' => 1, 'seg' => $seg, 'ufs' => $ufs])]);
    }
    erro('guerra', 'A guerra não abriu. Tente de novo em instantes.');
}

/* ---------- confrontos ---------- */
// rodada $d de um todos-contra-todos (método do círculo). Devolve pares [a, b]; b = null é folga
function guerra_rodada(array $times, int $d): array
{
    $n = count($times);
    if ($n < 2) {
        return $n ? [[$times[0], null]] : [];
    }
    if ($n % 2) {
        $times[] = null;
        $n++;
    }
    $r = $d % ($n - 1);
    $resto = array_slice($times, 1);
    $l = array_merge([$times[0]], array_slice($resto, $r), array_slice($resto, 0, $r));
    $pares = [];
    for ($i = 0; $i < $n / 2; $i++) {
        $a = $l[$i];
        $b = $l[$n - 1 - $i];
        $pares[] = $a === null ? [$b, null] : [$a, $b];
    }
    return $pares;
}
// as chaves, do maior estado para o menor, com tamanhos o mais iguais possível (27 estados: 6, 6, 5, 5 e 5)
function guerra_chaves(array $ordem): array
{
    $n = count($ordem);
    if ($n < 1) {
        return [];
    }
    $g = intdiv($n + GUERRA_CHAVE - 1, GUERRA_CHAVE);
    $chaves = [];
    $i = 0;
    for ($k = 0; $k < $g; $k++) {
        $t = intdiv($n, $g) + ($k < $n % $g ? 1 : 0);
        $chaves[] = array_slice($ordem, $i, $t);
        $i += $t;
    }
    return $chaves;
}
function guerra_pares_chaves(array $ordem, int $d): array
{
    $pares = [];
    foreach (guerra_chaves($ordem) as $chave) {
        $pares = array_merge($pares, guerra_rodada($chave, $d));
    }
    return $pares;
}
// sábado: vizinhos de placar; com número ímpar, o último folga
function guerra_pares_placar(array $ordem): array
{
    $pares = [];
    for ($i = 0; $i < count($ordem); $i += 2) {
        $pares[] = [$ordem[$i], $ordem[$i + 1] ?? null];
    }
    return $pares;
}
// os desafios lançados numa semana: uf => rival
function guerra_desafios(string $seg): array
{
    guerra_tabelas();
    $r = [];
    foreach (todos('SELECT uf, rival FROM guerra_desafios WHERE seg=? ORDER BY criado, uf', [$seg]) as $x) {
        $r[(string)$x['uf']] = (string)$x['rival'];
    }
    return $r;
}
// sábado: primeiro os desafios, na ordem do placar; depois, vizinhos de placar entre quem sobrou.
// $D: os desafios (uf => rival). Devolve os pares; o par que nasceu de desafio leva quem desafiou em 3º: [a, b, a]
function guerra_pares_sabado(array $ordem, array $D): array
{
    $pares = [];
    $livre = array_fill_keys($ordem, true);
    foreach ($ordem as $u) {
        $r = $D[$u] ?? '';
        if ($r !== '' && $r !== $u && isset($livre[$u], $livre[$r])) {
            $pares[] = [$u, $r, $u];
            unset($livre[$u], $livre[$r]);
        }
    }
    return array_merge($pares, guerra_pares_placar(array_keys($livre)));
}
// quem o estado pode desafiar agora: todos os da frente e até GUERRA_ATRAS posições atrás
function guerra_alvos(array $ordem, string $uf): array
{
    $i = array_search($uf, $ordem, true);
    return $i === false ? [] : array_values(array_diff(array_slice($ordem, 0, $i + 1 + GUERRA_ATRAS), [$uf]));
}

/* ---------- força ---------- */
// uf => [força, contas que lutaram, soma das melhores, corte (a 10ª melhor; 0 se menos de 10 lutaram)]
function guerra_forcas(string $dia, int $ate = 0): array
{
    $por = [];
    $sql = 'SELECT uf, conta_id, MAX(prova) p FROM partidas WHERE dia=? AND fim>0 AND prova>0' . ($ate ? ' AND fim<?' : '') . ' GROUP BY uf, conta_id';
    foreach (todos($sql, $ate ? [$dia, $ate] : [$dia]) as $r) {
        if (in_array($r['uf'], GUERRA_UFS, true)) {
            $por[(string)$r['uf']][] = (int)$r['p'];
        }
    }
    $f = [];
    // +2% por quartel de pé no estado, até +10%: vale o que estava de pé quando o dia acabou
    $q = [];
    if ($por && is_file(__DIR__ . '/quartel.php')) {
        require_once __DIR__ . '/quartel.php';
        $q = quartel_guerra($ate ?: guerra_hora(guerra_mais($dia, 1), 0), agora());
    }
    foreach ($por as $uf => $l) {
        rsort($l);
        $j = count($l);
        $s = array_sum(array_slice($l, 0, GUERRA_MELHORES));
        // conta com inteiros (meio ponto sobe): 50 pontos com 13 contas = 57, nunca 56 por erro de vírgula
        $f[$uf] = [intdiv($s * (100 + min(20, $j) + ($q[$uf] ?? 0)) + 50, 100), $j, $s, $j >= GUERRA_MELHORES ? $l[GUERRA_MELHORES - 1] : 0];
    }
    return $f;
}
// as forças de um dia que já acabou: calculadas uma vez e guardadas. $t = agora; com menos de 1 min do fim, ainda não guarda
function guerra_fechado(string $dia, int $t, int $ate = 0): array
{
    $k = 'guerra:D:' . $dia;
    $x = json_decode(meta($k), true);
    if (is_array($x) && ($x['v'] ?? 0) === 1 && is_array($x['f'] ?? null)) {
        return $x['f'];
    }
    $f = guerra_forcas($dia, $ate);
    $fim = $ate ?: guerra_hora(guerra_mais($dia, 1), 0);
    if ($t >= $fim + 60) {
        faz('INSERT OR IGNORE INTO meta(k,v) VALUES(?,?)', [$k, json_encode(['v' => 1, 'f' => $f ?: new stdClass()])]);
        $x = json_decode(meta($k), true);
        return is_array($x) && is_array($x['f'] ?? null) ? $x['f'] : $f;
    }
    return $f;
}
// [vitória, empate, folga com alguém lutando] de cada tipo de dia
function guerra_pontos(string $tipo): array
{
    return $tipo === 'dobro' ? [6, 2, 2] : [3, 1, 3];
}
function guerra_ordem(array $P): array
{
    uasort($P, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: $b['v'] <=> $a['v'] ?: $b['f'] <=> $a['f'] ?: $a['o'] <=> $b['o'];
    });
    return array_keys($P);
}
// fecha um dia: soma os pontos no placar ($P) e devolve o registro do dia
function guerra_apura(array &$P, string $dia, string $tipo, array $pares, array $F): array
{
    [$vit, $emp, $fol] = guerra_pontos($tipo);
    $duelos = [];
    $folga = [];
    foreach ($pares as $par) {
        [$a, $b] = $par;
        $fa = (int)($F[$a][0] ?? 0);
        $P[$a]['f'] += $fa;
        if ($b === null) {
            $p = $fa > 0 ? $fol : 0;
            $P[$a]['pts'] += $p;
            $folga[] = ['uf' => $a, 'f' => $fa, 'pts' => $p];
            continue;
        }
        $fb = (int)($F[$b][0] ?? 0);
        $P[$b]['f'] += $fb;
        $r = '-';
        if ($fa > $fb) {
            $r = 'a';
            $P[$a]['pts'] += $vit;
            $P[$a]['v']++;
            $P[$b]['d']++;
        } elseif ($fb > $fa) {
            $r = 'b';
            $P[$b]['pts'] += $vit;
            $P[$b]['v']++;
            $P[$a]['d']++;
        } elseif ($fa > 0) {
            $r = 'e';
            $P[$a]['pts'] += $emp;
            $P[$b]['pts'] += $emp;
            $P[$a]['e']++;
            $P[$b]['e']++;
        }
        $duelos[] = ['a' => $a, 'b' => $b, 'fa' => $fa, 'fb' => $fb, 'r' => $r] + (isset($par[2]) ? ['desafio' => $par[2]] : []);
    }
    return ['dia' => $dia, 'tipo' => $tipo, 'duelos' => $duelos, 'folga' => $folga];
}

/* ---------- o estado da guerra no instante $t (nunca no futuro: os dias fechados ficam guardados) ---------- */
function guerra_estado(int $t): array
{
    $seg = guerra_seg($t);
    $T = guerra_temporada($seg);
    $ordem0 = array_column($T['ufs'], 0);
    $P = [];
    foreach ($T['ufs'] as $k => [$u, $n]) {
        $P[$u] = ['uf' => $u, 'pts' => 0, 'v' => 0, 'e' => 0, 'd' => 0, 'f' => 0, 'n' => (int)$n, 'chave' => 0, 'o' => $k];
    }
    foreach (guerra_chaves($ordem0) as $k => $chave) {
        foreach ($chave as $u) {
            $P[$u]['chave'] = $k + 1;
        }
    }
    $i = (int)date('N', $t) - 1;            // 0 = segunda ... 6 = domingo
    $hoje = guerra_mais($seg, $i);
    $dom = guerra_mais($seg, 6);
    $D = guerra_desafios($seg);
    $dias = [];
    for ($d = 0; $d < min($i, 6); $d++) {
        $dia = guerra_mais($seg, $d);
        $pares = $d < 5 ? guerra_pares_chaves($ordem0, $d) : guerra_pares_sabado(guerra_ordem($P), $D);
        $dias[] = guerra_apura($P, $dia, $d < 5 ? 'duelo' : 'dobro', $pares, guerra_fechado($dia, $t));
    }
    $ordem = guerra_ordem($P);
    $E = ['seg' => $seg, 'n' => guerra_numero($seg), 'dia' => $i + 1, 'hoje' => $hoje, 'fim' => guerra_hora($dom, GUERRA_FIM), 'anuncio' => guerra_hora($dom, GUERRA_ANUNCIO),
        'proxima' => guerra_hora(guerra_mais($seg, 7), 0), 'dias' => $dias, 'escondido' => false, 'campeao' => null, 'resultado' => null];
    if ($i < 6) {
        $E['fase'] = $E['tipo'] = $i < 5 ? 'duelo' : 'dobro';
        $pares = $i < 5 ? guerra_pares_chaves($ordem0, $i) : guerra_pares_sabado($ordem, $D);
        $F = guerra_forcas($hoje);
    } else {
        $E['tipo'] = 'final';
        $E['fase'] = $t < $E['fim'] ? 'final' : ($t < $E['anuncio'] ? 'apuracao' : 'encerrada');
        $E['escondido'] = $t >= guerra_hora($dom, GUERRA_ESCONDE) && $t < $E['anuncio'];
        $pares = [[$ordem[0], $ordem[1]]];
        $F = $t < $E['fim'] ? guerra_forcas($hoje, $E['fim']) : guerra_fechado($hoje, $t, $E['fim']);
        if ($t >= $E['fim']) {
            [$a, $b] = $pares[0];
            $fa = (int)($F[$a][0] ?? 0);
            $fb = (int)($F[$b][0] ?? 0);
            $c = $fb > $fa ? $b : $a;
            // sem ninguém lutando a semana inteira, não há campeão
            if ($P[$c]['f'] + max($fa, $fb) > 0) {
                // fa = a força do campeão na final; fb = a do vice. Vice e 3º só existem se o estado lutou na temporada
                $v = $c === $a ? $b : $a;
                $fv = $c === $a ? $fb : $fa;
                $E['resultado'] = ['uf' => $c, 'vice' => $P[$v]['f'] + $fv > 0 ? $v : '', 'terceiro' => $P[$ordem[2]]['f'] > 0 ? $ordem[2] : '',
                    'fa' => $c === $a ? $fa : $fb, 'fb' => $fv];
            }
            // o público só vê o campeão na hora do episódio; o pedido assinado da equipe vê o resultado desde as 18h
            if ($E['fase'] === 'encerrada') {
                $E['campeao'] = $E['resultado'];
            }
        }
    }
    // o desafio de sábado: aberto de segunda a sexta. Só saem as siglas dos estados
    $E['desafio'] = ['aberto' => $i < 5, 'fecha' => guerra_hora(guerra_mais($seg, 5), 0), 'lista' => []];
    foreach ($D as $u => $r) {
        $E['desafio']['lista'][] = ['uf' => $u, 'rival' => $r];
    }
    [$E['vit'], $E['emp'], $E['fol']] = guerra_pontos($E['tipo']);
    $E['duelos'] = [];
    $E['folga'] = [];
    $E['rival'] = [];
    foreach ($pares as $par) {
        [$a, $b] = $par;
        if ($b === null) {
            $E['folga'][] = $a;
            continue;
        }
        $E['duelos'][] = ['a' => $a, 'b' => $b, 'fa' => (int)($F[$a][0] ?? 0), 'fb' => (int)($F[$b][0] ?? 0), 'ja' => (int)($F[$a][1] ?? 0), 'jb' => (int)($F[$b][1] ?? 0)] + (isset($par[2]) ? ['desafio' => $par[2]] : []);
        $E['rival'][$a] = $b;
        $E['rival'][$b] = $a;
    }
    $E['corte'] = [];
    foreach ($F as $uf => $x) {
        $E['corte'][$uf] = (int)($x[3] ?? 0);
    }
    $E['placar'] = [];
    foreach ($ordem as $u) {
        $x = $P[$u];
        unset($x['o']);
        $E['placar'][] = $x;
    }
    return $E;
}

/* ---------- fim da temporada: pódio guardado e prêmios dados uma vez só ---------- */
function guerra_fecha(string $seg): ?array
{
    $k = 'guerra:F:' . $seg;
    $x = json_decode(meta($k), true);
    if (is_array($x) && ($x['v'] ?? 0) === 1) {
        return $x;
    }
    if (meta('guerra:T:' . $seg) === '') {
        return null;       // semana em que ninguém abriu a guerra: não há o que fechar
    }
    $dom = guerra_mais($seg, 6);
    $E = guerra_estado(guerra_hora($dom, 23));
    $c = $E['campeao'];
    $x = ['v' => 1, 'id' => $seg, 'n' => $E['n'], 'uf' => $c ? $c['uf'] : '', 'vice' => $c ? $c['vice'] : '', 'terceiro' => $c ? $c['terceiro'] : '',
        'fa' => $c ? $c['fa'] : 0, 'fb' => $c ? $c['fb'] : 0];
    guerra_tabelas();
    tranca();
    if (meta($k) !== '') {
        solta();
        return json_decode(meta($k), true);
    }
    if ($c && $E['n'] > 0) {
        $fim = $E['fim'];
        $da = function (int $conta, string $tipo, string $uf, int $estrelas) use ($seg) {
            if (!um('SELECT id FROM contas WHERE id=?', [$conta])) {
                return;
            }
            if (faz('INSERT OR IGNORE INTO guerra_premios(temporada,conta_id,tipo,uf,estrelas,criado) VALUES(?,?,?,?,?,?)', [$seg, $conta, $tipo, $uf, $estrelas, time()]) && $estrelas > 0) {
                faz('UPDATE contas SET estrelas=estrelas+? WHERE id=?', [$estrelas, $conta]);
            }
        };
        // a melhor partida de cada conta em cada dia da temporada, pelo estado em que foi jogada (domingo só até as 18h)
        $l = todos('SELECT uf, conta_id, dia, MAX(prova) p FROM partidas WHERE dia>=? AND dia<=? AND fim>0 AND fim<? AND prova>0 GROUP BY uf, conta_id, dia', [$seg, $dom, $fim]);
        $nd = [];
        $soma = [];
        foreach ($l as $r) {
            $q = $r['uf'] . '|' . (int)$r['conta_id'];
            $nd[$q] = ($nd[$q] ?? 0) + 1;
            $soma[$q] = ($soma[$q] ?? 0) + (int)$r['p'];
        }
        $podio = [];
        foreach ([[$c['uf'], 'campeao', 10], [$c['vice'], 'vice', 5], [$c['terceiro'], 'terceiro', 5]] as [$u, $tipo, $estrelas]) {
            if (in_array($u, GUERRA_UFS, true) && !isset($podio[$u])) {
                $podio[$u] = [$tipo, $estrelas];
            }
        }
        $melhor = [];
        $cand = [];
        $pod = [];     // conta => [tipo, uf, estrelas]: um prêmio de pódio por conta na temporada
        foreach ($nd as $q => $n) {
            [$uf, $conta] = explode('|', $q);
            $conta = (int)$conta;
            // campeão, 2º e 3º: só para quem lutou 3 dias ou mais pelo estado
            // (quem se transferiu no meio da semana e lutou 3 dias por 2 estados do pódio fica com o melhor lugar: $podio está nessa ordem)
            if ($n >= 3 && isset($podio[$uf])) {
                $lugar = array_search($uf, array_keys($podio), true);
                if (!isset($pod[$conta]) || $lugar < $pod[$conta][3]) {
                    $pod[$conta] = [$podio[$uf][0], $uf, $podio[$uf][1], $lugar];
                }
            }
            if (in_array($uf, GUERRA_UFS, true)) {
                $cand[] = [$soma[$q], $conta, $uf];
            }
        }
        // destaque: a maior soma de cada estado (no empate, a conta mais antiga); uma conta só é destaque de um estado por temporada,
        // e o outro estado em que ela lutou fica com o lutador seguinte
        usort($cand, function ($a, $b) {
            return ($b[0] <=> $a[0]) ?: (($a[1] <=> $b[1]) ?: strcmp($a[2], $b[2]));
        });
        $tem = [];
        foreach ($cand as [$s, $conta, $uf]) {
            if (!isset($melhor[$uf]) && !isset($tem[$conta])) {
                $melhor[$uf] = [$conta, $s];
                $tem[$conta] = true;
            }
        }
        foreach ($pod as $conta => [$tipo, $uf, $estrelas]) {
            $da($conta, $tipo, $uf, $estrelas);
        }
        foreach ($melhor as $uf => [$conta]) {
            $da($conta, 'destaque', $uf, 0);
        }
    }
    meta($k, json_encode($x));
    solta();
    return $x;
}

/* ---------- pedidos ---------- */
// a conta de quem pede, pela sessão (a mesma leitura de logado()). Visitante ou sessão vencida: null, sem erro
function guerra_conta(array $B): ?array
{
    $t = is_string($B['tok'] ?? null) ? $B['tok'] : '';
    $s = preg_match('/^[a-f0-9]{64}$/', $t) ? um('SELECT * FROM sessoes WHERE tok=?', [hash('sha256', $t)]) : null;
    if (!$s || (int)$s['visto'] <= time() - 180 * 86400) {
        return null;
    }
    $c = um('SELECT * FROM contas WHERE id=?', [$s['conta_id']]);
    if (!$c || ($c['estado'] !== 'ativa' && $c['estado'] !== 'dono')) {
        return null;
    }
    if ((int)$s['visto'] < time() - 3600) {
        faz('UPDATE sessoes SET visto=? WHERE tok=?', [time(), $s['tok']]);
        faz('UPDATE contas SET visto=? WHERE id=?', [time(), $c['id']]);
    }
    return $c;
}
// o comandante do estado agora: a linha de pelotao_contas(), ou null (a mesma conta das alianças)
function guerra_cmd(string $uf, int $t): ?array
{
    if ($uf === '' || !is_file(__DIR__ . '/parceria.php')) {
        return null;
    }
    require_once __DIR__ . '/parceria.php';
    return parc_cmd($uf, '', $t);
}
// o que quem joga vê do desafio do estado dele: se comanda, se pode lançar, o rival escolhido e as opções
function guerra_eu_desafio(array $c, string $uf, array $E): ?array
{
    if ($uf === '' || !$E['desafio']['aberto']) {
        return null;
    }
    $cmd = guerra_cmd($uf, agora());
    $sou = $cmd && $cmd['id'] === (int)$c['id'];
    $pode = $cmd && $cmd['ordem'] > 0 && $cmd['ordem'] <= GUERRA_DESAFIA;
    $rival = '';
    $por = [];
    foreach ($E['desafio']['lista'] as $x) {
        if ($x['uf'] === $uf) {
            $rival = $x['rival'];
        }
        if ($x['rival'] === $uf) {
            $por[] = $x['uf'];
        }
    }
    return ['comando' => $sou, 'pode' => $sou && $pode, 'oficial' => $pode, 'cmd' => $cmd && !$sou ? $cmd['nome'] : '', 'pat' => $cmd ? $cmd['patente'] : '', 'rival' => $rival, 'por' => $por,
        'opcoes' => $sou && $pode ? guerra_alvos(array_column($E['placar'], 'uf'), $uf) : []];
}
function guerra_eu(array $c, array $E): array
{
    $uf = lugarDe($c)[1];
    $id = (int)$c['id'];
    $sql = 'SELECT MAX(prova) p FROM partidas WHERE conta_id=? AND uf=? AND dia=? AND fim>0' . ($E['tipo'] === 'final' ? ' AND fim<' . (int)$E['fim'] : '');
    $melhor = (int)(um($sql, [$id, $uf, $E['hoje']])['p'] ?? 0);
    // os dias em que lutou pelo estado de hoje (é o que vale para o prêmio)
    $dias = (int)um('SELECT COUNT(DISTINCT dia) n FROM partidas WHERE conta_id=? AND uf=? AND dia>=? AND dia<=? AND fim>0 AND fim<? AND prova>0', [$id, $uf, $E['seg'], guerra_mais($E['seg'], 6), $E['fim']])['n'];
    $pos = 0;
    foreach ($E['placar'] as $k => $x) {
        if ($x['uf'] === $uf) {
            $pos = $k + 1;
            break;
        }
    }
    guerra_tabelas();
    $premios = [];
    foreach (todos('SELECT temporada, tipo, uf, estrelas FROM guerra_premios WHERE conta_id=? ORDER BY temporada DESC, tipo LIMIT 24', [$id]) as $p) {
        $premios[] = ['temporada' => (string)$p['temporada'], 'n' => guerra_numero((string)$p['temporada']), 'tipo' => (string)$p['tipo'], 'uf' => (string)$p['uf'], 'estrelas' => (int)$p['estrelas']];
    }
    // com o placar da final escondido, não diz se a partida está entre as 10 do estado (seria uma pista do placar)
    return ['uf' => $uf, 'rival' => (string)($E['rival'][$uf] ?? ''), 'melhor' => $melhor, 'conta' => $E['escondido'] ? null : $melhor > 0 && $melhor >= (int)($E['corte'][$uf] ?? 0),
        'dias' => $dias, 'pos' => $pos, 'premios' => $premios, 'desafio' => guerra_eu_desafio($c, $uf, $E)];
}
// o que a página recebe. $tudo = sem esconder o placar da final (só para o pedido assinado da equipe)
function guerra_resposta(array $E, bool $tudo): array
{
    $duelos = $E['duelos'];
    $esc = $E['escondido'] && !$tudo;
    if ($esc) {
        foreach ($duelos as &$d) {
            $d['fa'] = $d['fb'] = $d['ja'] = $d['jb'] = null;
        }
        unset($d);
    }
    $ant = guerra_fecha(guerra_mais($E['seg'], -7));
    return ['ok' => true, 'agora' => agora() * 1000,
        'temporada' => ['id' => $E['seg'], 'n' => $E['n'], 'fase' => $E['fase'], 'dia' => $E['dia'], 'fim' => $E['fim'] * 1000, 'anuncio' => $E['anuncio'] * 1000, 'proxima' => $E['proxima'] * 1000,
            't1' => $E['n'] === 0 ? guerra_t1() : ''],
        'hoje' => ['dia' => $E['hoje'], 'tipo' => $E['tipo'], 'vit' => $E['vit'], 'emp' => $E['emp'], 'fol' => $E['fol'], 'escondido' => $esc, 'duelos' => $duelos, 'folga' => $E['folga']],
        'desafio' => ['aberto' => $E['desafio']['aberto'], 'fecha' => $E['desafio']['fecha'] * 1000, 'lista' => $E['desafio']['lista']],
        'placar' => $E['placar'], 'dias' => $E['dias'], 'campeao' => $E['campeao'],
        'anterior' => $ant && $ant['uf'] !== '' ? ['id' => $ant['id'], 'n' => $ant['n'], 'uf' => $ant['uf'], 'vice' => $ant['vice'], 'terceiro' => $ant['terceiro']] : null];
}
function guerra_pedido(string $a, array $B): void
{
    global $PRIV;
    guerra_tabelas();
    $t = agora();
    if ($a === 'guerra') {
        // a página aberta pede 1 vez por minuto; a folga é para muita gente atrás do mesmo endereço (rede de celular, quartel)
        limite('guerra:' . ip(), 1200, 600);
        $E = guerra_estado($t);
        if ($E['fase'] === 'encerrada') {
            guerra_fecha($E['seg']);
        }
        $r = guerra_resposta($E, false);
        $c = guerra_conta($B);
        $r['eu'] = $c ? guerra_eu($c, $E) : null;
        sai($r);
    }
    if ($a === 'guerra_desafio') {
        // o comandante do estado escolhe o rival de sábado ({rival:'XX'}), troca ou desiste ({rival:''}), de segunda a sexta
        $c = ativa();
        $id = (int)$c['id'];
        limite('guerra_desafio:' . $id, 30, 3600);
        $rival = $B['rival'] ?? null;
        if (!is_string($rival) || ($rival !== '' && !in_array($rival, GUERRA_UFS, true))) {
            erro('desafio_rival', 'Escolha um estado da lista.');
        }
        tranca();
        $t = agora();
        $c = um('SELECT * FROM contas WHERE id=?', [$id]);
        if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
            erro('sessao', 'Entre de novo na sua conta.');
        }
        $uf = lugarDe($c)[1];
        if (!in_array($uf, GUERRA_UFS, true)) {
            erro('desafio_lugar', 'Escolha na conta a cidade onde você quer servir para ter um exército.');
        }
        $E = guerra_estado($t);
        if (!$E['desafio']['aberto']) {
            erro('desafio_fechado', 'O desafio fecha na sexta, à meia-noite. Na segunda abre o da próxima semana.');
        }
        $cmd = guerra_cmd($uf, $t);
        if (!$cmd || $cmd['id'] !== $id) {
            erro('desafio_cmd', 'Só o comandante do estado lança o desafio.' . ($cmd ? ' Hoje o comandante é ' . $cmd['nome'] . '.' : ' Jogue uma partida: comanda quem está jogando.'));
        }
        if ($cmd['ordem'] < 1 || $cmd['ordem'] > GUERRA_DESAFIA) {
            erro('desafio_patente', 'Só coronel ou tenente-coronel lança o desafio.');
        }
        if ($rival !== '' && !in_array($rival, guerra_alvos(array_column($E['placar'], 'uf'), $uf), true)) {
            erro('desafio_rival', 'Escolha um estado que esteja na frente do seu no placar ou até ' . GUERRA_ATRAS . ' posições atrás.');
        }
        if ($rival === '') {
            faz('DELETE FROM guerra_desafios WHERE seg=? AND uf=?', [$E['seg'], $uf]);
        } else {
            faz('INSERT INTO guerra_desafios(seg, uf, rival, criado) VALUES(?,?,?,?) ON CONFLICT(seg, uf) DO UPDATE SET rival=excluded.rival, criado=excluded.criado', [$E['seg'], $uf, $rival, $t]);
        }
        solta();
        // responde a mesma leitura da página, já com o que mudou
        $E = guerra_estado($t);
        $r = guerra_resposta($E, false);
        $r['eu'] = guerra_eu(um('SELECT * FROM contas WHERE id=?', [$id]), $E);
        sai($r);
    }
    if ($a === 'guerra_apura') {
        // Para o episódio: a equipe precisa do resultado da final antes das 20h. O pedido vem assinado pelo computador da
        // equipe, com a mesma chave do envio dos liberados (aqui só a chave PÚBLICA confere). Sem assinatura certa, nada sai.
        $qd = is_int($B['quando'] ?? null) ? $B['quando'] : 0;
        $as = base64_decode(is_string($B['assinatura'] ?? null) ? $B['assinatura'] : '', true);
        $pub = (string)@file_get_contents($PRIV . '/liberar.pub');
        if ($pub === '' || !function_exists('openssl_verify') || !is_string($as) || $as === '' || abs(time() - $qd) > 600
            || @openssl_verify("tropa-guerra\n" . $qd, $as, $pub, OPENSSL_ALGO_SHA256) !== 1) {
            limite('guerra_apura:' . ip(), 30, 600);
            erro('guerra', 'Pedido recusado.');
        }
        $E = guerra_estado($t);
        $r = guerra_resposta($E, true);
        // o resultado só sai 1 min depois do fim da final, quando o dia já ficou guardado (não muda mais)
        $r['resultado'] = $t >= $E['fim'] + 60 ? $E['resultado'] : null;
        $r['eu'] = null;
        sai($r);
    }
    erro('pedido', 'Pedido inválido.');
}
