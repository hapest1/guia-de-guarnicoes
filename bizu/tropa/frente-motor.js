/* Motor do minijogo "Linha de Frente" (PLANO-GERAL, etapa C): só as regras, sem tela.
   Campo de 1080 x 1920 com 3 caminhos. Dois exércitos de bonecos, fictícios e iguais, se empurram até a bandeira do outro.
   Você escolhe o pelotão e o caminho: escudo vence arremessador, arremessador vence corredor, corredor vence escudo.
   Sem arma e sem sangue: quem perde o encontro senta, vê estrelinhas e volta para a base.
   O mesmo arquivo roda na página e nos testes (node), com sorteio por semente para dar sempre a mesma partida. */
var FRENTE=(function(){
'use strict';
// lado 0 = você (sobe a tela), lado 1 = o exército rival (desce a tela)
var FAIXAS=[180,540,900],MINHA=1400,RIVAL=330,DUR=75,PASSO=1/60,VAO=108,ALCANCE=118,LUTA=0.4,RECARGA=1.5,BANDEIRA=6;
var TIPOS={escudo:{v:130,nome:'Escudo'},arremessador:{v:165,nome:'Arremessador'},corredor:{v:250,nome:'Corredor'}},ORDEM=['escudo','arremessador','corredor'];
// VENCE[k] = o pelotão que k derruba; PERDE[k] = o pelotão que derruba k
var VENCE={escudo:'arremessador',arremessador:'corredor',corredor:'escudo'},PERDE={arremessador:'escudo',corredor:'arremessador',escudo:'corredor'};
var PTS={luta:30,igual:10,golpe:150,vitoria:1000,empate:300,bandeira:50};
function sorteio(s){return function(){s|=0;s=s+0x6D2B79F5|0;var t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
// reserva de pelotões: de 3 (soldado) a 6 (quem comanda 50 tropas ou mais)
function reserva(perfil){return Math.max(3,Math.min(6,3+Math.floor((+(perfil&&perfil.tropas)||0)/15)))}
// perfil = {muro: golpes que a sua bandeira aguenta, forca: % a mais nos pontos, tropas: quantas tropas comanda} (vem de TROPA.perfil)
// dif = força do exército rival (1 = normal; a guerra da semana vai trazer a força real do estado rival)
function cria(perfil,semente,dif){
  var b=Math.max(1,Math.round(perfil&&perfil.muro||6)),c=reserva(perfil);
  return {t:0,fim:'',pts:0,forca:Math.max(0,+(perfil&&perfil.forca)||0),band:[b,BANDEIRA],bandMax:[b,BANDEIRA],golpes:[0,0],en:[c,2],cap:[c,5],
    u:[],fx:[],id:0,venci:0,perdi:0,iguais:0,mandei:0,bonus:0,dif:Math.max(.5,Math.min(1.5,+dif||1)),pensa:1.2,rnd:sorteio(semente||1)};
}
function soma(s,base,x,y){var v=Math.round(base*(1+s.forca/100));s.pts+=v;s.fx.push({k:'pontos',x:x,y:y,t:s.t,v:v})}
// o pelotão da frente de cada lado num caminho
function frente(s,lado,f){var r=null,i,u;for(i=0;i<s.u.length;i++){u=s.u[i];if(u.lado===lado&&u.f===f&&(!r||(lado?u.y>r.y:u.y<r.y)))r=u}return r}
function entrada(lado){return lado?RIVAL+30:MINHA-30}
function livre(s,lado,f){var y=entrada(lado),i,u;for(i=0;i<s.u.length;i++){u=s.u[i];if(u.lado===lado&&u.f===f&&Math.abs(u.y-y)<VAO)return false}return true}
function poe(s,lado,f,k){
  if(s.fim||!(f>=0&&f<=2)||!TIPOS[k]||s.en[lado]<1||!livre(s,lado,f))return false;
  s.en[lado]-=1;s.u.push({id:++s.id,lado:lado,k:k,f:f,y:entrada(lado),ate:0,nasc:s.t});if(!lado)s.mandei++;return true;
}
// o rival ataca mais do que defende: recebe reforço mais rápido que você, mas só às vezes responde com o pelotão certo ao seu mais adiantado;
// no resto do tempo manda qualquer pelotão, de preferência por onde você não tem ninguém
function rival(s){
  if(s.en[1]<1)return;
  var f,a,alvo=null,vazios=[],x=s.rnd(),k,ff;
  for(f=0;f<3;f++){
    a=frente(s,0,f);
    if(a&&!s.u.some(function(u){return u.lado===1&&u.f===f&&VENCE[u.k]===a.k})&&(!alvo||a.y<alvo.y))alvo=a;
    if(!a)vazios.push(f);
  }
  if(alvo&&x<.3){ff=alvo.f;k=PERDE[alvo.k]}
  else if(alvo&&x<.42){ff=alvo.f;k=ORDEM[Math.floor(s.rnd()*3)]}
  else{if(!alvo&&s.en[1]<2&&s.t>4&&s.rnd()<.35)return;ff=vazios.length?vazios[Math.floor(s.rnd()*vazios.length)]:Math.floor(s.rnd()*3);k=ORDEM[Math.floor(s.rnd()*3)]}
  poe(s,1,ff,k);
}
function tira(s,u){var i=s.u.indexOf(u);if(i>=0)s.u.splice(i,1)}
function passo(s){
  if(s.fim)return;
  var dt=PASSO,i,j,u,o,a,b,f,y,lim;s.t+=dt;
  s.en[0]=Math.min(s.cap[0],s.en[0]+dt/RECARGA);
  // o reforço do rival acelera até o fim (a partida aperta)
  s.en[1]=Math.min(s.cap[1],s.en[1]+dt*s.dif/(1.27-.4*Math.min(1,s.t/DUR)));
  s.pensa-=dt;if(s.pensa<=0){s.pensa=.6;rival(s)}
  // marcha: ninguém atravessa o colega da frente; quem está num encontro fica parado
  for(i=0;i<s.u.length;i++){
    u=s.u[i];if(u.ate)continue;
    y=u.y+(u.lado?1:-1)*TIPOS[u.k].v*dt;
    for(j=0;j<s.u.length;j++){o=s.u[j];if(o===u||o.lado!==u.lado||o.f!==u.f)continue;
      if(u.lado?(o.y>u.y&&y>o.y-VAO):(o.y<u.y&&y<o.y+VAO))y=u.lado?Math.min(y,Math.max(u.y,o.y-VAO)):Math.max(y,Math.min(u.y,o.y+VAO))}
    u.y=y;
  }
  // encontro: os dois da frente param por um instante e o tipo decide
  for(f=0;f<3;f++){
    a=frente(s,0,f);b=frente(s,1,f);
    if(!a||!b||a.y-b.y>ALCANCE)continue;
    if(!a.ate||!b.ate){lim=Math.max(a.ate,b.ate)||s.t+LUTA;a.ate=b.ate=lim;continue}
    if(s.t<a.ate)continue;
    y=(a.y+b.y)/2;
    if(a.k===b.k){tira(s,a);tira(s,b);s.iguais++;s.fx.push({k:'cai',x:FAIXAS[f],y:a.y,t:s.t,lado:0},{k:'cai',x:FAIXAS[f],y:b.y,t:s.t,lado:1});soma(s,PTS.igual,FAIXAS[f],y)}
    else if(VENCE[a.k]===b.k){tira(s,b);a.ate=0;s.venci++;s.fx.push({k:'cai',x:FAIXAS[f],y:b.y,t:s.t,lado:1});soma(s,PTS.luta,FAIXAS[f],y)}
    else{tira(s,a);b.ate=0;s.perdi++;s.fx.push({k:'cai',x:FAIXAS[f],y:a.y,t:s.t,lado:0})}
  }
  // chegou à bandeira do outro: um golpe
  for(i=s.u.length-1;i>=0;i--){
    u=s.u[i];
    if(!u.lado&&u.y<=RIVAL){s.u.splice(i,1);s.band[1]--;s.golpes[0]++;s.fx.push({k:'golpe',x:FAIXAS[u.f],y:RIVAL,t:s.t,lado:1,f:u.f});soma(s,PTS.golpe,FAIXAS[u.f],RIVAL+150)}
    else if(u.lado&&u.y>=MINHA){s.u.splice(i,1);s.band[0]--;s.golpes[1]++;s.fx.push({k:'golpe',x:FAIXAS[u.f],y:MINHA,t:s.t,lado:0,f:u.f})}
  }
  for(i=s.fx.length-1;i>=0;i--)if(s.t-s.fx[i].t>1.2)s.fx.splice(i,1);
  // fim: bandeira derrubada, ou tempo esgotado (vence quem deu mais golpes na bandeira do outro; igual, quem ganhou mais encontros)
  if(s.band[1]<=0){s.band[1]=0;s.fim='venceu'}
  else if(s.band[0]<=0){s.band[0]=0;s.fim='perdeu'}
  else if(s.t>=DUR){i=s.golpes[0]-s.golpes[1]||s.venci-s.perdi;s.fim=i>0?'venceu':i<0?'perdeu':'empate'}
  if(s.fim){s.bonus=Math.round((s.fim==='venceu'?PTS.vitoria+s.band[0]*PTS.bandeira:s.fim==='empate'?PTS.empate:0)*(1+s.forca/100));s.pts+=s.bonus}
}
// você manda o pelotão k pelo caminho f (gasta 1 da reserva)
function manda(s,f,k){return poe(s,0,f,k)}
return {FAIXAS:FAIXAS,MINHA:MINHA,RIVAL:RIVAL,DUR:DUR,PASSO:PASSO,TIPOS:TIPOS,ORDEM:ORDEM,VENCE:VENCE,PERDE:PERDE,PTS:PTS,BANDEIRA:BANDEIRA,RECARGA:RECARGA,
  cria:cria,passo:passo,manda:manda,reserva:reserva,frente:frente,livre:livre};
})();
if(typeof module!=='undefined')module.exports=FRENTE;
