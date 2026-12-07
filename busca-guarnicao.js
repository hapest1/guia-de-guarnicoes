/* Busca de guarnição: cidade, UF, estado, Comando, OM ou apelido, sem acento e sem diferenciar maiúsculas.
   - <select data-busca>: vira campo digitável com sugestões. O <select> continua no formulário, escondido,
     e recebe o valor escolhido (dispara "change").
   - <input data-busca-ir>: campo com sugestões que abre a ficha escolhida (página inicial).
   - buscaGuarnicao.criar(lista): a mesma busca para outra lista (a lista de guarnições usa os cartões da página).
   A ordem do resultado: nome da cidade, UF, palavra do nome, OM (sigla como palavra inteira), depois o resto. */
(function(){
  var D=window.CMP||[], por={};
  D.forEach(function(g){ por[g.s]=g; });
  function norm(s){ return String(s||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/[º°ª]/g,'').replace(/[^a-z0-9]+/g,' ').trim(); }
  function esc(s){ return String(s==null?'':s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];}); }
  function palavras(s){ return s?s.split(' '):[]; }

  /* Como a tropa chama a cidade ou o colégio militar. Só vale a palavra inteira (não casa enquanto se digita). */
  var APELIDOS={
    bh:['belo-horizonte-mg'], beaga:['belo-horizonte-mg'], poa:['porto-alegre-rs'], sampa:['sao-paulo-sp'],
    floripa:['florianopolis-sc'], bsb:['brasilia-df'], cwb:['curitiba-pr'], ssa:['salvador-ba'], jampa:['joao-pessoa-pb'],
    jf:['juiz-de-fora-mg'], esa:['tres-coracoes-mg','EsSA'], sgc:['sao-gabriel-da-cachoeira-am'], pvh:['porto-velho-ro'], bv:['boa-vista-rr'],
    cmpa:['porto-alegre-rs','Colégio Militar de Porto Alegre'], cmrj:['rio-de-janeiro-rj','Colégio Militar do Rio de Janeiro'],
    cmm:['manaus-am','Colégio Militar de Manaus'], cmb:['brasilia-df','Colégio Militar de Brasília'],
    cmbh:['belo-horizonte-mg','Colégio Militar de Belo Horizonte'], cmc:['curitiba-pr','Colégio Militar de Curitiba'],
    cmcg:['campo-grande-ms','Colégio Militar de Campo Grande'], cmf:['fortaleza-ce','Colégio Militar de Fortaleza'],
    cmjf:['juiz-de-fora-mg','Colégio Militar de Juiz de Fora'], cmr:['recife-pe','Colégio Militar do Recife'],
    cmsm:['santa-maria-rs','Colégio Militar de Santa Maria'], cmbel:['belem-pa','Colégio Militar de Belém']
  };

  /* Os termos aparecem em sequência, como palavras inteiras ("1 bis" não casa "61 bis" nem "11 bis").
     Só a última palavra digitada pode estar pela metade ("rc me" casa "rc mec"); número nunca fica pela metade. */
  function casaPalavra(alvo,t,ultima){ return alvo===t || (ultima && t.length>=2 && !/\d/.test(t) && alvo.indexOf(t)===0); }
  function sequencia(alvo,termos,meia){
    var n=termos.length;
    for(var i=0;i+n<=alvo.length;i++){
      var ok=true;
      for(var k=0;k<n&&ok;k++) ok=casaPalavra(alvo[i+k],termos[k],meia&&k===n-1);
      if(ok) return i;
    }
    return -1;
  }
  /* nota da OM: palavra inteira vale mais que palavra pela metade ("cma" é o CMA antes de ser o começo de "CMAO");
     no começo do nome da OM vale mais que no meio */
  function notaOM(p,termos){
    var k=sequencia(p,termos,false); if(k>-1) return k===0?75:70;
    k=sequencia(p,termos,true); return k<0?0:(k===0?72:67);
  }
  /* distância de edição com troca de letras vizinhas ("manuas" fica a 1 de "manaus") */
  function distancia(a,b){
    var m=a.length,n=b.length,i,j,d=[];
    for(i=0;i<=m;i++){ d[i]=[i]; }
    for(j=1;j<=n;j++) d[0][j]=j;
    for(i=1;i<=m;i++) for(j=1;j<=n;j++){
      var c=a.charAt(i-1)===b.charAt(j-1)?0:1;
      d[i][j]=Math.min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+c);
      if(i>1&&j>1&&a.charAt(i-1)===b.charAt(j-2)&&a.charAt(i-2)===b.charAt(j-1)) d[i][j]=Math.min(d[i][j],d[i-2][j-2]+1);
    }
    return d[m][n];
  }

  function criar(lista){
    var IDX=(lista||[]).map(function(g){
      var nome=norm(g.c), resto=norm([g.e,g.cmd,g.cmdN,g.r].join(' '));
      return {g:g, nome:nome, np:palavras(nome), uf:norm(g.uf),
        om:(g.om||[]).map(function(o){return {t:o,p:palavras(norm(o))};}),
        tudo:palavras(norm([g.c,g.uf,resto,(g.om||[]).join(' '),g.txt||''].join(' ')))};
    });
    function buscar(q,limite){
      var n=norm(q); if(!n) return [];
      var termos=n.split(' '), ap=APELIDOS[n], res=[], temNumero=termos.some(function(t){ return /^\d+$/.test(t); });
      IDX.forEach(function(it){
        var pont=0, omHit=null, i, k;
        if(ap && ap[0]===it.g.s){ pont=99; omHit=ap[1]||null; }
        else if(it.nome.indexOf(n)===0) pont=100;
        else if((it.nome+' '+it.uf).indexOf(n)===0) pont=95;
        else if(n===it.uf) pont=90;
        else if(sequencia(it.np,termos,true)>-1) pont=80;
        if(pont<80){
          for(i=0;i<it.om.length;i++){
            k=notaOM(it.om[i].p,termos);
            if(k>pont){ omHit=it.om[i].t; pont=k; }
          }
        }
        /* palavras soltas em campos diferentes ("bis roraima"); com número na busca não vale, senão "1 bis"
           traria toda cidade que tem um "1º" qualquer e um BIS */
        if(!pont && !temNumero){
          if(termos.every(function(t){ return it.tudo.indexOf(t)>-1; })) pont=50;
          else if(termos.every(function(t){ return it.tudo.some(function(a){ return casaPalavra(a,t,true); }); })) pont=45;
        }
        if(pont) res.push({g:it.g,p:pont,om:omHit});
      });
      res.sort(function(a,b){ return b.p-a.p || a.g.c.localeCompare(b.g.c,'pt-BR'); });
      return res.slice(0,limite||8);
    }
    /* sem resultado: os nomes de cidade mais parecidos com o que foi digitado ("você quis dizer") */
    function sugerir(q){
      var n=norm(q); if(n.length<3) return [];
      var max=n.length<=5?1:(n.length<=10?2:3), res=[];
      IDX.forEach(function(it){
        var d=distancia(n,it.nome);
        if(it.nome.length>n.length) d=Math.min(d,distancia(n,it.nome.slice(0,n.length)));
        if(d<=max) res.push({g:it.g,d:d});
      });
      res.sort(function(a,b){ return a.d-b.d || a.g.c.localeCompare(b.g.c,'pt-BR'); });
      return res.slice(0,3).map(function(r){ return r.g; });
    }
    return {buscar:buscar, sugerir:sugerir};
  }
  var padrao=criar(D), buscar=padrao.buscar;

  function itemHtml(id,i,r){
    var g=r.g, sub=r.om?esc(r.om)+' · '+esc(g.cmd):esc(g.e)+' · '+esc(g.cmd);
    return '<li id="'+id+'-'+i+'" role="option" data-s="'+esc(g.s)+'"><b>'+esc(g.c)+'<span>-'+esc(g.uf)+'</span></b><small>'+sub+'</small></li>';
  }
  /* resultados; sem nenhum, "você quis dizer" com as cidades de nome parecido (também escolhíveis) */
  function resultados(q){
    var itens=buscar(q), vazio=false;
    if(String(q).trim() && !itens.length){ vazio=true; itens=padrao.sugerir(q).map(function(g){ return {g:g,p:0,om:null}; }); }
    return {itens:itens, vazio:vazio};
  }
  function listaHtml(id,r){
    var h='';
    if(r.vazio) h+='<li class="bg-vazio" aria-disabled="true">'+(r.itens.length?'Nenhuma guarnição com esse nome. Você quis dizer:':'Nenhuma guarnição encontrada')+'</li>';
    return h+r.itens.map(function(x,i){ return itemHtml(id,i,x); }).join('');
  }

  var seq=0;
  function montar(sel){
    if(sel._busca) return sel._busca;
    var id='bg'+(++seq), extra=sel.getAttribute('data-busca-extra');
    var box=document.createElement('div'); box.className='bg';
    box.innerHTML='<div class="bg-campo"><input type="text" class="bg-in" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="'+id+'" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search">'
      +'<button type="button" class="bg-limpa" aria-label="Limpar" hidden>×</button></div><ul class="bg-lista" id="'+id+'" role="listbox" hidden></ul>';
    sel.parentNode.insertBefore(box,sel.nextSibling);
    sel.hidden=true; sel.tabIndex=-1; sel.setAttribute('aria-hidden','true');
    var inp=box.querySelector('.bg-in'), lst=box.querySelector('.bg-lista'), limpa=box.querySelector('.bg-limpa');
    inp.placeholder=sel.getAttribute('data-busca-ph')||'Digite a cidade, o estado ou a OM';
    inp.id=id+'-in';
    var lbl=sel.getAttribute('aria-label'); if(lbl) inp.setAttribute('aria-label',lbl);
    var wrapLabel=sel.closest('label'); if(wrapLabel && !lbl){ var sp=wrapLabel.querySelector('span'); if(sp) inp.setAttribute('aria-label',sp.textContent.replace(/\s+/g,' ').trim()); }
    if(wrapLabel) wrapLabel.htmlFor=inp.id;
    if(sel.required){ sel.required=false; inp.required=true; }
    var itens=[], ativo=-1;
    function optDe(slug){
      return sel.querySelector('option[value="'+slug+'"]')||sel.querySelector('option[data-s="'+slug+'"]');
    }
    function slugDoSelect(){
      var o=sel.options[sel.selectedIndex]; if(!o||!o.value) return '';
      return o.getAttribute('data-s')||o.value;
    }
    function textoDe(slug){ var g=por[slug]; if(g) return g.c+'-'+g.uf; var o=optDe(slug); return o?o.textContent:''; }
    function validar(){
      if(inp.value.trim() && !sel.value) inp.setCustomValidity('Escolha uma opção da lista de sugestões.');
      else inp.setCustomValidity('');
    }
    function fechar(){ lst.hidden=true; inp.setAttribute('aria-expanded','false'); inp.removeAttribute('aria-activedescendant'); ativo=-1; }
    function marcar(i){
      ativo=i;
      var ops=lst.querySelectorAll('li[role=option]');
      [].forEach.call(ops,function(li,k){ li.setAttribute('aria-selected',k===i?'true':'false'); });
      if(i>-1){ inp.setAttribute('aria-activedescendant',id+'-'+i); var li=ops[i]; if(li&&li.scrollIntoView) li.scrollIntoView({block:'nearest'}); }
    }
    function escolher(slug){
      var o=optDe(slug); if(!o) return;
      sel.value=o.value; inp.value=o.getAttribute('data-busca-txt')||textoDe(slug);
      limpa.hidden=false; validar(); fechar();
      sel.dispatchEvent(new Event('change',{bubbles:true}));
    }
    function abrir(){
      var q=inp.value, r=resultados(q), h=listaHtml(id,r);
      itens=r.itens;
      if(extra && q.trim()){ itens.push({extra:1}); h+='<li id="'+id+'-'+(itens.length-1)+'" role="option" class="bg-extra" data-extra="1">'+esc(extra)+'</li>'; }
      lst.innerHTML=h;
      var tem=!!h; lst.hidden=!tem; inp.setAttribute('aria-expanded',tem?'true':'false');
      marcar(itens.length&&!itens[0].extra&&!r.vazio?0:-1);
    }
    function escolherItem(i){
      var it=itens[i]; if(!it) return;
      if(it.extra){ var o=sel.querySelector('option[data-extra]'); if(o){ sel.value=o.value; inp.value=o.getAttribute('data-busca-txt')||o.textContent; limpa.hidden=false; validar(); fechar(); sel.dispatchEvent(new Event('change',{bubbles:true})); } return; }
      escolher(it.g.s);
    }
    inp.addEventListener('input',function(){
      if(sel.value){ sel.value=''; sel.dispatchEvent(new Event('change',{bubbles:true})); }
      limpa.hidden=!inp.value; inp.setCustomValidity(''); abrir();
    });
    inp.addEventListener('focus',function(){ if(inp.value && !sel.value) abrir(); });
    inp.addEventListener('keydown',function(e){
      if(e.key==='ArrowDown'){ e.preventDefault(); if(lst.hidden) abrir(); else marcar(Math.min(ativo+1,itens.length-1)); }
      else if(e.key==='ArrowUp'){ e.preventDefault(); marcar(Math.max(ativo-1,0)); }
      else if(e.key==='Enter'){ if(!lst.hidden && ativo>-1){ e.preventDefault(); escolherItem(ativo); } }
      else if(e.key==='Escape'){ fechar(); }
    });
    lst.addEventListener('mousedown',function(e){ e.preventDefault(); });
    lst.addEventListener('click',function(e){
      var li=e.target.closest('li[role=option]'); if(!li) return;
      escolherItem([].indexOf.call(lst.querySelectorAll('li[role=option]'),li));
    });
    inp.addEventListener('blur',function(){ setTimeout(function(){ fechar(); validar(); },120); });
    limpa.addEventListener('click',function(){
      inp.value=''; limpa.hidden=true; inp.setCustomValidity('');
      if(sel.value){ sel.value=''; sel.dispatchEvent(new Event('change',{bubbles:true})); }
      fechar(); inp.focus();
    });
    var api={
      input:inp,
      sync:function(){ var s=slugDoSelect(), o=sel.options[sel.selectedIndex]; inp.value=s?(o.getAttribute('data-busca-txt')||textoDe(s)):''; limpa.hidden=!inp.value; validar(); },
      set required(v){ inp.required=!!v; }, get required(){ return inp.required; },
      set disabled(v){ inp.disabled=!!v; limpa.disabled=!!v; }
    };
    sel._busca=api; api.sync();
    return api;
  }

  /* Campo "Para onde você vai?": sugestões ao digitar; escolher abre a ficha. Sem escolha, o Enter segue o
     formulário (a lista de guarnições filtrada pelo que foi digitado). */
  function ligarCampo(inp){
    if(inp._busca) return; inp._busca=1;
    var id='bg'+(++seq), lst=document.createElement('ul'), itens=[], ativo=-1;
    lst.className='bg-lista'; lst.id=id; lst.setAttribute('role','listbox'); lst.hidden=true;
    var caixa=inp.closest('.bg')||inp.parentNode; caixa.appendChild(lst);
    inp.setAttribute('role','combobox'); inp.setAttribute('aria-autocomplete','list'); inp.setAttribute('aria-expanded','false'); inp.setAttribute('aria-controls',id);
    function fechar(){ lst.hidden=true; inp.setAttribute('aria-expanded','false'); inp.removeAttribute('aria-activedescendant'); ativo=-1; }
    function marcar(i){
      ativo=i;
      var ops=lst.querySelectorAll('li[role=option]');
      [].forEach.call(ops,function(li,k){ li.setAttribute('aria-selected',k===i?'true':'false'); });
      if(i>-1){ inp.setAttribute('aria-activedescendant',id+'-'+i); if(ops[i]&&ops[i].scrollIntoView) ops[i].scrollIntoView({block:'nearest'}); }
      else inp.removeAttribute('aria-activedescendant');
    }
    function abrir(){
      var r=resultados(inp.value), h=listaHtml(id,r);
      itens=r.itens; lst.innerHTML=h; lst.hidden=!h; inp.setAttribute('aria-expanded',h?'true':'false'); marcar(-1);
    }
    function ir(i){ var it=itens[i]; if(it) location.href="/"+it.g.s+(window.GG_APP?".html":""); }
    inp.addEventListener('input',abrir);
    inp.addEventListener('focus',function(){ if(inp.value) abrir(); });
    inp.addEventListener('keydown',function(e){
      if(e.key==='ArrowDown'){ e.preventDefault(); if(lst.hidden) abrir(); else marcar(Math.min(ativo+1,itens.length-1)); }
      else if(e.key==='ArrowUp'){ e.preventDefault(); marcar(Math.max(ativo-1,-1)); }
      else if(e.key==='Enter'){ if(!lst.hidden && ativo>-1){ e.preventDefault(); ir(ativo); } }
      else if(e.key==='Escape'){ fechar(); }
    });
    lst.addEventListener('mousedown',function(e){ e.preventDefault(); });
    lst.addEventListener('click',function(e){
      var li=e.target.closest('li[role=option]'); if(!li) return;
      ir([].indexOf.call(lst.querySelectorAll('li[role=option]'),li));
    });
    inp.addEventListener('blur',function(){ setTimeout(fechar,120); });
    if(inp.value && document.activeElement===inp) abrir();
  }

  montar.criar=criar; montar.buscar=buscar; montar.sugerir=padrao.sugerir; montar.campo=ligarCampo; montar.norm=norm;
  window.buscaGuarnicao=montar;
  function iniciar(){
    [].forEach.call(document.querySelectorAll('select[data-busca]'),montar);
    [].forEach.call(document.querySelectorAll('input[data-busca-ir]'),ligarCampo);
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',iniciar); else iniciar();
})();
