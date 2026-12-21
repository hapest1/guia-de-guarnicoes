/* Regras do jogo "Avante, Tropa!" (PLANO-GERAL, etapa A2). Uma fonte só: bizu/tropa.py cola este arquivo dentro de
   /tropa/ (index) e de /tropa/defesa. Tudo fica no aparelho (localStorage); nada daqui sai para servidor nem para o GA4. */
var TROPA=(function(){
'use strict';
// patente pela ordem de alistamento, em blocos de 300 (1–300 coronel ... 3.001–3.300 cabo; de 3.301 em diante, soldado)
var PAT=['Coronel','Tenente-coronel','Major','Capitão','1º tenente','2º tenente','Subtenente','1º sargento','2º sargento','3º sargento','Cabo'];
function patente(n){return PAT[Math.floor((n-1)/300)]||'Soldado'}
// vantagem de quem entrou primeiro, na mesma ordem das patentes: [tropas, % de força e de defesa]. Soldado (e quem ainda não tem número): 6 tropas, sem bônus.
var VANT=[[10,20],[9,18],[9,16],[8,14],[8,12],[8,10],[7,8],[7,6],[7,5],[7,4],[6,2]];
function vantagem(n){return (n>0&&VANT[Math.floor((n-1)/300)])||[6,0]}
// nível 1 a 30, ganho jogando: pontos para CHEGAR ao nível n (2: 20, 3: 50, 5: 140, 10: 540, 20: 2.090, 30: 4.640)
var NIVEL_MAX=30;
function limiar(n){return 20*(n-1)+5*(n-1)*(n-2)}
function nivel(pts){var n=1;while(n<NIVEL_MAX&&pts>=limiar(n+1))n++;return n}
// o nível dá, para qualquer patente, até +4 tropas e +20% de força e de defesa (no nível 30)
function doNivel(n){return [Math.floor((n-1)*4/(NIVEL_MAX-1)),Math.round((n-1)*20/(NIVEL_MAX-1))]}
// ordem = número de alistamento (0 se a pessoa não está na lista ou ainda aguarda cidade)
function perfil(ordem,pts){
  var v=vantagem(ordem),n=nivel(pts),b=doNivel(n),tropas=v[0]+b[0],bonus=v[1]+b[1];
  // muro: quantos golpes o quartel aguenta = tropas reforçadas pela defesa
  return {patente:ordem>0?patente(ordem):'',nivel:n,tropas:tropas,forca:bonus,defesa:bonus,muro:Math.round(tropas*(1+bonus/100))};
}
var CHAVE='tropa_jogo_v1',VALEM=3;
function dt(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
function hoje(){return dt(new Date())}
function le(){
  var J;try{J=JSON.parse(localStorage.getItem(CHAVE))||{}}catch(e){J={}}
  if(typeof J!=='object'||!J)J={};J.pts=+J.pts||0;J.seq=+J.seq||0;J.med=J.med||{};if(!J.dia||J.dia.d!==hoje())J.dia={d:hoje(),f:[]};
  var d=J.def;if(typeof d!=='object'||!d)d=J.def={};d.rec=+d.rec||0;d.tot=+d.tot||0;d.n=+d.n||0;if(d.d!==hoje()){d.d=hoje();d.n=0}
  return J;
}
function grava(J){try{localStorage.setItem(CHAVE,JSON.stringify(J))}catch(e){}}
// fim de uma partida de Defesa do Quartel. As 3 primeiras do dia valem pontos (5 por jogar + 5 se o quartel ficou de pé);
// depois é treino livre: não dá ponto, mas o recorde pessoal continua valendo.
function partida(J,pontos,defendeu){
  var d=J.def,antes=nivel(J.pts),r={valeu:false,ganhou:0,recorde:false,medalha:false,subiu:0};
  if(d.d!==hoje()){d.d=hoje();d.n=0}
  d.tot++;
  if(d.n<VALEM){d.n++;r.valeu=true;r.ganhou=5+(defendeu?5:0);J.pts+=r.ganhou}
  if(pontos>d.rec){d.rec=pontos;r.recorde=true}
  if(defendeu&&!J.med.defensor){J.med.defensor=hoje();r.medalha=true}
  if(nivel(J.pts)>antes)r.subiu=nivel(J.pts);
  return r;
}
return {PAT:PAT,patente:patente,vantagem:vantagem,nivel:nivel,limiar:limiar,doNivel:doNivel,perfil:perfil,NIVEL_MAX:NIVEL_MAX,VALEM:VALEM,dt:dt,hoje:hoje,le:le,grava:grava,partida:partida};
})();
if(typeof module!=='undefined')module.exports=TROPA;
