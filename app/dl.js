/* Sav TV - Téléchargements (Radarr/Sonarr) : cherche, ajoute, suit la file. ES5. */
var DL=(function(){
var RL=UI.RL,esc=UI.esc;
var S={on:false,mode:'',tok:0,type:'movie',q:'',res:[],cur:null,bi:0,queue:[]};
var root,det,spin;

/* ---------- HTTP ---------- */
function get(p,cb){var x=new XMLHttpRequest();x.open('GET',RL+p);x.timeout=20000;
 x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb(x.status==200,r)};
 x.onerror=x.ontimeout=function(){cb(false,null)};x.send()}
function post(p,body,cb){var x=new XMLHttpRequest();x.open('POST',RL+p);x.timeout=20000;
 x.setRequestHeader('Content-Type','application/json');
 x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb(x.status==200,r)};
 x.onerror=x.ontimeout=function(){cb(false,null)};
 x.send(JSON.stringify(body))}

/* ---------- styles ---------- */
function css(){var s=document.createElement('style');s.textContent=
'#dlroot{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#0b0b10;display:none;z-index:84;font-family:Inter,Helvetica,Arial,sans-serif;color:#f2f2f5}'+
'#dlroot .header{position:absolute;left:96px;top:60px;right:96px}'+
'#dlroot .title{font-size:48px;font-weight:800;letter-spacing:-1px;display:inline-block;vertical-align:middle}'+
'#dlroot .tabs{display:inline-block;margin-left:48px;vertical-align:middle}'+
'.dltab{display:inline-block;height:52px;line-height:52px;padding:0 28px;margin-right:12px;border-radius:26px;font-size:22px;font-weight:700;color:rgba(255,255,255,.55);cursor:pointer;-webkit-transition:background .15s;transition:background .15s}'+
'.dltab.f{background:rgba(255,255,255,.18);color:#fff}'+
'#dlroot .searchbar{position:absolute;left:96px;top:150px;width:1200px;height:76px;border-radius:20px;background:#1e1e28;display:-webkit-box;display:flex;-webkit-box-align:center;align-items:center;padding:0 28px}'+
'#dlroot .searchbar.f{box-shadow:inset 0 0 0 3px #FF4F6E}'+
'#dlroot .searchbar input{-webkit-box-flex:1;flex:1;background:transparent;border:0;color:#fff;font:600 32px Inter,Helvetica,Arial,sans-serif;outline:none}'+
'#dlroot .searchbar .hint{font-size:22px;color:rgba(255,255,255,.35);pointer-events:none}'+
'#dlroot .shelf-wrap{position:absolute;left:0;top:280px;width:1920px;height:800px;overflow:hidden}'+
'#dldet{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#0b0b10;display:none;z-index:85;font-family:Inter,Helvetica,Arial,sans-serif;color:#f2f2f5;overflow:hidden}'+
'#dldet .bdi{position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover;opacity:.35}'+
'#dldet .g1{position:absolute;left:0;top:0;width:1920px;height:1080px;background:-webkit-linear-gradient(right,#0b0b10 50%,transparent);background:linear-gradient(to right,#0b0b10 50%,transparent)}'+
'#dldet .po{position:absolute;right:120px;top:160px;width:280px;height:420px;border-radius:12px;overflow:hidden;background:#1a1a22}'+
'#dldet .po img{width:280px;height:420px;display:block;object-fit:cover}'+
'#dldet .tx{position:absolute;left:96px;top:160px;width:1360px}'+
'#dldet .k{font-size:20px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.6);margin-bottom:14px}'+
'#dldet .t{font-size:76px;font-weight:800;letter-spacing:-2px;line-height:84px;max-height:168px;overflow:hidden}'+
'#dldet .m{margin-top:14px;font-size:24px;font-weight:600;color:#c0c0cc}'+
'#dldet .d{margin-top:18px;width:1100px;font-size:24px;line-height:36px;color:rgba(255,255,255,.75);max-height:108px;overflow:hidden}'+
'#dldet .bt{margin-top:28px}'+
'#dldet .fb{display:inline-block;height:68px;line-height:68px;padding:0 32px;margin:0 14px 14px 0;border-radius:34px;background:rgba(255,255,255,.14);font-size:25px;font-weight:800;color:#fff;-webkit-transition:-webkit-transform .15s;transition:transform .15s}'+
'#dldet .fb svg{vertical-align:-5px;margin-right:10px}'+
'#dldet .fb.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.06);transform:scale(1.06)}'+
'#dldet .fb.green{background:#1a9e5a}#dldet .fb.orange{background:#c0680a}#dldet .fb.grey{background:#3a3a44;color:rgba(255,255,255,.5)}'+
'.dlspin{position:absolute;left:50%;top:50%;margin:-32px 0 0 -32px;width:64px;height:64px;border:4px solid rgba(255,255,255,.12);border-top-color:#FF4F6E;border-radius:50%;-webkit-animation:dlspin .9s linear infinite;animation:dlspin .9s linear infinite}'+
'@-webkit-keyframes dlspin{to{-webkit-transform:rotate(360deg)}}@keyframes dlspin{to{transform:rotate(360deg)}}'+
'#dlqueue{position:absolute;left:0;bottom:0;width:1920px;padding:28px 96px;background:-webkit-linear-gradient(top,transparent,rgba(11,11,16,.95));background:linear-gradient(to bottom,transparent,rgba(11,11,16,.95));display:none}'+
'#dlqueue .qt{font-size:20px;font-weight:700;color:rgba(255,255,255,.55);margin-bottom:12px}'+
'#dlqueue .qi{display:inline-block;margin-right:28px;font-size:21px;font-weight:600;color:#fff}'+
'#dlqueue .qi .bar{display:inline-block;width:140px;height:6px;border-radius:3px;background:rgba(255,255,255,.18);vertical-align:3px;margin:0 10px}'+
'#dlqueue .qi .bar i{display:block;height:6px;border-radius:3px;background:#FF4F6E}';
document.head.appendChild(s)}

function ic(name,size){return window.ICON&&ICON[name]?'<svg width="'+(size||24)+'" height="'+(size||24)+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+ICON[name]+'</svg>':'';}

/* ---------- construction DOM ---------- */
function mk(){
 css();
 root=UI.el('div','');root.id='dlroot';
 root.innerHTML='<div class="header"><span class="title">'+ic(16)+' Télécharger</span><span class="tabs">'+
  '<span class="dltab'+(S.type=='movie'?' f':'')+'">Films</span>'+
  '<span class="dltab'+(S.type=='serie'?' f':'')+'">Séries</span></span></div>'+
  '<div class="searchbar"><input id="dlq" placeholder="Titre à télécharger…" autocomplete="off"><span class="hint">OK pour chercher</span></div>'+
  '<div class="shelf-wrap" id="dlshelf-wrap"></div>';
 document.body.appendChild(root);
 S.shelf=new UI.Shelf(root.querySelector('#dlshelf-wrap'),{top:0});
 det=UI.el('div','');det.id='dldet';document.body.appendChild(det);
 spin=UI.el('div','dlspin');root.appendChild(spin);spin.style.display='none';
 var qbar=UI.el('div','');qbar.id='dlqueue';document.body.appendChild(qbar);
}

/* ---------- onglets ---------- */
function setType(t){
 S.type=t;
 if(!root)return;
 var tabs=root.querySelectorAll('.dltab');
 tabs[0].className='dltab'+(t=='movie'?' f':'');
 tabs[1].className='dltab'+(t=='serie'?' f':'');
}

/* ---------- barre de recherche ---------- */
function sbFocus(on){var sb=root&&root.querySelector('.searchbar');if(sb)sb.className='searchbar'+(on?' f':'');S.sf=!!on;}

/* ---------- open / close ---------- */
function open(){
 if(!root)mk();
 S.on=true;S.mode='search';S.tok++;
 root.style.display='block';
 det.style.display='none';
 UI.showTop(true);
 setType(S.type);
 sbFocus(true);
 var inp=document.getElementById('dlq');if(inp){inp.value=S.q||'';inp.focus();}
 renderQueue();
 if(S.res.length)renderResults();
}
function close(){
 S.on=false;S.tok++;
 if(root)root.style.display='none';
 if(det)det.style.display='none';
 UI.showTop(false);
}

/* ---------- recherche ---------- */
function search(){
 var inp=document.getElementById('dlq');
 var q=inp?(inp.value||'').replace(/^\s+|\s+$/g,''):'';
 if(!q)return;
 S.q=q;S.res=[];S.mode='results';
 var tok=++S.tok;
 sbFocus(false);
 spin.style.display='block';
 S.shelf.set([]);
 get('dl/search?q='+encodeURIComponent(q)+'&type='+S.type,function(ok,r){
  spin.style.display='none';
  if(tok!=S.tok)return;
  if(!ok||!r){UI.toast('Recherche impossible (relais du PC ?)',3000);return;}
  if(!r.length){UI.toast('Aucun résultat pour « '+esc(q)+' »',3000);return;}
  S.res=r;
  renderResults();
 });
}

/* ---------- affichage résultats ---------- */
function stBadge(item){
 if(item.has_file)return {t:'Disponible',cls:'green'};
 if(item.rid&&item.monitored)return {t:'En cours',cls:'orange'};
 if(item.rid)return {t:'Suivi',cls:''};
 return null;
}
function renderResults(){
 var items=S.res.map(function(x){
  var b=stBadge(x);
  return {t:x.title,s:(x.year||'')+(x.type=='serie'?' · Série':' · Film'),img:x.img,
   badge:b?b.t:'',fn:function(){openDet(x)}};
 });
 S.shelf.set([{kind:'poster',t:S.res.length+' résultat'+(S.res.length>1?'s':''),items:items}]);
}

/* ---------- fiche détail ---------- */
function openDet(x){
 S.cur=x;S.mode='det';S.bi=0;
 det.style.display='block';
 drawDet();
}
function detBtns(){
 var x=S.cur,B=[];
 if(x.has_file){
  B.push({h:ic('check',26)+' Disponible dans Mes vidéos',cls:'green',fn:function(){UI.toast('Déjà dans Jellyfin — va dans Mes vidéos !',3000);}});
 } else if(x.rid&&x.monitored){
  B.push({h:ic('loader',26)+' Téléchargement en cours',cls:'orange',fn:function(){refreshDet();}});
 } else {
  B.push({h:ic('download',26)+' Télécharger sur SavTV',cls:'',fn:function(){doAdd(x);}});
 }
 B.push({h:ic('arrow-left',26)+' Retour',cls:'grey',fn:function(){closeDet();}});
 return B;
}
function drawDet(){
 if(S.mode!='det')return;
 var x=S.cur,B=detBtns();S.B=B;
 if(S.bi>=B.length)S.bi=B.length-1;
 det.innerHTML=
  (x.img?'<img class="bdi" src="'+esc(UI.RL+'img?m=cover&w=1920&h=1080&u='+encodeURIComponent(x.img))+'">':'')+'<div class="g1"></div>'+
  (x.img?'<div class="po"><img src="'+esc(UI.RL+'img?m=cover&w=280&h=420&u='+encodeURIComponent(x.img))+'"></div>':'')+
  '<div class="tx">'+
   '<div class="k">'+(x.type=='serie'?'Série':'Film')+(x.status?' · '+esc(x.status):'')+'</div>'+
   '<div class="t">'+esc(x.title)+'</div>'+
   '<div class="m">'+esc([x.year,x.type=='serie'?'Série TV':'Film'].filter(function(a){return a;}).join('  ·  '))+'</div>'+
   '<div class="d">'+esc(x.overview||'')+'</div>'+
   '<div class="bt">'+B.map(function(b,i){return '<div class="fb '+b.cls+(i==S.bi?' f':'')+'">'+b.h+'</div>';}).join('')+'</div>'+
  '</div>';
}
function closeDet(){S.mode='results';det.style.display='none';}
function refreshDet(){
 if(!S.cur)return;
 var tok=++S.tok,type=S.cur.type,id=S.cur.id;
 get('dl/search?q='+encodeURIComponent(S.cur.title)+'&type='+type,function(ok,r){
  if(tok!=S.tok||!ok||!r)return;
  for(var i=0;i<r.length;i++){if(r[i].id==id){S.cur=r[i];break;}}
  drawDet();renderResults();
 });
}

/* ---------- ajouter ---------- */
function doAdd(x){
 S.bi=0;
 var btn=det.querySelectorAll('.fb');
 if(btn[0])btn[0].textContent='Envoi…';
 post('dl/add',{type:x.type,id:x.id,title:x.title},function(ok,r){
  if(!ok||!r||!r.ok){
   UI.toast('Erreur : '+(r&&r.err?r.err:'impossible d\'ajouter'),4000);
   drawDet();return;
  }
  UI.toast(esc(x.title)+' — téléchargement lancé !',3000);
  x.rid=r.rid;x.monitored=true;
  if(S.res){for(var i=0;i<S.res.length;i++){if(S.res[i].id==x.id){S.res[i].rid=r.rid;S.res[i].monitored=true;break;}}}
  renderResults();drawDet();
  refreshQueue();
 });
}

/* ---------- file de téléchargement ---------- */
function refreshQueue(){
 get('dl/queue',function(ok,r){
  if(!ok||!r)return;
  S.queue=r;renderQueue();
 });
}
function renderQueue(){
 var qbar=document.getElementById('dlqueue');
 if(!qbar)return;
 if(!S.queue||!S.queue.length){qbar.style.display='none';return;}
 qbar.style.display='block';
 var html='<div class="qt">Téléchargements en cours</div>';
 for(var i=0;i<S.queue.length&&i<5;i++){
  var q=S.queue[i];
  html+='<span class="qi">'+esc(q.title)+
   '<span class="bar"><i style="width:'+q.pct+'%"></i></span>'+
   q.pct+'%</span>';
 }
 qbar.innerHTML=html;
}

/* ---------- clavier ---------- */
function key(e){
 var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);
 if(S.mode=='det'){
  if(BK){closeDet();e.preventDefault&&e.preventDefault();return;}
  if(k==37){if(S.bi>0){S.bi--;drawDet();}e.preventDefault&&e.preventDefault();return;}
  if(k==39){if(S.bi<S.B.length-1){S.bi++;drawDet();}e.preventDefault&&e.preventDefault();return;}
  if(k==13){if(S.B[S.bi])S.B[S.bi].fn();e.preventDefault&&e.preventDefault();return;}
  return;
 }
 if(S.mode=='results'){
  if(BK){S.mode='search';sbFocus(true);var inp=document.getElementById('dlq');if(inp)inp.focus();e.preventDefault&&e.preventDefault();return;}
  S.shelf.key(e);return;
 }
 /* mode search */
 if(k==13&&!S.sf){open();return;}
 if(k==13){search();e.preventDefault&&e.preventDefault();return;}
 if(BK){close();FLM.open();e.preventDefault&&e.preventDefault();return;}
 if(k==37||k==39){
  /* changer le type */
  var inp2=document.getElementById('dlq');var v=inp2?inp2.value:'';
  if(!v||v==''){setType(k==37?'movie':'serie');e.preventDefault&&e.preventDefault();}
 }
}

/* ---------- API publique ---------- */
return {
 get on(){return S.on;},
 open:open,
 close:close,
 key:key,
 refreshQueue:refreshQueue
};
})();