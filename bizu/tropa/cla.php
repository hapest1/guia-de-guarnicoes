<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Clãs do jogo "Avante, Tropa!" (23/12/2026): grupos de até 20 militares do mesmo estado (30 com sede em um quartel), criados pelos jogadores.
   Este arquivo só funciona chamado pelo api.php (api.php?a=cla e a=cla_...); aberto direto, responde 404 e não faz nada.

   Regras (as do plano: "só com conta, até 20 militares; funda quem tem patente; nome montado com palavras nossas"):
   - Só com conta. Uma conta, um clã. O clã é do estado em que a pessoa serve; quem troca de estado sai dele.
   - Nome: sem texto livre. A pessoa escolhe uma palavra de cada lista (CLA_A e CLA_B); o nome não se repete no estado.
   - Insígnia: 1 de 8 desenhos e 1 de 6 cores, desenhados na página. Nada de símbolo oficial.
   - Funda: coronel e tenente-coronel. Estado sem nenhum dos dois jogando (partida nos últimos 7 dias): fundam os 3
     militares de maior patente que estão jogando e ainda não têm clã (e quem tem a mesma patente do 3º). Quem chegou
     transferido há menos de 14 dias não funda.
   - Entra: só pelo link de convite do clã, sendo do mesmo estado e havendo vaga. O link troca quando o líder tira alguém.
   - Líder que some: na virada da semana, o líder sem partida há 14 dias passa a liderança ao militar de maior patente
     que jogou nos últimos 7 dias (se ninguém jogou, nada muda).
   - Papéis, pela patente (ninguém nomeia ninguém): líder (fundou ou recebeu a liderança), vice (capitão para cima) e
     militar. Vê o link de convite: líder, vice e de cabo para cima.
   - Pontos na semana (a mesma da guerra e dos pelotões): a soma, dia a dia, da melhor partida de cada militar, só das
     partidas terminadas depois de ele entrar no clã. Domingo, das 15h às 20h, o placar fica parado, como nos pelotões.
   - Meta da semana em "dias de luta" (cada militar que lutou num dia conta 1). A meta escolhida vale a partir da
     segunda seguinte. Meta batida é só aparência: nunca patente, estrela nem vantagem na partida.
   - Sede: o clã com sede no quartel de uma cidade tem até 30 militares. A sede é pedida na página dos quartéis (quartel.php).
   A resposta leva só o que aparece na tela: o nome que os outros já veem no ranking, a patente e os pontos.
   A lista de militares e o link de convite só saem para quem é do clã. */
require_once __DIR__ . '/pelotao.php';

const CLA_MAX = 20;          // militares por clã
const CLA_SEDE = 30;         // militares do clã com sede em um quartel
const CLA_LISTA = 100;       // clãs na lista do estado
const CLA_METAS = [10, 25, 50, 100];   // metas da semana, em dias de luta
const CLA_INSIGNIAS = 8;
const CLA_CORES = 6;
const CLA_FUNDA = 600;       // lugar na fila das patentes até onde funda (coronel e tenente-coronel)
const CLA_VICE = 1200;       // até onde é vice-líder (capitão para cima)
const CLA_CONVIDA = 3300;    // até onde convida (cabo para cima)
const CLA_TOPO = 3;          // sem coronel nem tenente-coronel jogando: fundam os 3 de maior patente (e quem empata com o 3º)
const CLA_AUSENTE = 14;      // dias sem jogar para o líder passar a liderança, na virada da semana
const CLA_VOLTA = 8;         // semanas que a virada olha para trás (clã que ficou sem ninguém abrir a página)
const CLA_ACOES = ['cla_fundar', 'cla_entrar', 'cla_sair', 'cla_tirar', 'cla_passar', 'cla_meta', 'cla_insignia', 'cla_convite_novo'];
const CLA_A = ['Onças', 'Carcarás', 'Lobos-guará', 'Jacarés', 'Gaviões', 'Tamanduás', 'Sucuris', 'Capivaras', 'Araras', 'Quatis', 'Jaguatiricas', 'Tatus',
    'Harpias', 'Botos', 'Suçuaranas', 'Guarás', 'Tucanos', 'Jiboias', 'Ariranhas', 'Corujas', 'Piranhas', 'Emas', 'Queixadas', 'Falcões'];
const CLA_B = ['do Cerrado', 'da Serra', 'do Pantanal', 'da Caatinga', 'do Sertão', 'da Mata', 'dos Pampas', 'do Litoral', 'da Fronteira', 'do Planalto', 'da Chapada', 'do Rio',
    'da Selva', 'do Agreste', 'das Dunas', 'do Vale', 'da Restinga', 'do Mangue', 'da Campina', 'do Igarapé', 'da Várzea', 'do Chapadão', 'das Araucárias', 'do Recôncavo'];

function cla_tabelas(): void
{
    static $ok = false;
    if ($ok || ($ok = meta('cla_tabelas') === '2')) {
        return;
    }
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();   // a coluna nova entra uma vez só, mesmo com dois pedidos ao mesmo tempo
    }
    // meta: a que vale na semana meta_seg; meta_prox: a escolhida para as semanas seguintes; sede: o quartel onde o clã tem sede (0: nenhum)
    db()->exec("CREATE TABLE IF NOT EXISTS clas(id INTEGER PRIMARY KEY AUTOINCREMENT, uf TEXT NOT NULL, a INTEGER NOT NULL, b INTEGER NOT NULL,
        ins INTEGER NOT NULL DEFAULT 0, cor INTEGER NOT NULL DEFAULT 0, lider INTEGER NOT NULL, convite TEXT NOT NULL UNIQUE,
        meta INTEGER NOT NULL DEFAULT 10, meta_prox INTEGER NOT NULL DEFAULT 10, meta_seg TEXT NOT NULL DEFAULT '', criado INTEGER NOT NULL, sede INTEGER NOT NULL DEFAULT 0, sede_em INTEGER NOT NULL DEFAULT 0, UNIQUE(uf, a, b))");
    if (!in_array('sede', array_column(todos('PRAGMA table_info(clas)'), 'name'), true)) {
        db()->exec('ALTER TABLE clas ADD COLUMN sede INTEGER NOT NULL DEFAULT 0');
        db()->exec('ALTER TABLE clas ADD COLUMN sede_em INTEGER NOT NULL DEFAULT 0');
    }
    db()->exec('CREATE TABLE IF NOT EXISTS cla_membros(conta_id INTEGER PRIMARY KEY, cla_id INTEGER NOT NULL, entrou INTEGER NOT NULL)');
    db()->exec('CREATE INDEX IF NOT EXISTS cla_membros_cla ON cla_membros(cla_id)');
    // as metas batidas: uma linha por clã e semana
    db()->exec('CREATE TABLE IF NOT EXISTS cla_metas(cla_id INTEGER NOT NULL, seg TEXT NOT NULL, meta INTEGER NOT NULL, dias INTEGER NOT NULL, quando INTEGER NOT NULL, PRIMARY KEY(cla_id, seg))');
    meta('cla_tabelas', '2');
    if ($minha) {
        solta();
    }
    $ok = true;
}
function cla_nome(array $K): string
{
    return (CLA_A[(int)$K['a']] ?? 'Clã') . ' ' . (CLA_B[(int)$K['b']] ?? '');
}
// quantos militares cabem no clã: 20, ou 30 com sede em um quartel
function cla_cabe(array $K): int
{
    return (int)($K['sede'] ?? 0) > 0 ? CLA_SEDE : CLA_MAX;
}
function cla_ordem(array $m): int
{
    return $m['ordem'] > 0 ? $m['ordem'] : PHP_INT_MAX;
}
function cla_papel(array $m, int $lider): string
{
    return $m['id'] === $lider ? 'lider' : ($m['ordem'] > 0 && $m['ordem'] <= CLA_VICE ? 'vice' : 'militar');
}
function cla_convida(array $m, int $lider): bool
{
    return $m['id'] === $lider || ($m['ordem'] > 0 && $m['ordem'] <= CLA_CONVIDA);
}
function cla_esquece(string $uf): void
{
    faz('DELETE FROM meta WHERE k IN (?,?)', ['cla:C:' . $uf, 'cla:F:' . $uf]);
}
// um código de convite novo (12 letras e números, sem repetir)
function cla_codigo(): string
{
    do {
        $cod = bin2hex(random_bytes(6));
    } while (um('SELECT id FROM clas WHERE convite=?', [$cod]));
    return $cod;
}
// quem herda a liderança: a maior patente; no empate, quem entrou primeiro
function cla_sucessor(array $a, array $b): int
{
    return cla_ordem($a) <=> cla_ordem($b) ?: $a['entrou'] <=> $b['entrou'] ?: $a['id'] <=> $b['id'];
}
// o degrau da patente: 0 (coronel) a 10 (cabo); soldado (sem lugar na fila ou depois do último cabo) é o 11
function cla_degrau(int $ordem): int
{
    return $ordem > 0 ? min(intdiv($ordem - 1, 300), count(PAT)) : count(PAT);
}
// o clã de uma conta (a linha do clã + quando a pessoa entrou), ou null
function cla_meu(int $conta): ?array
{
    return um('SELECT k.*, g.entrou FROM cla_membros g JOIN clas k ON k.id=g.cla_id WHERE g.conta_id=?', [$conta]);
}
// os militares de um clã (ou de todos os clãs de um estado): clã, conta, nome que os outros veem, lugar na fila, patente,
// estado em que a pessoa está hoje e quando entrou
function cla_gente(?int $cla, ?string $uf = null): array
{
    $sql = 'SELECT g.cla_id, g.entrou, c.id, c.arroba, c.apelido, c.estado, c.cidade, c.uf, m.cidade mcidade, m.uf muf, m.alist, m.mostrar
        FROM cla_membros g JOIN contas c ON c.id=g.conta_id LEFT JOIN militares m ON m.id=c.militar_id WHERE ';
    $l = $cla !== null ? todos($sql . 'g.cla_id=?', [$cla]) : todos($sql . 'g.cla_id IN (SELECT id FROM clas WHERE uf=?)', [(string)$uf]);
    $fila = [];
    foreach ($l as $c) {
        if ((int)$c['alist'] > 0) {
            $fila = pelotao_fila();
            break;
        }
    }
    $r = [];
    foreach ($l as $c) {
        $ordem = $fila[(int)$c['alist']] ?? 0;
        // quem está na lista com "não mostrar" aparece com o apelido, como no ranking
        $nome = $c['mostrar'] !== null && !(int)$c['mostrar'] ? apelidoDaConta($c) : nomeDe($c);
        // o lugar da pessoa: o do militar, se ele tem cidade; senão, o da conta (a regra de lugarDe())
        $ondeUf = (string)($c['mcidade'] ?? '') !== '' ? (string)$c['muf'] : (string)$c['uf'];
        $r[] = ['cla' => (int)$c['cla_id'], 'id' => (int)$c['id'], 'nome' => $nome, 'ordem' => $ordem, 'patente' => $ordem > 0 ? patente($ordem) : 'Soldado',
            'uf' => $ondeUf, 'entrou' => (int)$c['entrou']];
    }
    return $r;
}
// os pontos de uma semana dos clãs de um estado: clã => ['pts' => soma, 'dias' => dias de luta, 'c' => [conta => [pontos, dias]]]
function cla_soma(string $seg, int $ate, string $uf, ?int $cla = null): array
{
    $sql = 'SELECT g.cla_id, g.conta_id, p.dia, MAX(p.prova) v FROM cla_membros g JOIN clas k ON k.id=g.cla_id JOIN partidas p ON p.conta_id=g.conta_id
        WHERE k.uf=? AND p.uf=k.uf AND p.dia>=? AND p.dia<=? AND p.fim>0 AND p.fim<? AND p.fim>=g.entrou AND p.prova>0';
    $p = [$uf, $seg, guerra_mais($seg, 6), $ate];
    if ($cla !== null) {
        $sql .= ' AND g.cla_id=?';
        $p[] = $cla;
    }
    $r = [];
    foreach (todos($sql . ' GROUP BY g.cla_id, g.conta_id, p.dia', $p) as $x) {
        $k = (int)$x['cla_id'];
        $id = (int)$x['conta_id'];
        if (!isset($r[$k])) {
            $r[$k] = ['pts' => 0, 'dias' => 0, 'c' => []];
        }
        if (!isset($r[$k]['c'][$id])) {
            $r[$k]['c'][$id] = [0, 0];
        }
        $r[$k]['pts'] += (int)$x['v'];
        $r[$k]['dias']++;
        $r[$k]['c'][$id][0] += (int)$x['v'];
        $r[$k]['c'][$id][1]++;
    }
    return $r;
}
// marca a meta batida de um clã numa semana (uma vez só). Devolve se bateu
function cla_bate(int $cla, string $seg, int $meta, int $dias, int $t): bool
{
    if ($meta < 1 || $dias < $meta) {
        return false;
    }
    faz('INSERT OR IGNORE INTO cla_metas(cla_id, seg, meta, dias, quando) VALUES(?,?,?,?,?)', [$cla, $seg, $meta, $dias, $t]);
    return true;
}
// virada da semana: a meta batida nas semanas que passaram fica marcada (mesmo que ninguém tenha olhado o placar depois),
// a meta escolhida para "a próxima semana" passa a valer e o líder que sumiu passa a liderança
function cla_vira(string $uf, array $S, int $t): void
{
    if (!um('SELECT id FROM clas WHERE uf=? AND meta_seg<>? LIMIT 1', [$uf, $S['seg']])) {
        return;
    }
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();
    }
    // lida com a tranca: dois pedidos ao mesmo tempo não viram a semana duas vezes
    $l = todos('SELECT id, lider, meta, meta_prox, meta_seg FROM clas WHERE uf=? AND meta_seg<>?', [$uf, $S['seg']]);
    $soma = [];
    $piso = guerra_mais($S['seg'], -7 * CLA_VOLTA);
    foreach ($l as $k) {
        $seg = (string)$k['meta_seg'];
        if (!preg_match('/^\d{4}-\d\d-\d\d$/', $seg) || $seg >= $S['seg']) {
            continue;
        }
        // a semana meta_seg valeu com "meta"; as seguintes, que ninguém abriu, com a meta escolhida para depois
        $meta = (int)$k['meta'];
        if ($seg < $piso) {
            $seg = $piso;
            $meta = (int)$k['meta_prox'];
        }
        for (; $seg < $S['seg']; $seg = guerra_mais($seg, 7), $meta = (int)$k['meta_prox']) {
            if (!isset($soma[$seg])) {
                $soma[$seg] = cla_soma($seg, guerra_hora(guerra_mais($seg, 6), GUERRA_FIM), $uf);
            }
            cla_bate((int)$k['id'], $seg, $meta, (int)($soma[$seg][(int)$k['id']]['dias'] ?? 0), $t);
        }
    }
    if ($l) {
        faz('UPDATE clas SET meta=meta_prox, meta_seg=? WHERE uf=? AND meta_seg<>?', [$S['seg'], $uf, $S['seg']]);
        // o líder que não joga há CLA_AUSENTE dias (e já está no clã há mais tempo que isso) passa a liderança
        $de = $t - CLA_AUSENTE * 86400;
        $ativos = null;
        foreach ($l as $k) {
            $lider = (int)$k['lider'];
            $e = um('SELECT entrou FROM cla_membros WHERE conta_id=? AND cla_id=?', [$lider, $k['id']]);
            if (!$e || (int)$e['entrou'] > $de || um('SELECT 1 x FROM partidas WHERE conta_id=? AND fim>? LIMIT 1', [$lider, $de])) {
                continue;
            }
            $ativos = $ativos ?? pelotao_ativos($t);
            $g = array_values(array_filter(cla_gente((int)$k['id']), function ($m) use ($ativos, $lider) {
                return $m['id'] !== $lider && isset($ativos[$m['id']]);
            }));
            if ($g) {
                usort($g, 'cla_sucessor');
                faz('UPDATE clas SET lider=? WHERE id=?', [$g[0]['id'], $k['id']]);
            }
        }
        cla_esquece($uf);
    }
    if ($minha) {
        solta();
    }
}
// tira uma conta do clã dela. Quem chama já está com a tranca. O líder que sai passa a liderança ao militar de maior
// patente (no empate, quem entrou primeiro); quando sai o último, o clã acaba e o nome fica livre
function cla_tira(int $conta): void
{
    $K = cla_meu($conta);
    if (!$K) {
        faz('DELETE FROM cla_membros WHERE conta_id=?', [$conta]);
        return;
    }
    $id = (int)$K['id'];
    $uf = (string)$K['uf'];
    // antes de sair: as semanas passadas e a meta desta semana ficam marcadas ainda com os dias de luta de quem sai
    $t = agora();
    $S = pelotao_semana($t);
    cla_vira($uf, $S, $t);
    $K = cla_meu($conta) ?? $K;
    if ((string)$K['meta_seg'] === $S['seg']) {
        cla_bate($id, $S['seg'], (int)$K['meta'], (int)(cla_soma($S['seg'], $S['ate'], $uf, $id)[$id]['dias'] ?? 0), $t);
    }
    faz('DELETE FROM cla_membros WHERE conta_id=?', [$conta]);
    $g = cla_gente($id);
    if (!$g) {
        faz('DELETE FROM cla_membros WHERE cla_id=?', [$id]);
        faz('DELETE FROM cla_metas WHERE cla_id=?', [$id]);
        faz('DELETE FROM clas WHERE id=?', [$id]);
    } elseif ((int)$K['lider'] === $conta) {
        usort($g, 'cla_sucessor');
        faz('UPDATE clas SET lider=? WHERE id=?', [$g[0]['id'], $id]);
    }
    cla_esquece($uf);
}
// chamada pelo api.php: a conta foi apagada ou se transferiu para outro estado (quem chama já está com a tranca)
function cla_apaga(int $conta): void
{
    cla_tabelas();
    cla_tira($conta);
}
// o clã da conta, conferido: quem aparece em outro estado (a lista do Instagram trocou a cidade) sai do clã aqui
function cla_certo(array $c): ?array
{
    $K = cla_meu((int)$c['id']);
    if ($K && (string)$K['uf'] !== lugarDe($c)[1]) {
        $minha = empty($GLOBALS['TRANCADO']);
        if ($minha) {
            tranca();
            // lê de novo com a tranca: outro pedido pode ter mexido na conta ou no clã neste meio-tempo
            $c = um('SELECT * FROM contas WHERE id=?', [(int)$c['id']]) ?? $c;
            $K = cla_meu((int)$c['id']);
            if (!$K || (string)$K['uf'] === lugarDe($c)[1]) {
                solta();
                return $K;
            }
        }
        cla_tira((int)$c['id']);
        if ($minha) {
            solta();
        }
        return null;
    }
    return $K;
}
// quem funda hoje num estado: 'of' (há coronel ou tenente-coronel jogando: só eles fundam) e, sem eles, 'corte' (o degrau
// de patente até onde funda quem está jogando e não tem clã: o do 3º de maior patente; com menos de 3, todos).
// Feita no máximo uma vez por minuto quando $guarda (guardada em meta; cla_esquece() apaga)
function cla_fundadores(string $uf, int $t, bool $guarda): array
{
    $k = 'cla:F:' . $uf;
    if ($guarda) {
        $d = json_decode(meta($k), true);
        $q = is_array($d) && ($d['v'] ?? 0) === 1 ? (int)($d['t'] ?? 0) : 0;
        if ($q > time() - 60 && $q <= time() + 5 && is_bool($d['of'] ?? null) && is_int($d['corte'] ?? null)) {
            return ['of' => $d['of'], 'corte' => $d['corte']];
        }
    }
    $chegou = $t - TRANSF_CMD * 86400;
    $ativos = pelotao_ativos($t);
    $tem = [];
    foreach (todos('SELECT g.conta_id FROM cla_membros g JOIN clas k ON k.id=g.cla_id WHERE k.uf=?', [$uf]) as $x) {
        $tem[(int)$x['conta_id']] = true;
    }
    $of = false;
    $d = [];
    foreach (pelotao_contas($uf) as $m) {
        // quem não está jogando ou chegou transferido há pouco não conta
        if (!isset($ativos[$m['id']]) || $m['transf'] > $chegou) {
            continue;
        }
        if ($m['ordem'] > 0 && $m['ordem'] <= CLA_FUNDA) {
            $of = true;
            break;
        }
        if (!isset($tem[$m['id']])) {
            $d[] = cla_degrau((int)$m['ordem']);
        }
    }
    sort($d);
    $r = ['of' => $of, 'corte' => $of ? -1 : (int)($d[CLA_TOPO - 1] ?? count(PAT))];
    if ($guarda) {
        meta($k, json_encode(['v' => 1, 't' => time()] + $r));
    }
    return $r;
}
// a pessoa pode fundar um clã agora? motivo: '' (pode), 'estado', 'transf', 'patente' ou 'jogar'. patente: quando o estado
// está sem coronel e sem tenente-coronel jogando, a menor patente que funda hoje. usados: os nomes já tomados no estado
// (só para quem pode). $guarda: aceita a conta de quem funda feita há até 1 minuto (nas leituras; ao fundar, é feita na hora)
function cla_funda(array $c, string $uf, int $t, bool $guarda = false): array
{
    $r = function (bool $pode, string $motivo = '', string $patente = '', int $em = 0) use ($uf): array {
        $usados = [];
        if ($pode) {
            foreach (todos('SELECT a, b FROM clas WHERE uf=? ORDER BY a, b', [$uf]) as $x) {
                $usados[] = [(int)$x['a'], (int)$x['b']];
            }
        }
        return ['pode' => $pode, 'motivo' => $motivo, 'patente' => $patente, 'em' => $em, 'usados' => $usados];
    };
    if (!in_array($uf, GUERRA_UFS, true) || lugarDe($c)[0] === '') {
        return $r(false, 'estado');
    }
    // quem chegou transferido há menos de TRANSF_CMD dias ainda não comanda (nem funda)
    if ((int)($c['transf'] ?? 0) > $t - TRANSF_CMD * 86400) {
        return $r(false, 'transf', '', ((int)$c['transf'] + TRANSF_CMD * 86400) * 1000);
    }
    $o = ordemDe($c['militar_id'] ? (int)$c['militar_id'] : null);
    if ($o > 0 && $o <= CLA_FUNDA) {
        return $r(true);
    }
    $F = cla_fundadores($uf, $t, $guarda);
    if ($F['of']) {
        // o estado tem coronel ou tenente-coronel jogando: só eles fundam
        return $r(false, 'patente');
    }
    $pat = PAT[$F['corte']] ?? 'Soldado';
    $de = $t - PELOTAO_ATIVO * 86400;
    if (!um('SELECT 1 x FROM partidas WHERE conta_id=? AND dia>=? AND fim>? AND fim<=? LIMIT 1', [(int)$c['id'], date('Y-m-d', $de), $de, $t])) {
        return $r(false, 'jogar', $pat);
    }
    return cla_degrau($o) <= $F['corte'] ? $r(true) : $r(false, 'patente', $pat);
}
function cla_porque(array $F): string
{
    switch ($F['motivo']) {
        case 'estado':
            return 'Escolha na conta a cidade onde você quer servir para poder fundar um clã.';
        case 'transf':
            return 'Quem chegou transferido espera 14 dias para fundar um clã.';
        case 'jogar':
            return 'Jogue uma partida: sem coronel nem tenente-coronel em atividade no estado, fundam os militares de maior patente que estão jogando.';
    }
    return $F['patente'] !== '' ? 'Hoje, no seu estado, funda clã quem está jogando e tem patente de ' . $F['patente'] . ' para cima.'
        : 'No seu estado, quem funda clã é coronel ou tenente-coronel.';
}
// ordem do placar: mais pontos, mais dias de luta, mais gente; por fim, o nome
function cla_antes(array $a, array $b): int
{
    return $b['pts'] <=> $a['pts'] ?: $b['dias'] <=> $a['dias'] ?: $b['n'] <=> $a['n'] ?: strcmp($a['nome'], $b['nome']) ?: $a['id'] <=> $b['id'];
}
// todos os clãs de um estado, em ordem
function cla_calcula(string $uf, array $S, int $t): array
{
    $G = cla_gente(null, $uf);
    $fora = [];
    foreach ($G as $m) {
        if ($m['uf'] !== $uf) {
            $fora[] = $m['id'];
        }
    }
    if ($fora && empty($GLOBALS['TRANCADO'])) {
        // quem mudou de estado por fora da transferência (a lista do Instagram trocou a cidade) sai do clã.
        // Com a tranca, lê de novo antes de tirar: outro pedido pode já ter tirado (ou a pessoa pode ter voltado)
        tranca();
        foreach (cla_gente(null, $uf) as $m) {
            if ($m['uf'] !== $uf) {
                cla_tira($m['id']);
            }
        }
        solta();
        $G = cla_gente(null, $uf);
    }
    $n = [];
    $nomes = [];
    foreach ($G as $m) {
        $n[$m['cla']] = ($n[$m['cla']] ?? 0) + 1;
        $nomes[$m['id']] = $m['nome'];
    }
    $soma = cla_soma($S['seg'], $S['ate'], $uf);
    $metas = [];
    foreach (todos('SELECT cla_id, COUNT(*) n, SUM(seg=?) u FROM cla_metas WHERE cla_id IN (SELECT id FROM clas WHERE uf=?) GROUP BY cla_id', [$S['seg'], $uf]) as $x) {
        $metas[(int)$x['cla_id']] = [(int)$x['n'], (int)$x['u'] > 0];
    }
    $L = [];
    foreach (todos('SELECT * FROM clas WHERE uf=?', [$uf]) as $K) {
        $id = (int)$K['id'];
        $gente = (int)($n[$id] ?? 0);
        $dias = (int)($soma[$id]['dias'] ?? 0);
        [$quantas, $bateu] = $metas[$id] ?? [0, false];
        // só marca a meta de uma semana que já virou (meta_seg é a semana a que "meta" se refere)
        if (!$bateu && (string)$K['meta_seg'] === $S['seg'] && cla_bate($id, $S['seg'], (int)$K['meta'], $dias, $t)) {
            $bateu = true;
            $quantas++;
        }
        $L[] = ['id' => $id, 'lid' => (int)$K['lider'], 'nome' => cla_nome($K), 'ins' => (int)$K['ins'], 'cor' => (int)$K['cor'], 'n' => $gente,
            'vagas' => max(0, cla_cabe($K) - $gente), 'pts' => (int)($soma[$id]['pts'] ?? 0), 'dias' => $dias, 'meta' => (int)$K['meta'], 'batida' => $bateu,
            'metas' => $quantas, 'lider' => (string)($nomes[(int)$K['lider']] ?? '')];
    }
    usort($L, 'cla_antes');
    return $L;
}
// a lista do estado, feita no máximo uma vez por minuto (guardada em meta). $guarda: usa e grava a guardada; $refaz: não lê
function cla_lista(string $uf, array $S, int $t, bool $guarda, bool $refaz = false): array
{
    $k = 'cla:C:' . $uf;
    if ($guarda && !$refaz) {
        $d = json_decode(meta($k), true);
        $q = is_array($d) && ($d['v'] ?? 0) === 1 ? (int)($d['t'] ?? 0) : 0;
        if ($q > time() - 60 && $q <= time() + 5 && ($d['seg'] ?? '') === $S['seg'] && (int)($d['ate'] ?? 0) === $S['ate'] && is_array($d['l'] ?? null)) {
            return $d['l'];
        }
    }
    $l = cla_calcula($uf, $S, $t);
    if ($guarda) {
        $j = json_encode(['v' => 1, 't' => time(), 'seg' => $S['seg'], 'ate' => $S['ate'], 'l' => $l], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($j !== false) {
            meta($k, $j);
        }
    }
    return $l;
}
// o clã de quem pede: lugar no placar do estado, a meta e os militares
function cla_eu(array $c, array $K, array $L, array $S, int $t): array
{
    $id = (int)$c['id'];
    $kid = (int)$K['id'];
    $lider = (int)$K['lider'];
    $soma = cla_soma($S['seg'], $S['ate'], (string)$K['uf'], $kid)[$kid] ?? ['pts' => 0, 'dias' => 0, 'c' => []];
    $g = [];
    foreach (cla_gente($kid) as $m) {
        $m['pts'] = (int)($soma['c'][$m['id']][0] ?? 0);
        $m['dias'] = (int)($soma['c'][$m['id']][1] ?? 0);
        $g[] = $m;
    }
    usort($g, function ($a, $b) {
        return $b['pts'] <=> $a['pts'] ?: cla_ordem($a) <=> cla_ordem($b) ?: $a['entrou'] <=> $b['entrou'] ?: $a['id'] <=> $b['id'];
    });
    $membros = [];
    $meus = ['pts' => 0, 'dias' => 0, 'pos' => 0];
    $eu = ['id' => $id, 'ordem' => 0];
    $nomeLider = '';
    foreach ($g as $i => $m) {
        $sou = $m['id'] === $id;
        if ($sou) {
            $meus = ['pts' => $m['pts'], 'dias' => $m['dias'], 'pos' => $i + 1];
            $eu = $m;
        }
        if ($m['id'] === $lider) {
            $nomeLider = $m['nome'];
        }
        $membros[] = ['id' => $m['id'], 'nome' => $m['nome'], 'patente' => $m['patente'], 'pts' => $m['pts'], 'dias' => $m['dias'],
            'papel' => cla_papel($m, $lider), 'eu' => $sou, 'entrou' => $m['entrou'] * 1000];
    }
    $pos = 0;
    $P = null;
    foreach ($L as $i => $x) {
        if ($x['id'] === $kid) {
            $pos = $i + 1;
            $P = $x;
            break;
        }
    }
    $x = um('SELECT COUNT(*) n, SUM(seg=?) u FROM cla_metas WHERE cla_id=?', [$S['seg'], $kid]);
    $quantas = (int)($x['n'] ?? 0);
    $bateu = (int)($x['u'] ?? 0) > 0;
    if (!$bateu && (string)$K['meta_seg'] === $S['seg'] && cla_bate($kid, $S['seg'], (int)$K['meta'], (int)$soma['dias'], $t)) {
        $bateu = true;
        $quantas++;
    }
    $n = count($g);
    $convida = cla_convida($eu, $lider);
    // "velha": a lista guardada do estado ainda não tem os números de agora (alguém do clã acabou de jogar, por exemplo)
    return ['nome' => cla_nome($K), 'a' => (int)$K['a'], 'b' => (int)$K['b'], 'ins' => (int)$K['ins'], 'cor' => (int)$K['cor'], 'pos' => $pos, 'total' => count($L),
        'n' => $n, 'vagas' => max(0, cla_cabe($K) - $n), 'pts' => (int)$soma['pts'], 'dias' => (int)$soma['dias'], 'meta' => (int)$K['meta'],
        'meta_prox' => (int)$K['meta_prox'], 'batida' => $bateu, 'metas' => $quantas, 'criado' => (int)$K['criado'] * 1000, 'lider' => $nomeLider,
        'papel' => cla_papel($eu, $lider), 'convida' => $convida, 'convite' => $convida ? (string)$K['convite'] : '', 'meus' => $meus, 'membros' => $membros,
        'velha' => !$P || (int)$P['pts'] !== (int)$soma['pts'] || (int)$P['dias'] !== (int)$soma['dias'] || (int)$P['n'] !== $n || (bool)$P['batida'] !== $bateu
            || (int)$P['lid'] !== $lider]
        // a cidade do quartel onde o clã tem sede; sem sede, o campo não vem
        + ((int)($K['sede'] ?? 0) > 0 ? ['sede' => (string)(um('SELECT cidade FROM quarteis WHERE id=?', [$K['sede']])['cidade'] ?? '')] : []);
}
// a resposta de toda leitura e de toda ação que deu certo. $c: a conta de quem pede (null: visitante)
function cla_resposta(array $B, ?array $c): void
{
    global $TESTE;
    $t = agora();
    $S = pelotao_semana($t);
    $meuUf = $c ? lugarDe($c)[1] : '';
    if (!in_array($meuUf, GUERRA_UFS, true)) {
        $meuUf = '';
    }
    $K = $c ? cla_certo($c) : null;
    // o convite que veio no link
    $KC = null;
    $conv = null;
    if (isset($B['convite'])) {
        $KC = is_string($B['convite']) && preg_match('/^[a-f0-9]{12}$/', $B['convite']) ? um('SELECT * FROM clas WHERE convite=?', [$B['convite']]) : null;
        if (!$KC) {
            $conv = ['erro' => 'cla_convite'];
        }
    }
    $uf = is_string($B['uf'] ?? null) && in_array($B['uf'], GUERRA_UFS, true) ? $B['uf']
        : ($KC ? (string)$KC['uf'] : ($meuUf !== '' ? $meuUf : pelotao_movimentado($S)));
    // no modo de teste a lista é refeita a cada pedido, a não ser que o pedido traga _cache:1
    $guarda = !$TESTE || !empty($B['_cache']);
    cla_vira($uf, $S, $t);
    if ($meuUf !== '' && $meuUf !== $uf) {
        cla_vira($meuUf, $S, $t);
    }
    $L = cla_lista($uf, $S, $t, $guarda);
    $eu = null;
    if ($c) {
        $eu = ['uf' => $meuUf, 'cla' => null];
        // lê de novo: a virada da semana pode ter trocado a meta, e a lista refeita pode ter passado a liderança
        $K = $K ? cla_meu((int)$c['id']) : null;
        if ($K) {
            $M = $meuUf === $uf ? $L : cla_lista($meuUf, $S, $t, $guarda);
            $e = cla_eu($c, $K, $M, $S, $t);
            if ($e['velha'] && $guarda) {
                // clã novo, gente nova ou partida nova depois da última lista guardada: refaz agora, para a pessoa já ver
                // o clã com os mesmos números no cartão e na lista do estado
                $M = cla_lista($meuUf, $S, $t, true, true);
                if ($meuUf === $uf) {
                    $L = $M;
                }
                $K = cla_meu((int)$c['id']) ?? $K;
                $e = cla_eu($c, $K, $M, $S, $t);
            }
            unset($e['velha']);
            $eu['cla'] = $e;
        } else {
            $eu['funda'] = cla_funda($c, $meuUf, $t, $guarda);
        }
    }
    if ($KC) {
        $kid = (int)$KC['id'];
        $g = cla_gente($kid);
        $nomeLider = '';
        foreach ($g as $m) {
            if ($m['id'] === (int)$KC['lider']) {
                $nomeLider = $m['nome'];
            }
        }
        $motivo = !$c ? 'sessao' : ($K && (int)$K['id'] === $kid ? 'meu' : ($K ? 'ja' : ($meuUf !== (string)$KC['uf'] ? 'estado' : (count($g) >= cla_cabe($KC) ? 'cheio' : ''))));
        $conv = ['nome' => cla_nome($KC), 'uf' => (string)$KC['uf'], 'ins' => (int)$KC['ins'], 'cor' => (int)$KC['cor'], 'n' => count($g),
            'vagas' => max(0, cla_cabe($KC) - count($g)), 'lider' => $nomeLider, 'pode' => $motivo === '', 'motivo' => $motivo];
    }
    $meuId = $K ? (int)$K['id'] : 0;
    $lista = [];
    foreach ($L as $i => $x) {
        if ($i >= CLA_LISTA) {
            break;
        }
        $x['meu'] = $x['id'] === $meuId;
        unset($x['id'], $x['lid']);
        $lista[] = ['pos' => $i + 1] + $x;
    }
    sai(['ok' => true, 'agora' => $t * 1000,
        'semana' => ['id' => $S['seg'], 'n' => guerra_numero($S['seg']), 'fim' => $S['fim'] * 1000, 'anuncio' => $S['anuncio'] * 1000, 'proxima' => $S['proxima'] * 1000,
            'aberta' => $S['aberta'], 'parado' => $S['parado']],
        'uf' => $uf, 'total' => count($L), 'clas' => $lista,
        'opcoes' => ['a' => CLA_A, 'b' => CLA_B, 'insignias' => CLA_INSIGNIAS, 'cores' => CLA_CORES, 'metas' => CLA_METAS, 'max' => CLA_MAX],
        'convite' => $conv, 'eu' => $eu]);
}
function cla_pedido(string $a, array $B): void
{
    guerra_tabelas();
    cla_tabelas();
    if ($a === 'cla') {
        // a página aberta pede 1 vez por minuto; a folga é para muita gente atrás do mesmo endereço (rede de celular, quartel)
        limite('cla:' . ip(), 600, 600);
        cla_resposta($B, guerra_conta($B));
    }
    if (!in_array($a, CLA_ACOES, true)) {
        erro('pedido', 'Pedido desconhecido.');
    }
    $c = ativa();
    $id = (int)$c['id'];
    limite('cla:w' . $id, 30, 3600);
    $t = agora();
    // um número inteiro de 0 a $max-1 no pedido, ou null
    $num = function (string $k, int $max) use ($B): ?int {
        return is_int($B[$k] ?? null) && $B[$k] >= 0 && $B[$k] < $max ? $B[$k] : null;
    };
    // com a porta trancada: a conta lida de novo e o clã dela ($lider: a ação é só do líder)
    $meu = function (bool $lider = false) use ($id, &$c, $t): array {
        tranca();
        $c = um('SELECT * FROM contas WHERE id=?', [$id]);
        if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
            erro('sessao', 'Entre de novo na sua conta.');
        }
        $K = cla_certo($c);
        if (!$K) {
            erro('cla_nao', 'Você não está em um clã.');
        }
        $S = pelotao_semana($t);
        if ((string)$K['meta_seg'] !== $S['seg']) {
            // a semana ainda não virou para este clã: vira antes da ação (a meta nova só vale na semana seguinte, e a
            // liderança pode ter passado adiante)
            cla_vira((string)$K['uf'], $S, $t);
            $K = cla_meu($id) ?? $K;
        }
        if ($lider && (int)$K['lider'] !== $id) {
            erro('cla_lider', 'Só o líder do clã pode fazer isso.');
        }
        return $K;
    };
    // o militar do clã que a ação do líder aponta (nunca o próprio líder)
    $quem = function (array $K) use ($B, $id): int {
        $q = is_int($B['quem'] ?? null) ? $B['quem'] : 0;
        if ($q < 1 || $q === $id || !um('SELECT conta_id FROM cla_membros WHERE conta_id=? AND cla_id=?', [$q, $K['id']])) {
            erro('cla_quem', 'Esse militar não está no seu clã.');
        }
        return $q;
    };
    switch ($a) {
        case 'cla_fundar':
            $ai = $num('a', count(CLA_A));
            $bi = $num('b', count(CLA_B));
            if ($ai === null || $bi === null) {
                erro('cla_nome', 'Escolha as duas partes do nome do clã.');
            }
            $ins = $num('ins', CLA_INSIGNIAS);
            $cor = $num('cor', CLA_CORES);
            if ($ins === null || $cor === null) {
                erro('cla_insignia', 'Escolha a insígnia e a cor do clã.');
            }
            tranca();
            // lê de novo com a porta trancada: dois pedidos ao mesmo tempo não fundam dois clãs
            $c = um('SELECT * FROM contas WHERE id=?', [$id]);
            if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
                erro('sessao', 'Entre de novo na sua conta.');
            }
            if (cla_certo($c)) {
                erro('cla_ja', 'Você já está em um clã. Saia dele antes de fundar outro.');
            }
            $uf = lugarDe($c)[1];
            $F = cla_funda($c, $uf, $t);
            if (!$F['pode']) {
                erro('cla_funda', cla_porque($F), ['funda' => $F]);
            }
            if (um('SELECT id FROM clas WHERE uf=? AND a=? AND b=?', [$uf, $ai, $bi])) {
                erro('cla_nome_usado', 'Já existe um clã com esse nome no seu estado. Escolha outro.');
            }
            // até 6 clãs fundados por dia pela mesma conta (fundar, sair e fundar de novo)
            limite('cla:f' . $id, 6, 86400);
            faz('INSERT INTO clas(uf, a, b, ins, cor, lider, convite, meta, meta_prox, meta_seg, criado) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                [$uf, $ai, $bi, $ins, $cor, $id, cla_codigo(), CLA_METAS[0], CLA_METAS[0], pelotao_semana($t)['seg'], $t]);
            faz('INSERT INTO cla_membros(conta_id, cla_id, entrou) VALUES(?,?,?)', [$id, (int)db()->lastInsertId(), $t]);
            cla_esquece($uf);
            solta();
            break;

        case 'cla_entrar':
            $cod = is_string($B['convite'] ?? null) && preg_match('/^[a-f0-9]{12}$/', $B['convite']) ? $B['convite'] : '';
            tranca();
            $c = um('SELECT * FROM contas WHERE id=?', [$id]);
            if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
                erro('sessao', 'Entre de novo na sua conta.');
            }
            $K = $cod !== '' ? um('SELECT * FROM clas WHERE convite=?', [$cod]) : null;
            if (!$K) {
                erro('cla_convite', 'Convite inválido ou trocado. Peça um novo a quem convidou.');
            }
            $ja = cla_certo($c);
            if ($ja && (int)$ja['id'] === (int)$K['id']) {
                // já é do clã (2 toques, 2 abas): nada muda
                solta();
                break;
            }
            if ($ja) {
                erro('cla_ja', 'Você já está em um clã. Saia dele antes de entrar em outro.');
            }
            if (lugarDe($c)[1] !== (string)$K['uf']) {
                erro('cla_estado', 'Este clã é de outro estado (' . $K['uf'] . '). Só entra quem serve no mesmo estado.');
            }
            if ((int)um('SELECT COUNT(*) n FROM cla_membros WHERE cla_id=?', [$K['id']])['n'] >= cla_cabe($K)) {
                erro('cla_cheio', 'Este clã está completo.');
            }
            faz('INSERT INTO cla_membros(conta_id, cla_id, entrou) VALUES(?,?,?)', [$id, $K['id'], $t]);
            cla_esquece((string)$K['uf']);
            solta();
            break;

        case 'cla_sair':
            $meu();
            cla_tira($id);
            solta();
            break;

        case 'cla_tirar':
            $K = $meu(true);
            cla_tira($quem($K));
            // quem foi tirado não volta pelo mesmo link: o convite troca
            faz('UPDATE clas SET convite=? WHERE id=?', [cla_codigo(), $K['id']]);
            solta();
            break;

        case 'cla_passar':
            $K = $meu(true);
            faz('UPDATE clas SET lider=? WHERE id=?', [$quem($K), $K['id']]);
            cla_esquece((string)$K['uf']);
            solta();
            break;

        case 'cla_meta':
            $K = $meu();
            $o = ordemDe($c['militar_id'] ? (int)$c['militar_id'] : null);
            if ((int)$K['lider'] !== $id && !($o > 0 && $o <= CLA_VICE)) {
                erro('cla_lider', 'Só o líder e os vice-líderes escolhem a meta.');
            }
            if (!is_int($B['meta'] ?? null) || !in_array($B['meta'], CLA_METAS, true)) {
                erro('cla_meta', 'Escolha uma das metas da lista.');
            }
            faz('UPDATE clas SET meta_prox=? WHERE id=?', [$B['meta'], $K['id']]);
            solta();
            break;

        case 'cla_insignia':
            $ins = $num('ins', CLA_INSIGNIAS);
            $cor = $num('cor', CLA_CORES);
            if ($ins === null || $cor === null) {
                erro('cla_insignia', 'Escolha a insígnia e a cor do clã.');
            }
            $K = $meu(true);
            faz('UPDATE clas SET ins=?, cor=? WHERE id=?', [$ins, $cor, $K['id']]);
            cla_esquece((string)$K['uf']);
            solta();
            break;

        case 'cla_convite_novo':
            $K = $meu(true);
            faz('UPDATE clas SET convite=? WHERE id=?', [cla_codigo(), $K['id']]);
            solta();
            break;
    }
    // toda ação que deu certo responde a mesma leitura, já com o que mudou, no estado da conta
    unset($B['convite'], $B['uf']);
    cla_resposta($B, um('SELECT * FROM contas WHERE id=?', [$id]));
}
