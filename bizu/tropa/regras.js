/* Regras do jogo "Avante, Tropa!" (PLANO-GERAL, etapas A2 e B). Uma fonte só: bizu/tropa.py cola este arquivo dentro de
   /tropa/ (index), de /tropa/defesa e de /tropa/frente. Desde a etapa B o progresso é da conta e quem decide é o servidor (/tropa/api.php, com
   as mesmas regras); aqui ficam as contas para a tela e a cópia guardada no aparelho. Nada daqui vai para o GA4. */
var TROPA=(function(){
'use strict';
// patente pela ordem de alistamento de quem comentou a cidade, em blocos de 300 (1–300 coronel ... 3.001–3.300 cabo; de 3.301 em diante, soldado).
// Quem só segue o perfil, quem ainda não tem cidade e quem criou conta sem estar na lista não tem número (ordem 0): é soldado.
var PAT=['Coronel','Tenente-coronel','Major','Capitão','1º tenente','2º tenente','Subtenente','1º sargento','2º sargento','3º sargento','Cabo'];
function patente(n){return PAT[Math.floor((n-1)/300)]||'Soldado'}
// vantagem de quem entrou primeiro, na mesma ordem das patentes (escala aprovada em 21/12/2026):
// [força, tropas que comanda, golpes que o muro aguenta, bônus em %]. Força e tropas aparecem na ficha e valem na guerra (etapa C);
// muro e bônus valem na Defesa do Quartel. Soldado (e quem não tem número): 3, 3, muro 6, sem bônus.
var VANT=[[20,60,12,40],[18,50,11,35],[16,42,10,30],[14,35,10,25],[12,28,9,20],[11,22,9,17],[9,16,8,14],[8,12,8,11],[7,9,7,8],[6,7,7,6],[5,5,7,3]];
function vantagem(n){return (n>0&&VANT[Math.floor((n-1)/300)])||[3,3,6,0]}
// nível 1 a 30, ganho jogando: pontos para CHEGAR ao nível n (2: 20, 3: 50, 5: 140, 10: 540, 20: 2.090, 30: 4.640)
var NIVEL_MAX=30;
function limiar(n){return 20*(n-1)+5*(n-1)*(n-2)}
function nivel(pts){var n=1;while(n<NIVEL_MAX&&pts>=limiar(n+1))n++;return n}
// o nível dá, para qualquer patente, até +4 golpes de muro e +20% de bônus (no nível 30)
function doNivel(n){return [Math.floor((n-1)*4/(NIVEL_MAX-1)),Math.round((n-1)*20/(NIVEL_MAX-1))]}
// ordem = número de alistamento (0 = sem número: soldado)
function perfil(ordem,pts){
  var v=vantagem(ordem),n=nivel(pts),b=doNivel(n),bonus=v[3]+b[1];
  // poder = a Força da ficha; forca e defesa = o bônus em %, como o motor do minijogo espera
  return {patente:ordem>0?patente(ordem):'Soldado',nivel:n,poder:v[0],tropas:v[1],muro:v[2]+b[0],bonus:bonus,forca:bonus,defesa:bonus};
}
var CHAVE='tropa_jogo_v1',VALEM=3;
function dt(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
// o dia do jogo é o do servidor (horário de Brasília), não o do relógio do aparelho: acerta() recebe a hora do servidor
var DESVIO=0;
function acerta(ms){if(ms>0)DESVIO=ms-Date.now()}
function agora(){return Date.now()+DESVIO}
function dia(n){return new Date(Date.now()+DESVIO-108e5+n*864e5).toISOString().slice(0,10)}
function hoje(){return dia(0)}
function ontem(){return dia(-1)}
function le(){
  var J;try{J=JSON.parse(localStorage.getItem(CHAVE))||{}}catch(e){J={}}
  if(typeof J!=='object'||!J)J={};J.pts=+J.pts||0;J.seq=+J.seq||0;J.med=J.med||{};if(!J.dia||J.dia.d!==hoje())J.dia={d:hoje(),f:[]};
  // def = Defesa do Quartel, fre = Linha de Frente: recorde, partidas jogadas e quantas já valeram pontos hoje
  ['def','fre'].forEach(function(k){var d=J[k];if(typeof d!=='object'||!d)d=J[k]={};d.rec=+d.rec||0;d.tot=+d.tot||0;d.n=+d.n||0;if(d.d!==hoje()){d.d=hoje();d.n=0}});
  J.fre.vit=+J.fre.vit||0;
  return J;
}
function grava(J){try{localStorage.setItem(CHAVE,JSON.stringify(J))}catch(e){}}
// fim de uma partida de minijogo (jogo: 'def' Defesa do Quartel, que é o padrão, ou 'fre' Linha de Frente). Em cada minijogo,
// as 3 primeiras do dia valem pontos (5 por jogar + 5 por vencer); depois é treino livre: não dá ponto, mas o recorde pessoal continua valendo.
function partida(J,pontos,defendeu,jogo){
  var fre=jogo==='fre',d=fre?J.fre:J.def,m=fre?'frente':'defensor',antes=nivel(J.pts),r={valeu:false,ganhou:0,recorde:false,medalha:false,subiu:0};
  if(d.d!==hoje()){d.d=hoje();d.n=0}
  d.tot++;if(fre&&defendeu)d.vit++;
  if(d.n<VALEM){d.n++;r.valeu=true;r.ganhou=5+(defendeu?5:0);J.pts+=r.ganhou}
  if(pontos>d.rec){d.rec=pontos;r.recorde=true}
  if(defendeu&&!J.med[m]){J.med[m]=hoje();r.medalha=true}
  if(nivel(J.pts)>antes)r.subiu=nivel(J.pts);
  return r;
}
return {PAT:PAT,patente:patente,vantagem:vantagem,nivel:nivel,limiar:limiar,doNivel:doNivel,perfil:perfil,NIVEL_MAX:NIVEL_MAX,VALEM:VALEM,dt:dt,hoje:hoje,ontem:ontem,acerta:acerta,agora:agora,le:le,grava:grava,partida:partida};
})();
if(typeof module!=='undefined')module.exports=TROPA;
