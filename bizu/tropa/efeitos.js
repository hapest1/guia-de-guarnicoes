/* Efeitos do jogo da Tropa (redesenho de 23/12/2026): retorno na hora para cada ação. Uma fonte só, colada pelo gerador na página principal
   e nos minijogos. Sem biblioteca de fora e sem arquivo de som: tudo é desenhado e tocado pelo próprio navegador.
   Sons: desligados até a pessoa ligar (tropa_som_v1). Quem pediu menos movimento no aparelho não vê voo, confete nem contagem. */
var TROPA_FX=(function(){
'use strict';
var SOM='tropa_som_v1',AC=null,calmo=!!(window.matchMedia&&matchMedia('(prefers-reduced-motion:reduce)').matches),pt=function(n){return Number(n).toLocaleString('pt-BR')};
function lig(){try{return localStorage.getItem(SOM)==='1'}catch(e){return false}}
function liga(v){try{localStorage.setItem(SOM,v?'1':'0')}catch(e){}if(v)som('estrela');return v}
// notas curtas: [frequência, começo, duração, volume]
var NOTAS={toque:[[420,0,.05,.05]],abre:[[330,0,.06,.05],[494,.05,.08,.05]],fecha:[[392,0,.05,.04]],ponto:[[880,0,.07,.05]],estrela:[[1047,0,.09,.07],[1568,.07,.16,.06]],
 presente:[[523,0,.1,.08],[659,.09,.1,.08],[784,.18,.2,.09]],nivel:[[523,0,.12,.09],[659,.11,.12,.09],[784,.22,.12,.09],[1047,.33,.34,.1]],patente:[[392,0,.16,.09],[523,.15,.16,.09],[659,.3,.16,.09],[784,.45,.18,.1],[1047,.62,.5,.11]],nao:[[196,0,.14,.07]]};
function som(n){
  if(!lig()||document.hidden)return;var l=NOTAS[n];if(!l)return;
  try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();if(AC.state==='suspended')AC.resume();var t=AC.currentTime+.01;
    l.forEach(function(x){var o=AC.createOscillator(),g=AC.createGain();o.type='triangle';o.frequency.value=x[0];g.gain.setValueAtTime(0,t+x[1]);g.gain.linearRampToValueAtTime(x[3],t+x[1]+.012);g.gain.exponentialRampToValueAtTime(.0001,t+x[1]+x[2]);o.connect(g);g.connect(AC.destination);o.start(t+x[1]);o.stop(t+x[1]+x[2]+.03)})}catch(e){}
}
function vibra(p){try{if(navigator.vibrate)navigator.vibrate(p)}catch(e){}}
// número que sobe (ou desce) até o valor; o último quadro é sempre o valor certo
function conta(e,de,ate,ms){
  if(!e)return;var id=e._fx=(e._fx||0)+1;if(calmo||de===ate||document.hidden){e.textContent=pt(ate);return}
  var t0=0;ms=ms||700;(function f(t){if(e._fx!==id)return;if(!t){requestAnimationFrame(f);return}if(!t0)t0=t;var k=Math.min(1,(t-t0)/ms);e.textContent=pt(Math.round(de+(ate-de)*(1-Math.pow(1-k,3))));if(k<1)requestAnimationFrame(f)})(0);
  setTimeout(function(){if(e._fx===id)e.textContent=pt(ate)},ms+400);
}
function pulsa(e,c){if(!e)return;c=c||'fx-pulsa';e.classList.remove(c);void e.offsetWidth;e.classList.add(c)}
var ICO={estrela:'<svg viewBox="0 0 24 24"><path d="M12 1.8l3 6.6 7.2.8-5.4 4.8 1.5 7.1L12 17.5l-6.3 3.6 1.5-7.1L1.8 9.2 9 8.4z" fill="#ffcd46" stroke="#14160f" stroke-width="1.8" stroke-linejoin="round"/></svg>',
 ponto:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9.5" fill="#86c552" stroke="#14160f" stroke-width="1.8"/><path d="M7 14.5l5-5 5 5" fill="none" stroke="#14160f" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'};
// estrelas ou pontos voam de um lugar da tela até o contador
function voa(de,ate,n,tipo,chega){
  var fim=function(){if(chega){var c=chega;chega=null;c()}};
  if(calmo||!de||!ate||document.hidden||!document.body.animate){fim();return}
  var a=de.getBoundingClientRect?de.getBoundingClientRect():de,b=ate.getBoundingClientRect(),x0=a.left+a.width/2,y0=a.top+a.height/2,x1=b.left+Math.min(b.width/2,18),y1=b.top+b.height/2;
  if(!b.width){fim();return}n=Math.max(1,Math.min(10,n));
  for(var i=0;i<n;i++)(function(i){
    var s=document.createElement('i'),r=2*Math.PI*i/n+Math.random(),d=34+Math.random()*34,mx=x0+Math.cos(r)*d,my=y0+Math.sin(r)*d-24;s.className='fx-voa';s.setAttribute('aria-hidden','true');s.innerHTML=ICO[tipo]||ICO.ponto;document.body.appendChild(s);
    var k=s.animate([{transform:'translate('+x0+'px,'+y0+'px) scale(.3)',opacity:0},{transform:'translate('+mx+'px,'+my+'px) scale(1.15)',opacity:1,offset:.3,easing:'cubic-bezier(.5,0,.8,.5)'},{transform:'translate('+x1+'px,'+y1+'px) scale(.6)',opacity:1}],{duration:720+i*55,delay:i*28,easing:'cubic-bezier(.1,.8,.3,1)',fill:'both'}),feito=false;
    var ok=function(){if(feito)return;feito=true;s.remove();pulsa(ate);som(tipo==='estrela'?'estrela':'ponto');if(i===0)fim()};k.onfinish=ok;setTimeout(ok,1500);
  })(i);
}
// texto que sobe do lugar do toque ("+10")
function sobe(de,t){
  if(!de)return;var a=de.getBoundingClientRect?de.getBoundingClientRect():de,s=document.createElement('b');s.className='fx-sobe';s.setAttribute('aria-hidden','true');s.textContent=t;s.style.left=(a.left+a.width/2)+'px';s.style.top=(a.top+Math.min(a.height/2,40))+'px';document.body.appendChild(s);setTimeout(function(){s.remove()},1100);
}
var CORES=['#ffcd46','#86c552','#2c5a37','#fffdf4','#ef8a1f'];
function confete(q){
  if(calmo||document.hidden)return;var c=document.createElement('canvas'),W=innerWidth,H=innerHeight,d=Math.min(2,window.devicePixelRatio||1),x=c.getContext('2d'),l=[],t0=0,u=0;c.className='fx-conf';c.setAttribute('aria-hidden','true');c.width=W*d;c.height=H*d;x.scale(d,d);document.body.appendChild(c);
  for(var i=0;i<(q||110);i++){var e=i%2;l.push({x:e?W+8:-8,y:H*.62,vx:(e?-1:1)*(W/160+Math.random()*W/95),vy:-(H/60+Math.random()*H/46),r:Math.random()*6.3,g:(Math.random()-.5)*.3,w:6+Math.random()*7,h:4+Math.random()*5,c:CORES[i%5]})}
  (function f(t){if(!t){requestAnimationFrame(f);return}if(!t0){t0=u=t}var k=Math.min(3,(t-u)/16.7);u=t;x.clearRect(0,0,W,H);l.forEach(function(p){p.vy+=.34*k*H/800;p.vx*=Math.pow(.985,k);p.x+=p.vx*k;p.y+=p.vy*k;p.r+=p.g*k;x.save();x.translate(p.x,p.y);x.rotate(p.r);x.fillStyle=p.c;x.fillRect(-p.w/2,-p.h/2*Math.abs(Math.cos(p.r*1.7)),p.w,p.h*Math.abs(Math.cos(p.r*1.7))+1);x.restore()});if(t-t0<3200)requestAnimationFrame(f);else c.remove()})(0);setTimeout(function(){c.remove()},5000);
}
/* tela de comemoração: o = {faixa, titulo, texto, figura (elemento), itens:[texto], botao, grande, fim}. Várias em seguida entram numa fila. */
var FILA=[],ON=null;
function festa(o){FILA.push(o);if(!ON)prox()}
function prox(){
  var o=FILA.shift();if(!o){ON=null;return}
  var antes=document.activeElement,f=document.createElement('div'),c=document.createElement('div'),add=function(t,cl,tx,p){var e=document.createElement(t);if(cl)e.className=cl;if(tx!=null)e.textContent=tx;(p||c).appendChild(e);return e};
  ON=f;f.className='fx-festa'+(o.grande?' grande':'');f.setAttribute('role','dialog');f.setAttribute('aria-modal','true');f.setAttribute('aria-label',(o.faixa?o.faixa+': ':'')+o.titulo);c.className='fx-cx';f.appendChild(add('i','fx-raios',null,f));f.appendChild(c);
  if(o.faixa)add('p','fx-faixa',o.faixa);var g=add('div','fx-fig');if(o.figura)g.appendChild(o.figura);add('p','fx-tit',o.titulo);if(o.texto)add('p','fx-tx',o.texto);
  if(o.itens&&o.itens.length){var u=add('ul','fx-itens');o.itens.forEach(function(t){add('li','',t,u)})}
  var b=add('button','bt',o.botao||'Continuar'),ja=false,sai=function(){if(ja)return;ja=true;removeEventListener('keydown',tecla,true);f.classList.add('sai');setTimeout(function(){f.remove();if(o.fim)o.fim();try{if(antes&&antes.focus)antes.focus({preventScroll:true})}catch(e){}prox()},calmo?0:180)},tecla=function(e){if(e.key==='Escape'){e.stopPropagation();sai()}else if(e.key==='Tab'){e.preventDefault();b.focus()}};
  b.type='button';b.onclick=sai;addEventListener('keydown',tecla,true);document.body.appendChild(f);try{b.focus({preventScroll:true})}catch(e){}
  som(o.grande?'patente':'nivel');vibra(o.grande?[40,60,40,60,120]:[30,50,60]);confete(o.grande?170:100);
}
// todo toque num botão responde: um toque leve (vibração) e, com o som ligado, um clique
document.addEventListener('pointerdown',function(e){var b=e.target.closest&&e.target.closest('button,a.bt,.tl,[data-fx]');if(!b||b.disabled)return;if(e.pointerType!=='mouse')vibra(8);som('toque')},{passive:true});
return {som:som,ligado:lig,liga:liga,vibra:vibra,conta:conta,pulsa:pulsa,voa:voa,sobe:sobe,confete:confete,festa:festa,aberta:function(){return !!ON},calmo:calmo,ICO:ICO};
})();
