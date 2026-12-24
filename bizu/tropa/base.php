<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Modo base do jogo "Avante, Tropa!" (24/12/2026): cada militar monta o seu quartel, treina a tropa e ataca.
   Este arquivo só funciona chamado pelo api.php (api.php?a=base_...); aberto direto, responde 404. Contrato: CONTRATO.md.
   Números: base_regras.json (cópia de regras/regras.json). A luta é refeita aqui por base_sim.php; do aparelho só vêm as ordens.

   - Nada roda sozinho: produção, obras, treino e evolução são calculados pela hora a cada leitura (base_aplica).
   - Um quartel é uma linha de base_quarteis (as obras e a tropa em JSON), então toda mudança é uma gravação só.
   - Cada pessoa tem no máximo um bilhete de ataque. Bilhete aberto contra um jogador reserva esse jogador: ninguém mais o
     recebe como alvo até o bilhete ser usado, trocado por outro ou vencer.
   - A luta é simulada fora da tranca (pode levar perto de 1 s) e só depois, trancado, o bilhete é gasto e o saque muda de mão.
   - Comandantes: abrem e sobem com a Casa do Comandante. O escalado vai na foto do bilhete; se cair na luta, descansa.
   - Alianças: são os clãs do cla.php (mesmo estado, convite, liderança). Aqui só entram a ajuda nas obras e a influência no mapa.
   - Quem está na lista com "não mostrar" não vira alvo nem entra no ranking; no diário aparece com o apelido, como no jogo. */

const BASE_BILHETE = 600;     // segundos que o bilhete vale
const BASE_GUARDA = 14;       // dias que uma luta fica guardada
const BASE_DIARIO = 20;
const BASE_FILA = 12;         // grupos na fila de treino
const BASE_SEMANAS = 5;       // semanas de influência guardadas
const BASE_REC = ['racao', 'aco'];
// % de dano a mais das defesas no último acampamento (sobe de 0 em linha reta): sem isto, tropa do mesmo nível passa por todos
const BASE_ZUMBI_DEF = 200;
// os 40 acampamentos dos zumbis, do mais fácil ao mais difícil
// as cidades do jogo, escolhidas pela Tropa
const BASE_CIDADES = ['inferno-verde' => 'Inferno Verde', 'alexandria' => 'Alexandria'];
const BASE_ZUMBIS = ['Acampamento Soneca', 'Barraca Furada', 'Toca do Bocejo', 'Rancho do Miolo Mole', 'Posto Pé Trocado', 'Vila Meia Sem Par', 'Clareira do Cochilo', 'Forte Papelão',
    'Quintal dos Lerdos', 'Morro do Arrasta-Pé', 'Trincheira da Gelatina', 'Recanto do Gemido', 'Curva do Chulé', 'Lagoa da Meleca', 'Estação Bafo de Onça', 'Pântano do Coturno Perdido',
    'Fazenda Cabeça de Vento', 'Ponte do Tropeço', 'Vale dos Desengonçados', 'Bosque do Uuurgh', 'Ferro-Velho do Zé Mumunha', 'Colina do Joelho Ralado', 'Porto Maré de Lodo', 'Gruta do Eco Atrasado',
    'Vila Resmungo', 'Serra do Dente Mole', 'Mirante Olho Torto', 'Usina do Pum Verde', 'Labirinto da Tia Zumbilda', 'Castelo de Marmita', 'Ilha dos Esfomeados', 'Baixada do Braço Solto',
    'Quartel do Sargento Mofo', 'Fortaleza do Ronco', 'Paredão da Preguiça', 'Cânion do Grande Bocejo', 'Bastião da Gosma', 'Cidadela Carcomida', 'Muralha do Capitão Bolor', 'Trono do Rei Molenga'];

function base_regras(): array
{
    static $R = null;
    if ($R === null) {
        $R = json_decode((string)@file_get_contents(__DIR__ . '/base_regras.json'), true);
        if (!is_array($R) || !isset($R['obras'], $R['tropas'])) {
            throw new RuntimeException('base_regras.json não serve');
        }
    }
    return $R;
}
function base_tabelas(): void
{
    static $ok = false;
    if ($ok || ($ok = meta('base_tabelas') === '4')) {
        return;
    }
    $minha = empty($GLOBALS['TRANCADO']);
    if ($minha) {
        tranca();
    }
    // obras: [{id,t,n,x,y,fim,g,p}]: g = produzido e não recolhido, em 1/3600 de unidade; p = até que hora a produção já foi contada
    // prox: o id da próxima obra. zumbi: o acampamento a enfrentar (41 = venceu todos). lido: último ataque que a pessoa já viu no diário
    db()->exec('CREATE TABLE IF NOT EXISTS base_quarteis(conta_id INTEGER PRIMARY KEY, criada INTEGER NOT NULL, honra INTEGER NOT NULL, escudo INTEGER NOT NULL,
        racao INTEGER NOT NULL, aco INTEGER NOT NULL, zumbi INTEGER NOT NULL DEFAULT 1, prox INTEGER NOT NULL, lido INTEGER NOT NULL DEFAULT 0,
        obras TEXT NOT NULL, tropas TEXT NOT NULL, niveis TEXT NOT NULL, evolui TEXT NOT NULL, treino TEXT NOT NULL)');
    db()->exec('CREATE INDEX IF NOT EXISTS base_quarteis_honra ON base_quarteis(honra)');
    // um por pessoa. alvo_id: a conta atacada (0 = zumbis). foto: o quartel alvo e a tropa de quem ataca na hora em que o bilhete abriu
    db()->exec('CREATE TABLE IF NOT EXISTS base_bilhetes(conta_id INTEGER PRIMARY KEY, bilhete TEXT NOT NULL UNIQUE, alvo_id INTEGER NOT NULL, zumbi INTEGER NOT NULL,
        vence INTEGER NOT NULL, usado INTEGER NOT NULL DEFAULT 0, foto TEXT NOT NULL)');
    db()->exec('CREATE INDEX IF NOT EXISTS base_bilhetes_alvo ON base_bilhetes(alvo_id, usado, vence)');
    db()->exec('CREATE TABLE IF NOT EXISTS base_ataques(id INTEGER PRIMARY KEY AUTOINCREMENT, quando INTEGER NOT NULL, atacante INTEGER NOT NULL, defensor INTEGER NOT NULL, zumbi INTEGER NOT NULL,
        pct INTEGER NOT NULL, bandeiras INTEGER NOT NULL, racao INTEGER NOT NULL, aco INTEGER NOT NULL, honra_a INTEGER NOT NULL, honra_d INTEGER NOT NULL, usadas TEXT NOT NULL, luta TEXT NOT NULL)');
    db()->exec('CREATE INDEX IF NOT EXISTS base_ataques_a ON base_ataques(atacante, id)');
    db()->exec('CREATE INDEX IF NOT EXISTS base_ataques_d ON base_ataques(defensor, id)');
    db()->exec('CREATE INDEX IF NOT EXISTS base_ataques_q ON base_ataques(quando)');
    // versão 2. comandantes: {tipo:{n: nível, livre: até quando descansa, ate: fim da promoção}}; chefe: o escalado
    if (!in_array('chefe', array_column(todos('PRAGMA table_info(base_quarteis)'), 'name'), true)) {
        db()->exec("ALTER TABLE base_quarteis ADD COLUMN comandantes TEXT NOT NULL DEFAULT '{}'");
        db()->exec("ALTER TABLE base_quarteis ADD COLUMN chefe TEXT NOT NULL DEFAULT ''");
    }
    // pedidos de ajuda (um por obra; nivel: o nível que a obra vai ter) e quem já ajudou em cada um
    db()->exec('CREATE TABLE IF NOT EXISTS base_ajudas(id INTEGER PRIMARY KEY AUTOINCREMENT, conta_id INTEGER NOT NULL, obra INTEGER NOT NULL, nivel INTEGER NOT NULL, quando INTEGER NOT NULL,
        feitas INTEGER NOT NULL DEFAULT 0, max INTEGER NOT NULL, UNIQUE(conta_id, obra))');
    db()->exec('CREATE TABLE IF NOT EXISTS base_ajudou(ajuda_id INTEGER NOT NULL, conta_id INTEGER NOT NULL, PRIMARY KEY(ajuda_id, conta_id))');
    // a honra que cada aliança ganhou em cada estado, por semana (seg: a segunda-feira)
    db()->exec('CREATE TABLE IF NOT EXISTS base_influencia(seg TEXT NOT NULL, uf TEXT NOT NULL, cla_id INTEGER NOT NULL, pts INTEGER NOT NULL, PRIMARY KEY(seg, uf, cla_id))');
    // versão 3. morada: onde o quartel fica ('' = ainda não escolheu, 'casa' = a cidade da conta, 'br' = a cidade de morada_cidade/morada_uf, ou uma de BASE_CIDADES)
    if (!in_array('morada_uf', array_column(todos('PRAGMA table_info(base_quarteis)'), 'name'), true)) {
        db()->exec("ALTER TABLE base_quarteis ADD COLUMN morada TEXT NOT NULL DEFAULT ''");
        db()->exec("ALTER TABLE base_quarteis ADD COLUMN morada_cidade TEXT NOT NULL DEFAULT ''");
        db()->exec("ALTER TABLE base_quarteis ADD COLUMN morada_uf TEXT NOT NULL DEFAULT ''");
    }
    // versão 4. a cidade Esparta virou Alexandria: quem morava lá mora em Alexandria
    db()->exec("UPDATE base_quarteis SET morada='alexandria' WHERE morada='esparta'");
    meta('base_tabelas', '4');
    if ($minha) {
        solta();
    }
    $ok = true;
}
// a conta foi apagada: some o quartel, o bilhete dela, os bilhetes abertos contra ela e as lutas em que ela esteve
function base_apaga(int $conta): void
{
    base_tabelas();
    faz('DELETE FROM base_quarteis WHERE conta_id=?', [$conta]);
    faz('DELETE FROM base_bilhetes WHERE conta_id=? OR alvo_id=?', [$conta, $conta]);
    faz('DELETE FROM base_ataques WHERE atacante=? OR defensor=?', [$conta, $conta]);
    faz('DELETE FROM base_ajudou WHERE conta_id=? OR ajuda_id IN (SELECT id FROM base_ajudas WHERE conta_id=?)', [$conta, $conta]);
    faz('DELETE FROM base_ajudas WHERE conta_id=?', [$conta]);
}

/* ---------- o quartel ---------- */
function base_json($x): string
{
    return json_encode($x, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR);
}
// lê o quartel com o tempo já aplicado; null se a pessoa ainda não tem
function base_le(int $conta, int $t): ?array
{
    $q = um('SELECT * FROM base_quarteis WHERE conta_id=?', [$conta]);
    return $q ? base_abre($q, $t) : null;
}
function base_abre(array $q, int $t): array
{
    foreach (['obras', 'tropas', 'niveis', 'evolui', 'treino', 'comandantes'] as $k) {
        $q[$k] = json_decode((string)$q[$k], true, 16, JSON_THROW_ON_ERROR);
    }
    foreach (['conta_id', 'criada', 'honra', 'escudo', 'racao', 'aco', 'zumbi', 'prox', 'lido'] as $k) {
        $q[$k] = (int)$q[$k];
    }
    base_aplica($q, $t);
    return $q;
}
function base_grava(array $q): void
{
    faz('UPDATE base_quarteis SET honra=?, escudo=?, racao=?, aco=?, zumbi=?, prox=?, lido=?, obras=?, tropas=?, niveis=?, evolui=?, treino=?, comandantes=?, chefe=? WHERE conta_id=?',
        [$q['honra'], $q['escudo'], $q['racao'], $q['aco'], $q['zumbi'], $q['prox'], $q['lido'], base_json($q['obras']), base_json($q['tropas']), base_json($q['niveis']),
            base_json($q['evolui']), base_json($q['treino']), base_json((object)$q['comandantes']), $q['chefe'], $q['conta_id']]);
}
// o quartel de quem pede; nasce aqui na primeira vez. Chamar com o banco trancado
function base_meu(int $conta, int $t): array
{
    $q = base_le($conta, $t);
    if ($q) {
        return $q;
    }
    $R = base_regras();
    $obras = [];
    foreach ($R['inicio']['obras'] as $i => $o) {
        $obras[] = ['id' => $i + 1, 't' => $o[0], 'n' => $o[1], 'x' => $o[2], 'y' => $o[3], 'fim' => 0, 'g' => 0, 'p' => $t];
    }
    $tropas = [];
    $niveis = [];
    foreach ($R['tropas'] as $k => $_) {
        $tropas[$k] = (int)($R['inicio']['tropas'][$k] ?? 0);
        $niveis[$k] = 1;
    }
    faz('INSERT INTO base_quarteis(conta_id,criada,honra,escudo,racao,aco,prox,obras,tropas,niveis,evolui,treino) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
        [$conta, $t, $R['honra']['inicio'], $t + $R['inicio']['escudo'], $R['inicio']['recursos']['racao'], $R['inicio']['recursos']['aco'], count($obras) + 1,
            base_json($obras), base_json($tropas), base_json($niveis), 'null', '[]']);
    return base_le($conta, $t);
}
// aplica o tempo até $t: obras prontas, produção, tropa treinada (uma a uma) e evolução
function base_aplica(array &$q, int $t): void
{
    $R = base_regras();
    foreach ($q['obras'] as &$o) {
        $D = $R['obras'][$o['t']];
        if ($o['fim'] > 0 && $o['fim'] <= $t) {
            $o['n']++;
            $o['p'] = $o['fim'];
            $o['fim'] = 0;
        }
        if (isset($D['produz']) && $o['n'] > 0 && $o['fim'] === 0 && $t > $o['p']) {
            $o['g'] = min($D['guarda'][$o['n'] - 1] * 3600, $o['g'] + $D['hora'][$o['n'] - 1] * ($t - $o['p']));
            $o['p'] = $t;
        }
    }
    unset($o);
    $fila = [];
    foreach ($q['treino'] as $f) {
        $seg = $R['tropas'][$f['t']]['seg'];
        $faltam = $f['fim'] > $t ? min($f['q'], intdiv($f['fim'] - $t + $seg - 1, $seg)) : 0;
        $q['tropas'][$f['t']] += $f['q'] - $faltam;
        if ($faltam > 0) {
            $fila[] = ['t' => $f['t'], 'q' => $faltam, 'fim' => $f['fim']];
        }
    }
    $q['treino'] = $fila;
    if ($q['evolui'] && $q['evolui']['fim'] <= $t) {
        $q['niveis'][$q['evolui']['t']]++;
        $q['evolui'] = null;
    }
    foreach ($q['comandantes'] as &$k) {
        if ($k['ate'] > 0 && $k['ate'] <= $t) {
            $k['n']++;
            $k['ate'] = 0;
        }
    }
    unset($k);
}
// soma de um número por nível ('cabe', 'protege', 'vagas') nas obras prontas de um tipo
function base_soma(array $q, string $tipo, string $campo): int
{
    $L = base_regras()['obras'][$tipo][$campo];
    $s = 0;
    foreach ($q['obras'] as $o) {
        if ($o['t'] === $tipo && $o['n'] > 0) {
            $s += $L[$o['n'] - 1];
        }
    }
    return $s;
}
function base_cabe(array $q): int
{
    return base_regras()['cabeBase'] + base_soma($q, 'deposito', 'cabe');
}
// o maior nível pronto de um tipo de obra (0 = não tem)
function base_nivel(array $q, string $tipo): int
{
    $n = 0;
    foreach ($q['obras'] as $o) {
        if ($o['t'] === $tipo) {
            $n = max($n, $o['n']);
        }
    }
    return $n;
}
function base_livres(array $q): int
{
    $n = base_regras()['engenheiros'];
    foreach ($q['obras'] as $o) {
        $n -= $o['fim'] > 0 ? 1 : 0;
    }
    return max(0, $n);
}
// a patente dá % de dano (tropa e defesa) e vagas a mais
function base_patente(array $c): array
{
    $P = base_regras()['patente'];
    $n = ordemDe($c['militar_id'] ? (int)$c['militar_id'] : null);
    $v = vantagem($n);
    return ['patente' => patente($n) ?: 'Soldado', 'pct' => intdiv($v[3], $P['ataque']), 'vagas' => intdiv($v[1], $P['vagas'])];
}
function base_vagas(array $c, array $q): array
{
    $R = base_regras();
    $n = 0;
    foreach ($q['tropas'] as $k => $x) {
        $n += $x * $R['tropas'][$k]['vagas'];
    }
    foreach ($q['treino'] as $f) {
        $n += $f['q'] * $R['tropas'][$f['t']]['vagas'];
    }
    return ['total' => base_soma($q, 'alojamento', 'vagas') + base_patente($c)['vagas'], 'usadas' => $n];
}
// como os outros veem a pessoa: a mesma regra do ranking (quem escolheu não mostrar aparece com o apelido)
// onde o quartel fica: [cidade, uf, cenário]. Nas cidades do jogo a pessoa continua lutando pelo estado dela
function base_onde(array $c): array
{
    [$cidade, $uf] = lugarDe($c);
    $q = um('SELECT morada, morada_cidade, morada_uf FROM base_quarteis WHERE conta_id=?', [$c['id']]);
    $m = $q ? $q['morada'] : '';
    if ($m === 'br' && $q['morada_uf'] !== '') {
        return [$q['morada_cidade'], $q['morada_uf'], ''];
    }
    return isset(BASE_CIDADES[$m]) ? [BASE_CIDADES[$m], $uf, $m] : [$cidade, $uf, ''];
}
// muda só o lugar: obras, tropa, honra, patente e aliança ficam como estão
function base_morar(array $c, array &$q, array $B): void
{
    $m = $B['morada'] ?? null;
    if ($m === 'esparta') {
        $m = 'alexandria'; // app antigo, que ainda mostra o nome de antes
    }
    if (!is_string($m) || ($m !== 'casa' && $m !== 'br' && !isset(BASE_CIDADES[$m]))) {
        erro('pedido', 'Pedido inválido.');
    }
    $n = $m === 'br' ? cidadeDe($B['cidade'] ?? '', $B['uf'] ?? '') : ['', ''];
    faz('UPDATE base_quarteis SET morada=?, morada_cidade=?, morada_uf=? WHERE conta_id=?', [$m, $n[0], $n[1], $c['id']]);
    [$q['morada'], $q['morada_cidade'], $q['morada_uf']] = [$m, $n[0], $n[1]];
}
// o estado em que o quartel fica, para as consultas (q, m e c)
const BASE_UF = "CASE WHEN q.morada_uf<>'' THEN q.morada_uf WHEN COALESCE(m.cidade,'')<>'' THEN m.uf ELSE c.uf END";
function base_quem(array $c): array
{
    $m = $c['militar_id'] ? um('SELECT mostrar FROM militares WHERE id=?', [$c['militar_id']]) : null;
    [$cidade, $uf, $cena] = base_onde($c);
    return ['nome' => $m && !(int)$m['mostrar'] ? apelidoDaConta($c) : nomeDe($c), 'uf' => $uf, 'cidade' => $cidade, 'cenario' => $cena, 'patente' => base_patente($c)['patente']];
}
// os comandantes que a Casa do Comandante já abriu: {tipo:{n,livre,ate}}
function base_comandantes(array $q): array
{
    $casa = base_nivel($q, 'casa');
    $r = [];
    foreach (base_regras()['comandantes'] as $k => $K) {
        if ($casa >= $K['abre']) {
            $r[$k] = $q['comandantes'][$k] ?? ['n' => 1, 'livre' => 0, 'ate' => 0];
        }
    }
    return $r;
}
// o escalado; quem nunca escolheu leva o primeiro que abriu ('' = nenhum)
function base_chefe(array $q): string
{
    $C = base_comandantes($q);
    return isset($C[$q['chefe']]) ? $q['chefe'] : (string)(array_key_first($C) ?? '');
}
// o comandante pronto para a luta: {tipo,nivel}, ou null se não há ou está descansando
function base_escalado(array $q, int $t): ?array
{
    $k = base_chefe($q);
    $K = $k !== '' ? base_comandantes($q)[$k] : null;
    return $K && $K['livre'] <= $t ? ['tipo' => $k, 'nivel' => $K['n']] : null;
}
// os pedidos de ajuda da própria pessoa que ainda valem: a obra em andamento é a mesma do pedido
function base_ajudas(array $q, int $t): array
{
    $r = [];
    foreach (todos('SELECT obra, nivel, feitas, max FROM base_ajudas WHERE conta_id=?', [$q['conta_id']]) as $a) {
        foreach ($q['obras'] as $o) {
            if ($o['id'] === (int)$a['obra'] && $o['fim'] > $t && $o['n'] + 1 === (int)$a['nivel']) {
                $r[] = ['obra' => $o['id'], 'feitas' => (int)$a['feitas'], 'max' => (int)$a['max']];
            }
        }
    }
    return $r;
}
function base_estado(array $c, array $q, int $t): array
{
    $R = base_regras();
    $b = base_patente($c);
    $cabe = base_cabe($q);
    $obras = [];
    foreach ($q['obras'] as $o) {
        $obras[] = ['id' => $o['id'], 't' => $o['t'], 'n' => $o['n'], 'x' => $o['x'], 'y' => $o['y'], 'fim' => $o['fim'], 'guardado' => intdiv($o['g'], 3600)];
    }
    return ['agora' => $t, 'criada' => $q['criada'], 'morada' => $q['morada'], 'origem' => array_slice(lugarDe($c), 0, 2)] + base_quem($c) + ['honra' => $q['honra'], 'escudo' => $q['escudo'] > $t ? $q['escudo'] : 0,
        'recursos' => ['racao' => $q['racao'], 'aco' => $q['aco']], 'cabe' => ['racao' => $cabe, 'aco' => $cabe], 'obras' => $obras,
        'engenheiros' => ['total' => $R['engenheiros'], 'livres' => base_livres($q)], 'tropas' => $q['tropas'], 'niveis' => $q['niveis'], 'evolui' => $q['evolui'], 'treino' => $q['treino'],
        'vagas' => base_vagas($c, $q), 'bonus' => ['atq' => $b['pct'], 'def' => $b['pct']], 'zumbi' => $q['zumbi'],
        'comandantes' => (object)base_comandantes($q), 'chefe' => base_chefe($q), 'ajudas' => base_ajudas($q, $t),
        'novidades' => (int)um('SELECT COUNT(*) n FROM base_ataques WHERE defensor=? AND id>?', [$q['conta_id'], $q['lido']])['n']];
}

/* ---------- conferências ---------- */
function base_int($v, int $min, int $max): int
{
    if (!is_int($v) || $v < $min || $v > $max) {
        erro('pedido', 'Pedido inválido.');
    }
    return $v;
}
// lista de verdade (0,1,2...), sem passar de $max itens
function base_lista($v, int $max, int $min = 1): array
{
    if (!is_array($v) || count($v) < $min || count($v) > $max || ($v && array_keys($v) !== range(0, count($v) - 1))) {
        erro('pedido', 'Pedido inválido.');
    }
    return $v;
}
function base_tipo($v, string $de): string
{
    if (!is_string($v) || !isset(base_regras()[$de][$v])) {
        erro('pedido', 'Pedido inválido.');
    }
    return $v;
}
function base_acha(array $q, $id): int
{
    foreach ($q['obras'] as $i => $o) {
        if ($o['id'] === $id) {
            return $i;
        }
    }
    erro('obra', 'Essa construção não existe mais.');
    return -1;
}
// todas as obras dentro do terreno e nenhuma em cima da outra
function base_terreno(array $obras): bool
{
    $R = base_regras();
    $max = $R['mapa'] - $R['borda'];
    $casa = [];
    foreach ($obras as $o) {
        $l = $R['obras'][$o['t']]['lado'];
        if ($o['x'] < $R['borda'] || $o['y'] < $R['borda'] || $o['x'] + $l > $max || $o['y'] + $l > $max) {
            return false;
        }
        for ($y = $o['y']; $y < $o['y'] + $l; $y++) {
            for ($x = $o['x']; $x < $o['x'] + $l; $x++) {
                if (isset($casa[$y * 100 + $x])) {
                    return false;
                }
                $casa[$y * 100 + $x] = 1;
            }
        }
    }
    return true;
}
function base_paga(array &$q, array $custo): void
{
    foreach (BASE_REC as $k) {
        if ($q[$k] < ($custo[$k] ?? 0)) {
            erro('recursos', $k === 'aco' ? 'Falta aço.' : 'Falta ração.', ['falta' => [$k => $custo[$k] - $q[$k]]]);
        }
    }
    foreach (BASE_REC as $k) {
        $q[$k] -= $custo[$k] ?? 0;
    }
}
function base_custo(string $t, int $n): array
{
    return array_map(function ($l) use ($n) {
        return $l[$n - 1];
    }, base_regras()['obras'][$t]['custo']);
}
// soma recursos sem passar do que cabe (nem tirar de quem já está acima). Devolve o que entrou
function base_soma_rec(array &$q, array $r): array
{
    $cabe = base_cabe($q);
    foreach (BASE_REC as $k) {
        $r[$k] = max(0, min($r[$k] ?? 0, $cabe - $q[$k]));
        $q[$k] += $r[$k];
    }
    return $r;
}

/* ---------- as ações do quartel. Recebem o quartel com o tempo aplicado e o banco trancado ---------- */
function base_constroi(array &$q, array $B, int $t): void
{
    $R = base_regras();
    $tipo = base_tipo($B['t'] ?? null, 'obras');
    $D = $R['obras'][$tipo];
    $onde = $tipo === 'muro' && isset($B['lista']) ? base_lista($B['lista'], max($D['qtd'])) : [[$B['x'] ?? null, $B['y'] ?? null]];
    $tem = count(array_filter($q['obras'], function ($o) use ($tipo) {
        return $o['t'] === $tipo;
    }));
    if ($tem + count($onde) > $D['qtd'][base_nivel($q, 'comando') - 1]) {
        erro('limite', 'Melhore o Posto de Comando para construir mais.');
    }
    $seg = $D['tempo'][0];
    if ($seg > 0 && base_livres($q) < 1) {
        erro('engenheiros', 'Todos os engenheiros estão ocupados.');
    }
    foreach ($onde as $p) {
        $p = base_lista($p, 2, 2);
        $q['obras'][] = ['id' => $q['prox']++, 't' => $tipo, 'n' => $seg > 0 ? 0 : 1, 'x' => base_int($p[0], 0, $R['mapa']), 'y' => base_int($p[1], 0, $R['mapa']),
            'fim' => $seg > 0 ? $t + $seg : 0, 'g' => 0, 'p' => $t];
    }
    if (!base_terreno($q['obras'])) {
        erro('lugar', 'Não cabe aí.');
    }
    base_paga($q, array_map(function ($v) use ($onde) {
        return $v * count($onde);
    }, base_custo($tipo, 1)));
}
function base_move(array &$q, array $B): void
{
    $M = base_regras()['mapa'];
    $ja = [];
    foreach (base_lista($B['itens'] ?? null, 400) as $m) {
        $m = base_lista($m, 3, 3);
        $i = base_acha($q, $m[0]);
        if (isset($ja[$i])) {
            erro('pedido', 'Pedido inválido.');
        }
        $ja[$i] = 1;
        $q['obras'][$i]['x'] = base_int($m[1], 0, $M);
        $q['obras'][$i]['y'] = base_int($m[2], 0, $M);
    }
    if (!base_terreno($q['obras'])) {
        erro('lugar', 'Não cabe aí.');
    }
}
function base_melhora(array &$q, array $B, int $t): void
{
    $R = base_regras();
    $ids = isset($B['ids']) ? base_lista($B['ids'], max($R['obras']['muro']['qtd'])) : [$B['id'] ?? null];
    $posto = base_nivel($q, 'comando');
    $custo = [];
    $ja = [];
    foreach ($ids as $id) {
        $i = base_acha($q, $id);
        $o = &$q['obras'][$i];
        if (isset($ja[$i]) || (isset($B['ids']) && $o['t'] !== 'muro')) {
            erro('pedido', 'Pedido inválido.');
        }
        $ja[$i] = 1;
        if ($o['fim'] > 0) {
            erro('ocupada', 'Essa construção já está em obra.');
        }
        $n = $o['n'] + 1;
        if ($n > $R['nivelMax']) {
            erro('nivel', 'Já está no nível máximo.');
        }
        if ($o['t'] !== 'comando' && $n > $posto) {
            erro('nivel', 'Melhore antes o Posto de Comando.');
        }
        $seg = $R['obras'][$o['t']]['tempo'][$n - 1];
        if ($seg > 0) {
            if (base_livres($q) < 1) {
                erro('engenheiros', 'Todos os engenheiros estão ocupados.');
            }
            $o['fim'] = $t + $seg;
        } else {
            $o['n'] = $n;
        }
        foreach (base_custo($o['t'], $n) as $k => $v) {
            $custo[$k] = ($custo[$k] ?? 0) + $v;
        }
        unset($o);
    }
    base_paga($q, $custo);
}
function base_cancela(array &$q, array $B, int $t): void
{
    $i = base_acha($q, $B['id'] ?? null);
    $o = $q['obras'][$i];
    if ($o['fim'] === 0) {
        erro('obra', 'Essa construção não está em obra.');
    }
    base_soma_rec($q, array_map(function ($v) {
        return intdiv($v, 2);
    }, base_custo($o['t'], $o['n'] + 1)));
    base_desajuda($q['conta_id'], $o['id']);
    if ($o['n'] === 0) {
        array_splice($q['obras'], $i, 1);
        return;
    }
    $q['obras'][$i]['fim'] = 0;
    $q['obras'][$i]['p'] = $t;
}
function base_recolhe(array &$q): array
{
    $R = base_regras();
    $foi = ['racao' => 0, 'aco' => 0];
    foreach ($q['obras'] as $i => $o) {
        $k = $R['obras'][$o['t']]['produz'] ?? '';
        if ($k !== '') {
            $e = base_soma_rec($q, [$k => intdiv($o['g'], 3600)])[$k];
            $q['obras'][$i]['g'] -= $e * 3600;
            $foi[$k] += $e;
        }
    }
    return $foi;
}
function base_treina(array $c, array &$q, array $B, int $t): void
{
    $tipo = base_tipo($B['t'] ?? null, 'tropas');
    $n = base_int($B['q'] ?? null, 1, 200);
    $T = base_regras()['tropas'][$tipo];
    if (base_nivel($q, 'comando') < $T['abre']) {
        erro('nivel', 'Essa tropa abre com o Posto de Comando no nível ' . $T['abre'] . '.');
    }
    $v = base_vagas($c, $q);
    if ($v['usadas'] + $n * $T['vagas'] > $v['total']) {
        erro('vagas', 'Não há vaga no alojamento.');
    }
    base_paga($q, ['racao' => $n * $T['custo'][$q['niveis'][$tipo] - 1]]);
    $u = count($q['treino']) - 1;
    $fim = ($u >= 0 ? $q['treino'][$u]['fim'] : $t) + $n * $T['seg'];
    if ($u >= 0 && $q['treino'][$u]['t'] === $tipo) {
        $q['treino'][$u] = ['t' => $tipo, 'q' => $q['treino'][$u]['q'] + $n, 'fim' => $fim];
    } elseif ($u + 1 >= BASE_FILA) {
        erro('fila', 'A fila de treino está cheia.');
    } else {
        $q['treino'][] = ['t' => $tipo, 'q' => $n, 'fim' => $fim];
    }
}
function base_evolui(array &$q, array $B, int $t): void
{
    $R = base_regras();
    $tipo = base_tipo($B['t'] ?? null, 'tropas');
    $T = $R['tropas'][$tipo];
    $n = $q['niveis'][$tipo] + 1;
    if ($q['evolui']) {
        erro('ocupada', 'O Campo de Instrução já está evoluindo uma tropa.');
    }
    if ($n > $R['nivelMax']) {
        erro('nivel', 'Já está no nível máximo.');
    }
    if (base_nivel($q, 'comando') < $T['abre']) {
        erro('nivel', 'Essa tropa abre com o Posto de Comando no nível ' . $T['abre'] . '.');
    }
    if (base_nivel($q, 'instrucao') < $n - 1) {
        erro('campo', 'Precisa do Campo de Instrução no nível ' . ($n - 1) . '.');
    }
    base_paga($q, ['aco' => $T['evolui']['aco'][$n - 1]]);
    $q['evolui'] = ['t' => $tipo, 'fim' => $t + $T['evolui']['tempo'][$n - 1]];
}

/* ---------- comandantes ---------- */
// o tipo pedido, se a Casa do Comandante já abriu
function base_qual(array $q, array $B): string
{
    $k = base_tipo($B['t'] ?? null, 'comandantes');
    if (!isset(base_comandantes($q)[$k])) {
        erro('nivel', 'Esse comandante chega com a Casa do Comandante no nível ' . base_regras()['comandantes'][$k]['abre'] . '.');
    }
    return $k;
}
function base_promove(array &$q, array $B, int $t): void
{
    $R = base_regras();
    $k = base_qual($q, $B);
    $C = base_comandantes($q);
    $n = $C[$k]['n'] + 1;
    foreach ($C as $x) {
        if ($x['ate'] > 0) {
            erro('ocupada', 'Um comandante já está em promoção.');
        }
    }
    if ($n > $R['nivelMax']) {
        erro('nivel', 'Já está no nível máximo.');
    }
    if ($n > base_nivel($q, 'casa')) {
        erro('casa', 'Precisa da Casa do Comandante no nível ' . $n . '.');
    }
    $E = $R['comandantes'][$k]['evolui'];
    base_paga($q, ['aco' => $E['aco'][$n - 1]]);
    $C[$k]['ate'] = $t + $E['tempo'][$n - 1];
    $q['comandantes'][$k] = $C[$k];
}

/* ---------- aliança (os clãs do cla.php) ---------- */
function base_cla(): bool
{
    if (!is_file(__DIR__ . '/cla.php')) {
        return false;
    }
    require_once __DIR__ . '/cla.php';
    cla_tabelas();
    return true;
}
function base_desajuda(int $conta, int $obra): void
{
    faz('DELETE FROM base_ajudou WHERE ajuda_id IN (SELECT id FROM base_ajudas WHERE conta_id=? AND obra=?)', [$conta, $obra]);
    faz('DELETE FROM base_ajudas WHERE conta_id=? AND obra=?', [$conta, $obra]);
}
// pede ajuda para uma obra em andamento: um pedido por obra
function base_pede(array $c, array $q, array $B, int $t): void
{
    $o = $q['obras'][base_acha($q, $B['id'] ?? null)];
    $radio = base_nivel($q, 'radio');
    if ($radio < 1) {
        erro('radio', 'Construa o Posto de Rádio para pedir ajuda.');
    }
    if (!base_cla() || !cla_certo($c)) {
        erro('alianca', 'Entre em uma aliança para pedir ajuda.');
    }
    if ($o['fim'] <= $t) {
        erro('obra', 'Essa construção não está em obra.');
    }
    foreach (base_ajudas($q, $t) as $a) {
        if ($a['obra'] === $o['id']) {
            erro('pedida', 'Você já pediu ajuda para essa obra.');
        }
    }
    base_desajuda($q['conta_id'], $o['id']);
    faz('INSERT INTO base_ajudas(conta_id,obra,nivel,quando,max) VALUES(?,?,?,?,?)', [$q['conta_id'], $o['id'], $o['n'] + 1, $t, base_regras()['ajuda']['vezes'][$radio - 1]]);
}
// os pedidos abertos da aliança, dos mais antigos aos mais novos: [pedido, quartel do dono, índice da obra]
function base_pedidos(int $cla, int $t): array
{
    $r = [];
    $Q = [];
    foreach (todos('SELECT a.* FROM base_ajudas a JOIN cla_membros g ON g.conta_id=a.conta_id WHERE g.cla_id=? ORDER BY a.id', [$cla]) as $a) {
        $de = (int)$a['conta_id'];
        $Q[$de] = $Q[$de] ?? base_le($de, $t);
        foreach ($Q[$de]['obras'] ?? [] as $i => $o) {
            if ($o['id'] === (int)$a['obra'] && $o['fim'] > $t && $o['n'] + 1 === (int)$a['nivel']) {
                $r[] = [$a, $Q[$de], $i];
            }
        }
    }
    return $r;
}
// ajuda em tudo o que está aberto e ainda não ajudou. Cada ajuda tira uma parte do tempo total da obra
function base_ajuda(array $c, int $t): int
{
    if (!base_cla() || !($K = cla_certo($c))) {
        erro('alianca', 'Entre em uma aliança para ajudar.');
    }
    $R = base_regras();
    $eu = (int)$c['id'];
    $n = 0;
    foreach (base_pedidos((int)$K['id'], $t) as [$a, $_, $i]) {
        $de = (int)$a['conta_id'];
        if ($de === $eu || (int)$a['feitas'] >= (int)$a['max'] || um('SELECT 1 x FROM base_ajudou WHERE ajuda_id=? AND conta_id=?', [$a['id'], $eu])) {
            continue;
        }
        $D = base_le($de, $t);      // de novo: a mesma pessoa pode ter dois pedidos
        $o = &$D['obras'][$i];
        $total = $R['obras'][$o['t']]['tempo'][$o['n']];
        $o['fim'] = max($t, $o['fim'] - max($R['ajuda']['min'], intdiv($total * $R['ajuda']['parte'], 100)));
        unset($o);
        base_grava($D);
        faz('INSERT INTO base_ajudou(ajuda_id,conta_id) VALUES(?,?)', [$a['id'], $eu]);
        faz('UPDATE base_ajudas SET feitas=feitas+1 WHERE id=?', [$a['id']]);
        $n++;
    }
    return $n;
}
function base_brasao(array $K): array
{
    return ['nome' => cla_nome($K), 'uf' => (string)$K['uf'], 'ins' => (int)$K['ins'], 'cor' => (int)$K['cor']];
}
// a aliança de quem pede: gente, honra de cada um e pedidos de ajuda. null = não está em nenhuma
function base_alianca(array $c, int $t): ?array
{
    if (!base_cla() || !($K = cla_certo($c))) {
        return null;
    }
    $eu = (int)$c['id'];
    $H = [];
    foreach (todos('SELECT q.conta_id, q.honra FROM base_quarteis q JOIN cla_membros g ON g.conta_id=q.conta_id WHERE g.cla_id=?', [$K['id']]) as $x) {
        $H[(int)$x['conta_id']] = (int)$x['honra'];
    }
    $nome = [];
    $gente = [];
    foreach (cla_gente((int)$K['id']) as $m) {
        $nome[$m['id']] = $m['nome'];
        $gente[] = ['nome' => $m['nome'], 'patente' => $m['patente'], 'honra' => $H[$m['id']] ?? null, 'lider' => $m['id'] === (int)$K['lider'], 'eu' => $m['id'] === $eu];
    }
    usort($gente, function ($a, $b) {
        return ($b['honra'] ?? -1) <=> ($a['honra'] ?? -1);
    });
    $ped = [];
    foreach (base_pedidos((int)$K['id'], $t) as [$a, $D, $i]) {
        $o = $D['obras'][$i];
        $ped[] = ['nome' => $nome[$D['conta_id']] ?? '', 't' => $o['t'], 'n' => $o['n'] + 1, 'fim' => $o['fim'], 'feitas' => (int)$a['feitas'], 'max' => (int)$a['max'], 'eu' => $D['conta_id'] === $eu,
            'ajudei' => (bool)um('SELECT 1 x FROM base_ajudou WHERE ajuda_id=? AND conta_id=?', [$a['id'], $eu])];
    }
    return base_brasao($K) + ['honra' => array_sum($H), 'gente' => $gente, 'pedidos' => $ped];
}

/* ---------- mapa do Brasil: em cada estado, a aliança que mais ganhou honra atacando ali na semana ---------- */
function base_mapa(array $c, int $t): array
{
    $tem = base_cla();
    $K = $tem ? cla_certo($c) : null;
    $meu = $K ? (int)$K['id'] : 0;
    $S = $tem ? pelotao_semana($t) : null;
    $E = [];
    $uf = BASE_UF;
    foreach (todos("SELECT $uf uf, COUNT(*) n FROM base_quarteis q JOIN contas c ON c.id=q.conta_id LEFT JOIN militares m ON m.id=c.militar_id
        WHERE c.estado IN ('ativa','dono') AND COALESCE(m.mostrar,1)<>0 AND $uf<>'' GROUP BY 1") as $x) {
        $E[$x['uf']] = ['uf' => $x['uf'], 'n' => (int)$x['n'], 'top' => [], 'meus' => 0];
    }
    foreach ($tem ? todos('SELECT i.uf onde, i.pts, i.cla_id, k.* FROM base_influencia i JOIN clas k ON k.id=i.cla_id WHERE i.seg=? AND i.pts>0 ORDER BY i.pts DESC, i.cla_id', [$S['seg']]) : [] as $x) {
        $u = $x['onde'];
        $E[$u] = $E[$u] ?? ['uf' => $u, 'n' => 0, 'top' => [], 'meus' => 0];
        $e = (int)$x['cla_id'] === $meu;
        if ($e) {
            $E[$u]['meus'] = (int)$x['pts'];
        }
        if (count($E[$u]['top']) < 3) {
            $E[$u]['top'][] = base_brasao($x) + ['pts' => (int)$x['pts'], 'meu' => $e];
        }
    }
    ksort($E);
    return ['estados' => array_values($E), 'fim' => $S ? $S['proxima'] : 0, 'alianca' => $K ? base_brasao($K) : null, 'uf' => base_onde($c)[1]];
}
// honra ganha de outro jogador vira influência da aliança no estado dele
function base_influi(array $c, string $uf, int $pts, int $t): ?array
{
    if ($pts < 1 || $uf === '' || !base_cla() || !($K = cla_certo($c))) {
        return null;
    }
    $seg = pelotao_semana($t)['seg'];
    faz('INSERT INTO base_influencia(seg,uf,cla_id,pts) VALUES(?,?,?,?) ON CONFLICT(seg,uf,cla_id) DO UPDATE SET pts=pts+excluded.pts', [$seg, $uf, $K['id'], $pts]);
    faz('DELETE FROM base_influencia WHERE seg<?', [guerra_mais($seg, -7 * BASE_SEMANAS)]);
    return ['uf' => $uf, 'pts' => $pts];
}

/* ---------- campanha dos zumbis: o acampamento $z (1 a 40), sempre o mesmo para o mesmo número ----------
   O passo vai de 0 a 7.000 (níveis 1 a 8, em milésimos): quantidades, níveis das obras e saque sobem um pouco a cada acampamento. */
function base_acampamento(int $z): array
{
    $R = base_regras();
    $p = intdiv(($z - 1) * ($R['nivelMax'] - 1) * 1000, $R['zumbis'] - 1);
    $n = intdiv($p, 1000);      // índice do nível (0 a 7)
    $f = $p % 1000;             // o quanto já andou para o nível seguinte
    $n2 = min($n + 1, $R['nivelMax'] - 1);
    $entre = function (array $l) use ($n, $n2, $f): int {
        return $l[$n] + intdiv(($l[$n2] - $l[$n]) * $f, 1000);
    };
    $s = $z * 7919 + 17;
    $sorte = function (int $ate) use (&$s): int {
        $s = ($s * 1103515245 + 12345) & 0x7fffffff;
        return ($s >> 8) % $ate;
    };
    $B = $R['borda'];
    $M = $R['mapa'];
    $cheio = array_fill(0, $M * $M, false);
    $obras = [];
    // livre com $folga casas em volta
    $livre = function (int $x, int $y, int $l, int $folga) use (&$cheio, $B, $M): bool {
        if ($x < $B || $y < $B || $x + $l > $M - $B || $y + $l > $M - $B) {
            return false;
        }
        for ($j = $y - $folga; $j < $y + $l + $folga; $j++) {
            for ($i = $x - $folga; $i < $x + $l + $folga; $i++) {
                if ($cheio[$j * $M + $i]) {
                    return false;
                }
            }
        }
        return true;
    };
    $poe = function (string $t, int $nivel, int $x, int $y) use (&$cheio, &$obras, $R, $M): void {
        $l = $R['obras'][$t]['lado'];
        for ($j = $y; $j < $y + $l; $j++) {
            for ($i = $x; $i < $x + $l; $i++) {
                $cheio[$j * $M + $i] = true;
            }
        }
        $obras[] = [count($obras) + 1, $t, $nivel, $x, $y];
    };
    $cx = 13 + $sorte(3);
    $cy = 13 + $sorte(3);
    $poe('comando', $n + 1 + ($f >= 500 ? 1 : 0), $cx, $cy);
    // o pátio em volta do Posto de Comando (até 2 casas) fica livre para o muro
    $patio = function (int $x, int $y, int $l) use ($cx, $cy): bool {
        return $x + $l > $cx - 3 && $x < $cx + 7 && $y + $l > $cy - 3 && $y < $cy + 7;
    };
    // as defesas primeiro, mais perto do meio; as grandes antes das pequenas
    foreach (['guarita', 'tinta', 'jato', 'rancho', 'oficina', 'deposito', 'alojamento', 'instrucao', 'casa', 'radio'] as $t) {
        $l = $R['obras'][$t]['lado'];
        for ($k = $entre($R['obras'][$t]['qtd']); $k > 0; $k--) {
            $lugar = null;
            for ($i = 0; $i < 120 && !$lugar; $i++) {
                $r = 8 + intdiv($i, 20);
                $x = $cx + 2 - $r + $sorte(2 * $r - $l + 1);
                $y = $cy + 2 - $r + $sorte(2 * $r - $l + 1);
                if (!$patio($x, $y, $l) && $livre($x, $y, $l, 1)) {
                    $lugar = [$x, $y];
                }
            }
            // não achou no sorteio: o primeiro canto livre, com folga e depois sem
            for ($i = 0; $i < 2 * $M * $M && !$lugar; $i++) {
                $x = $i % $M;
                $y = intdiv($i, $M) % $M;
                if (!$patio($x, $y, $l) && $livre($x, $y, $l, $i < $M * $M ? 1 : 0)) {
                    $lugar = [$x, $y];
                }
            }
            if ($lugar) {
                $poe($t, $n + 1 + ($sorte(1000) < $f ? 1 : 0), $lugar[0], $lugar[1]);
            }
        }
    }
    // muro em anéis: o do pátio inteiro e, sobrando, o de fora por entre as obras
    $muros = $entre($R['obras']['muro']['qtd']);
    foreach ([2, 6, 8] as $d) {
        $x0 = $cx - $d;
        $y0 = $cy - $d;
        $lado = 3 + 2 * $d;
        for ($i = 0; $i < 4 * $lado && $muros > 0; $i++) {
            $k = $i % $lado;
            [$x, $y] = [[$x0 + $k, $y0], [$x0 + $lado, $y0 + $k], [$x0 + $lado - $k, $y0 + $lado], [$x0, $y0 + $lado - $k]][intdiv($i, $lado)];
            if ($livre($x, $y, 1, 0)) {
                $poe('muro', $n + 1, $x, $y);
                $muros--;
            }
        }
    }
    return ['nome' => BASE_ZUMBIS[$z - 1], 'obras' => $obras, 'def' => intdiv(($z - 1) * BASE_ZUMBI_DEF, $R['zumbis'] - 1), 'saque' => ['racao' => $entre($R['saque']['zumbi']['racao']), 'aco' => $entre($R['saque']['zumbi']['aco'])]];
}

/* ---------- ataque ---------- */
// o que se pode levar do quartel: a parte do que passa do protegido pelo depósito (só do que já foi recolhido)
function base_saque(array $q): array
{
    $R = base_regras();
    $prot = base_soma($q, 'deposito', 'protege');
    $s = [];
    foreach (BASE_REC as $k) {
        $s[$k] = intdiv(max(0, $q[$k] - $prot) * $R['saque']['parte'], 100);
    }
    return $s;
}
function base_alvo(array $c, array $q, array $B, int $t): array
{
    $R = base_regras();
    $eu = (int)$c['id'];
    $modo = $B['modo'] ?? null;
    if ($modo !== 'zumbi' && $modo !== 'jogador') {
        erro('pedido', 'Pedido inválido.');
    }
    if (array_sum($q['tropas']) < 1) {
        erro('tropas', 'Treine a tropa antes de atacar.');
    }
    $de = 0;
    $z = 0;
    if ($modo === 'zumbi') {
        $z = min($q['zumbi'], $R['zumbis']);
        $A = base_acampamento($z);
        $alvo = ['nome' => $A['nome'], 'uf' => '', 'cidade' => '', 'cenario' => '', 'patente' => '', 'zumbi' => $z, 'obras' => $A['obras'], 'def' => $A['def'], 'saque' => $A['saque'], 'ganha' => [0, 0, 0, 0], 'perde' => [0, 0, 0, 0]];
    } else {
        // do mapa pode vir o estado (uf)
        $onde = $B['uf'] ?? '';
        if (!is_string($onde) || ($onde !== '' && !preg_match('/^[A-Z]{2}\z/', $onde))) {
            erro('pedido', 'Pedido inválido.');
        }
        // na faixa de honra, sem escudo, sem ninguém atacando, e que aceita aparecer. O último alvo só volta se não houver outro
        $ult = um('SELECT alvo_id FROM base_bilhetes WHERE conta_id=?', [$eu]);
        $a = um("SELECT q.conta_id FROM base_quarteis q JOIN contas c ON c.id=q.conta_id LEFT JOIN militares m ON m.id=c.militar_id
            WHERE q.honra BETWEEN ? AND ? AND q.conta_id<>? AND q.escudo<=? AND c.estado IN ('ativa','dono') AND COALESCE(m.mostrar,1)<>0
            AND (?='' OR (" . BASE_UF . ")=?)
            AND NOT EXISTS(SELECT 1 FROM base_bilhetes b WHERE b.alvo_id=q.conta_id AND b.usado=0 AND b.vence>=? AND b.conta_id<>?)
            ORDER BY q.conta_id=?, RANDOM() LIMIT 1", [$q['honra'] - $R['honraFaixa'], $q['honra'] + $R['honraFaixa'], $eu, $t, $onde, $onde, $t, $eu, $ult ? (int)$ult['alvo_id'] : 0]);
        if (!$a) {
            erro('sem_alvo', $onde !== '' ? 'Nenhum quartel livre nesse estado agora. Tente outro estado.' : 'Nenhum quartel para atacar agora. Tente mais tarde ou enfrente os zumbis.');
        }
        $de = (int)$a['conta_id'];
        $d = um('SELECT * FROM contas WHERE id=?', [$de]);
        $D = base_le($de, $t);
        $obras = [];
        foreach ($D['obras'] as $o) {
            if ($o['n'] > 0) {
                $obras[] = [$o['id'], $o['t'], $o['n'], $o['x'], $o['y']];
            }
        }
        $alvo = base_quem($d) + ['zumbi' => 0, 'obras' => $obras, 'def' => base_patente($d)['pct'], 'saque' => base_saque($D), 'ganha' => $R['honra']['ganha'], 'perde' => $R['honra']['perde']];
    }
    $foto = ['obras' => $alvo['obras'], 'def' => $alvo['def'], 'saque' => $alvo['saque'], 'niveis' => $q['niveis'], 'atq' => base_patente($c)['pct']] + (($k = base_escalado($q, $t)) ? ['comandante' => $k] : []);
    $b = bin2hex(random_bytes(16));
    faz('INSERT OR REPLACE INTO base_bilhetes(conta_id,bilhete,alvo_id,zumbi,vence,usado,foto) VALUES(?,?,?,?,?,0,?)', [$eu, $b, $de, $z, $t + BASE_BILHETE, base_json($foto)]);
    return ['bilhete' => $b, 'vence' => $t + BASE_BILHETE, 'alvo' => $alvo, 'eu' => ['niveis' => $foto['niveis'], 'atq' => $foto['atq'], 'comandante' => $foto['comandante'] ?? null]];
}
// as ordens conferidas: [ordens, quantas de cada tropa]. $chefe: o comandante do bilhete, que vale uma ordem e dá o poder (o simulador confere a vez de cada um)
function base_ordens($v, string $chefe = ''): array
{
    $R = base_regras();
    $n = [];
    $ant = 0;
    foreach (base_lista($v, $R['ordensMax'], 0) as $o) {
        $o = base_lista($o, 4, 4);
        $ant = base_int($o[0], $ant, $R['duracao']);
        $k = $chefe !== '' && ($o[1] === $chefe || $o[1] === 'poder') ? '' : base_tipo($o[1], 'tropas');
        base_int($o[2], 0, $R['mapa'] * 1000 - 1);
        base_int($o[3], 0, $R['mapa'] * 1000 - 1);
        if ($k !== '') {
            $n[$k] = ($n[$k] ?? 0) + 1;
        }
    }
    return [$v, $n];
}
function base_tem(array $q, array $n): void
{
    foreach ($n as $k => $x) {
        if ($x > $q['tropas'][$k]) {
            erro('tropas', 'Você não tem essa tropa toda.');
        }
    }
}
function base_bilhete(int $conta, $b, int $t): array
{
    $r = is_string($b) && preg_match('/^[a-f0-9]{32}\z/', $b) ? um('SELECT * FROM base_bilhetes WHERE conta_id=? AND bilhete=? AND usado=0 AND vence>=?', [$conta, $b, $t]) : null;
    if (!$r) {
        erro('bilhete', 'Esse ataque já acabou. Procure outro alvo.');
    }
    return $r;
}
// abre e fecha a tranca sozinha, porque a luta é simulada antes dela
function base_ataca(array $c, array $B, int $t): void
{
    $R = base_regras();
    $eu = (int)$c['id'];
    $L = base_bilhete($eu, $B['bilhete'] ?? null, $t);
    $F = json_decode((string)$L['foto'], true);
    $chefe = $F['comandante'] ?? null;
    [$ordens, $n] = base_ordens($B['ordens'] ?? null, (string)($chefe['tipo'] ?? ''));
    $fim = base_int($B['fim'] ?? null, 0, $R['duracao']);
    $q = base_le($eu, $t);
    base_tem($q, $n);
    $r = ['pct' => 0, 'bandeiras' => 0, 'batidas' => 0, 'usadas' => [], 'derrubadas' => [], 'comando' => false];
    $luta = ['obras' => $F['obras'], 'niveis' => $F['niveis'], 'atq' => $F['atq'], 'def' => $F['def'], 'ordens' => $ordens, 'fim' => $fim] + ($chefe ? ['comandante' => $chefe] : []);
    if ($ordens) {
        require_once __DIR__ . '/base_sim.php';
        sim_usaRegras($R);
        $r = sim_roda($luta);
        if (empty($r['valida'])) {
            erro('ordens', 'Essas ordens não valem.');
        }
    }
    $pct = max(0, min(100, (int)$r['pct']));
    $band = max(0, min(3, (int)$r['bandeiras']));
    tranca();
    base_bilhete($eu, $L['bilhete'], $t);    // outro pedido pode ter gasto o bilhete enquanto a luta era refeita
    faz('UPDATE base_bilhetes SET usado=1 WHERE conta_id=?', [$eu]);
    $q = base_le($eu, $t);
    base_tem($q, $n);
    $usadas = [];
    foreach ($r['usadas'] as $k => $x) {
        $x = min((int)$x, $n[$k] ?? 0);
        if ($x > 0) {
            $q['tropas'][$k] -= $x;
            $usadas[$k] = $x;
        }
    }
    // o comandante que caiu descansa
    if ($chefe && ($r['lider'] ?? 1) <= 0) {
        $q['comandantes'][$chefe['tipo']] = ['livre' => $t + $R['descanso']] + ($q['comandantes'][$chefe['tipo']] ?? ['n' => 1, 'ate' => 0]);
    }
    $pega = ['racao' => intdiv($F['saque']['racao'] * $pct, 100), 'aco' => intdiv($F['saque']['aco'] * $pct, 100)];
    $ha = 0;
    $hd = 0;
    $id = 0;
    $influi = null;
    $de = (int)$L['alvo_id'];
    if ($ordens) {
        if ($de > 0) {
            $D = base_le($de, $t);
            $prot = base_soma($D, 'deposito', 'protege');
            foreach (BASE_REC as $k) {
                $pega[$k] = min($pega[$k], max(0, $D[$k] - $prot));
            }
            $pega = base_soma_rec($q, $pega);
            $ha = $R['honra']['ganha'][$band];
            $hd = -min($D['honra'], $R['honra']['perde'][$band]);
            $q['honra'] += $ha;
            $influi = base_influi($c, base_onde(um('SELECT * FROM contas WHERE id=?', [$de]))[1], $ha, $t);
            $q['escudo'] = 0;
            foreach (BASE_REC as $k) {
                $D[$k] -= $pega[$k];
            }
            $D['honra'] += $hd;
            foreach ($R['escudo'] as [$min, $seg]) {
                if ($pct >= $min) {
                    $D['escudo'] = max($D['escudo'], $t + $seg);
                }
            }
            base_grava($D);
        } else {
            $pega = base_soma_rec($q, $pega);
            if ($band > 0) {
                $q['zumbi'] = max($q['zumbi'], (int)$L['zumbi'] + 1);
            }
        }
        faz('INSERT INTO base_ataques(quando,atacante,defensor,zumbi,pct,bandeiras,racao,aco,honra_a,honra_d,usadas,luta) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
            [$t, $eu, $de, (int)$L['zumbi'], $pct, $band, $pega['racao'], $pega['aco'], $ha, $hd, base_json((object)$usadas), base_json($luta)]);
        $id = (int)db()->lastInsertId();
        // faxina: lutas velhas e as de zumbi que já saíram do diário
        faz('DELETE FROM base_ataques WHERE quando<?', [$t - BASE_GUARDA * 86400]);
        faz('DELETE FROM base_ataques WHERE atacante=? AND defensor=0 AND id<=COALESCE((SELECT id FROM base_ataques WHERE atacante=? ORDER BY id DESC LIMIT 1 OFFSET ' . BASE_DIARIO . '),0)', [$eu, $eu]);
    }
    base_grava($q);
    solta();
    sai(['ok' => true, 'resultado' => ['id' => $id, 'pct' => $pct, 'bandeiras' => $band, 'comando' => (bool)($r['comando'] ?? false), 'batidas' => (int)($r['batidas'] ?? 0), 'usadas' => (object)$usadas,
        'derrubadas' => $r['derrubadas'] ?? [], 'assinatura' => $r['assinatura'] ?? null, 'saque' => $pega, 'honra' => $ha, 'influencia' => $influi, 'descansa' => $chefe !== null && ($r['lider'] ?? 1) <= 0], 'base' => base_estado($c, $q, $t)]);
}

/* ---------- diário, replay e ranking ---------- */
// uma luta vista por quem pede: os recursos e a honra com o sinal do lado dele
function base_linha(array $a, int $eu): array
{
    $ataque = (int)$a['atacante'] === $eu;
    $outro = $ataque ? (int)$a['defensor'] : (int)$a['atacante'];
    $z = (int)$a['zumbi'];
    $c = $outro > 0 ? um('SELECT * FROM contas WHERE id=?', [$outro]) : null;
    $s = $ataque ? 1 : -1;
    return ['id' => (int)$a['id'], 'quando' => (int)$a['quando'], 'lado' => $ataque ? 'ataque' : 'defesa', 'modo' => $z > 0 ? 'zumbi' : 'jogador', 'zumbi' => $z]
        + ($c ? base_quem($c) : ['nome' => BASE_ZUMBIS[$z - 1] ?? '', 'uf' => '', 'cidade' => '', 'cenario' => '', 'patente' => ''])
        + ['pct' => (int)$a['pct'], 'bandeiras' => (int)$a['bandeiras'], 'saque' => ['racao' => $s * (int)$a['racao'], 'aco' => $s * (int)$a['aco']],
            'honra' => (int)$a[$ataque ? 'honra_a' : 'honra_d'], 'usadas' => (object)json_decode((string)$a['usadas'], true)];
}
function base_diario(int $eu): array
{
    $l = todos('SELECT id,quando,atacante,defensor,zumbi,pct,bandeiras,racao,aco,honra_a,honra_d,usadas FROM base_ataques WHERE atacante=? OR defensor=? ORDER BY id DESC LIMIT ' . BASE_DIARIO, [$eu, $eu]);
    faz('UPDATE base_quarteis SET lido=(SELECT COALESCE(MAX(id),0) FROM base_ataques) WHERE conta_id=?', [$eu]);
    return array_map(function ($a) use ($eu) {
        return base_linha($a, $eu);
    }, $l);
}
function base_replay(int $eu, array $B): array
{
    $a = um('SELECT * FROM base_ataques WHERE id=? AND (atacante=? OR defensor=?)', [base_int($B['id'] ?? null, 1, PHP_INT_MAX), $eu, $eu]);
    if (!$a) {
        erro('replay', 'Essa luta não está mais guardada.');
    }
    return base_linha($a, $eu) + json_decode((string)$a['luta'], true);
}
function base_ranking(array $c, array $q): array
{
    $de = "FROM base_quarteis q JOIN contas c ON c.id=q.conta_id LEFT JOIN militares m ON m.id=c.militar_id WHERE c.estado IN ('ativa','dono') AND COALESCE(m.mostrar,1)<>0";
    $geral = [];
    foreach (todos('SELECT c.*, q.honra ' . $de . ' ORDER BY q.honra DESC, q.conta_id LIMIT 50') as $i => $x) {
        $geral[] = ['pos' => $i + 1] + base_quem($x) + ['honra' => (int)$x['honra'], 'eu' => (int)$x['id'] === (int)$c['id']];
    }
    $m = $c['militar_id'] ? um('SELECT mostrar FROM militares WHERE id=?', [$c['militar_id']]) : null;
    $eu = $m && !(int)$m['mostrar'] ? 0 : 1 + (int)um('SELECT COUNT(*) n ' . $de . ' AND (q.honra>? OR (q.honra=? AND q.conta_id<?))', [$q['honra'], $q['honra'], $c['id']])['n'];
    $uf = BASE_UF;
    $est = array_map(function ($e) {
        return ['uf' => $e['uf'], 'honra' => (int)$e['honra'], 'n' => (int)$e['n']];
    }, todos("SELECT $uf uf, SUM(q.honra) honra, COUNT(*) n $de AND $uf<>'' GROUP BY 1 ORDER BY 2 DESC, 1"));
    $ali = [];
    if (base_cla()) {
        $meu = cla_meu((int)$c['id']);
        foreach (todos("SELECT k.*, SUM(q.honra) honra, COUNT(*) n FROM base_quarteis q JOIN cla_membros g ON g.conta_id=q.conta_id JOIN clas k ON k.id=g.cla_id JOIN contas c ON c.id=q.conta_id
            LEFT JOIN militares m ON m.id=c.militar_id WHERE c.estado IN ('ativa','dono') AND COALESCE(m.mostrar,1)<>0 GROUP BY k.id ORDER BY honra DESC, k.id LIMIT 30") as $i => $x) {
            $ali[] = ['pos' => $i + 1] + base_brasao($x) + ['honra' => (int)$x['honra'], 'n' => (int)$x['n'], 'meu' => $meu && (int)$meu['id'] === (int)$x['id']];
        }
    }
    return ['geral' => $geral, 'aliancas' => $ali, 'eu' => ['pos' => $eu, 'honra' => $q['honra']], 'estados' => $est];
}

/* ---------- pedido ---------- */
function base_pedido(string $a, array $B): void
{
    $faz = ['base_ver', 'base_constroi', 'base_move', 'base_melhora', 'base_cancela', 'base_recolhe', 'base_treina', 'base_evolui', 'base_alvo', 'base_ataca', 'base_diario', 'base_replay', 'base_ranking',
        'base_comandante', 'base_promove', 'base_alianca', 'base_pede', 'base_ajuda', 'base_mapa', 'base_morar'];
    if (!in_array($a, $faz, true)) {
        erro('pedido', 'Pedido desconhecido.');
    }
    $c = ativa();
    $id = (int)$c['id'];
    $t = agora();
    limite('base:c' . $id, 600, 600);
    if ($a === 'base_alvo' || $a === 'base_ataca') {
        limite($a . ':c' . $id, 120, 3600);
    } elseif ($a === 'base_ranking' || $a === 'base_replay' || $a === 'base_mapa') {
        limite($a . ':c' . $id, 60, 600);
    }
    if ($a === 'base_morar') {
        limite($a . ':c' . $id, 40, 3600);
    }
    base_tabelas();
    if ($a === 'base_ataca') {
        base_ataca($c, $B, $t);
    }
    $q = base_le($id, $t);
    if ($q && $a === 'base_ver') {
        sai(['ok' => true, 'base' => base_estado($c, $q, $t)]);
    }
    if ($q && $a === 'base_replay') {
        sai(['ok' => true, 'replay' => base_replay($id, $B)]);
    }
    if ($q && $a === 'base_ranking') {
        sai(['ok' => true] + base_ranking($c, $q));
    }
    if ($q && $a === 'base_mapa') {
        sai(['ok' => true, 'mapa' => base_mapa($c, $t)]);
    }
    tranca();
    // com a porta trancada: a conta e o quartel lidos de novo
    $c = um("SELECT * FROM contas WHERE id=? AND estado IN ('ativa','dono')", [$id]);
    if (!$c) {
        erro('sessao', 'Entre de novo na sua conta.');
    }
    $q = base_meu($id, $t);
    $mais = [];
    switch ($a) {
        case 'base_constroi':
            base_constroi($q, $B, $t);
            break;
        case 'base_move':
            base_move($q, $B);
            break;
        case 'base_melhora':
            base_melhora($q, $B, $t);
            break;
        case 'base_cancela':
            base_cancela($q, $B, $t);
            break;
        case 'base_recolhe':
            $mais['recolhido'] = base_recolhe($q);
            break;
        case 'base_treina':
            base_treina($c, $q, $B, $t);
            break;
        case 'base_evolui':
            base_evolui($q, $B, $t);
            break;
        case 'base_alvo':
            $mais = base_alvo($c, $q, $B, $t);
            break;
        case 'base_diario':
            $mais['diario'] = base_diario($id);
            $q = base_le($id, $t);
            break;
        case 'base_replay':
            $mais['replay'] = base_replay($id, $B);
            break;
        case 'base_ranking':
            $mais = base_ranking($c, $q);
            break;
        case 'base_comandante':
            $q['chefe'] = base_qual($q, $B);
            break;
        case 'base_promove':
            base_promove($q, $B, $t);
            break;
        case 'base_pede':
            base_pede($c, $q, $B, $t);
            $mais['alianca'] = base_alianca($c, $t);
            break;
        case 'base_ajuda':
            $mais['ajudou'] = base_ajuda($c, $t);
            $mais['alianca'] = base_alianca($c, $t);
            break;
        case 'base_alianca':
            $mais['alianca'] = base_alianca($c, $t);
            break;
        case 'base_morar':
            base_morar($c, $q, $B);
            break;
        case 'base_mapa':
            $mais['mapa'] = base_mapa($c, $t);
            break;
    }
    base_grava($q);
    solta();
    sai(['ok' => true] + $mais + ['base' => base_estado($c, $q, $t)]);
}
