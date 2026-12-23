<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Quartéis do jogo "Avante, Tropa!" (23/12/2026): a tropa da cidade ergue o quartel com tijolos, que só se ganham jogando.
   Este arquivo só funciona chamado pelo api.php (api.php?a=quartel e a=quartel_abrir); aberto direto, responde 404.

   Regras (as do plano, com os números aprovados em 22/12/2026):
   - 1 quartel por cidade, com o nome "Quartel de (cidade)". Sem texto livre.
   - Quem abre a obra: coronel ou tenente-coronel da cidade, com conta. Se a cidade não tem nenhum dos dois jogando nos
     últimos 7 dias, abre o militar de maior patente da cidade que esteja jogando e tenha nível 5 ou mais (pode ser soldado).
     Quem chegou transferido há menos de 14 dias não abre.
   - Para abrir: 5 militares da cidade com conta que jogaram nos últimos 7 dias.
   - Tijolo: 2 pelo Presente!, 2 por partida que vale (até 3 no dia) e 2 pelas 4 missões do dia; teto de 10 por militar por
     dia. A tarefa do episódio dá 5, fora do teto. O tijolo vai direto para o quartel da cidade da pessoa; sem obra aberta
     nem quartel na cidade, não há tijolo. Tijolo não se compra, não se troca e não sai de onde foi posto.
   - Obra: nível 1 com 300 tijolos de pelo menos 5 militares diferentes; nível 2 com mais 900; nível 3 com mais 1.800.
     A obra não tem prazo e não perde tijolo. Depois do nível 1 a obra do nível seguinte segue sozinha.
   - Por estado: até 2 obras de nível 1 ao mesmo tempo e até 5 quartéis; cada 100 militares com conta no estado abrem
     mais 1 vaga, até 10.
   - Na reserva: quartel de pé com menos de 3 militares jogando em 14 dias. Volta sozinho quando a cidade volta a jogar.
     Quartel nunca é destruído nem tomado.
   - Quartel nº 1: nasce pronto (nível 1) na cidade com mais alistados quando a fila chega a 300 coronéis. Não custa nada.
   - A tela pública só mostra cidade, nível e total de tijolos. Os tijolos de cada pessoa só ela vê. */
require_once __DIR__ . '/pelotao.php';

const QUARTEL_NIVEIS = [300, 900, 1800];  // tijolos de cada nível (somam)
const QUARTEL_GENTE = 5;      // militares jogando para abrir a obra, e mãos diferentes para o nível 1
const QUARTEL_DIA = 10;       // teto de tijolos por militar por dia (fora a tarefa do episódio)
const QUARTEL_GANHA = ['pres' => [2, 1], 'part' => [2, 3], 'mis' => [2, 1], 'ep' => [5, 0]];  // tijolos, vezes por dia (0: sem teto)
const QUARTEL_OBRAS = 2;      // obras de nível 1 ao mesmo tempo no estado
const QUARTEL_VAGAS = 5;      // quartéis por estado (de pé ou em obra)
const QUARTEL_MAIS = 100;     // contas no estado que abrem mais 1 vaga
const QUARTEL_TETO = 10;      // teto de quartéis por estado
const QUARTEL_ABRE = 600;     // até tenente-coronel abre a obra
const QUARTEL_NIVEL = 5;      // nível mínimo de quem abre sem ser coronel nem tenente-coronel
const QUARTEL_RESERVA = 3;    // menos que isto jogando...
const QUARTEL_PARADO = 14;    // ...nestes dias: na reserva
const QUARTEL_UM = 300;       // a fila que faz nascer o quartel nº 1
const QUARTEL_LISTA = 100;

function quartel_tabelas(): void
{
    static $ok = false;
    if ($ok || ($ok = meta('quartel_tabelas') === '1')) {
        return;
    }
    // nivel 0: em obra. tijolos: todos os que já entraram. maos: militares diferentes que já puseram tijolo.
    // numero 1: o quartel nº 1 (o único que não nasce de obra)
    db()->exec("CREATE TABLE IF NOT EXISTS quarteis(id INTEGER PRIMARY KEY AUTOINCREMENT, uf TEXT NOT NULL, cidade TEXT NOT NULL, nivel INTEGER NOT NULL DEFAULT 0,
        tijolos INTEGER NOT NULL DEFAULT 0, maos INTEGER NOT NULL DEFAULT 0, numero INTEGER NOT NULL DEFAULT 0, aberto INTEGER NOT NULL, pronto INTEGER NOT NULL DEFAULT 0,
        subiu INTEGER NOT NULL DEFAULT 0, UNIQUE(uf, cidade))");
    // os tijolos de cada pessoa, por dia e por quartel: quantas vezes cada fonte já rendeu
    db()->exec('CREATE TABLE IF NOT EXISTS tijolos(conta_id INTEGER NOT NULL, dia TEXT NOT NULL, quartel_id INTEGER NOT NULL, pres INTEGER NOT NULL DEFAULT 0,
        part INTEGER NOT NULL DEFAULT 0, mis INTEGER NOT NULL DEFAULT 0, ep INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(conta_id, dia, quartel_id))');
    db()->exec('CREATE INDEX IF NOT EXISTS tijolos_quartel ON tijolos(quartel_id, conta_id)');
    meta('quartel_tabelas', '1');
    $ok = true;
}
function quartel_esquece(string $uf): void
{
    faz('DELETE FROM meta WHERE k=?', ['quartel:' . $uf]);
}
// tijolos que o quartel precisa ter para estar no nível $n
function quartel_base(int $n): int
{
    return array_sum(array_slice(QUARTEL_NIVEIS, 0, max(0, $n)));
}
// o nível que os tijolos e as mãos dão
function quartel_nivel(int $tijolos, int $maos, int $atual): int
{
    $n = $atual;
    while ($n < count(QUARTEL_NIVEIS) && $tijolos >= quartel_base($n + 1) && ($n > 0 || $maos >= QUARTEL_GENTE)) {
        $n++;
    }
    return $n;
}
function quartel_de(string $uf, string $cidade): ?array
{
    return $cidade === '' ? null : um('SELECT * FROM quarteis WHERE uf=? AND cidade=?', [$uf, $cidade]);
}
// o que a pessoa já ganhou de tijolo hoje, somando todos os quartéis (quem muda de cidade não zera o teto)
function quartel_hoje(int $conta): array
{
    $x = um('SELECT COALESCE(SUM(pres),0) pres, COALESCE(SUM(part),0) part, COALESCE(SUM(mis),0) mis FROM tijolos WHERE conta_id=? AND dia=?', [$conta, hoje()]);
    $r = ['pres' => (int)$x['pres'], 'part' => (int)$x['part'], 'mis' => (int)$x['mis']];
    $r['n'] = QUARTEL_GANHA['pres'][0] * $r['pres'] + QUARTEL_GANHA['part'][0] * $r['part'] + QUARTEL_GANHA['mis'][0] * $r['mis'];
    return $r;
}
/* Um tijolo ganho jogando. Chamado pelo api.php, já com a porta trancada, na hora do Presente! ('pres'), da partida que vale
   ('part'), da 4ª missão do dia ('mis') e da tarefa do episódio ('ep'). Devolve quantos tijolos entraram (0: nenhum). */
function quartel_tijolo(array $c, string $tipo): int
{
    if (!isset(QUARTEL_GANHA[$tipo]) || !in_array($c['estado'] ?? '', ['ativa', 'dono'], true)) {
        return 0;
    }
    quartel_tabelas();
    [$cidade, $uf] = lugarDe($c);
    $Q = quartel_de($uf, $cidade);
    if (!$Q) {
        return 0;
    }
    $id = (int)$c['id'];
    [$ganha, $vezes] = QUARTEL_GANHA[$tipo];
    if ($vezes > 0) {
        $h = quartel_hoje($id);
        if ($h[$tipo] >= $vezes || $h['n'] + $ganha > QUARTEL_DIA) {
            return 0;
        }
    }
    $novo = !um('SELECT 1 x FROM tijolos WHERE conta_id=? AND quartel_id=? LIMIT 1', [$id, $Q['id']]);
    faz('INSERT OR IGNORE INTO tijolos(conta_id, dia, quartel_id) VALUES(?,?,?)', [$id, hoje(), $Q['id']]);
    // $tipo vem da lista fixa acima, nunca do pedido
    faz('UPDATE tijolos SET ' . $tipo . '=' . $tipo . '+1 WHERE conta_id=? AND dia=? AND quartel_id=?', [$id, hoje(), $Q['id']]);
    $tij = (int)$Q['tijolos'] + $ganha;
    $maos = (int)$Q['maos'] + ($novo ? 1 : 0);
    $n = quartel_nivel($tij, $maos, (int)$Q['nivel']);
    $t = time();
    faz('UPDATE quarteis SET tijolos=?, maos=?, nivel=?, pronto=?, subiu=? WHERE id=?',
        [$tij, $maos, $n, (int)$Q['pronto'] > 0 ? $Q['pronto'] : ($n > 0 ? $t : 0), $n > (int)$Q['nivel'] ? $t : $Q['subiu'], $Q['id']]);
    quartel_esquece($uf);
    return $ganha;
}
// conta apagada: os tijolos ficam no quartel (o total é da cidade); a lista de quem pôs perde a pessoa
function quartel_apaga(int $conta): void
{
    quartel_tabelas();
    faz('DELETE FROM tijolos WHERE conta_id=?', [$conta]);
}
// o quartel nº 1: nasce pronto na cidade com mais alistados quando a fila chega a 300. Uma vez só
function quartel_primeiro(int $t): void
{
    static $visto = false;
    if ($visto || ($visto = meta('quartel_um') === '1')) {
        return;
    }
    $visto = true;
    if ((int)um('SELECT COUNT(*) n FROM militares WHERE alist>0')['n'] < QUARTEL_UM) {
        return;
    }
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();
    }
    if (meta('quartel_um') !== '1') {
        // a cidade mais votada: a que tem mais alistados na fila; no empate, a de quem se alistou primeiro
        $x = um("SELECT uf, cidade, COUNT(*) n, MIN(alist) o FROM militares WHERE alist>0 AND cidade<>'' GROUP BY uf, cidade ORDER BY n DESC, o ASC LIMIT 1");
        if ($x && in_array($x['uf'], GUERRA_UFS, true)) {
            $Q = quartel_de((string)$x['uf'], (string)$x['cidade']);
            if ($Q) {
                // a cidade já tinha obra ou quartel: ele vira o nº 1, pronto, sem perder nada (o número vai escrito no SQL: como
                // parâmetro ele chegaria como texto, e para o SQLite todo texto é maior que qualquer número)
                faz('UPDATE quarteis SET numero=1, nivel=MAX(nivel,1), tijolos=MAX(tijolos,' . QUARTEL_NIVEIS[0] . '), pronto=CASE WHEN pronto>0 THEN pronto ELSE ? END WHERE id=?', [$t, $Q['id']]);
            } else {
                faz('INSERT INTO quarteis(uf, cidade, nivel, tijolos, numero, aberto, pronto) VALUES(?,?,1,?,1,?,?)', [$x['uf'], $x['cidade'], QUARTEL_NIVEIS[0], $t, $t]);
            }
            meta('quartel_um', '1');
            quartel_esquece((string)$x['uf']);
        }
    }
    if ($minha) {
        solta();
    }
}
// quantos militares da cidade terminaram partida nos últimos 14 dias
function quartel_jogando(string $uf, string $cidade, int $t): int
{
    $de = $t - QUARTEL_PARADO * 86400;
    return (int)um('SELECT COUNT(DISTINCT conta_id) n FROM partidas WHERE dia>=? AND uf=? AND cidade=? AND fim>? AND fim<=?', [date('Y-m-d', $de), $uf, $cidade, $de, $t])['n'];
}
// as vagas de quartel do estado: 5, mais 1 a cada 100 militares com conta, até 10
function quartel_vagas(string $uf): int
{
    return min(QUARTEL_TETO, QUARTEL_VAGAS + intdiv(count(pelotao_contas($uf)), QUARTEL_MAIS));
}
// um quartel como a tela pública mostra: só cidade, nível, tijolos e a obra
function quartel_mostra(array $Q, int $t): array
{
    $n = (int)$Q['nivel'];
    $tij = (int)$Q['tijolos'];
    $obra = null;
    if ($n < count(QUARTEL_NIVEIS)) {
        $obra = ['nivel' => $n + 1, 'tem' => min(QUARTEL_NIVEIS[$n], max(0, $tij - quartel_base($n))), 'precisa' => QUARTEL_NIVEIS[$n]];
        if ($n === 0) {
            $obra['maos'] = min(QUARTEL_GENTE, (int)$Q['maos']);
            $obra['maosPrecisa'] = QUARTEL_GENTE;
        }
    }
    return ['uf' => (string)$Q['uf'], 'cidade' => (string)$Q['cidade'], 'nivel' => $n, 'tijolos' => $tij, 'obra' => $obra, 'um' => (int)$Q['numero'] === 1,
        // na reserva: de pé há 14 dias ou mais e com menos de 3 militares jogando nesses 14 dias
        'reserva' => $n > 0 && (int)$Q['pronto'] <= $t - QUARTEL_PARADO * 86400 && quartel_jogando((string)$Q['uf'], (string)$Q['cidade'], $t) < QUARTEL_RESERVA, 'desde' => (int)($n > 0 ? $Q['pronto'] : $Q['aberto']) * 1000];
}
// ordem da lista: maior nível, mais tijolos, o mais antigo
function quartel_antes(array $a, array $b): int
{
    return $b['nivel'] <=> $a['nivel'] ?: $b['tijolos'] <=> $a['tijolos'] ?: $a['desde'] <=> $b['desde'] ?: strcmp($a['cidade'], $b['cidade']);
}
// os quartéis e as vagas do estado. Feito no máximo uma vez por minuto quando $guarda
function quartel_estado(string $uf, int $t, bool $guarda): array
{
    $k = 'quartel:' . $uf;
    if ($guarda) {
        $d = json_decode(meta($k), true);
        $q = is_array($d) && ($d['v'] ?? 0) === 1 ? (int)($d['t'] ?? 0) : 0;
        if ($q > time() - 60 && $q <= time() + 5 && is_array($d['l'] ?? null) && is_array($d['vagas'] ?? null)) {
            return $d;
        }
    }
    $l = [];
    $obras = 0;
    foreach (todos('SELECT * FROM quarteis WHERE uf=?', [$uf]) as $Q) {
        $l[] = quartel_mostra($Q, $t);
        $obras += (int)$Q['nivel'] === 0 ? 1 : 0;
    }
    usort($l, 'quartel_antes');
    $d = ['v' => 1, 't' => time(), 'l' => $l, 'vagas' => ['obras' => $obras, 'obrasMax' => QUARTEL_OBRAS, 'quarteis' => count($l), 'max' => quartel_vagas($uf)]];
    if ($guarda) {
        $j = json_encode($d, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($j !== false) {
            meta($k, $j);
        }
    }
    return $d;
}
/* Pode abrir a obra na cidade? Devolve ['pode', 'motivo', 'jogando', 'quem'].
   motivo: '' | 'tem' (a cidade já tem) | 'gente' (faltam militares jogando) | 'obras' (2 obras no estado) | 'cheio' (sem vaga no estado)
   | 'patente' (há coronel ou tenente-coronel jogando: é com eles) | 'outro' (é com o militar de maior patente que joga; 'quem' diz o nome)
   | 'nivel' (ninguém que joga tem nível 5) | 'transf' (chegou há menos de 14 dias) */
function quartel_abre(array $c, string $uf, string $cidade, int $t): array
{
    $id = (int)$c['id'];
    $contas = pelotao_contas($uf, $cidade);
    $ativos = pelotao_ativos($t);
    $eu = null;
    $jogando = 0;
    $oficial = false;
    foreach ($contas as $x) {
        $joga = isset($ativos[$x['id']]);
        $jogando += $joga ? 1 : 0;
        $oficial = $oficial || ($joga && $x['ordem'] > 0 && $x['ordem'] <= QUARTEL_ABRE);
        if ($x['id'] === $id) {
            $eu = $x;
        }
    }
    $r = ['pode' => false, 'motivo' => '', 'jogando' => $jogando, 'quem' => ''];
    if (quartel_de($uf, $cidade)) {
        return ['motivo' => 'tem'] + $r;
    }
    if (!$eu) {
        return ['motivo' => 'patente'] + $r;
    }
    $chegou = $t - TRANSF_CMD * 86400;
    $sou = $eu['ordem'] > 0 && $eu['ordem'] <= QUARTEL_ABRE;
    if (!$sou) {
        if ($oficial) {
            return ['motivo' => 'patente'] + $r;
        }
        // sem coronel nem tenente-coronel jogando: o de maior patente que joga e tem nível 5 ou mais
        $melhor = null;
        foreach ($contas as $x) {
            if (!isset($ativos[$x['id']]) || $x['transf'] > $chegou || ($melhor && !pelotao_manda($x, $melhor))) {
                continue;
            }
            $k = um('SELECT * FROM contas WHERE id=?', [$x['id']]);
            if ($k && nivel(progDe($k)['pts']) >= QUARTEL_NIVEL) {
                $melhor = $x;
            }
        }
        if (!$melhor) {
            // quem joga, tem o nível e só não abre porque chegou há menos de 14 dias ouve o motivo certo
            return ['motivo' => $eu['transf'] > $chegou && isset($ativos[$id]) && nivel(progDe($c)['pts']) >= QUARTEL_NIVEL ? 'transf' : 'nivel'] + $r;
        }
        if ($melhor['id'] !== $id) {
            return ['motivo' => 'outro', 'quem' => $melhor['nome']] + $r;
        }
    }
    if ($eu['transf'] > $chegou) {
        return ['motivo' => 'transf'] + $r;
    }
    if ($jogando < QUARTEL_GENTE) {
        return ['motivo' => 'gente'] + $r;
    }
    $obras = (int)um('SELECT COUNT(*) n FROM quarteis WHERE uf=? AND nivel=0', [$uf])['n'];
    if ($obras >= QUARTEL_OBRAS) {
        return ['motivo' => 'obras'] + $r;
    }
    if ((int)um('SELECT COUNT(*) n FROM quarteis WHERE uf=?', [$uf])['n'] >= quartel_vagas($uf)) {
        return ['motivo' => 'cheio'] + $r;
    }
    return ['pode' => true] + $r;
}
function quartel_porque(array $f): string
{
    switch ($f['motivo']) {
        case 'tem':
            return 'Sua cidade já tem quartel.';
        case 'gente':
            return 'Para abrir a obra, a cidade precisa de ' . QUARTEL_GENTE . ' militares com conta jogando nos últimos 7 dias. Hoje são ' . $f['jogando'] . '.';
        case 'obras':
            return 'Seu estado já tem ' . QUARTEL_OBRAS . ' obras abertas. Quando uma ficar pronta, abre vaga.';
        case 'cheio':
            return 'Seu estado já tem todos os quartéis que cabem hoje. Cada ' . QUARTEL_MAIS . ' militares com conta no estado abrem mais 1 vaga.';
        case 'patente':
            return 'Quem abre a obra é coronel ou tenente-coronel da cidade.';
        case 'outro':
            return 'Sem coronel nem tenente-coronel jogando, quem abre a obra é ' . $f['quem'] . ', o militar de maior patente que está jogando.';
        case 'nivel':
            return 'Sem coronel nem tenente-coronel jogando, abre a obra o militar de maior patente que esteja jogando e tenha nível ' . QUARTEL_NIVEL . ' ou mais.';
        case 'transf':
            return 'Quem chegou transferido há menos de ' . TRANSF_CMD . ' dias ainda não abre obra.';
    }
    return '';
}
// a resposta de toda leitura e da obra aberta. $c: a conta de quem pede (null: visitante)
function quartel_resposta(array $B, ?array $c): void
{
    global $TESTE;
    $t = agora();
    quartel_primeiro($t);
    $lugar = $c ? lugarDe($c) : ['', ''];
    $tem = $lugar[0] !== '' && in_array($lugar[1], GUERRA_UFS, true);
    $uf = is_string($B['uf'] ?? null) && in_array($B['uf'], GUERRA_UFS, true) ? $B['uf'] : ($tem ? $lugar[1] : pelotao_movimentado(pelotao_semana($t)));
    // no modo de teste a lista é refeita a cada pedido, a não ser que o pedido traga _cache:1
    $E = quartel_estado($uf, $t, !$TESTE || !empty($B['_cache']));
    $eu = null;
    if ($c) {
        $eu = ['uf' => '', 'cidade' => ''];
        if ($tem) {
            $id = (int)$c['id'];
            $Q = quartel_de($lugar[1], $lugar[0]);
            $h = quartel_hoje($id);
            $eu = ['uf' => $lugar[1], 'cidade' => $lugar[0], 'quartel' => null, 'abrir' => null,
                'hoje' => ['n' => $h['n'], 'teto' => QUARTEL_DIA, 'presente' => $h['pres'] > 0, 'partidas' => $h['part'], 'partidasMax' => QUARTEL_GANHA['part'][1], 'missoes' => $h['mis'] > 0]];
            if ($Q) {
                $x = um('SELECT COALESCE(SUM(pres),0) pres, COALESCE(SUM(part),0) part, COALESCE(SUM(mis),0) mis, COALESCE(SUM(ep),0) ep FROM tijolos WHERE conta_id=? AND quartel_id=?', [$id, $Q['id']]);
                $eu['quartel'] = quartel_mostra($Q, $t) + ['meus' => QUARTEL_GANHA['pres'][0] * (int)$x['pres'] + QUARTEL_GANHA['part'][0] * (int)$x['part']
                    + QUARTEL_GANHA['mis'][0] * (int)$x['mis'] + QUARTEL_GANHA['ep'][0] * (int)$x['ep']];
            } else {
                $f = quartel_abre($c, $lugar[1], $lugar[0], $t);
                $eu['abrir'] = ['pode' => $f['pode'], 'motivo' => $f['motivo'], 'msg' => quartel_porque($f), 'jogando' => $f['jogando'], 'precisa' => QUARTEL_GENTE];
            }
        }
    }
    $lista = [];
    foreach ($E['l'] as $i => $x) {
        if ($i >= QUARTEL_LISTA) {
            break;
        }
        $x['meu'] = $tem && $x['uf'] === $lugar[1] && $x['cidade'] === $lugar[0];
        $lista[] = ['pos' => $i + 1] + $x;
    }
    sai(['ok' => true, 'agora' => $t * 1000, 'uf' => $uf, 'total' => count($E['l']), 'quarteis' => $lista, 'vagas' => $E['vagas'],
        'regras' => ['niveis' => QUARTEL_NIVEIS, 'gente' => QUARTEL_GENTE, 'dia' => QUARTEL_DIA, 'ep' => QUARTEL_GANHA['ep'][0]], 'eu' => $eu]);
}
function quartel_pedido(string $a, array $B): void
{
    guerra_tabelas();
    quartel_tabelas();
    if ($a === 'quartel') {
        // a página aberta pede 1 vez por minuto; a folga é para muita gente atrás do mesmo endereço (rede de celular, quartel)
        limite('quartel:' . ip(), 600, 600);
        quartel_resposta($B, guerra_conta($B));
    }
    if ($a !== 'quartel_abrir') {
        erro('pedido', 'Pedido desconhecido.');
    }
    $c = ativa();
    $id = (int)$c['id'];
    limite('quartel:w' . $id, 20, 3600);
    $t = agora();
    quartel_primeiro($t);
    tranca();
    // com a porta trancada: a conta lida de novo, a cidade dela e as condições conferidas na hora
    $c = um('SELECT * FROM contas WHERE id=?', [$id]);
    if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
        erro('sessao', 'Entre de novo na sua conta.');
    }
    [$cidade, $uf] = lugarDe($c);
    if ($cidade === '' || !in_array($uf, GUERRA_UFS, true)) {
        erro('quartel_lugar', 'Escolha na conta a cidade onde você quer servir para erguer um quartel.');
    }
    $f = quartel_abre($c, $uf, $cidade, $t);
    if (!$f['pode']) {
        erro('quartel_' . $f['motivo'], quartel_porque($f));
    }
    faz('INSERT INTO quarteis(uf, cidade, aberto) VALUES(?,?,?)', [$uf, $cidade, $t]);
    quartel_esquece($uf);
    solta();
    unset($B['uf']);
    quartel_resposta($B, um('SELECT * FROM contas WHERE id=?', [$id]));
}
