<?php
// Motor de combate do "Avante, Tropa!": GÊMEO de src/sim.js, função por função (mudou aqui, muda lá; node testes/paridade.mjs confere).
// Só inteiros, sem saída. Uso: sim_usaRegras($R) com o regras.json decodificado em array; depois
// sim_roda(['obras'=>[[id,tipo,nivel,x,y]], 'niveis'=>[tropa=>nivel], 'atq'=>0, 'def'=>0, 'ordens'=>[[batida,tropa,X,Y]], 'fim'=>null]).
// Não gera eventos (são só para a tela).
const SIM_INF = 1000000000, SIM_MURO = 60;
const SIM_RECURSO = ['rancho' => 1, 'oficina' => 1, 'deposito' => 1, 'comando' => 1];
$SIM_R = null; $SIM_L = 0; $SIM_ORT = []; $SIM_DIA = [];

function sim_usaRegras(array $R): void {
  global $SIM_R, $SIM_L, $SIM_ORT, $SIM_DIA;
  $SIM_R = $R; $SIM_L = $L = $R['mapa'] + 2;
  $SIM_ORT = [-$L, 1, $L, -1];
  $SIM_DIA = [[1 - $L, -$L, 1], [$L + 1, $L, 1], [$L - 1, $L, -1], [-$L - 1, -$L, -1]];
}

function sim_mil($v): int { return (int)round(($v ?? 0) * 1000); }
function sim_nivel($n): int { global $SIM_R; return min(max((int)($n ?? 0), 1), $SIM_R['nivelMax']) - 1; }
function sim_casa(int $x, int $y): int { global $SIM_L; return (intdiv($y, 1000) + 1) * $SIM_L + intdiv($x, 1000) + 1; }
function sim_mistura(object $s, int $v): void { $s->h = ($s->h * 131 + $v) % 2147483647; }
function sim_raiz(int $n): int {
  if ($n < 2) return $n;
  $a = $n <= 4194304 ? 2048 : 94906266; $b = intdiv($a + intdiv($n, $a), 2);
  while ($b < $a) { $a = $b; $b = intdiv($a + intdiv($n, $a), 2); }
  return $a;
}
function sim_dist2(object $a, object $b): int { return ($a->x - $b->x) * ($a->x - $b->x) + ($a->y - $b->y) * ($a->y - $b->y); }
function sim_beirada2(object $o, object $t): int {
  $x = $t->x; $y = $t->y;
  $dx = $x < $o->x0 ? $o->x0 - $x : ($x > $o->x1 ? $x - $o->x1 : 0); $dy = $y < $o->y0 ? $o->y0 - $y : ($y > $o->y1 ? $y - $o->y1 : 0);
  return $dx * $dx + $dy * $dy;
}

function sim_cria(array $p): object {
  global $SIM_R, $SIM_L; $R = $SIM_R; $L = $SIM_L;
  $fim = $p['fim'] ?? null;
  $s = (object)[
    'batida' => 0, 'acabou' => '', 'obras' => [], 'tropas' => [], 'vivas' => [], 'ordens' => [], 'usadas' => [], 'derrubadas' => [], 'total' => 0, 'caidas' => 0, 'comando' => false,
    'niveis' => $p['niveis'] ?? [], 'atq' => (int)floor($p['atq'] ?? 0), 'def' => (int)floor($p['def'] ?? 0), 'sobra' => $p['tropas'] ?? null,
    'fila' => $p['ordens'] ?? null, 'prox' => 0, 'fim' => is_int($fim) && $fim >= 0 ? $fim : null, 'invalida' => false,
    'piso' => array_fill(0, $L * $L, 2), 'dono' => array_fill(0, $L * $L, -1), 'campos' => [], 'viz' => [], 'quedas' => [], 'muros' => 0, 'perto' => [], 'h' => 7, 'caiu' => false,
    'chefe' => $p['comandante'] ?? null, 'lider' => null, 'poderEm' => 0,
  ];
  for ($y = 1; $y <= $R['mapa']; $y++) for ($x = 1; $x <= $R['mapa']; $x++) $s->piso[$y * $L + $x] = 0;
  $obras = $p['obras'];
  usort($obras, fn($a, $b) => $a[0] <=> $b[0]);
  foreach ($obras as [$id, $tipo, $n, $x, $y]) {
    $r = $R['obras'][$tipo]; $i = sim_nivel($n); $l = $r['lado']; $k = count($s->obras); $muro = $tipo === 'muro';
    $s->obras[] = (object)[
      'id' => $id, 'tipo' => $tipo, 'nivel' => $n, 'x' => $x, 'y' => $y, 'lado' => $l, 'vida' => $r['vida'][$i], 'vidaMax' => $r['vida'][$i], 'alvo' => null,
      'x0' => $x * 1000, 'y0' => $y * 1000, 'x1' => ($x + $l) * 1000, 'y1' => ($y + $l) * 1000, 'cx' => $x * 1000 + $l * 500, 'cy' => $y * 1000 + $l * 500,
      'muro' => $muro, 'defesa' => !empty($r['dano']), 'recurso' => isset(SIM_RECURSO[$tipo]), 'mira' => null, 'pronto' => 0,
      'dano' => !empty($r['dano']) && $n > 0 ? intdiv($r['dano'][$i] * (100 + $s->def), 100) : 0,
      'cada' => $r['cada'] ?? 0, 'alc2' => sim_mil($r['alcance'] ?? 0) ** 2, 'min2' => sim_mil($r['minimo'] ?? 0) ** 2, 'area2' => sim_mil($r['area'] ?? 0) ** 2,
      'lento' => $r['lento'] ?? 0, 'lentoPor' => $r['lentoPor'] ?? 0,
    ];
    if ($muro) $s->muros++; else $s->total++;
    for ($b = 0; $b < $l; $b++) for ($a = 0; $a < $l; $a++) { $c = ($y + $b + 1) * $L + $x + $a + 1; $s->piso[$c] = $muro ? 1 : 2; $s->dono[$c] = $k; }
  }
  return $s;
}

function sim_podeSoltar(object $s, $X, $Y): bool {
  global $SIM_R, $SIM_L; $L = $SIM_L;
  $m = $SIM_R['mapa'] * 1000;
  if ($s->acabou !== '' || !is_int($X) || !is_int($Y) || $X < 0 || $Y < 0 || $X >= $m || $Y >= $m) return false;
  $c = sim_casa($X, $Y); $x = intdiv($X, 1000); $y = intdiv($Y, 1000); $b = $SIM_R['borda']; $f = $SIM_R['mapa'] - $b;
  if ($s->piso[$c] !== 0) return false;
  if ($x < $b || $y < $b || $x >= $f || $y >= $f) return true;
  for ($j = -$L; $j <= $L; $j += $L) for ($i = -1; $i <= 1; $i++) if ($s->piso[$c + $j + $i] === 2) return false;
  return true;
}

function sim_solta(object $s, $tipo, $X, $Y): ?object {
  global $SIM_R;
  if ($tipo === 'poder') return sim_usaPoder($s, $X, $Y);
  $eChefe = $s->chefe && $tipo === $s->chefe['tipo']; $r = $eChefe ? $SIM_R['comandantes'][$tipo] : (is_string($tipo) ? ($SIM_R['tropas'][$tipo] ?? null) : null);
  if (!$r || count($s->ordens) >= $SIM_R['ordensMax'] || ($eChefe ? $s->lider : $s->sobra !== null && !(($s->sobra[$tipo] ?? 0) > 0)) || !sim_podeSoltar($s, $X, $Y)) return null;
  $n = sim_nivel($eChefe ? $s->chefe['nivel'] : ($s->niveis[$tipo] ?? 0)); $alc = sim_mil($r['alcance']);
  $t = (object)[
    'id' => count($s->tropas) + 1, 'tipo' => $tipo, 'nivel' => $n + 1, 'x' => $X, 'y' => $Y, 'vida' => $r['vida'][$n], 'vidaMax' => $r['vida'][$n], 'alvo' => null, 'estado' => 'anda',
    'mira' => $r['mira'], 'dano' => intdiv($r['dano'][$n] * (100 + $s->atq), 100), 'vezes' => $r['vezes'] ?? [], 'cada' => $r['cada'], 'alc2' => $alc * $alc, 'meio2' => intdiv($alc, 2) ** 2,
    'passo' => $r['passo'], 'cura' => isset($r['cura']) ? $r['cura'][$n] : 0, 'area2' => sim_mil($r['area'] ?? 0) ** 2, 'pronto' => 0, 'lento' => 0, 'lentoAte' => 0, 'ob' => -1, 'bate' => -1, 'sem' => -1, 'amigo' => null, 'olha' => 0, 'casca' => 0, 'cascaAte' => 0,
  ];
  $s->tropas[] = $t; $s->vivas[] = $t; $s->ordens[] = [$s->batida, $tipo, $X, $Y];
  if ($eChefe) return $s->lider = $t;
  $s->usadas[$tipo] = ($s->usadas[$tipo] ?? 0) + 1;
  if ($s->sobra !== null) $s->sobra[$tipo]--;
  return $t;
}
function sim_podePoder(object $s): bool { return $s->acabou === '' && $s->lider && $s->lider->vida > 0 && $s->batida >= $s->poderEm; }
function sim_usaPoder(object $s, $X, $Y): ?object {
  global $SIM_R;
  if (!sim_podePoder($s) || $X !== 0 || $Y !== 0 || count($s->ordens) >= $SIM_R['ordensMax']) return null;
  $l = $s->lider; $p = $SIM_R['comandantes'][$l->tipo]['poder']; $v = $p['forca'][$l->nivel - 1]; $r2 = sim_mil($p['raio']) ** 2;
  $s->poderEm = $s->batida + $p['recarga']; $s->ordens[] = [$s->batida, 'poder', 0, 0]; sim_mistura($s, $s->batida * 8 + 4);
  if ($p['tipo'] === 'tinta') { foreach ($s->obras as $o) if ($o->vida > 0 && sim_beirada2($o, $l) <= $r2) sim_fere($s, $o, $v); }
  elseif ($p['tipo'] === 'fumaca') { foreach ($s->obras as $o) if ($o->dano && $o->vida > 0 && sim_beirada2($o, $l) <= $r2) { $o->pronto = max($o->pronto, $s->batida + $v); $o->mira = null; $o->alvo = null; } }
  else foreach ($s->vivas as $t) {
    if ($t->vida <= 0 || sim_dist2($t, $l) > $r2) continue;
    if ($p['tipo'] === 'casca') { $t->casca = $v; $t->cascaAte = $s->batida + $p['dura']; }
    elseif ($t->vida < $t->vidaMax) { $t->vida = min($t->vidaMax, $t->vida + $v); sim_mistura($s, $t->vida * 8 + 2); }
  }
  return $l;
}

// ---------- caminho: campo por alvo, preguiçoso e consertado quando algo cai
function sim_vizinhas(object $s, int $u): array {            // [casa que pode entrar em u => custo]
  global $SIM_ORT, $SIM_DIA;
  $P = $s->piso; $l = []; $k = $P[$u] === 1 ? 10 + SIM_MURO : 10;
  foreach ($SIM_ORT as $o) if (($P[$u + $o] ?? 2) !== 2) $l[$u + $o] = $k;
  if ($P[$u] === 0) foreach ($SIM_DIA as [$o, $a, $b]) if ($P[$u + $o] === 0 && $P[$u + $a] === 0 && $P[$u + $b] === 0) $l[$u + $o] = 14;
  return $s->viz[$u] = $l;
}
function sim_espalha(object $s, object $f, int $c): void {
  $d = $f->d; $B = $f->B; $n = $f->n; $semMuro = $f->semMuro; $P = $s->piso;
  $f->d = $f->B = null;                                      // sem outra referência, o PHP altera as listas no lugar
  for ($k = $f->k; $n > 0 && $k < $d[$c]; $k++) {
    if (!isset($B[$k])) continue;
    $b = $B[$k]; unset($B[$k]); $n -= count($b);
    foreach ($b as $u) {
      if ($d[$u] !== $k) continue;
      $x = $k === 0 && $P[$u] === 1 ? SIM_MURO : 0;
      foreach ($s->viz[$u] ?? sim_vizinhas($s, $u) as $v => $r) {
        $r += $k - $x;
        if ($r < $d[$v] && !($semMuro && $P[$v] === 1)) { $d[$v] = $r; $B[$r][] = $v; $n++; }
      }
    }
  }
  $f->d = $d; $f->B = $B; $f->n = $n; $f->k = $k;
}
function sim_contorno(object $o, int $m): array {
  global $SIM_L; $l = [];
  for ($b = 1 - $m; $b <= $o->lado + $m; $b++) for ($a = 1 - $m; $a <= $o->lado + $m; $a++) $l[] = ($o->y + $b) * $SIM_L + $o->x + $a;
  return $l;
}
function sim_campo(object $s, int $chave, bool $semMuro, int $c): object {
  global $SIM_L;
  $f = $s->campos[$chave] ?? null; $q = count($s->quedas);
  if (!$f) {
    $meta = $semMuro ? [$chave - 100000] : sim_contorno($s->obras[$chave], 0);
    $f = $s->campos[$chave] = (object)['d' => array_fill(0, $SIM_L * $SIM_L, SIM_INF), 'B' => [0 => $meta], 'n' => count($meta), 'k' => 0, 'q' => $q, 'prox' => [], 'semMuro' => $semMuro];
    foreach ($meta as $u) $f->d[$u] = 0;
  } elseif ($f->q < $q) {
    for (; $f->q < $q; $f->q++) foreach (sim_contorno($s->quedas[$f->q], 1) as $u) {
      $k = $f->d[$u];
      if ($k < SIM_INF) { $f->B[$k][] = $u; $f->n++; if ($k < $f->k) $f->k = $k; }
    }
    $f->prox = [];
  }
  if ($f->n > 0 && $f->k < $f->d[$c]) sim_espalha($s, $f, $c);
  return $f;
}
function sim_proxima(object $s, object $f, int $c): int {
  if (isset($f->prox[$c])) return $f->prox[$c];
  global $SIM_ORT, $SIM_DIA;
  $P = $s->piso; $m = SIM_INF; $n = -1;
  foreach ($SIM_ORT as $o) { $v = $c + $o; $d = $f->d[$v]; $k = $d + 10 + ($P[$v] === 1 && $d > 0 ? SIM_MURO : 0); if ($k < $m) { $m = $k; $n = $v; } }
  foreach ($SIM_DIA as [$o, $a, $b]) { $v = $c + $o; $k = $f->d[$v] + 14; if ($k < $m && $P[$v] === 0 && $P[$c + $a] === 0 && $P[$c + $b] === 0) { $m = $k; $n = $v; } }
  return $f->prox[$c] = $n;
}
function sim_anda(object $s, object $t, int $n): void {
  global $SIM_L;
  $dx = (($n % $SIM_L) - 1) * 1000 + 500 - $t->x; $dy = (intdiv($n, $SIM_L) - 1) * 1000 + 500 - $t->y;
  $p = $s->batida < $t->lentoAte ? intdiv($t->passo * (100 - $t->lento), 100) : $t->passo; $d = sim_raiz($dx * $dx + $dy * $dy);
  $t->estado = 'anda'; $t->bate = -1;
  if ($d <= $p) { $t->x += $dx; $t->y += $dy; return; }
  $t->x += intdiv($dx * $p, $d); $t->y += intdiv($dy * $p, $d); // intdiv corta para o zero, igual ao ±floor(|v|) do JS
}

// ---------- alvo
function sim_maisPerto(object $s, object $t, string $grupo): int {
  $fora = []; $c = sim_casa($t->x, $t->y);
  for (;;) {
    $m = -1; $md = SIM_INF * 1000;
    foreach ($s->obras as $i => $o) {
      if ($o->vida <= 0 || $o->muro || ($grupo !== '' && !$o->$grupo) || isset($fora[$i])) continue;
      $d = sim_beirada2($o, $t);
      if ($d < $md) { $md = $d; $m = $i; }
    }
    if ($m < 0 || $md <= $t->alc2 || sim_campo($s, $m, false, $c)->d[$c] < SIM_INF) return $m;
    $fora[$m] = 1;
  }
}
function sim_escolhe(object $s, object $t): int {
  if ($t->mira === 'defesa' || $t->mira === 'recurso') { $m = sim_maisPerto($s, $t, $t->mira); if ($m >= 0) return $m; }
  $m = sim_maisPerto($s, $t, '');
  return $t->mira === 'muro' && $m >= 0 && $s->muros > 0 ? sim_muroDoCaminho($s, $t, $m) : $m;
}
function sim_muroDoCaminho(object $s, object $t, int $m): int {
  global $SIM_L; $L = $SIM_L;
  $c0 = sim_casa($t->x, $t->y); $chave = $c0 * 1000 + $m;
  if (isset($s->perto[$chave])) return $s->perto[$chave];
  $f = sim_campo($s, $m, false, $c0); $rota = []; $r = $m; $md = SIM_INF;
  if ($f->d[$c0] < SIM_INF) {
    for ($c = $c0; $f->d[$c] > 0; $c = sim_proxima($s, $f, $c)) { if ($s->piso[$c] === 1) return $s->perto[$chave] = $s->dono[$c]; $rota[] = $c; }
    foreach ($rota as $c) {
      $cx = $c % $L - 1; $cy = intdiv($c, $L) - 1;
      foreach ($s->obras as $i => $o) {
        if (!$o->muro || $o->vida <= 0) continue;
        $dx = $o->x - $cx; $dy = $o->y - $cy; $d = $dx * $dx + $dy * $dy;
        if ($d < $md) { $md = $d; $r = $i; }
      }
    }
    if (sim_campo($s, $r, false, $c0)->d[$c0] >= SIM_INF) $r = $m;
  }
  return $s->perto[$chave] = $r;
}

// ---------- ações
function sim_bateNaObra(object $s, object $t, int $i): void {
  $o = $s->obras[$i]; $v = $t->vezes; $x = $o->muro ? ($v['muro'] ?? 1) : ($o->defesa ? ($v['defesa'] ?? 1) : ($o->recurso ? ($v['recurso'] ?? 1) : 1));
  sim_fere($s, $o, $t->dano * ($x ?: 1));
}
function sim_fere(object $s, object $o, int $dano): void {
  $o->vida = max(0, $o->vida - $dano);
  sim_mistura($s, $o->vida * 8 + 1);
  if ($o->vida > 0) return;
  foreach (sim_contorno($o, 0) as $c) { $s->piso[$c] = 0; $s->dono[$c] = -1; }
  foreach (sim_contorno($o, 1) as $c) unset($s->viz[$c]);
  $s->quedas[] = $o; $s->derrubadas[] = $o->id; $s->perto = [];
  if ($o->muro) $s->muros--; else $s->caidas++;
  if ($o->tipo === 'comando') $s->comando = true;
}
function sim_ataca(object $s, object $t): void {
  $b = $s->batida;                                           // (a tropa que só espera a próxima pancada já foi pulada em sim_passa, por velocidade)
  if ($t->ob < 0 || $s->obras[$t->ob]->vida <= 0) {
    if ($t->sem === count($s->quedas)) return;
    $t->ob = sim_escolhe($s, $t); $t->alvo = $t->ob < 0 ? null : $s->obras[$t->ob]->id;
    if ($t->ob < 0) { $t->sem = count($s->quedas); $t->estado = 'anda'; $t->bate = -1; return; }
  }
  $em = $t->ob;
  if (sim_beirada2($s->obras[$em], $t) > $t->alc2) {
    $c = sim_casa($t->x, $t->y); $n = sim_proxima($s, sim_campo($s, $em, false, $c), $c);
    if ($s->piso[$n] !== 1 || sim_beirada2($s->obras[$s->dono[$n]], $t) > $t->alc2) { sim_anda($s, $t, $n); return; }
    $em = $s->dono[$n];
  }
  $t->estado = 'bate'; $t->bate = $em;
  if ($b >= $t->pronto) { $t->pronto = $b + $t->cada; sim_bateNaObra($s, $t, $em); }
}
function sim_socorre(object $s, object $t): void {
  $b = $s->batida;
  $a = $t->amigo;
  if (!$a || $a->vida <= 0 || $b >= $t->olha) {
    $m1 = $m2 = SIM_INF * 1000; $a = $a2 = null; $x = $t->x; $y = $t->y;
    foreach ($s->vivas as $c) {
      if ($c === $t || $c->vida <= 0) continue;
      $d = ($c->x - $x) * ($c->x - $x) + ($c->y - $y) * ($c->y - $y);
      if ($c->vida < $c->vidaMax) { if ($d < $m1) { $m1 = $d; $a = $c; } } elseif (!$c->cura && $d < $m2) { $m2 = $d; $a2 = $c; }
    }
    $t->amigo = $a = $a ?? $a2; $t->alvo = $a ? $a->id : null; $t->olha = $b + 10;
  }
  $t->estado = 'anda';
  if (!$a) return;
  $ferido = $a->vida < $a->vidaMax;
  if (sim_dist2($a, $t) > ($ferido ? $t->alc2 : $t->meio2)) {
    $ca = sim_casa($a->x, $a->y); $c = sim_casa($t->x, $t->y);
    $n = $ca === $c ? -1 : sim_proxima($s, sim_campo($s, 100000 + $ca, true, $c), $c);
    if ($n >= 0) sim_anda($s, $t, $n);
    return;
  }
  if (!$ferido) return;
  $t->estado = 'bate';
  if ($b < $t->pronto) return;
  $t->pronto = $b + $t->cada; $t->olha = $t->pronto;
  foreach ($s->vivas as $c) if ($c->vida > 0 && $c->vida < $c->vidaMax && sim_dist2($c, $a) <= $t->area2) { $c->vida = min($c->vidaMax, $c->vida + $t->cura); sim_mistura($s, $c->vida * 8 + 2); }
}
function sim_defende(object $s, object $o): void {
  $b = $s->batida; $cx = $o->cx; $cy = $o->cy; $max = $o->alc2; $min = $o->min2;
  $a = $o->mira;
  if ($a) { $d = ($a->x - $cx) * ($a->x - $cx) + ($a->y - $cy) * ($a->y - $cy); if ($a->vida <= 0 || $d > $max || $d < $min) $a = null; }
  if (!$a) {
    $m = SIM_INF * 1000;
    foreach ($s->vivas as $t) {
      if ($t->vida <= 0) continue;
      $d = ($t->x - $cx) * ($t->x - $cx) + ($t->y - $cy) * ($t->y - $cy);
      if ($d <= $max && $d >= $min && $d < $m) { $m = $d; $a = $t; }
    }
    $o->mira = $a; $o->alvo = $a ? $a->id : null;
  }
  if (!$a) return;
  $o->pronto = $b + $o->cada;
  foreach ($o->area2 ? $s->vivas : [$a] as $t) {
    if ($t->vida <= 0 || ($o->area2 && sim_dist2($t, $a) > $o->area2)) continue;
    $t->vida = max(0, $t->vida - ($b < $t->cascaAte ? intdiv($o->dano * (100 - $t->casca), 100) : $o->dano));
    sim_mistura($s, $t->vida * 8 + 3);
    if ($o->lento) { $t->lento = $o->lento; $t->lentoAte = $b + $o->lentoPor; }
    if ($t->vida === 0) { $t->estado = 'caiu'; $s->caiu = true; }
  }
}

function sim_confere(object $s): string {
  global $SIM_R;
  if ($s->caidas >= $s->total) $s->acabou = 'tudo';
  elseif ($s->batida >= $SIM_R['duracao']) $s->acabou = 'tempo';
  elseif (!$s->vivas) {
    if ($s->fila !== null) $resta = $s->prox < count($s->fila);
    else $resta = $s->sobra === null || ($s->chefe && !$s->lider) || max(0, 0, ...array_values($s->sobra)) > 0;
    if (!$resta) $s->acabou = 'tropas';
  }
  return $s->acabou;
}
function sim_passa(object $s): object {
  if ($s->acabou !== '') return $s;
  while ($s->fila !== null && $s->prox < count($s->fila)) {
    $o = $s->fila[$s->prox] ?? null;
    $ok = is_array($o) && count($o) === 4 && array_is_list($o);
    if ($ok && is_int($o[0]) && $o[0] > $s->batida) break;
    if (!$ok || $o[0] !== $s->batida || !sim_solta($s, $o[1], $o[2], $o[3])) { $s->invalida = true; $s->acabou = 'invalida'; return $s; }
    $s->prox++;
  }
  if ($s->fim !== null && $s->batida >= $s->fim) { $s->acabou = 'rendicao'; return $s; }
  if (sim_confere($s) !== '') return $s;
  $b = $s->batida;
  foreach ($s->obras as $o) if ($o->dano && $o->vida > 0 && $b >= $o->pronto) sim_defende($s, $o);
  if ($s->caiu) { $s->vivas = array_values(array_filter($s->vivas, fn($t) => $t->vida > 0)); $s->caiu = false; }
  foreach ($s->vivas as $t) {
    if ($b < $t->pronto && $t->bate >= 0 && $s->obras[$t->bate]->vida > 0) continue;
    if ($t->mira === 'cura') sim_socorre($s, $t); else sim_ataca($s, $t);
  }
  $s->batida++;
  sim_confere($s);
  return $s;
}
function sim_resultado(object $s): array {
  global $SIM_R;
  $pct = $s->total ? intdiv(100 * $s->caidas, $s->total) : 0; $b = $SIM_R['bandeiras']; $h = $s->h;
  $mix = function (int $v) use (&$h) { $h = ($h * 131 + $v) % 2147483647; };
  $mix($s->batida);
  foreach ($s->tropas as $t) { $mix($t->x); $mix($t->y); $mix($t->vida); $mix($t->pronto); }
  foreach ($s->obras as $o) { $mix($o->vida); $mix($o->pronto); }
  return ['valida' => !$s->invalida, 'pct' => $pct, 'bandeiras' => ($pct >= $b['meia'] ? 1 : 0) + ($s->comando ? 1 : 0) + ($pct >= $b['tudo'] ? 1 : 0), 'batidas' => $s->batida, 'usadas' => $s->usadas, 'derrubadas' => $s->derrubadas, 'comando' => $s->comando, 'assinatura' => $h] + ($s->lider ? ['lider' => $s->lider->vida] : []);
}
function sim_roda(array $p): array {
  $p['ordens'] = is_array($p['ordens'] ?? null) ? $p['ordens'] : [];
  $s = sim_cria($p);
  while ($s->acabou === '') sim_passa($s);
  if ($s->invalida || $s->prox < count($s->fila)) return ['valida' => false, 'ordem' => $s->prox, 'pct' => 0, 'bandeiras' => 0, 'batidas' => $s->batida, 'usadas' => [], 'derrubadas' => [], 'comando' => false, 'assinatura' => 0];
  return sim_resultado($s);
}
