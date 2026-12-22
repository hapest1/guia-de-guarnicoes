/* Avatar do "Avante, Tropa!" (PLANO-GERAL, etapa A3). Uma fonte só: bizu/tropa.py cola este arquivo dentro de
   /tropa/ (index), de /tropa/defesa e de /tropa/frente. O visual escolhido fica no aparelho (J.av, junto dos pontos); nada daqui sai
   para servidor nem para o GA4. As cores são trocadas por código em cima da arte do soldado (dq-soldado-*.webp),
   com uma máscara por pose (av-*.png, feita por bizu/tropa_mascara.py): cada ponto da máscara diz
   se ali é 1 pele, 2 cabelo, 3 farda escura, 4 farda clara ou 5 boina (valor do cinza = parte x 50). */
var TROPA_AV=(function(){
'use strict';
// item: [id, nome, cor (null = a cor da arte), 2ª cor (só farda: a parte clara), requisito, cor do botão]
// requisito: 0 = livre desde o começo; {n: nível}; {m: medalha}. Pele e cabelo são sempre livres.
var PARTES=[['p','pele','Pele'],['c','cabelo','Cabelo'],['f','farda','Farda'],['b','boina','Boina'],['m','moldura','Moldura']];
var ITENS={
 p:[['p1','Tom 1','#ffe0c2'],['p2','Tom 2','#f3c9a0'],['p0','Tom 3',null,null,0,'#f9b66e'],['p4','Tom 4','#c68642'],['p5','Tom 5','#8d5524'],['p6','Tom 6','#5a3418']],
 c:[['c1','Preto','#1c1c1c'],['c2','Castanho-escuro','#3b2314'],['c0','Castanho',null,null,0,'#5a3a14'],['c4','Loiro','#d9a441'],['c5','Ruivo','#b5462a'],['c6','Grisalho','#9a9a9a']],
 f:[['f0','Mata',null,null,0,'#494c15','#998835'],['f1','Caatinga','#8a7446','#d8c48e',{n:2}],['f2','Cerrado','#6b4a2b','#c79a5b',{n:4}],['f3','Pantanal','#3d5a3a','#c9c2a0',{n:6}],
    ['f4','Urbano','#5c6670','#aab3bb',{n:9}],['f5','Noturno','#27364f','#6f86a8',{n:12}],['f6','Serra','#4a3f5c','#a79bbd',{n:16}]],
 b:[['b0','Verde',null,null,0,'#536a21'],['b1','Preta','#2a2a2a',null,{m:'boina'}],['b2','Azul','#274690',null,{n:3}],['b3','Vinho','#7a1f2b',null,{n:5}],
    ['b4','Areia','#c8b27a',null,{n:7}],['b5','Cinza','#7d8790',null,{n:10}],['b6','Laranja','#d9772b',null,{n:14}]],
 m:[['m0','Sem moldura',null],['m1','Dourada','#ffcd46',null,{m:'moldura'}],['m2','Verde','#86c552',null,{n:8}],['m3','Prateada','#c9d1d6',null,{n:15}],
    ['m4','Azul','#4da3e8',null,{n:20}],['m5','Vermelha','#e8553d',null,{n:30}]]
};
var MED_TXT={boina:'3 dias seguidos',moldura:'7 dias seguidos'};
function item(parte,id){var l=ITENS[parte];for(var i=0;i<l.length;i++)if(l[i][0]===id)return l[i];return null}
function nivelDe(J){return typeof TROPA!=='undefined'?TROPA.nivel(+J.pts||0):1}
function livre(it,J){var r=it[4];if(!r)return true;if(r.n)return nivelDe(J)>=r.n;return !!(J.med&&J.med[r.m])}
// texto curto do que falta para abrir o item: "Nível 4", "3 dias seguidos"
function falta(it){var r=it[4];return !r?'':r.n?'Nível '+r.n:MED_TXT[r.m]}
// visual que vale agora: o escolhido, se existir e estiver aberto; senão o do começo.
// Quem ganhou a moldura (7 dias) e nunca escolheu outra fica com a dourada, como já era antes do avatar.
function visual(J){
  var a=(J&&typeof J.av==='object'&&J.av)||{},v={};
  PARTES.forEach(function(p){var k=p[0],it=a[k]?item(k,a[k]):null;v[k]=it&&livre(it,J)?it[0]:ITENS[k].filter(function(x){return x[2]===null})[0][0]});
  if(!a.m&&J&&J.med&&J.med.moldura)v.m='m1';
  return v;
}
// cores para pintar a arte: {1: pele, 2: cabelo, 3: farda escura, 4: farda clara, 5: boina}; null = fica como está
function cores(v){var f=item('f',v.f);return {1:item('p',v.p)[2],2:item('c',v.c)[2],3:f[2],4:f[2]?f[3]:null,5:item('b',v.b)[2]}}
function moldura(v){return item('m',v.m)[2]}
// o próximo item que abre com o nível (para avisar na página)
function proximo(J){
  var n=nivelDe(J),m=null;
  PARTES.forEach(function(p){ITENS[p[0]].forEach(function(it){var r=it[4];if(r&&r.n&&r.n>n&&(!m||r.n<m.n))m={n:r.n,nome:rotulo(p,it)}})});
  return m;
}
// itens que abrem exatamente no nível n (para avisar quando a pessoa sobe de nível)
function abreNo(n){var l=[];PARTES.forEach(function(p){ITENS[p[0]].forEach(function(it){if(it[4]&&it[4].n===n)l.push(rotulo(p,it))})});return l}
// "farda Caatinga", "boina azul", "moldura verde"
function rotulo(p,it){return p[0]==='f'?'farda '+it[1]:p[2].toLowerCase()+' '+it[1].toLowerCase()}
function rgb(h){return [parseInt(h.substr(1,2),16),parseInt(h.substr(3,2),16),parseInt(h.substr(5,2),16)]}
// claridade de referência de cada parte na arte: abaixo dela a cor nova escurece (sombra), acima clareia (brilho)
var REF={1:.72,2:.20,3:.34,4:.50,5:.34};
// devolve uma tela com a arte pintada, ou null se não há o que pintar ou se o navegador não deixa ler a imagem
// (aí quem chama usa a arte como está)
function pinta(im,ma,cs){
  try{
    var T={},tem=false,k;for(k in cs)if(cs[k]){T[k]=rgb(cs[k]);tem=true}
    if(!tem||!im||!ma)return null;
    var w=im.naturalWidth||im.width,h=im.naturalHeight||im.height,c=document.createElement('canvas'),m=document.createElement('canvas');
    c.width=m.width=w;c.height=m.height=h;
    var x=c.getContext('2d',{willReadFrequently:true}),mx=m.getContext('2d',{willReadFrequently:true});
    x.drawImage(im,0,0,w,h);mx.drawImage(ma,0,0,w,h);
    var d=x.getImageData(0,0,w,h),p=d.data,q=mx.getImageData(0,0,w,h).data,n=0,i,t,y,r,f,g;
    // confere a leitura: o canto é vazio e a máscara tem um tanto de pele. Se não bater, a leitura foi embaralhada pelo navegador.
    if(p[3]!==0||q[0]>20)return null;
    for(i=0;i<q.length;i+=4)if(q[i]>25&&q[i]<75)n++;
    if(n<w*h*.005||n>w*h*.2)return null;
    for(i=0;i<p.length;i+=4){
      k=Math.round(q[i]/50);t=T[k];if(!t||p[i+3]<8)continue;
      r=REF[k];y=(.299*p[i]+.587*p[i+1]+.114*p[i+2])/255;
      f=y<r?y/r:1;g=y>r?(y-r)/(1-r)*.6:0;
      p[i]=t[0]*f+(255-t[0])*g;p[i+1]=t[1]*f+(255-t[1])*g;p[i+2]=t[2]*f+(255-t[2])*g;
    }
    x.putImageData(d,0,0);return c;
  }catch(e){return null}
}
return {PARTES:PARTES,ITENS:ITENS,item:item,livre:livre,falta:falta,visual:visual,cores:cores,moldura:moldura,proximo:proximo,abreNo:abreNo,rotulo:rotulo,pinta:pinta,CORTE:[108,44,168,336]};
})();
if(typeof module!=='undefined')module.exports=TROPA_AV;
