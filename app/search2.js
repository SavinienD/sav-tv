/* Sav TV — Recherche unifiée (onglet Recherche) : une saisie, toutes les sources.
   Clavier à l'écran rapide (flèches + OK), chiffres et lettres de la télécommande / d'un clavier, suggestions dès 2 lettres.
   Sources : relais /search (search.py) : local (chaînes nom + numéro, guide, Jellyfin, tops musique) puis Twitch, YouTube, musique, « où regarder ».
   Résultats en rangées façon Apple TV. ES5 strict (Tizen 3), animations transform/opacity, rangées et cartes virtualisées. */
var SRCH=(function(){
'use strict';
var RL=UI.RL,esc=UI.esc,CW=300,CH=169,PITCH=324,RH=292,ROW0=300,ROWK=176,X0=780,VIS=3;
var KEYS='abcdefghijklmnopqrstuvwxyz-\'1234567890.&:!'.split('');
var ORDER=['chn','epg','jf','yt','tw','mus','ytc','jw'],REMOTE=['tw,mus','yt,jw'];  /* 2 requêtes distantes : Chrome 47 n'ouvre que 6 connexions par hôte */
var S={on:false,q:'',zone:'kb',kr:0,kc:0,si:0,sugs:[],ysugs:[],parts:{},rows:[],R:[],r:0,tok:0,pend:{},ms:{},ret:0,lzT:0,t0:0,xs:[]};
var root,qb,kb,sg,rs,page,det,st;
function el(t,c,h){return UI.el(t,c,h)}
function tr(e,x,y){var v='translate3d('+x+'px,'+y+'px,0)';e.style.webkitTransform=v;e.style.transform=v}
function img(u,w,h,m){return u?RL+'img?m='+(m||'cover')+'&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function hm(t){var d=new Date(t*1000);return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}
function pct(s,e){var n=Date.now()/1000;return Math.max(0,Math.min(100,Math.round((n-s)*100/Math.max(1,e-s))))}
function trim(s){return String(s||'').replace(/^\s+|\s+$/g,'')}
function hex(s){var o='';for(var i=0;i<s.length;i++)o+=('0'+s.charCodeAt(i).toString(16)).slice(-2);return o}
function css(){var s=document.createElement('style');s.textContent=
"#srch{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;background:#0b0b10;color:#fff;display:none;z-index:65;font-family:Inter,Helvetica,Arial,sans-serif}"+
"#srch .qb{position:absolute;left:96px;top:52px;width:1728px;height:84px;border-radius:42px;background:rgba(255,255,255,.1);font-size:40px;font-weight:600;line-height:84px;padding:0 36px;white-space:nowrap;overflow:hidden}"+
"#srch .qb .ph{color:rgba(255,255,255,.45)}#srch .qb .cr{display:inline-block;width:3px;height:44px;margin-left:4px;vertical-align:-6px;background:#fff;-webkit-animation:sb 1s steps(1) infinite;animation:sb 1s steps(1) infinite}"+
"@-webkit-keyframes sb{50%{opacity:0}}@keyframes sb{50%{opacity:0}}"+
"#srch .qs{position:absolute;right:132px;top:52px;line-height:84px;font-size:24px;color:rgba(255,255,255,.55)}"+
"#srch .kb{position:absolute;left:96px;top:176px;width:640px;height:520px}"+
"#srch .k{position:absolute;width:84px;height:66px;line-height:66px;border-radius:12px;text-align:center;font-size:32px;font-weight:600;background:rgba(255,255,255,.08);color:rgba(255,255,255,.9);-webkit-transition:-webkit-transform .15s;transition:transform .15s}"+
"#srch .k.f{background:#fff;color:#111;-webkit-transform:scale(1.12);transform:scale(1.12)}"+
"#srch .k.w{font-size:26px}"+
"#srch .sg{position:absolute;left:96px;top:740px;width:640px}"+
"#srch .s{height:58px;line-height:58px;padding:0 24px;margin-bottom:6px;border-radius:29px;font-size:28px;color:rgba(255,255,255,.8);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"+
"#srch .s.f{background:#fff;color:#111}"+
"#srch .sgh{font-size:20px;font-weight:800;letter-spacing:2px;color:rgba(255,255,255,.45);margin-bottom:12px}"+
"#srch .det{position:absolute;left:"+X0+"px;top:160px;width:1050px;height:130px}"+
"#srch .det .kk{font-size:20px;font-weight:800;letter-spacing:2px;color:rgba(255,255,255,.6);text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"+
"#srch .det .tt{margin-top:6px;font-size:42px;font-weight:800;line-height:52px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"+
"#srch .det .mm{margin-top:6px;font-size:24px;color:rgba(255,255,255,.62);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"+
"#srch .rs{position:absolute;left:"+X0+"px;top:0;width:"+(1920-X0)+"px;height:1080px;overflow:hidden}"+
"#srch .pg{position:absolute;left:0;top:0;width:"+(1920-X0)+"px;-webkit-transition:-webkit-transform .3s cubic-bezier(.2,.85,.25,1);transition:transform .3s cubic-bezier(.2,.85,.25,1)}"+
"#srch .row{position:absolute;left:0;height:"+RH+"px;width:"+(1920-X0)+"px;-webkit-transition:opacity .25s;transition:opacity .25s}#srch .row.gone{opacity:0}"+
"#srch .rh{position:absolute;left:0;top:0;font-size:25px;font-weight:600;color:rgba(255,255,255,.75)}"+
"#srch .strip{position:absolute;left:0;top:44px;-webkit-transition:-webkit-transform .28s cubic-bezier(.2,.85,.25,1);transition:transform .28s cubic-bezier(.2,.85,.25,1)}"+
"#srch .cd{position:absolute;top:0;width:"+CW+"px;height:"+CH+"px}"+
"#srch .cd .in{position:absolute;left:0;top:0;width:"+CW+"px;height:"+CH+"px;border-radius:10px;overflow:hidden;background:#24242b;-webkit-transition:-webkit-transform .22s cubic-bezier(.2,.9,.3,1.15);transition:transform .22s cubic-bezier(.2,.9,.3,1.15)}"+
"#srch .cd .in img.full{display:block;width:"+CW+"px;height:"+CH+"px}"+
"#srch .cd .lb{position:absolute;left:0;top:"+(CH+16)+"px;width:"+CW+"px;font-size:22px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.55)}"+
"#srch .cd.f .in{-webkit-transform:scale(1.1);transform:scale(1.1);box-shadow:0 14px 34px rgba(0,0,0,.6)}#srch .cd.f .lb{color:#fff;-webkit-transform:translate3d(0,10px,0);transform:translate3d(0,10px,0)}"+
"#srch .ctr{position:absolute;left:0;top:0;width:"+CW+"px;height:"+CH+"px}"+
"#srch .ctr img{position:absolute;left:60px;top:30px;width:180px;height:100px}"+
"#srch .ctr img.av{left:85px;top:20px;width:130px;height:130px;border-radius:65px}"+
"#srch .ctr img.sq{left:65px;top:0;width:169px;height:169px}"+
"#srch .num{position:absolute;left:10px;bottom:10px;height:30px;line-height:30px;padding:0 10px;border-radius:6px;background:rgba(0,0,0,.55);font-size:19px;font-weight:800}"+
"#srch .chip{position:absolute;left:10px;top:10px;width:78px;height:46px;border-radius:9px;background:#fff}#srch .chip img{position:absolute;left:7px;top:5px;width:64px;height:36px}"+
"#srch .prog{position:absolute;left:12px;right:12px;bottom:10px;height:5px;border-radius:3px;background:rgba(255,255,255,.3);overflow:hidden}#srch .prog i{display:block;height:5px;background:#fff}"+
"#srch .lv{position:absolute;right:10px;top:10px;height:28px;line-height:28px;padding:0 9px;border-radius:6px;background:#e5243b;font-size:16px;font-weight:800}"+
"#srch .tg{position:absolute;right:10px;top:10px;height:28px;line-height:28px;padding:0 9px;border-radius:6px;background:rgba(0,0,0,.6);font-size:16px;font-weight:800}"+
"#srch .msg{position:absolute;left:"+X0+"px;top:"+(ROW0+20)+"px;width:1050px;font-size:28px;line-height:40px;color:rgba(255,255,255,.55)}"+
"#srch .st{position:absolute;right:140px;top:52px;line-height:84px;font-size:22px;color:rgba(255,255,255,.5)}";
document.getElementsByTagName('head')[0].appendChild(s)}
function mk(){css();root=el('div','');root.id='srch';
 root.innerHTML='<div class="qb"></div><div class="kb"></div><div class="sg"></div><div class="rs"><div class="pg"></div></div><div class="det"><div class="kk"></div><div class="tt"></div><div class="mm"></div></div><div class="msg"></div><div class="st"></div>';
 document.body.appendChild(root);qb=root.querySelector('.qb');kb=root.querySelector('.kb');sg=root.querySelector('.sg');rs=root.querySelector('.rs');page=root.querySelector('.pg');det=root.querySelector('.det');st=root.querySelector('.st');
 var h='';for(var i=0;i<KEYS.length;i++)h+='<div class="k" style="left:'+((i%7)*92)+'px;top:'+(Math.floor(i/7)*74)+'px">'+esc(KEYS[i])+'</div>';
 h+='<div class="k w" style="left:0;top:444px;width:268px">Espace</div><div class="k w" style="left:276px;top:444px;width:176px">&#9003; Effacer</div><div class="k w" style="left:460px;top:444px;width:176px">Tout effacer</div>';kb.innerHTML=h}
/* ---------- clavier ---------- */
function kbIdx(){return S.kr<6?S.kr*7+S.kc:KEYS.length+(S.kc<3?0:S.kc<5?1:2)}
function drawKb(){var K=kb.children,fi=S.zone=='kb'?kbIdx():-1;for(var i=0;i<K.length;i++){var c='k'+(i>=KEYS.length?' w':'')+(i==fi?' f':'');if(K[i].className!=c)K[i].className=c}}
function drawQ(){qb.innerHTML=(S.q?esc(S.q):'<span class="ph">Chaînes, programmes, films, YouTube, Twitch, musique…</span>')+(S.zone!='res'?'<span class="cr"></span>':'')}
function allSugs(){var o=[],seen={};function add(a){for(var i=0;i<a.length&&o.length<6;i++){var k=String(a[i]).toLowerCase();if(!seen[k]&&k!=trim(S.q).toLowerCase()){seen[k]=1;o.push(a[i])}}}add(S.sugs);add(S.ysugs);return o}
function drawSg(){var L=allSugs();if(S.si>=L.length)S.si=Math.max(0,L.length-1);if(S.zone=='sug'&&!L.length)S.zone='kb';
 sg.innerHTML=L.length?'<div class="sgh">SUGGESTIONS</div>'+L.map(function(s,i){return '<div class="s'+(S.zone=='sug'&&i==S.si?' f':'')+'">'+esc(s)+'</div>'}).join(''):''}
/* ---------- requêtes ---------- */
function getJ(u,cb,to){var x=new XMLHttpRequest(),done=0;S.xs.push(x);x.open('GET',RL+u);x.timeout=to||8000;x.onload=function(){if(done++)return;var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}if(d&&d.err&&!d.rows)d=null;cb(d,x.status)};x.onerror=x.ontimeout=function(){if(done++)return;cb(null,0)};x.send()}
function norm(s){return trim(String(s||'').toLowerCase())}
function abortAll(){var L=S.xs;S.xs=[];for(var i=0;i<L.length;i++){try{if(L[i].readyState!=4)L[i].abort()}catch(e){}}}
function typed(){S.si=0;drawQ();clearTimeout(S.lT);clearTimeout(S.rT);clearTimeout(S.yT);abortAll();var q=trim(S.q),tok=++S.tok;S.pend={};
 if(!q||(q.length<2&&!/^\d+$/.test(q))){S.parts={};S.sugs=[];S.ysugs=[];S.ms={};compose();drawSg();return}
 S.t0=Date.now();
 S.lT=setTimeout(function(){S.pend.local=1;status();var t=Date.now();getJ('search?s=local&q='+encodeURIComponent(q),function(d){if(tok!=S.tok)return;delete S.pend.local;S.ms.local=Date.now()-t;
  S.err=!d;if(d){S.parts.local=d.rows||[];S.sugs=d.sug||[];for(var k in d.ms)S.ms['_'+k]=d.ms[k]}else S.parts.local=[];compose();drawSg();tele('local',S.ms.local)},6000)},90);
 if(q.length<2||/^\d{1,4}$/.test(q))return;
 S.yT=setTimeout(function(){getJ('search/suggest?q='+encodeURIComponent(q),function(d){if(tok!=S.tok||!d||!d.length)return;S.ysugs=d;drawSg()},6000)},350);
 S.rT=setTimeout(function(){REMOTE.forEach(function(s){S.pend[s]=1;var t=Date.now();getJ('search?b=9000&s='+s+'&q='+encodeURIComponent(q),function(d){if(tok!=S.tok)return;delete S.pend[s];S.ms[s]=Date.now()-t;
  if(d&&d.ms)for(var k in d.ms)if(k!='total')S.ms['_'+k]=d.ms[k];S.parts[s]=d&&d.rows?d.rows:[];compose();tele(s,S.ms[s])},20000)});status()},450)}
function tele(s,ms){try{if(!S.tl)S.tl=[];S.tl.push(s+'='+ms);if(S.tl.length>=5||!Object.keys(S.pend).length){var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent('search ms '+S.tl.join(' ')));x.send();S.tl=[]}}catch(e){}}
/* ---------- données -> rangées ---------- */
function item(k,x,list){
 if(k=='chn')return {kind:k,kk:'Chaîne '+x.num+(x.src?' · '+x.src:''),t:x.n,m:'Regarder en direct',logo:x.l,col:x.col||'#2a2a33',num:x.num,lab:x.num+'  '+x.n,go:function(){leave();CHN.open(x.num)}};
 if(k=='epg')return {kind:k,kk:(x.live?'En cours':'À '+hm(x.s))+' · '+x.num+' '+x.ch,t:x.t,m:hm(x.s)+' – '+hm(x.e)+(x.live?'   ·   en cours':'   ·   à venir'),img:x.img,logo:x.l,s:x.s,e:x.e,live:x.live,num:x.num,lab:x.t,
  go:function(){if(!x.live)UI.toast('« '+esc(x.t)+' » commence à '+hm(x.s)+' sur '+esc(x.ch),3500);leave();CHN.open(x.num)}};
 if(k=='jf'){var ser=x.ty=='Series';return {kind:k,kk:(ser?'Série':'Film')+' · Jellyfin',t:x.t,m:[x.y,x.g,x.min&&!ser?x.min+' min':'',ser&&x.nep?x.nep+' épisodes':''].filter(function(a){return a}).join('  ·  '),img:x.th||x.bd||x.img,pct:x.pct||0,lab:x.t,go:function(){leave();if(window.JF)JF.openDet(x)}}}
 if(k=='yt')return {kind:k,kk:'YouTube · '+(x.ch||''),t:x.t,m:[x.ch,x.d,x.v,x.p].filter(function(a){return a}).join('  ·  '),img:x.img,tag:x.d,lab:x.t,go:function(){leave();var key='y_'+hex(x.id);
  if(window.YTV&&YTV.play){YTV.play(x,list);return}FLM.open();FLM.play({key:key,id:key,t:x.t,yt:1})}};  /* lecteur « YouTube sans pub » (ytv.js) s'il est là */
 if(k=='ytc')return {kind:k,kk:'Chaîne YouTube',t:x.n,m:[x.h,x.subs].filter(function(a){return a}).join('  ·  '),av:x.av,lab:x.n,go:function(){if(window.YTV&&YTV.openChannel){leave();YTV.openChannel(x.id);return}S.q=x.n;typed()}};
 if(k=='tw')return {kind:k,kk:x.live?'Twitch · '+(x.game||'en direct'):'Twitch · hors ligne',t:x.name,m:x.live?UI.kfmt(x.viewers)+' spectateurs  ·  '+x.title:'Hors ligne',img:x.live?x.img:'',av:x.live?'':x.av,live:x.live,lab:x.name,
  go:function(){if(!x.live){UI.toast(esc(x.name)+' est hors ligne',2500);return}leave();var L=list.filter(function(y){return y.live}).map(function(y){return {login:y.login,name:y.name,live:true,title:y.title,game:y.game,viewers:y.viewers}});
   TWA.S.alt=L;TWA.open();TWA.fromAtv();TWA.playIt({login:x.login,name:x.name,live:true,title:x.title,game:x.game,viewers:x.viewers})}};
 if(k=='mus')return {kind:k,kk:x.src||'Musique',t:x.t,m:x.a+(x.alb?'  ·  '+x.alb:''),sq:x.img,lab:x.a+' — '+x.t,go:function(){leave();var i=list.indexOf(x);MUS.open(list,i<0?0:i,'Recherche')}};
 if(k=='jw'){var off=(x.offers||[]).map(function(o){return o.name}).slice(0,4).join(', ');return {kind:k,kk:(x.kind=='SHOW'?'Série':'Film')+' · où regarder',t:x.t,m:[x.y,off||'pas d\'offre en France'].filter(function(a){return a}).join('  ·  '),img:x.img,lab:x.t+(x.y?' ('+x.y+')':''),
  go:function(){leave();var y={k:'jw_'+x.t+'_'+x.y,src:'jw',t:x.t,y:x.y,g:x.kind=='SHOW'?'Série':'Film',img:x.img,d:x.d,offers:x.offers};FLM.open();FLM.fromAtv();FLM.openDet(y)}}}
 return null}
function compose(){var by={},seenMus={},i,j;
 function add(rows){for(var a=0;a<rows.length;a++){var r=rows[a];if(!r||!r.items||!r.items.length)continue;if(r.k=='ytc'&&!(window.YTV&&YTV.openChannel))continue;
  if(!by[r.k])by[r.k]={k:r.k,t:r.t,raw:[],sc:0};by[r.k].sc=Math.max(by[r.k].sc,r.sc||0);for(var b=0;b<r.items.length;b++){var x=r.items[b];if(r.k=='mus'){if(seenMus[x.k])continue;seenMus[x.k]=1}by[r.k].raw.push(x)}}}
 add(S.parts.local||[]);for(i=0;i<REMOTE.length;i++)add(S.parts[REMOTE[i]]||[]);
 var curK=S.rows[S.r]&&S.rows[S.r].k,curC=S.R[S.r]?S.R[S.r].c:0,old={};for(i=0;i<S.R.length;i++)if(S.rows[i])old[S.rows[i].k]=S.R[i].c;
 var rows=[];for(i=0;i<ORDER.length;i++){var g=by[ORDER[i]];if(!g)continue;var raw=g.raw.slice(0,24),its=[];for(j=0;j<raw.length;j++){var it=item(g.k,raw[j],raw);if(it)its.push(it)}if(its.length)rows.push({k:g.k,t:g.t,items:its,sc:g.sc,o:i})}
 /* rangées par pertinence (nom exact d'abord), puis ordre fixe : chaînes, guide, Jellyfin, YouTube, Twitch, musique */
 rows.sort(function(a,b){return (b.sc-a.sc)||(a.o-b.o)});
 page.innerHTML='';S.rows=rows;S.R=rows.map(function(r){return {c:Math.min(old[r.k]||0,r.items.length-1),el:null}});S.r=0;
 if(S.zone=='res')for(i=0;i<rows.length;i++)if(rows[i].k==curK)S.r=i;if(S.zone=='res'&&!rows.length)S.zone='kb';
 layout();status()}
function status(){var n=0;for(var i=0;i<S.rows.length;i++)n+=S.rows[i].items.length;var P=Object.keys(S.pend),q=trim(S.q),m=root.querySelector('.msg');
 var nm={local:'chaînes et guide','tw,mus':'Twitch et musique','yt,jw':'YouTube et streaming'};
 st.textContent=P.length?'Recherche en cours : '+P.map(function(p){return nm[p]}).join(', ')+'…':(q&&S.ms.local!=null?n+' résultat'+(n>1?'s':'')+' · chaînes et guide en '+S.ms.local+' ms':'');
 m.style.display=S.rows.length?'none':'block';
 m.innerHTML=!q?'Tape quelques lettres avec le clavier (ou les chiffres de la télécommande pour un numéro de chaîne).<br>Chaînes TV, programmes du guide, films et séries, YouTube, Twitch en direct et musique : tout arrive ici.':(P.length?'Recherche…':(S.err?'Recherche indisponible : le relais du PC ne répond pas. Réessaie dans un instant.':'Aucun résultat pour « '+esc(q)+' »'))}
/* ---------- rendu des rangées (virtualisées) ---------- */
function cardHTML(it){var h='';
 if(it.kind=='chn'){h+='<div class="ctr" style="background:'+esc(it.col)+'">'+(it.logo?'<i class="lz" data-src="'+esc(img(it.logo,180,100,'contain'))+'"></i>':'<span style="position:absolute;left:0;width:'+CW+'px;top:60px;text-align:center;font-size:34px;font-weight:800">'+esc(it.t)+'</span>')+'</div><div class="num">'+it.num+'</div>'}
 else if(it.av&&!it.img){h+='<div class="ctr" style="background:#1d1d26"><i class="lz av" data-src="'+esc(img(it.av,130,130))+'"></i></div>'}
 else if(it.sq){h+='<div class="ctr" style="background:#1d1d26"><i class="lz sq" data-src="'+esc(img(it.sq,169,169))+'"></i></div>'}
 else if(it.img){h+='<i class="lz full" data-src="'+esc(img(it.img,CW,CH))+'"></i>'}
 else if(it.logo){h+='<div class="ctr" style="background:#2a2a33"><i class="lz" data-src="'+esc(img(it.logo,180,100,'contain'))+'"></i></div>'}
 if(it.kind=='epg'){if(it.img&&it.logo)h+='<div class="chip"><i class="lz" data-src="'+esc(img(it.logo,64,36,'contain'))+'"></i></div>';if(it.live)h+='<div class="prog"><i style="width:'+pct(it.s,it.e)+'%"></i></div>';else h+='<div class="tg">'+hm(it.s)+'</div>'}
 if(it.kind=='tw'&&it.live)h+='<div class="lv">LIVE</div>';
 if(it.kind=='yt'&&it.tag)h+='<div class="tg">'+esc(it.tag)+'</div>';
 if(it.pct)h+='<div class="prog"><i style="width:'+it.pct+'%"></i></div>';
 return '<div class="in">'+h+'</div><div class="lb">'+esc(it.lab||it.t)+'</div>'}
function lazy(){clearTimeout(S.lzT);S.lzT=setTimeout(function step(){if(!S.on)return;var ph=page.querySelector('i.lz');if(!ph)return;var im=new Image();im.className=ph.className.replace('lz','').replace(/^\s+|\s+$/g,'');im.src=ph.getAttribute('data-src');
 im.onerror=function(){this.style.visibility='hidden'};ph.parentNode.replaceChild(im,ph);S.lzT=setTimeout(step,30)},100)}
function rowEl(i){var s=S.R[i];if(s.el)return s;var e=el('div','row');e.style.top=(ROW0+i*RH)+'px';e.innerHTML='<div class="rh">'+esc(S.rows[i].t)+' <span style="color:rgba(255,255,255,.4)">'+S.rows[i].items.length+'</span></div><div class="strip"></div>';page.appendChild(e);s.el=e;s.strip=e.lastChild;s.cards={};return s}
function syncRow(i){var s=rowEl(i),n=S.rows[i].items.length,f=Math.max(0,Math.min(s.c-1,n-3));if(s.c==0)f=0;tr(s.strip,-f*PITCH,0);
 var a=Math.max(0,f-1),b=Math.min(n-1,f+4);for(var j in s.cards)if(j<a||j>b){s.strip.removeChild(s.cards[j]);delete s.cards[j]}
 for(var k=a;k<=b;k++){if(!s.cards[k]){var c=el('div','cd');c.style.left=(k*PITCH)+'px';c.innerHTML=cardHTML(S.rows[i].items[k]);s.strip.appendChild(c);s.cards[k]=c}
  var cl='cd'+(S.zone=='res'&&i==S.r&&k==s.c?' f':'');if(s.cards[k].className!=cl)s.cards[k].className=cl}
 s.el.className='row'+(S.zone=='res'&&i<S.r?' gone':'')}
function layout(){var top=S.zone=='res'?S.r:0;tr(page,0,S.zone=='res'?-top*RH:ROWK-ROW0);
 for(var i=0;i<S.R.length;i++){if(i>=top-1&&i<=top+VIS)syncRow(i);else if(S.R[i].el&&(i<top-2||i>top+VIS+1)){page.removeChild(S.R[i].el);S.R[i].el=null}}
 showDet();lazy()}
function cur(){var r=S.rows[S.r];return r&&S.zone=='res'?r.items[S.R[S.r].c]:null}
function showDet(){var it=cur(),k=det.children;if(!it){det.style.display='none';return}det.style.display='block';k[0].textContent=it.kk||'';k[1].textContent=it.t||'';k[2].textContent=it.m||''}
function draw(){drawQ();drawKb();drawSg();layout()}
/* ---------- touches ---------- */
function addc(c){if(S.q.length>=60)return;S.q+=c;typed()}
function toRes(){if(!S.rows.length)return false;S.zone='res';S.r=0;drawKb();drawSg();drawQ();layout();return true}
function key(e){var k=e.keyCode,BK=(k==10009||k==27);if(e.preventDefault&&(BK||k==8||(k>=37&&k<=40)))e.preventDefault();
 if(k>=48&&k<=57){addc(String.fromCharCode(k));return}if(k>=96&&k<=105){addc(String(k-96));return}
 if(k>=65&&k<=90&&!e.ctrlKey&&!e.altKey&&!e.metaKey){addc(String.fromCharCode(k+32));return}
 if(k==32){addc(' ');return}
 if(k==8||k==46){if(S.q){S.q=S.q.slice(0,-1);typed()}return}
 if(BK){if(S.zone=='res'){S.zone='kb';draw();return}leaveToHome();return}
 if(S.zone=='kb'){
  if(k==37){if(S.kr==6)S.kc=S.kc<3?0:S.kc<5?0:3;else if(S.kc>0)S.kc--}
  else if(k==39){if(S.kr==6){if(S.kc<3)S.kc=3;else if(S.kc<5)S.kc=5;else{if(toRes())return}}else if(S.kc<6)S.kc++;else{if(toRes())return}}
  else if(k==38){if(S.kr>0){S.kr--;if(S.kr==5&&S.kc>6)S.kc=6}}
  else if(k==40){if(S.kr<6){S.kr++;if(S.kr==6)S.kc=S.kc<3?0:S.kc<5?3:5}else if(allSugs().length){S.zone='sug';S.si=0;drawSg()}}
  else if(k==13){var i=kbIdx();if(i<KEYS.length)addc(KEYS[i]);else if(i==KEYS.length)addc(' ');else if(i==KEYS.length+1){S.q=S.q.slice(0,-1);typed()}else{S.q='';typed()}return}
  drawKb();return}
 if(S.zone=='sug'){var L=allSugs();
  if(k==38){if(S.si>0)S.si--;else{S.zone='kb';S.kr=6;S.kc=0}}else if(k==40){if(S.si<L.length-1)S.si++}else if(k==39){if(toRes())return}
  else if(k==13&&L[S.si]){S.q=L[S.si];S.zone='kb';S.kr=0;S.kc=0;typed();drawKb();return}
  drawKb();drawSg();return}
 if(S.zone=='res'){var s=S.R[S.r],n=S.rows[S.r]?S.rows[S.r].items.length:0;if(!s){S.zone='kb';draw();return}
  if(k==37){if(s.c>0){s.c--;syncRow(S.r);showDet();lazy()}else{S.zone='kb';S.kc=6;if(S.kr==6)S.kr=5;draw()}}
  else if(k==39){if(s.c<n-1){s.c++;syncRow(S.r);showDet();lazy()}}
  else if(k==38){if(S.r>0){S.r--;layout()}}
  else if(k==40){if(S.r<S.rows.length-1){S.r++;layout()}}
  else if(k==13){var it=cur();if(it&&it.go)it.go()}}}
/* ---------- ouverture / retour ---------- */
var atvOpen=null;
function hookAtv(){if(atvOpen||!window.ATV)return;atvOpen=ATV.open;ATV.open=function(){if(S.ret){S.ret=0;open(true);return}return atvOpen.apply(ATV,arguments)}}
function leave(){S.ret=1;S.on=false;root.style.display='none'}
function leaveToHome(){close();try{var T=document.querySelectorAll('#atv .tab');for(var i=0;i<T.length;i++)if(T[i].textContent=='Recherche'){ATV.S.zone='tabs';ATV.S.tab=i}}catch(e){}(atvOpen||ATV.open).call(ATV)}
function open(back){try{if(window.YTV&&YTV.on&&YTV.close)YTV.close()}catch(e_y){}hookAtv();if(!root)mk();try{if(window.ATV&&ATV.on)ATV.close()}catch(e){}S.on=true;S.ret=0;root.style.display='block';UI.showTop(false);
 try{var v=document.getElementById('v');if(v&&v.src){v.pause();v.removeAttribute('src');v.load()}}catch(e){}
 if(!back){S.zone='kb';S.kr=0;S.kc=0}draw();status()}
function close(){S.on=false;S.ret=0;clearTimeout(S.lzT);abortAll();if(root)root.style.display='none'}
return {open:open,close:close,key:key,get on(){return S.on},S:S,type:function(q){S.q=String(q||'');typed()}}})();
