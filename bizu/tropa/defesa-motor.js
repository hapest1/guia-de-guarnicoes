/* Motor do minijogo "Defesa do Quartel" (PLANO-GERAL, etapa A2): só as regras, sem tela.
   Campo de 1080 x 1920; zumbis de desenho descem por 3 caminhos até o muro; o toque no caminho arremessa um objeto
   (saco de areia, coturno, panela do rancho, bexiga de tinta). Sem arma e sem sangue: zumbi acertado vira fumaça.
   O mesmo arquivo roda na página e nos testes (node), com sorteio por semente para dar sempre a mesma partida. */
var DEFESA=(function(){
'use strict';
var FAIXAS=[180,540,900],TOPO=230,MURO=1440,SAIDA=1470,VEL_OBJ=2400,DUR=90,ESPERA=0.22,PASSO=1/60;
var TIPOS={lento:{v:150,hp:1,pts:10,dano:1,r:70},rapido:{v:290,hp:1,pts:15,dano:1,r:58},grandao:{v:95,hp:3,pts:40,dano:2,r:100}};
var OBJ=['saco_areia','coturno','panela_rancho','bexiga_tinta'];
function sorteio(s){return function(){s|=0;s=s+0x6D2B79F5|0;var t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
// perfil = {muro: golpes que o quartel aguenta, forca: % a mais nos pontos} (vem de TROPA.perfil: patente + nível)
function cria(perfil,semente){
  var muro=Math.max(1,Math.round(perfil&&perfil.muro||6));
  return {t:0,fim:'',pts:0,combo:0,melhorCombo:0,muro:muro,muroMax:muro,forca:Math.max(0,+(perfil&&perfil.forca)||0),
    z:[],o:[],fx:[],prox:1,espera:[0,0,0],jogou:[-9,-9,-9],acertos:0,erros:0,derrotados:0,passaram:0,bonus:0,id:0,lances:0,rnd:sorteio(semente||1)};
}
// as ondas aceleram: um zumbi a cada 1,25 s no começo e a cada 0,4 s no fim; todos andam até 70% mais rápido.
// Depois de 12 s entram os rápidos (32%) e depois de 30 s os grandões (15%, aguentam 3 acertos e valem 2 golpes no muro).
function intervalo(t){return 1.25-0.85*Math.min(1,t/DUR)}
function ritmo(t){return 1+0.7*Math.min(1,t/DUR)}
function tipo(s){var x=s.rnd();if(s.t>30&&x<0.15)return 'grandao';if(s.t>12&&x>0.68)return 'rapido';return 'lento'}
function mult(combo){return 1+Math.min(4,Math.floor(combo/5))}
function soma(s,base,x,y){var v=Math.round(base*mult(s.combo)*(1+s.forca/100));s.pts+=v;s.fx.push({k:'pontos',x:x,y:y,t:s.t,v:v})}
function passo(s){
  if(s.fim)return;
  var dt=PASSO,i,j,z,o,alvo;s.t+=dt;
  for(i=0;i<3;i++)if(s.espera[i]>0)s.espera[i]-=dt;
  while(s.t>=s.prox){var k=tipo(s),f=Math.floor(s.rnd()*3);s.z.push({id:++s.id,k:k,f:f,y:TOPO,hp:TIPOS[k].hp,nasc:s.t});s.prox+=intervalo(s.t)}
  for(i=s.z.length-1;i>=0;i--){
    z=s.z[i];z.y+=TIPOS[z.k].v*ritmo(s.t)*dt;
    if(z.y>=MURO){s.z.splice(i,1);s.muro-=TIPOS[z.k].dano;s.passaram++;s.combo=0;s.fx.push({k:'batida',x:FAIXAS[z.f],y:MURO,t:s.t,f:z.f});
      if(s.muro<=0){s.muro=0;s.fim='caiu';return}}
  }
  for(i=s.o.length-1;i>=0;i--){
    o=s.o[i];o.y-=VEL_OBJ*dt;alvo=null;
    for(j=0;j<s.z.length;j++){z=s.z[j];if(z.f===o.f&&(!alvo||z.y>alvo.y))alvo=z}
    if(alvo&&o.y<=alvo.y+TIPOS[alvo.k].r*0.5){
      s.o.splice(i,1);s.acertos++;s.combo++;if(s.combo>s.melhorCombo)s.melhorCombo=s.combo;alvo.hp--;alvo.toc=s.t;
      if(alvo.hp<=0){s.z.splice(s.z.indexOf(alvo),1);s.derrotados++;s.fx.push({k:'fumaca',x:FAIXAS[alvo.f],y:alvo.y,t:s.t,g:alvo.k==='grandao'});soma(s,TIPOS[alvo.k].pts,FAIXAS[alvo.f],alvo.y)}
      else{s.fx.push({k:'toc',x:FAIXAS[alvo.f],y:alvo.y+40,t:s.t});soma(s,5,FAIXAS[alvo.f],alvo.y)}
    }else if(o.y<TOPO-60){s.o.splice(i,1);s.erros++;s.combo=0}
  }
  for(i=s.fx.length-1;i>=0;i--)if(s.t-s.fx[i].t>1.2)s.fx.splice(i,1);
  // tempo esgotado com o muro de pé: quartel defendido, e cada golpe que o muro ainda aguentava vale 20 pontos
  if(s.t>=DUR){s.fim='defendeu';s.bonus=s.muro*20;s.pts+=s.bonus}
}
function toque(s,f){
  if(s.fim||f<0||f>2||s.espera[f]>0)return false;
  s.espera[f]=ESPERA;s.jogou[f]=s.t;s.o.push({f:f,y:SAIDA,k:OBJ[s.lances++%OBJ.length],t:s.t});return true;
}
return {FAIXAS:FAIXAS,TOPO:TOPO,MURO:MURO,SAIDA:SAIDA,DUR:DUR,PASSO:PASSO,TIPOS:TIPOS,OBJ:OBJ,cria:cria,passo:passo,toque:toque,mult:mult};
})();
if(typeof module!=='undefined')module.exports=DEFESA;
