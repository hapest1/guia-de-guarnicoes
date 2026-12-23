<?php
if (!function_exists('sai')) { http_response_code(404); exit; }
/* Mural da tropa: frases prontas, reações e grito de guerra do pelotão (23/12/2026).
   Este arquivo só funciona chamado pelo api.php (/tropa/api.php?a=mural...): sozinho responde 404.
   - Não existe texto livre: cada recado é uma frase da lista abaixo, escolhida pelo número. O que o aparelho manda é só o número.
   - Um mural por estado. O recado vai sempre para o mural do estado da conta (lugarDe); ler pode qualquer um, de qualquer estado.
   - Reação: uma por conta em cada recado, de uma lista fixa. Mandar a mesma de novo tira; mandar outra troca.
   - Grito de guerra: uma frase da lista de gritos, com o nome da cidade, fixada no pelotão (cidade) por quem é 1º sargento ou
     mais, ou pelo comandante do pelotão. Quem tem patente menor não troca o grito de quem tem patente maior por 7 dias.
   - Tudo aqui é só conversa e aparência: não dá ponto, estrela, tijolo nem vantagem.
   A resposta leva só o que aparece na tela: o nome que os outros já veem no ranking, a patente e a cidade. */
require_once __DIR__ . '/pelotao.php';

// os números das frases nunca mudam de dono: frase aposentada sai da lista e o número não volta
const MURAL_FRASES = [
    1 => ['Chamada', 'Bom dia, tropa!'], 2 => ['Chamada', 'Boa noite, tropa!'], 3 => ['Chamada', 'Presente!'], 4 => ['Chamada', 'Quem luta hoje?'],
    5 => ['Chamada', 'Bora pra cima!'], 23 => ['Chamada', 'Bizu: não esqueça o Presente! de hoje.'],
    6 => ['Guerra', 'Hoje a vitória é nossa!'], 7 => ['Guerra', 'Ninguém fica para trás.'], 8 => ['Guerra', 'Falta pouco, não desistam!'],
    9 => ['Guerra', 'Todo mundo na partida de hoje!'], 10 => ['Guerra', 'Segura o muro!'], 11 => ['Guerra', 'Avançar!'],
    12 => ['Apoio', 'Tamo junto, tropa.'], 13 => ['Apoio', 'Boa partida a todos.'], 14 => ['Apoio', 'Missão dada é missão cumprida.'],
    15 => ['Apoio', 'Parabéns pela vitória!'], 16 => ['Apoio', 'Bem-vindo, recruta!'], 17 => ['Apoio', 'Valeu pela ajuda!'],
    18 => ['Apoio', 'Hoje perdemos, amanhã tem mais.'], 24 => ['Apoio', 'Respeito ao adversário.'],
    19 => ['Quartel e clã', 'Um tijolo por dia e o quartel sobe.'], 20 => ['Quartel e clã', 'Nosso pelotão precisa de você.'],
    21 => ['Quartel e clã', 'Procurando clã.'], 22 => ['Quartel e clã', 'Tem vaga no meu clã.'],
];
const MURAL_REACOES = ['forca' => ['💪', 'Força'], 'fogo' => ['🔥', 'Fogo'], 'palmas' => ['👏', 'Palmas'], 'junto' => ['🤝', 'Tamo junto']];
// {cidade} vira o nome da cidade do pelotão
const MURAL_GRITOS = [
    1 => '{cidade} não recua!', 2 => 'Aqui é {cidade}!', 3 => '{cidade} em peso na guerra!', 4 => 'Quem é de {cidade} levanta a mão!',
    5 => '{cidade}: um por todos, todos por um.', 6 => '{cidade} presente!', 7 => 'Devagar e sempre: {cidade} chega lá.', 8 => '{cidade} segura o muro!',
    9 => 'O pelotão de {cidade} não dorme.', 10 => 'Ninguém passa por {cidade}.', 11 => '{cidade} unida, tropa forte.', 12 => 'Força e honra, {cidade}!',
];
const MURAL_LISTA = 50;       // recados que a tela mostra
const MURAL_GUARDA = 200;     // recados guardados por estado
const MURAL_DIA = 6;          // recados por conta por dia
const MURAL_PAUSA = 60;       // segundos entre dois recados da mesma conta
const MURAL_GRITO_ATE = 2400; // lugar na fila até o qual a patente fixa o grito (1º sargento)
const MURAL_TRAVA = 7;        // dias em que o grito de uma patente maior não é trocado por uma menor

function mural_tabelas(): void
{
    if (meta('mural_v') === '1') {
        return;
    }
    $d = db();
    // AUTOINCREMENT: o número de um recado apagado nunca volta a ser usado
    $d->exec('CREATE TABLE IF NOT EXISTS mural(id INTEGER PRIMARY KEY AUTOINCREMENT, uf TEXT NOT NULL, cidade TEXT NOT NULL, conta_id INTEGER NOT NULL, frase INTEGER NOT NULL, t INTEGER NOT NULL)');
    $d->exec('CREATE INDEX IF NOT EXISTS mural_uf ON mural(uf, id)');
    $d->exec('CREATE INDEX IF NOT EXISTS mural_conta ON mural(conta_id, t)');
    $d->exec('CREATE TABLE IF NOT EXISTS mural_reacoes(post_id INTEGER NOT NULL, conta_id INTEGER NOT NULL, r TEXT NOT NULL, PRIMARY KEY(post_id, conta_id))');
    $d->exec('CREATE INDEX IF NOT EXISTS mural_reacoes_conta ON mural_reacoes(conta_id)');
    $d->exec('CREATE TABLE IF NOT EXISTS mural_gritos(uf TEXT NOT NULL, cidade TEXT NOT NULL, grito INTEGER NOT NULL, conta_id INTEGER NOT NULL, t INTEGER NOT NULL, PRIMARY KEY(uf, cidade))');
    meta('mural_v', '1');
}
// conta apagada: os recados e as reações dela somem; o grito que ela fixou continua no pelotão, sem o nome dela
function mural_apaga(int $conta): void
{
    mural_tabelas();
    faz('DELETE FROM mural_reacoes WHERE post_id IN (SELECT id FROM mural WHERE conta_id=?)', [$conta]);
    faz('DELETE FROM mural WHERE conta_id=?', [$conta]);
    faz('DELETE FROM mural_reacoes WHERE conta_id=?', [$conta]);
    faz('UPDATE mural_gritos SET conta_id=0 WHERE conta_id=?', [$conta]);
}
// o nome que os outros veem, a patente e o lugar na fila de cada conta: id => [nome, patente, ordem]. Só contas que jogam
function mural_gente(array $ids): array
{
    $ids = array_values(array_unique(array_filter(array_map('intval', $ids))));
    if (!$ids) {
        return [];
    }
    $l = todos("SELECT c.id, c.arroba, c.apelido, c.estado, m.alist, m.mostrar FROM contas c LEFT JOIN militares m ON m.id=c.militar_id
        WHERE c.estado IN ('ativa','dono') AND c.id IN (" . implode(',', array_fill(0, count($ids), '?')) . ')', $ids);
    $r = [];
    foreach ($l as $c) {
        $ordem = (int)$c['alist'] > 0 ? (pelotao_fila()[(int)$c['alist']] ?? 0) : 0;
        // quem está na lista com "não mostrar" aparece com o apelido, como no ranking
        $nome = $c['mostrar'] !== null && !(int)$c['mostrar'] ? apelidoDaConta($c) : nomeDe($c);
        $r[(int)$c['id']] = ['nome' => $nome, 'patente' => $ordem > 0 ? patente($ordem) : 'Soldado', 'ordem' => $ordem];
    }
    return $r;
}
// o lugar da conta: [uf, cidade], ou null se ela ainda não escolheu a cidade
function mural_lado(array $c): ?array
{
    [$cidade, $uf] = lugarDe($c);
    return $cidade !== '' && in_array($uf, GUERRA_UFS, true) ? [$uf, $cidade] : null;
}
// o comandante do pelotão: o de maior patente que terminou partida nos últimos 7 dias e não chegou transferido há menos de 14 (0: ninguém)
function mural_cmd(string $uf, string $cidade, int $t): int
{
    $at = pelotao_ativos($t);
    $m = null;
    foreach (pelotao_contas($uf, $cidade) as $x) {
        if (isset($at[$x['id']]) && $x['transf'] <= $t - TRANSF_CMD * 86400 && (!$m || pelotao_manda($x, $m))) {
            $m = $x;
        }
    }
    return $m ? $m['id'] : 0;
}
function mural_grito_txt(int $grito, string $cidade): string
{
    return str_replace('{cidade}', $cidade, MURAL_GRITOS[$grito] ?? '');
}
// a conta pode fixar o grito do pelotão dela? [pode, motivo ('' | 'patente' | 'trava'), até quando vale a trava]
function mural_pode_grito(array $c, array $meu, int $t): array
{
    $id = (int)$c['id'];
    $ordem = ordemDe($c['militar_id'] ? (int)$c['militar_id'] : null);
    if (!($ordem > 0 && $ordem <= MURAL_GRITO_ATE) && mural_cmd($meu[0], $meu[1], $t) !== $id) {
        return [false, 'patente', 0];
    }
    $G = um('SELECT * FROM mural_gritos WHERE uf=? AND cidade=?', [$meu[0], $meu[1]]);
    if ($G && (int)$G['conta_id'] !== $id && (int)$G['conta_id'] > 0 && (int)$G['t'] > $t - MURAL_TRAVA * 86400) {
        $o = mural_gente([(int)$G['conta_id']])[(int)$G['conta_id']]['ordem'] ?? 0;
        if ($o > 0 && ($ordem < 1 || $o < $ordem)) {
            return [false, 'trava', (int)$G['t'] + MURAL_TRAVA * 86400];
        }
    }
    return [true, '', 0];
}
function mural_porque(string $motivo, int $ate): string
{
    if ($motivo === 'trava') {
        return 'Quem fixou o grito tem patente maior que a sua. Ele vale até ' . date('d/m', $ate) . '.';
    }
    return 'Fixa o grito de guerra quem é 1º sargento ou mais, ou o comandante do pelotão.';
}
// o começo do dia de $t
function mural_dia(int $t): int
{
    return (int)strtotime(date('Y-m-d', $t) . ' 00:00:00');
}
// a resposta de toda leitura e de toda ação que deu certo. $c: a conta de quem pede (null: visitante)
function mural_resposta(array $B, ?array $c): void
{
    $t = agora();
    $meu = $c ? mural_lado($c) : null;
    $uf = is_string($B['uf'] ?? null) && in_array($B['uf'], GUERRA_UFS, true) ? $B['uf'] : ($meu ? $meu[0] : pelotao_movimentado(pelotao_semana($t)));
    $eu = $c ? (int)$c['id'] : 0;
    $P = todos('SELECT * FROM mural WHERE uf=? ORDER BY id DESC LIMIT ' . MURAL_LISTA, [$uf]);
    $G = todos('SELECT * FROM mural_gritos WHERE uf=? ORDER BY cidade', [$uf]);
    $gente = mural_gente(array_merge(array_column($P, 'conta_id'), array_column($G, 'conta_id')));
    $R = [];
    $minhas = [];
    if ($P) {
        $ids = array_map('intval', array_column($P, 'id'));
        $onde = implode(',', array_fill(0, count($ids), '?'));
        foreach (todos("SELECT post_id, r, COUNT(*) n FROM mural_reacoes WHERE post_id IN ($onde) GROUP BY post_id, r", $ids) as $x) {
            if (isset(MURAL_REACOES[$x['r']])) {
                $R[(int)$x['post_id']][$x['r']] = (int)$x['n'];
            }
        }
        if ($eu) {
            foreach (todos("SELECT post_id, r FROM mural_reacoes WHERE conta_id=? AND post_id IN ($onde)", array_merge([$eu], $ids)) as $x) {
                $minhas[(int)$x['post_id']] = (string)$x['r'];
            }
        }
    }
    $lista = [];
    foreach ($P as $p) {
        $g = $gente[(int)$p['conta_id']] ?? null;
        // recado de frase aposentada ou de conta que não joga mais não aparece
        if (!$g || !isset(MURAL_FRASES[(int)$p['frase']])) {
            continue;
        }
        $lista[] = ['id' => (int)$p['id'], 'nome' => $g['nome'], 'patente' => $g['patente'], 'cidade' => (string)$p['cidade'], 'frase' => (int)$p['frase'], 't' => (int)$p['t'] * 1000,
            'r' => (object)($R[(int)$p['id']] ?? []), 'minha' => $minhas[(int)$p['id']] ?? '', 'meu' => $eu > 0 && (int)$p['conta_id'] === $eu];
    }
    $gritos = [];
    foreach ($G as $x) {
        if (!isset(MURAL_GRITOS[(int)$x['grito']])) {
            continue;
        }
        $g = $gente[(int)$x['conta_id']] ?? null;
        $gritos[] = ['cidade' => (string)$x['cidade'], 'txt' => mural_grito_txt((int)$x['grito'], (string)$x['cidade']), 'por' => $g ? $g['nome'] : '', 'pat' => $g ? $g['patente'] : '',
            'meu' => $meu !== null && $meu[0] === $uf && $meu[1] === (string)$x['cidade']];
    }
    $E = null;
    if ($c) {
        $E = ['uf' => '', 'cidade' => ''];
        if ($meu) {
            $hoje = (int)um('SELECT COUNT(*) n FROM mural WHERE conta_id=? AND t>=?', [$eu, mural_dia($t)])['n'];
            $ult = (int)(um('SELECT MAX(t) t FROM mural WHERE conta_id=?', [$eu])['t'] ?? 0);
            $g = um('SELECT * FROM mural_gritos WHERE uf=? AND cidade=?', [$meu[0], $meu[1]]);
            $gid = $g && isset(MURAL_GRITOS[(int)$g['grito']]) ? (int)$g['grito'] : 0;
            [$pode, $motivo, $ate] = mural_pode_grito($c, $meu, $t);
            $E = ['uf' => $meu[0], 'cidade' => $meu[1], 'hoje' => $hoje, 'max' => MURAL_DIA, 'livre' => $hoje < MURAL_DIA && $ult + MURAL_PAUSA > $t ? ($ult + MURAL_PAUSA) * 1000 : 0,
                'grito' => ['id' => $gid, 'txt' => $gid ? mural_grito_txt($gid, $meu[1]) : '', 'pode' => $pode, 'porque' => $pode ? '' : mural_porque($motivo, $ate)]];
        }
    }
    $frases = [];
    foreach (MURAL_FRASES as $id => $f) {
        $frases[] = ['id' => $id, 'g' => $f[0], 'txt' => $f[1]];
    }
    $reacoes = [];
    foreach (MURAL_REACOES as $id => $f) {
        $reacoes[] = ['id' => $id, 'e' => $f[0], 'txt' => $f[1]];
    }
    $cat = [];
    foreach (MURAL_GRITOS as $id => $f) {
        $cat[] = ['id' => $id, 'txt' => $f];
    }
    sai(['ok' => true, 'agora' => $t * 1000, 'uf' => $uf, 'lista' => $lista, 'gritos' => $gritos, 'eu' => $E, 'frases' => $frases, 'reacoes' => $reacoes, 'catalogo' => $cat]);
}
function mural_pedido(string $a, array $B): void
{
    guerra_tabelas();
    mural_tabelas();
    if ($a === 'mural') {
        // a página aberta pede 1 vez por minuto; a folga é para muita gente atrás do mesmo endereço (rede de celular, quartel)
        limite('mural:' . ip(), 600, 600);
        mural_resposta($B, guerra_conta($B));
    }
    if (!in_array($a, ['mural_postar', 'mural_reagir', 'mural_apagar', 'mural_grito'], true)) {
        erro('pedido', 'Pedido desconhecido.');
    }
    $c = ativa();
    $id = (int)$c['id'];
    limite('mural:w' . $id, 240, 3600);
    $t = agora();
    tranca();
    // com a porta trancada: a conta lida de novo e o lugar dela conferido na hora
    $c = um('SELECT * FROM contas WHERE id=?', [$id]);
    if (!$c || !in_array($c['estado'], ['ativa', 'dono'], true)) {
        erro('sessao', 'Entre de novo na sua conta.');
    }
    $meu = mural_lado($c);
    switch ($a) {
        case 'mural_postar':
            if (!$meu) {
                erro('mural_lugar', 'Escolha na conta a cidade onde você quer servir para escrever no mural.');
            }
            if (!is_int($B['frase'] ?? null) || !isset(MURAL_FRASES[$B['frase']])) {
                erro('mural_frase', 'Escolha uma das frases da lista.');
            }
            if ((int)um('SELECT COUNT(*) n FROM mural WHERE conta_id=? AND t>=?', [$id, mural_dia($t)])['n'] >= MURAL_DIA) {
                erro('mural_dia', 'Você já mandou os ' . MURAL_DIA . ' recados de hoje. Amanhã tem mais.');
            }
            $ult = (int)(um('SELECT MAX(t) t FROM mural WHERE conta_id=?', [$id])['t'] ?? 0);
            if ($ult + MURAL_PAUSA > $t) {
                erro('mural_pausa', 'Espere um pouco para mandar outro recado.', ['livre' => ($ult + MURAL_PAUSA) * 1000]);
            }
            faz('INSERT INTO mural(uf, cidade, conta_id, frase, t) VALUES(?,?,?,?,?)', [$meu[0], $meu[1], $id, $B['frase'], $t]);
            faz("DELETE FROM mural WHERE uf='' AND t<?", [mural_dia($t)]);
            // ficam só os últimos recados do estado
            $corte = um('SELECT id FROM mural WHERE uf=? ORDER BY id DESC LIMIT 1 OFFSET ' . MURAL_GUARDA, [$meu[0]]);
            if ($corte) {
                faz('DELETE FROM mural_reacoes WHERE post_id IN (SELECT id FROM mural WHERE uf=? AND id<=?)', [$meu[0], $corte['id']]);
                faz('DELETE FROM mural WHERE uf=? AND id<=?', [$meu[0], $corte['id']]);
            }
            unset($B['uf']);
            break;

        case 'mural_reagir':
            $p = is_int($B['id'] ?? null) && $B['id'] > 0 ? um('SELECT id, uf FROM mural WHERE id=? AND uf<>\'\'', [$B['id']]) : null;
            if (!$p) {
                erro('mural_recado', 'Esse recado não existe mais.');
            }
            $r = is_string($B['r'] ?? null) ? $B['r'] : '';
            if ($r !== '' && !isset(MURAL_REACOES[$r])) {
                erro('mural_reacao', 'Escolha uma das reações da lista.');
            }
            $tem = um('SELECT r FROM mural_reacoes WHERE post_id=? AND conta_id=?', [$p['id'], $id]);
            // a mesma reação de novo tira; outra troca; vazio tira
            if ($r === '' || ($tem && (string)$tem['r'] === $r)) {
                faz('DELETE FROM mural_reacoes WHERE post_id=? AND conta_id=?', [$p['id'], $id]);
            } else {
                faz('INSERT INTO mural_reacoes(post_id, conta_id, r) VALUES(?,?,?) ON CONFLICT(post_id, conta_id) DO UPDATE SET r=excluded.r', [$p['id'], $id, $r]);
            }
            // a resposta volta no mural em que o recado está
            $B['uf'] = (string)$p['uf'];
            break;

        case 'mural_apagar':
            $p = is_int($B['id'] ?? null) && $B['id'] > 0 ? um('SELECT id, uf FROM mural WHERE id=? AND conta_id=? AND uf<>\'\'', [$B['id'], $id]) : null;
            if (!$p) {
                erro('mural_recado', 'Esse recado não existe mais.');
            }
            faz('DELETE FROM mural_reacoes WHERE post_id=?', [$p['id']]);
            // sai de todo mural (uf vazio), mas a linha fica até o dia virar: apagar não devolve o recado do dia nem corta a pausa
            faz("UPDATE mural SET uf='' WHERE id=?", [$p['id']]);
            $B['uf'] = (string)$p['uf'];
            break;

        case 'mural_grito':
            if (!$meu) {
                erro('mural_lugar', 'Escolha na conta a cidade onde você quer servir para ter um pelotão.');
            }
            if (!is_int($B['grito'] ?? null) || ($B['grito'] !== 0 && !isset(MURAL_GRITOS[$B['grito']]))) {
                erro('mural_grito', 'Escolha um dos gritos da lista.');
            }
            [$pode, $motivo, $ate] = mural_pode_grito($c, $meu, $t);
            if (!$pode) {
                erro('mural_' . $motivo, mural_porque($motivo, $ate));
            }
            // até 3 trocas de grito por dia pela mesma conta
            limite('mural:g' . $id, 3, 86400);
            if ($B['grito'] === 0) {
                faz('DELETE FROM mural_gritos WHERE uf=? AND cidade=?', [$meu[0], $meu[1]]);
            } else {
                faz('INSERT INTO mural_gritos(uf, cidade, grito, conta_id, t) VALUES(?,?,?,?,?) ON CONFLICT(uf, cidade) DO UPDATE SET grito=excluded.grito, conta_id=excluded.conta_id, t=excluded.t',
                    [$meu[0], $meu[1], $B['grito'], $id, $t]);
            }
            unset($B['uf']);
            break;
    }
    solta();
    unset($B['id'], $B['r'], $B['frase'], $B['grito']);
    mural_resposta($B, um('SELECT * FROM contas WHERE id=?', [$id]));
}
