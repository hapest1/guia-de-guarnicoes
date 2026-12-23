/* Conta do jogo "Avante, Tropa!" (PLANO-GERAL, etapa B). bizu/tropa.py cola este arquivo dentro de /tropa/, de /tropa/defesa e de /tropa/frente.
   A conta vive no servidor (/tropa/api.php). Neste aparelho ficam só o código da sessão e uma cópia do que o servidor
   respondeu (tropa_conta_v1), para a página abrir sem esperar. A senha nunca é guardada aqui. Nada disso vai para o GA4. */
var TROPA_CONTA=(function(){
'use strict';
var CH='tropa_conta_v1',APP=!!window.GG_APP||location.protocol==='capacitor:',URL=(APP?'https://bizudatropa.com/tropa/':'')+'api.php?a=',pend=0,fila=Promise.resolve();
var REDE={ok:false,erro:'rede',msg:'Sem conexão. Confira a internet e tente de novo.'};
function le(){try{var x=JSON.parse(localStorage.getItem(CH));return x&&typeof x==='object'&&x.t?x:null}catch(e){return null}}
// o progresso que o jogo usa (tropa_jogo_v1) passa a ser cópia do que está na conta
function espelha(c){
  if(!c)return;TROPA.acerta(c.agora);
  if((c.estado==='ativa'||c.estado==='dono')&&c.prog){var J=JSON.parse(JSON.stringify(c.prog));J.c=1;J.eu=c.arroba;TROPA.grava(J)}
}
function sai(){try{localStorage.removeItem(CH);localStorage.removeItem('tropa_jogo_v1');localStorage.removeItem('tropa_tarefa_v1')}catch(e){}}
// tarefa do episódio: true só na primeira vez em que este aparelho vê a tarefa daquele episódio cumprida (para contar uma vez só)
function cumpriu(c){var t=c&&c.tarefa;if(!t||!t.feito)return false;try{if(+localStorage.getItem('tropa_tarefa_v1')===t.ep)return false;localStorage.setItem('tropa_tarefa_v1',t.ep)}catch(e){return false}return true}
function guarda(r,vez){
  if(r.erro==='sessao'){sai();return}
  // com outros pedidos na fila, a resposta deste já está velha: a do último é a que vale
  if(!r.conta||(!r.tok&&pend>vez))return;
  var s=le()||{};if(r.tok)s.t=r.tok;if(!s.t)return;s.c=r.conta;
  try{localStorage.setItem(CH,JSON.stringify(s))}catch(e){}
  espelha(s.c);
}
function pede(a,d,vez){
  d=d||{};var s=le();if(s&&!d.tok)d.tok=s.t;
  return fetch(URL+a,{method:'POST',headers:{'Content-Type':'text/plain'},body:JSON.stringify(d),cache:'no-store',keepalive:true})
    .then(function(r){return r.json()}).then(function(r){return r&&typeof r==='object'?r:REDE},function(){return REDE})
    .then(function(r){guarda(r,vez);return r});
}
// pedido solto (criar, entrar, confirmar...)
function api(a,d){return pede(a,d,0)}
// pedido do jogo: um de cada vez, na ordem em que a pessoa tocou
function manda(a,d){pend++;var p=fila.then(function(){return pede(a,d,1)});fila=p.then(function(){pend--},function(){pend--});return p}
return {le:le,api:api,manda:manda,sai:sai,cumpriu:cumpriu,pend:function(){return pend},APP:APP};
})();
