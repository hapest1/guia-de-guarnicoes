<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Quartéis do jogo "Avante, Tropa!" (23/12/2026): a tropa da cidade ergue o quartel com tijolos, que só se ganham jogando.
   Este arquivo só funciona chamado pelo api.php (api.php?a=quartel e a=quartel_...); aberto direto, responde 404.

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
   - A tela pública só mostra cidade, nível e total de tijolos. Os tijolos de cada pessoa só ela vê.

   O que o quartel de pé dá à cidade (parte 2, 23/12/2026). Tudo vem de jogo: nada aqui se compra.
   - Na Defesa do Quartel, para os militares da cidade: nível 1, +1 golpe no muro e +5% nos pontos; nível 2, +2 e +10%;
     nível 3, +3 e +15%. O teto de pontos do servidor sobe junto, e o que vale é o nível no começo da partida: ele fica
     guardado no bilhete. O portão do jogo leva o nome do quartel; no nível 2, a bandeira do clã da casa; no nível 3, torres.
   - Na reserva: o bônus pausa e volta sozinho. O teto do bilhete é sempre o do nível cheio (o aparelho pode ter aberto o
     jogo um pouco antes de o quartel entrar na reserva, e a partida dele não pode ser recusada por isso).
   - Sede de clã: cabem 1, 2 ou 3 clãs (o nível do quartel). O líder pede, e só na cidade em que ele serve. O clã com sede
     passa de 20 para 30 militares. Clã sem ninguém jogando há 14 dias perde a sede se outro clã pedir o lugar. Clã que sai
     da sede com mais de 20 não perde ninguém: só não entra gente nova até caber.
   - Na guerra: +2% na força do dia do estado por quartel de pé (fora os da reserva), até +10%.

   O ataque da semana (parte 3, 23/12/2026): toda quarta-feira, da 0h à meia-noite (longe do domingo da guerra e do sábado
   do desafio), os zumbis atacam os quartéis de pé.
   - A defesa é a soma das partidas que valem (de qualquer um dos jogos) feitas na cidade na quarta-feira.
   - A meta é de 2 partidas por militar ativo (quem terminou partida na cidade nos 7 dias antes da quarta), com o mínimo de
     3 militares: 6 partidas. A meta fica fechada à 0h da quarta.
   - Só é atacado quem já estava de pé à 0h da quarta e fora da reserva.
   - Bateu a meta: a medalha "Noite do ataque" para quem fez partida que vale ali naquele dia, e +1 ataque vencido no quartel.
   - Não bateu: o quartel fica danificado, com o bônus da Defesa pela metade (para baixo), até a cidade pôr 50 tijolos. O
     mesmo tijolo conta para o conserto e para a obra; nada se perde. Perder de novo volta o conserto para 50, sem somar.
     O dano não mexe no nível, na sede de clã, na guerra nem no teto do bilhete.
   - Sem cron: a primeira visita ao jogo a partir da 0h da quinta fecha a conta, uma vez só (quartel_apura). Na estreia, a
     semana em curso não conta: o primeiro ataque é o da quarta seguinte. */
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
const QUARTEL_BONUS = [1 => [1, 5], 2 => [2, 10], 3 => [3, 15]];  // por nível: golpes a mais no muro e % a mais nos pontos da Defesa
const QUARTEL_BANDEIRA = 2;   // nível em que a bandeira do clã da casa aparece no portão
const QUARTEL_GUERRA = 2;     // % a mais na força do dia do estado por quartel de pé...
const QUARTEL_GUERRA_TETO = 10;   // ...até aqui
const QUARTEL_SEDE_PARADO = 14;   // clã sem ninguém jogando há tantos dias abre a vaga de sede para outro
const QUARTEL_ATAQUE = 3;     // o dia do ataque: 3 = quarta-feira (o domingo é 7)
const QUARTEL_ATAQUE_CADA = 2;    // partidas que valem por militar ativo...
const QUARTEL_ATAQUE_MIN = 3;     // ...contando pelo menos tantos militares
const QUARTEL_ATAQUE_DIAS = 7;    // ativo: terminou partida na cidade nestes dias antes do ataque
const QUARTEL_ATAQUE_DANO = 50;   // tijolos do conserto
const QUARTEL_ATAQUE_VOLTA = 8;   // semanas que a apuração olha para trás (jogo que ficou sem visita)

function quartel_tabelas(): void
{
    static $ok = false;
    if ($ok || ($ok = meta('quartel_tabelas') === '2')) {
        return;
    }
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();
    }
    // nivel 0: em obra. tijolos: todos os que já entraram. maos: militares diferentes que já puseram tijolo.
    // numero 1: o quartel nº 1 (o único que não nasce de obra)
    db()->exec("CREATE TABLE IF NOT EXISTS quarteis(id INTEGER PRIMARY KEY AUTOINCREMENT, uf TEXT NOT NULL, cidade TEXT NOT NULL, nivel INTEGER NOT NULL DEFAULT 0,
        tijolos INTEGER NOT NULL DEFAULT 0, maos INTEGER NOT NULL DEFAULT 0, numero INTEGER NOT NULL DEFAULT 0, aberto INTEGER NOT NULL, pronto INTEGER NOT NULL DEFAULT 0,
        subiu INTEGER NOT NULL DEFAULT 0, dano INTEGER NOT NULL DEFAULT 0, vitorias INTEGER NOT NULL DEFAULT 0, UNIQUE(uf, cidade))");
    // dano: tijolos que faltam para o conserto. vitorias: ataques vencidos (as duas colunas chegaram na parte 3)
    $tem = array_column(todos('PRAGMA table_info(quarteis)'), 'name');
    foreach (['dano', 'vitorias'] as $x) {
        if (!in_array($x, $tem, true)) {
            db()->exec('ALTER TABLE quarteis ADD COLUMN ' . $x . ' INTEGER NOT NULL DEFAULT 0');
        }
    }
    // os ataques já apurados, um por quartel e quarta-feira. Só números da cidade, nada de pessoa
    db()->exec('CREATE TABLE IF NOT EXISTS ataques(quartel_id INTEGER NOT NULL, dia TEXT NOT NULL, meta INTEGER NOT NULL, fez INTEGER NOT NULL, gente INTEGER NOT NULL,
        bateu INTEGER NOT NULL, PRIMARY KEY(quartel_id, dia))');
    // os tijolos de cada pessoa, por dia e por quartel: quantas vezes cada fonte já rendeu
    db()->exec('CREATE TABLE IF NOT EXISTS tijolos(conta_id INTEGER NOT NULL, dia TEXT NOT NULL, quartel_id INTEGER NOT NULL, pres INTEGER NOT NULL DEFAULT 0,
        part INTEGER NOT NULL DEFAULT 0, mis INTEGER NOT NULL DEFAULT 0, ep INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(conta_id, dia, quartel_id))');
    db()->exec('CREATE INDEX IF NOT EXISTS tijolos_quartel ON tijolos(quartel_id, conta_id)');
    meta('quartel_tabelas', '2');
    if ($minha) {
        solta();
    }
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
    // o tijolo conserta o que o ataque danificou e, ao mesmo tempo, sobe a obra
    faz('UPDATE quarteis SET tijolos=?, maos=?, nivel=?, dano=?, pronto=?, subiu=? WHERE id=?',
        [$tij, $maos, $n, max(0, (int)$Q['dano'] - $ganha), (int)$Q['pronto'] > 0 ? $Q['pronto'] : ($n > 0 ? $t : 0), $n > (int)$Q['nivel'] ? $t : $Q['subiu'], $Q['id']]);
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
// na reserva: de pé há 14 dias ou mais e com menos de 3 militares jogando nesses 14 dias
function quartel_reserva(array $Q, int $t): bool
{
    return (int)$Q['nivel'] > 0 && (int)$Q['pronto'] <= $t - QUARTEL_PARADO * 86400 && quartel_jogando((string)$Q['uf'], (string)$Q['cidade'], $t) < QUARTEL_RESERVA;
}
// o bônus que o quartel dá agora na Defesa: [golpes no muro, % nos pontos]. Danificado, a metade, para baixo
function quartel_bonus(array $Q, bool $reserva): array
{
    if ((int)$Q['nivel'] < 1 || $reserva) {
        return [0, 0];
    }
    [$muro, $bonus] = QUARTEL_BONUS[(int)$Q['nivel']];
    return (int)$Q['dano'] > 0 ? [intdiv($muro, 2), intdiv($bonus, 2)] : [$muro, $bonus];
}
/* ---------- o ataque da semana ---------- */
// a quarta-feira mais recente até $dia (ele incluído)
function quartel_quarta(string $dia): string
{
    return guerra_mais($dia, -(((int)date('N', strtotime($dia . ' 12:00:00')) + 7 - QUARTEL_ATAQUE) % 7));
}
// a meta de partidas da cidade para o ataque do dia $dia: 2 por militar que terminou partida ali nos 7 dias antes
function quartel_ataque_meta(array $Q, string $dia): int
{
    $n = (int)um('SELECT COUNT(DISTINCT conta_id) n FROM partidas WHERE dia>=? AND dia<? AND uf=? AND cidade=? AND fim>0', [guerra_mais($dia, -QUARTEL_ATAQUE_DIAS), $dia, $Q['uf'], $Q['cidade']])['n'];
    return QUARTEL_ATAQUE_CADA * max(QUARTEL_ATAQUE_MIN, $n);
}
// quem defendeu a cidade no dia: conta => partidas que valem
function quartel_ataque_fez(array $Q, string $dia): array
{
    $r = [];
    foreach (todos('SELECT conta_id, COUNT(*) n FROM partidas WHERE dia=? AND uf=? AND cidade=? AND fim>0 AND valeu=1 GROUP BY conta_id', [$dia, $Q['uf'], $Q['cidade']]) as $x) {
        $r[(int)$x['conta_id']] = (int)$x['n'];
    }
    return $r;
}
// o quartel entra no ataque que começa em $ini? De pé antes dele e fora da reserva
function quartel_ataque_vai(array $Q, int $ini, int $t): bool
{
    return (int)$Q['nivel'] > 0 && (int)$Q['pronto'] > 0 && (int)$Q['pronto'] < $ini && !quartel_reserva($Q, min($ini, $t));
}
/* Fecha as quartas-feiras que já passaram, uma vez só. O api.php chama na primeira visita a partir da 0h da quinta; quem
   chega junto espera na porta trancada e encontra tudo feito. */
function quartel_apura(int $t): void
{
    $hoje = date('Y-m-d', $t);
    if (meta('quartel_ataque') === '') {
        // estreia: a quarta desta semana (a de hoje também) não conta; ninguém tinha sido avisado
        meta('quartel_ataque', quartel_quarta($hoje));
        return;
    }
    guerra_tabelas();
    quartel_tabelas();
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();
    }
    $feito = meta('quartel_ataque');
    $ult = quartel_quarta(guerra_mais($hoje, -1));
    if ($ult > $feito) {
        for ($dia = max(guerra_mais($feito, 7), guerra_mais($ult, -7 * (QUARTEL_ATAQUE_VOLTA - 1))); $dia <= $ult; $dia = guerra_mais($dia, 7)) {
            quartel_ataque_fecha($dia);
        }
        meta('quartel_ataque', $ult);
    }
    if ($minha) {
        solta();
    }
}
function quartel_ataque_fecha(string $dia): void
{
    $ini = guerra_hora($dia, 0);
    foreach (todos('SELECT * FROM quarteis WHERE nivel>0 AND pronto>0 AND pronto<?', [$ini]) as $Q) {
        if (!quartel_ataque_vai($Q, $ini, $ini)) {
            continue;
        }
        $meta = quartel_ataque_meta($Q, $dia);
        $quem = quartel_ataque_fez($Q, $dia);
        $fez = array_sum($quem);
        $bateu = $fez >= $meta;
        if (!faz('INSERT OR IGNORE INTO ataques(quartel_id, dia, meta, fez, gente, bateu) VALUES(?,?,?,?,?,?)', [$Q['id'], $dia, $meta, $fez, count($quem), $bateu ? 1 : 0])) {
            continue;
        }
        if ($bateu) {
            faz('UPDATE quarteis SET vitorias=vitorias+1 WHERE id=?', [$Q['id']]);
            foreach (array_keys($quem) as $id) {
                $k = um('SELECT * FROM contas WHERE id=?', [$id]);
                if (!$k) {
                    continue;
                }
                $J = progDe($k);
                if (!isset($J['med']['cerco'])) {
                    $J['med']['cerco'] = $dia;
                    guardaProg($id, $J);
                }
            }
        } else {
            faz('UPDATE quarteis SET dano=' . QUARTEL_ATAQUE_DANO . ' WHERE id=?', [$Q['id']]);
        }
        quartel_esquece((string)$Q['uf']);
    }
}
// o ataque de agora ou o próximo: o dia, a hora em que começa e a em que acaba
function quartel_ataque(int $t): array
{
    $hoje = date('Y-m-d', $t);
    $dia = quartel_quarta(guerra_mais($hoje, 6));
    if ($dia <= meta('quartel_ataque')) {
        $dia = guerra_mais($dia, 7);
    }
    return ['dia' => $dia, 'de' => guerra_hora($dia, 0), 'ate' => guerra_hora(guerra_mais($dia, 1), 0), 'hoje' => $dia === $hoje];
}
// o ataque como a pessoa vê, no quartel de pé da cidade dela. Antes da quarta, a meta é a de agora e ainda pode mudar
function quartel_ataque_ve(array $Q, int $conta, int $t): array
{
    $A = quartel_ataque($t);
    $quem = $A['hoje'] ? quartel_ataque_fez($Q, $A['dia']) : [];
    $u = um('SELECT dia, meta, fez, gente, bateu FROM ataques WHERE quartel_id=? ORDER BY dia DESC LIMIT 1', [$Q['id']]);
    return ['vai' => quartel_ataque_vai($Q, $A['de'], $t), 'meta' => quartel_ataque_meta($Q, $A['hoje'] ? $A['dia'] : guerra_mais(date('Y-m-d', $t), 1)), 'fez' => array_sum($quem), 'gente' => count($quem), 'meus' => $quem[$conta] ?? 0,
        'ultimo' => $u ? ['dia' => (string)$u['dia'], 'meta' => (int)$u['meta'], 'fez' => (int)$u['fez'], 'gente' => (int)$u['gente'], 'bateu' => (int)$u['bateu'] === 1] : null];
}
// o bônus cheio do nível, para o teto de pontos do bilhete (api.php, "partida_inicio")
function quartel_teto(string $uf, string $cidade): array
{
    quartel_tabelas();
    $Q = quartel_de($uf, $cidade);
    return $Q ? QUARTEL_BONUS[(int)$Q['nivel']] ?? [0, 0] : [0, 0];
}
/* O quartel de pé da cidade da conta, como a Defesa usa (ve(), no api.php): nível, bônus de agora, nome do portão e a
   bandeira do clã da casa (o clã da pessoa, se ele tem sede ali; senão, o que chegou primeiro). null: sem quartel de pé. */
function quartel_ve(array $c): ?array
{
    quartel_tabelas();
    [$cidade, $uf] = lugarDe($c);
    $Q = quartel_de($uf, $cidade);
    if (!$Q || (int)$Q['nivel'] < 1) {
        return null;
    }
    $t = agora();
    $res = quartel_reserva($Q, $t);
    [$muro, $bonus] = quartel_bonus($Q, $res);
    $r = ['nivel' => (int)$Q['nivel'], 'muro' => $muro, 'bonus' => $bonus, 'nome' => 'Quartel de ' . $cidade, 'reserva' => $res, 'dano' => (int)$Q['dano'], 'cla' => null];
    if ((int)$Q['nivel'] >= QUARTEL_BANDEIRA) {
        foreach (quartel_clas((int)$Q['id'], (int)$c['id']) as $K) {
            if (!$r['cla'] || $K['meu']) {
                $r['cla'] = ['ins' => $K['ins'], 'cor' => $K['cor']];
            }
        }
    }
    return $r;
}
/* % a mais na força do dia de cada estado: uf => 2 por quartel de pé, até 10. $fim: a hora em que o dia acaba; vale o que
   estava de pé até lá (ou até agora, se o dia ainda corre). Dia que já acabou dá sempre o mesmo número. */
function quartel_guerra(int $fim, int $t): array
{
    if (meta('quartel_tabelas') === '') {
        return [];
    }
    $t = min($t, $fim);
    $de = $t - QUARTEL_PARADO * 86400;
    $jog = null;
    $r = [];
    foreach (todos('SELECT uf, cidade, pronto FROM quarteis WHERE nivel>0 AND pronto>0 AND pronto<=?', [$t]) as $Q) {
        if ((int)$Q['pronto'] <= $de) {
            if ($jog === null) {
                $jog = [];
                foreach (todos('SELECT uf, cidade, COUNT(DISTINCT conta_id) n FROM partidas WHERE dia>=? AND fim>? AND fim<=? GROUP BY uf, cidade', [date('Y-m-d', $de), $de, $t]) as $x) {
                    $jog[$x['uf'] . '|' . $x['cidade']] = (int)$x['n'];
                }
            }
            if (($jog[$Q['uf'] . '|' . $Q['cidade']] ?? 0) < QUARTEL_RESERVA) {
                continue;
            }
        }
        $r[(string)$Q['uf']] = min(QUARTEL_GUERRA_TETO, ($r[(string)$Q['uf']] ?? 0) + QUARTEL_GUERRA);
    }
    return $r;
}
// os clãs com sede no quartel, o mais antigo na casa primeiro. $conta: de quem é o clã marcado com "meu"
function quartel_clas(int $quartel, int $conta): array
{
    if (!is_file(__DIR__ . '/cla.php')) {
        return [];
    }
    require_once __DIR__ . '/cla.php';
    cla_tabelas();
    $meu = um('SELECT cla_id FROM cla_membros WHERE conta_id=?', [$conta]);
    $r = [];
    foreach (todos('SELECT * FROM clas WHERE sede=? ORDER BY sede_em, id', [$quartel]) as $K) {
        $r[] = ['id' => (int)$K['id'], 'desde' => (int)$K['sede_em'], 'nome' => cla_nome($K), 'ins' => (int)$K['ins'], 'cor' => (int)$K['cor'], 'meu' => $meu && (int)$meu['cla_id'] === (int)$K['id']];
    }
    return $r;
}
// o clã está na casa há 14 dias ou mais e ninguém dele terminou partida nesses 14 dias?
function quartel_cla_parado(array $K, int $t): bool
{
    $de = $t - QUARTEL_SEDE_PARADO * 86400;
    return $K['desde'] <= $de && !um('SELECT 1 x FROM cla_membros g JOIN partidas p ON p.conta_id=g.conta_id WHERE g.cla_id=? AND p.fim>? AND p.fim<=? LIMIT 1', [$K['id'], $de, $t]);
}
/* A sede de clã no quartel, como a pessoa vê: os clãs da casa e se ela pode pedir a sede para o clã dela.
   motivo: '' | 'obra' (o quartel ainda não está de pé) | 'cla' (sem clã) | 'lider' (não é o líder) | 'ja' (o clã já está aqui) | 'cheio' */
function quartel_sede(array $c, array $Q, int $t): array
{
    $n = (int)$Q['nivel'];
    $l = quartel_clas((int)$Q['id'], (int)$c['id']);
    $r = ['lugares' => $n, 'clas' => array_map(function ($K) {
        return ['cla' => $K['nome'], 'ins' => $K['ins'], 'cor' => $K['cor'], 'meu' => $K['meu']];
    }, $l), 'pode' => false, 'motivo' => '', 'sai' => false, 'outra' => '', 'parados' => []];
    if ($n < 1) {
        return ['motivo' => 'obra'] + $r;
    }
    if (!is_file(__DIR__ . '/cla.php')) {
        return ['motivo' => 'cla'] + $r;
    }
    $K = cla_certo($c);
    if (!$K) {
        return ['motivo' => 'cla'] + $r;
    }
    $sou = (int)$K['lider'] === (int)$c['id'];
    if ((int)$K['sede'] > 0) {
        $r['sai'] = $sou;
        if ((int)$K['sede'] === (int)$Q['id']) {
            return ['motivo' => 'ja'] + $r;
        }
        $r['outra'] = (string)(um('SELECT cidade FROM quarteis WHERE id=?', [$K['sede']])['cidade'] ?? '');
    }
    if (!$sou) {
        return ['motivo' => 'lider'] + $r;
    }
    if (count($l) >= $n) {
        foreach ($l as $x) {
            if (quartel_cla_parado($x, $t)) {
                $r['parados'][] = $x['id'];
            }
        }
        if (!$r['parados']) {
            return ['motivo' => 'cheio'] + $r;
        }
    }
    return ['pode' => true] + $r;
}
function quartel_sede_porque(string $motivo): string
{
    switch ($motivo) {
        case 'obra':
            return 'A sede de clã abre quando o quartel fica pronto, no nível 1.';
        case 'cla':
            return 'Quem pede a sede é o líder de um clã. Você não está em um clã.';
        case 'lider':
            return 'Só o líder do clã pede a sede.';
        case 'ja':
            return 'Seu clã já tem sede neste quartel.';
        case 'cheio':
            return 'Os lugares de sede deste quartel já estão ocupados. Cada nível do quartel abre mais 1 lugar, até 3.';
    }
    return '';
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
        'reserva' => quartel_reserva($Q, $t), 'dano' => (int)$Q['dano'], 'vitorias' => (int)$Q['vitorias'], 'desde' => (int)($n > 0 ? $Q['pronto'] : $Q['aberto']) * 1000];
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
            $eu = ['uf' => $lugar[1], 'cidade' => $lugar[0], 'quartel' => null, 'ataque' => null, 'abrir' => null,
                'hoje' => ['n' => $h['n'], 'teto' => QUARTEL_DIA, 'presente' => $h['pres'] > 0, 'partidas' => $h['part'], 'partidasMax' => QUARTEL_GANHA['part'][1], 'missoes' => $h['mis'] > 0]];
            if ($Q) {
                $x = um('SELECT COALESCE(SUM(pres),0) pres, COALESCE(SUM(part),0) part, COALESCE(SUM(mis),0) mis, COALESCE(SUM(ep),0) ep FROM tijolos WHERE conta_id=? AND quartel_id=?', [$id, $Q['id']]);
                $eu['quartel'] = quartel_mostra($Q, $t) + ['meus' => QUARTEL_GANHA['pres'][0] * (int)$x['pres'] + QUARTEL_GANHA['part'][0] * (int)$x['part']
                    + QUARTEL_GANHA['mis'][0] * (int)$x['mis'] + QUARTEL_GANHA['ep'][0] * (int)$x['ep']];
                [$muro, $bonus] = quartel_bonus($Q, $eu['quartel']['reserva']);
                $eu['quartel']['bonus'] = ['muro' => $muro, 'pontos' => $bonus];
                $eu['ataque'] = (int)$Q['nivel'] > 0 ? quartel_ataque_ve($Q, $id, $t) : null;
                $s = quartel_sede($c, $Q, $t);
                unset($s['parados']);
                $eu['quartel']['sede'] = $s + ['msg' => quartel_sede_porque($s['motivo'])];
            } else {
                $f = quartel_abre($c, $lugar[1], $lugar[0], $t);
                $eu['abrir'] = ['pode' => $f['pode'], 'motivo' => $f['motivo'], 'msg' => quartel_porque($f), 'jogando' => $f['jogando'], 'precisa' => QUARTEL_GENTE];
            }
        }
    }
    $A = quartel_ataque($t);
    $lista = [];
    foreach ($E['l'] as $i => $x) {
        if ($i >= QUARTEL_LISTA) {
            break;
        }
        $x['meu'] = $tem && $x['uf'] === $lugar[1] && $x['cidade'] === $lugar[0];
        $lista[] = ['pos' => $i + 1] + $x;
    }
    sai(['ok' => true, 'agora' => $t * 1000, 'uf' => $uf, 'total' => count($E['l']), 'quarteis' => $lista, 'vagas' => $E['vagas'], 'guerra' => quartel_guerra($t, $t)[$uf] ?? 0,
        'ataque' => ['dia' => $A['dia'], 'de' => $A['de'] * 1000, 'ate' => $A['ate'] * 1000, 'hoje' => $A['hoje'], 'dano' => QUARTEL_ATAQUE_DANO],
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
    if (!in_array($a, ['quartel_abrir', 'quartel_sede', 'quartel_sede_sai'], true)) {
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
    if ($a === 'quartel_abrir') {
        $f = quartel_abre($c, $uf, $cidade, $t);
        if (!$f['pode']) {
            erro('quartel_' . $f['motivo'], quartel_porque($f));
        }
        faz('INSERT INTO quarteis(uf, cidade, aberto) VALUES(?,?,?)', [$uf, $cidade, $t]);
        quartel_esquece($uf);
    } elseif ($a === 'quartel_sede') {
        // a sede de clã: o líder pede na cidade em que serve; o clã que já tinha sede em outra cidade muda para esta
        $Q = quartel_de($uf, $cidade);
        if (!$Q) {
            erro('quartel_sede', 'Sua cidade ainda não tem quartel.');
        }
        $s = quartel_sede($c, $Q, $t);
        if (!$s['pode']) {
            erro('quartel_sede', quartel_sede_porque($s['motivo']));
        }
        if (count($s['clas']) >= $s['lugares'] && $s['parados']) {
            // casa cheia, com clã parado: sai o parado que está na casa há mais tempo
            faz('UPDATE clas SET sede=0, sede_em=0 WHERE id=?', [$s['parados'][0]]);
        }
        faz('UPDATE clas SET sede=?, sede_em=? WHERE id=?', [$Q['id'], $t, cla_meu($id)['id']]);
        cla_esquece($uf);
    } else {
        $K = is_file(__DIR__ . '/cla.php') ? (function () use ($c) {
            require_once __DIR__ . '/cla.php';
            cla_tabelas();
            return cla_certo($c);
        })() : null;
        if (!$K || (int)$K['lider'] !== $id) {
            erro('quartel_sede', quartel_sede_porque($K ? 'lider' : 'cla'));
        }
        if ((int)$K['sede'] < 1) {
            erro('quartel_sede', 'Seu clã não tem sede em nenhum quartel.');
        }
        faz('UPDATE clas SET sede=0, sede_em=0 WHERE id=?', [$K['id']]);
        cla_esquece($uf);
    }
    solta();
    unset($B['uf']);
    quartel_resposta($B, um('SELECT * FROM contas WHERE id=?', [$id]));
}
