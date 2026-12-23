/* A base do jogador (redesenho de 23/12/2026): o cenário da tela principal, desenhado em SVG por código e com a arte que o jogo já tem
   (muro, soldado). A construção muda com o nível: é só visual, não dá força. Sem símbolo oficial: a bandeira é verde com uma estrela. */
var TROPA_CENA=(function(){
'use strict';
var T='#14160f',ETAPAS=[[1,'Acampamento'],[4,'Alojamento'],[8,'Quartel'],[14,'Quartel com torres'],[20,'Fortaleza']];
function etapa(nv){for(var i=ETAPAS.length;i--;)if(nv>=ETAPAS[i][0])return i;return 0}
// peças: retângulo, telhado, janela, porta, bandeira e torre; y é a linha do chão da peça
function r(x,y,w,h,c,k){return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"'+(k?' rx="'+k+'"':'')+'/>'}
function bloco(x,y,w,h,c,s){return '<g stroke="'+T+'" stroke-width="4" stroke-linejoin="round">'+r(x,y-h,w,h,c)+'</g>'+r(x+w-13,y-h+2,11,h-4,s)+r(x+2,y-12,w-4,10,s)}
function agua(x,y,w,h,b){return '<path d="M'+(x-b)+' '+y+'L'+(x+h*.7)+' '+(y-h)+'H'+(x+w-h*.7)+'L'+(x+w+b)+' '+y+'Z" fill="#4c8a3f" stroke="'+T+'" stroke-width="4" stroke-linejoin="round"/><path d="M'+(x-b+14)+' '+(y-6)+'H'+(x+w+b-14)+'" stroke="#2c5a37" stroke-width="7"/>'}
function jan(x,y,w,h){return '<g stroke="'+T+'" stroke-width="3">'+r(x,y,w,h,'#ffe28a',2)+'<path d="M'+(x+w/2)+' '+y+'v'+h+'M'+x+' '+(y+h/2)+'h'+w+'" stroke-width="2"/></g>'}
function porta(x,y,w,h){return '<path d="M'+x+' '+y+'v-'+(h-w/2)+'a'+w/2+' '+w/2+' 0 0 1 '+w+' 0v'+(h-w/2)+'z" fill="#2c5a37" stroke="'+T+'" stroke-width="4"/><path d="M'+(x+w/2)+' '+y+'v-'+h+'" stroke="'+T+'" stroke-width="2.5"/><circle cx="'+(x+w/2-6)+'" cy="'+(y-h*.4)+'" r="2.4" fill="#ffcd46"/><circle cx="'+(x+w/2+6)+'" cy="'+(y-h*.4)+'" r="2.4" fill="#ffcd46"/>'}
function estrela(x,y,s){return '<path transform="translate('+x+' '+y+') scale('+s+')" d="M0-10l2.9 6.3 6.9.8-5.1 4.7 1.4 6.8L0 5.2l-6.1 3.4 1.4-6.8-5.1-4.7 6.9-.8z" fill="#ffcd46" stroke="'+T+'" stroke-width="'+(2.2/s).toFixed(2)+'" stroke-linejoin="round"/>'}
var calmo=!!(window.matchMedia&&matchMedia('(prefers-reduced-motion:reduce)').matches);
function band(x,y,h,s){
  var a='M0 0C10-5 18 5 30 0S46-3 50 0V26C44 23 40 29 30 26S10 21 0 26Z',b='M0 0C10 5 18-5 30 0S46 4 50 0V26C44 30 40 22 30 26S10 31 0 26Z';
  return '<path d="M'+x+' '+y+'v-'+h+'" stroke="'+T+'" stroke-width="7" stroke-linecap="round"/><path d="M'+x+' '+y+'v-'+h+'" stroke="#e9e2cb" stroke-width="3" stroke-linecap="round"/><circle cx="'+x+'" cy="'+(y-h-3)+'" r="4.5" fill="#ffcd46" stroke="'+T+'" stroke-width="2.5"/><g transform="translate('+(x+3)+' '+(y-h+4)+') scale('+(s||1)+')"><path d="'+a+'" fill="#2f8f46" stroke="'+T+'" stroke-width="3" stroke-linejoin="round">'+(calmo?'':'<animate attributeName="d" dur="2.2s" repeatCount="indefinite" values="'+a+';'+b+';'+a+'"/>')+'</path>'+estrela(24,14,.75)+'</g>';
}
function ameia(x,y,w,c,n){var s='',p=w/(n*2-1);for(var i=0;i<n;i++)s+='<rect x="'+(x+i*2*p).toFixed(1)+'" y="'+(y-12)+'" width="'+p.toFixed(1)+'" height="14" fill="'+c+'" stroke="'+T+'" stroke-width="3.5" stroke-linejoin="round"/>';return s}
function torre(x,y,w,h,f){return bloco(x,y,w,h,'#ecd9a8','#d2ba80')+jan(x+w/2-8,y-h+26,16,20)+'<path d="M'+(x-9)+' '+(y-h)+'L'+(x+w/2)+' '+(y-h-34)+'L'+(x+w+9)+' '+(y-h)+'Z" fill="#4c8a3f" stroke="'+T+'" stroke-width="4" stroke-linejoin="round"/>'+(f?band(x+w/2,y-h-30,30,.6):'')}
function placa(x,y,w){return '<g stroke="'+T+'" stroke-width="3.5">'+r(x-w/2,y-11,w,22,'#2c5a37',5)+'</g>'+estrela(x-w/2+16,y,.7)+estrela(x,y,.7)+estrela(x+w/2-16,y,.7)}
var DES=[
 function(){var t=function(x,k,c,s){return '<g transform="translate('+x+' 190) scale('+k+')"><path d="M-78 0L-12-92H24L82 0Z" fill="'+c+'" stroke="'+T+'" stroke-width="4" stroke-linejoin="round"/><path d="M24-92L82 0H40Z" fill="'+s+'"/><path d="M-26 0L-3-66L22 0Z" fill="#1f3d26" stroke="'+T+'" stroke-width="4" stroke-linejoin="round"/><path d="M-3-66L-20 0H-26Z" fill="#8fb35a"/></g>'};
  return band(180,150,120,1.15)+t(82,.82,'#6f8f45','#567335')+t(288,.82,'#6f8f45','#567335')+t(180,1.12,'#7fa14f','#61803c')},
 function(){return band(286,128,96,1.1)+bloco(66,190,228,82,'#ecd9a8','#d2ba80')+agua(66,110,228,46,14)+jan(88,128,34,30)+jan(238,128,34,30)+porta(158,190,44,66)+placa(180,92,96)},
 function(){return band(180,52,64,1.15)+bloco(20,190,320,84,'#ecd9a8','#d2ba80')+agua(20,108,320,28,10)+bloco(112,190,136,128,'#f4e5bd','#dcc791')+agua(112,64,136,34,12)+jan(38,130,26,30)+jan(74,130,26,30)+jan(260,130,26,30)+jan(296,130,26,30)+jan(126,78,28,28)+jan(206,78,28,28)+'<g stroke="'+T+'" stroke-width="3.5">'+r(162,80,36,24,'#2c5a37',5)+'</g>'+estrela(180,92,.85)+porta(156,190,48,66)},
 function(){return band(180,40,64,1.12)+bloco(40,190,280,86,'#ecd9a8','#d2ba80')+agua(40,106,280,28,4)+bloco(112,190,136,138,'#f4e5bd','#dcc791')+agua(112,54,136,34,12)+torre(6,190,54,128,true)+torre(300,190,54,128,true)+jan(74,128,28,32)+jan(258,128,28,32)+jan(126,68,28,28)+jan(206,68,28,28)+placa(180,112,108)+porta(156,190,48,64)},
 function(){var c='#d9d2bd',s='#b9b196',t=function(x,h){return bloco(x,190,62,h,c,s)+ameia(x-5,190-h,72,c,4)+jan(x+22,190-h+24,18,24)};
  return band(180,34,46,1.1)+bloco(50,190,260,94,c,s)+ameia(66,96,228,c,9)+bloco(118,190,124,146,'#e8e1cc','#c9c1a8')+ameia(112,44,136,'#e8e1cc',6)+t(2,132)+t(296,132)+band(33,48,30,.62)+band(327,48,30,.62)+jan(80,122,26,32)+jan(254,122,26,32)+jan(134,64,26,28)+jan(200,64,26,28)+placa(180,110,104)+'<path d="M118 126H242" stroke="#ffcd46" stroke-width="5"/>'+porta(152,190,56,58)}
];
function base(i){return '<svg viewBox="-24 -34 408 226" aria-hidden="true" focusable="false">'+DES[i]()+'</svg>'}
function arvore(x,k,p){return '<g transform="translate('+x+' 0) scale('+k+')">'+(p?'<path d="M-5 0v-18h10V0z" fill="#7a4a25" stroke="'+T+'" stroke-width="3"/><path d="M0-92L30-44H18L36-14H-36L-18-44H-30Z" fill="#2f7a3c" stroke="'+T+'" stroke-width="3.5" stroke-linejoin="round"/><path d="M0-92L30-44H18L36-14H8Z" fill="#256231" opacity=".7"/>':'<path d="M-6 0v-30H6V0z" fill="#7a4a25" stroke="'+T+'" stroke-width="3"/><path d="M-32-40C-44-58-28-78-14-76C-8-94 20-92 22-76C40-76 42-50 30-40C20-28-20-28-32-40Z" fill="#4f9a3e" stroke="'+T+'" stroke-width="3.5" stroke-linejoin="round"/><path d="M-20-58C-16-68-6-70 0-66" stroke="#86c552" stroke-width="4" fill="none" stroke-linecap="round"/>')+'</g>'}
// lugares da tropa em forma, dos mais perto do portão para fora: [x, y, tamanho], em unidades do cenário, a partir do horizonte
var LUG=[];[[66,84,.72],[104,84,.72],[142,84,.72],[78,58,.58],[110,58,.58],[142,58,.58],[90,38,.46],[116,38,.46],[142,38,.46]].forEach(function(l){LUG.push([-l[0],l[1],l[2]],l)});
var R=null,FAIXA=108;
// o cenário inteiro mede pela unidade --u: cabe no celular pequeno e cresce no computador, sempre com o portão no centro
function mede(){
  if(!R)return;var w=R.clientWidth,h=R.clientHeight,d=R.parentNode.querySelector('.doca'),livre=h-(d?d.offsetHeight:0),u;if(!w||!h)return;
  u=Math.max(.5,Math.min(w/390,livre/392,1.5));var P=R.parentNode.style;P.setProperty('--u',u.toFixed(4)+'px');P.setProperty('--hz',Math.round(livre-172*u)+'px');P.setProperty('--ch',Math.round(livre)+'px');
  var n=Math.max(0,Math.ceil((w/2-238*u)/(146*u))),m=R.querySelector('.c-muro');if(m.getAttribute('data-n')!==String(n)){m.setAttribute('data-n',n);[].slice.call(m.querySelectorAll('i')).forEach(function(e){e.remove()});for(var i=0;i<n;i++)[-1,1].forEach(function(l){var e=document.createElement('i');e.style.setProperty('--x',l*(238.5+73+i*146));if(l>0)e.style.transform='scaleX(-1)';m.appendChild(e)})}
}
function monta(e){
  R=e;e.innerHTML='<div class="c-sol"></div><div class="c-nuv"><i></i><i></i><i></i></div>'
   +'<svg class="c-mont" viewBox="0 0 1200 120" preserveAspectRatio="xMidYMax slice" aria-hidden="true"><path d="M0 120V62Q120 8 260 52T520 44T800 40T1040 30T1200 58V120Z" fill="#8ecb74"/><path d="M0 120V86Q160 46 330 78T640 76T930 66T1200 84V120Z" fill="#6db554"/></svg>'
   +'<svg class="c-arv" viewBox="-600 -110 1200 112" aria-hidden="true">'+[[-560,1,1],[-505,.9,0],[-440,1.1,1],[-385,.8,1],[-330,1,0],[-262,1.05,1],[-214,.86,0],[214,.9,1],[262,1.05,0],[330,1,1],[385,.8,0],[440,1.1,1],[505,.9,0],[560,1,1]].map(function(a){return arvore(a[0],a[1],a[2])}).join('')+'</svg>'
   +'<div class="c-base" id="c-base"></div><div class="c-chao"></div><div class="c-pista"></div><div class="c-muro"><b></b></div><div class="c-tropa" id="c-tropa"></div>';
  if(window.ResizeObserver)new ResizeObserver(mede).observe(e);addEventListener('resize',mede);mede();
}
function poeBase(i){var b=R&&R.querySelector('#c-base');if(!b||b.getAttribute('data-e')===String(i))return false;var era=b.hasAttribute('data-e');b.setAttribute('data-e',i);b.innerHTML=base(i);return era}
function poeTropa(n){
  var t=R&&R.querySelector('#c-tropa');if(!t)return;n=Math.max(0,Math.min(LUG.length,n));if(+t.getAttribute('data-n')===n&&t.hasAttribute('data-n'))return;var era=+t.getAttribute('data-n')||0;t.setAttribute('data-n',n);t.textContent='';
  LUG.slice(0,n).map(function(l,i){return [l,i]}).sort(function(a,b){return a[0][1]-b[0][1]}).forEach(function(q){var l=q[0],e=document.createElement('i');e.style.cssText='--x:'+l[0]+';--y:'+l[1]+';--s:'+l[2]+';animation-delay:-'+(q[1]*.37%2.6).toFixed(2)+'s';if(era&&q[1]>=era)e.className='novo';t.appendChild(e)});
}
return {ETAPAS:ETAPAS,etapa:etapa,base:base,monta:monta,mede:mede,poeBase:poeBase,poeTropa:poeTropa,quantos:function(nv,tropas){return 2+Math.floor(nv/2)+Math.floor(tropas/12)}};
})();
