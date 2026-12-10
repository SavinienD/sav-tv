/* Sav TV — accueil façon Apple TV (tvOS) : backdrop de l'élément sélectionné, barre d'onglets pilule, rangées de cartes 16:9.
   ES5 strict, animations transform/opacity uniquement, rangées et cartes virtualisées. */
var ATV=(function(){
var RL=UI.RL,esc=UI.esc,CW=420,CH=236,PITCH=460,RH=380,ROW0=620;
var TABS=[{t:'Accueil',k:'home'},{t:'Guide TV',k:'guide'},{t:'Films et séries',k:'flm'},{t:'YouTube',k:'ytv'},{t:'Musique',k:'mus'},{t:'Recherche',k:'search'},{t:'Réglages',k:'set'}];var TABS0=TABS.slice();  /* onglets_hooks : Musique masquée quand /version dit yt:0 (Oracle sans PC) */
function ytMask(off){S.ytOff=off;TABS=off?TABS0.filter(function(t){return t.k!='mus'&&t.k!='ytv'}):TABS0.slice();if(S.tab>=TABS.length)S.tab=TABS.length-1;if(!tabsEl)return;tabsEl.innerHTML=TABS.map(function(t){return '<div class="tab">'+t.t+'</div>'}).join('');if(off&&S.src=='mus'){S.tab=0;setSrc('home')}else if(S.data&&(S.src||'home')=='home')render();else drawTabs()}
function ytChk(){var n=new Date().getTime();if(n-(S.ytT||0)<60000)return;S.ytT=n;getJ('version',function(v){if(v&&(v.yt===0)!=!!S.ytOff)ytMask(v.yt===0)})}
var TT='xvvl3S1TT1.TizenTubeStandalone',MAPPS={spotify:{id:'3201606009684',n:'Spotify'},deezer:{id:'3201608010191',n:'Deezer'},ytmusic:{id:'',n:'YouTube Music'}};
function appCard(brand,name,sub,fn){return {kind:'app',kk:'Application',t:name,m:sub||'',brand:brand,lab:name,go:fn}}
var S={on:false,zone:'rows',tab:0,r:0,rows:[],R:[],data:null,bdi:0,bdT:0,lzT:0,lastBd:''};var root,page,tabsEl,info,bds,clk,ld;
function img(u,w,h,m){return u?RL+'img?m='+(m||'cover')+'&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function hm(t){var d=new Date(t*1000);return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}
function pct(s,e){var n=Date.now()/1000;return Math.max(0,Math.min(100,Math.round((n-s)*100/Math.max(1,e-s))))}
function mk(){root=UI.el('div','');root.id='atv';
 root.innerHTML='<img class="bd"><img class="bd"><img class="gr" src="assets/atv_grad.png"><div class="dim"></div><div class="info"><div class="kk"></div><div class="tt"></div><div class="mm"></div><div class="pb"><i></i></div></div><div class="page"></div><div class="ld">Chargement…</div><div class="tabs"></div><div class="clk"></div>';
 document.body.appendChild(root);page=root.querySelector('.page');tabsEl=root.querySelector('.tabs');info=root.querySelector('.info');bds=root.querySelectorAll('img.bd');clk=root.querySelector('.clk');ld=root.querySelector('.ld');
 for(var i=0;i<2;i++)bds[i].onload=function(){var o=bds[S.bdi];if(this===o)return;this.className='bd v';o.className='bd';S.bdi=S.bdi?0:1};
 tabsEl.innerHTML=TABS.map(function(t,i){return '<div class="tab">'+t.t+'</div>'}).join('');
 function tick(){var d=new Date();clk.textContent=('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}tick();setInterval(tick,15000)}
/* ---------- données -> rangées ---------- */
function fpos(id){return +localStorage.getItem('pos_'+id)||0}
function filmItem(x,kk){var p=fpos(x.id);return {kind:'film',kk:kk||'Film gratuit · Pluto TV',t:x.t,m:[x.y,x.ep||x.g,x.min?x.min+' min':''].filter(function(a){return a}).join('  ·  '),img:x.bg||x.img,bd:x.bg||x.img,lab:x.t+(p>60&&x.min?' — reprise à '+Math.floor(p/60)+' min':''),go:function(){go('film',x)}}}
function persoRows(d){var R=[],seen={},rep=[];function chk(x){if(!x||!x.id||seen[x.id])return;seen[x.id]=1;var p=fpos(x.id);if(p>60&&x.min&&p<x.min*60-120)rep.push(x)}
 (S.avoir||[]).forEach(chk);(d.films||[]).forEach(function(r){r.items.forEach(chk)});(d.series||[]).forEach(function(r){r.items.forEach(chk)});
 if(rep.length)R.push({t:'Reprendre',items:rep.map(function(x){return filmItem(x,'Reprendre')})});
 if(S.avoir&&S.avoir.length)R.push({t:'À voir',items:S.avoir.map(function(x){return filmItem(x,'À voir')})});return R}
function build(d){var R=[],RF=[],RS=[];
 if(d.tw){d.tw.forEach(function(r){var it=r.items.filter(function(x){return !x.search});if(it.length)R.push({t:r.t,items:it.map(function(h){return {kind:'tw',login:h.login,live:h.live,kk:h.live?('Twitch · '+(h.game||'en direct')):'Twitch · hors ligne',t:h.name,m:h.title||'',img:h.img,abs:1,live:h.live,bd:h.live?h.img:'',lab:h.name+(h.live?' — '+UI.kfmt(h.viewers)+' spectateurs':' — hors ligne'),go:function(){if(h.live)go('twlive',{login:h.login,name:h.name,title:h.title,game:h.game,viewers:h.viewers});else UI.toast(esc(h.name)+' est hors ligne',2500)}}})})});return R}
 if(d.live&&d.live.length)R.push({t:'En direct',items:d.live.map(function(c){return {kind:'live',kk:'En direct · '+c.num+' '+c.n,t:c.t,m:hm(c.s)+' – '+hm(c.e)+(c.nx?'   ·   Ensuite : '+c.nx:''),s:c.s,e:c.e,img:c.img,logo:c.l,col:c.col,bd:c.img,lab:c.n+' — '+c.t,go:function(){go('chn',c.num)}}})});
 if(window.GUIDE2&&d.live&&!d.tw&&!d.mus&&!d.flmtab)R=GUIDE2.atvRow(R);if(!d.mus)R=R.concat(persoRows(d));
 if((d.youtube&&!d.youtube.length)||(d.mus&&d.mus.off)||S.ytOff)ytChk();if(d.youtube&&!S.ytOff)R.push({t:'YouTube',items:[appCard('youtube','YouTube sans pub','Recherche, chaînes, abonnements — sans publicité',function(){if(window.YTV){close();YTV.open()}else go('app',{id:'111299001912'})})].concat(d.youtube.map(function(v){return {kind:'yt',kk:'YouTube · '+v.ch,t:v.t,m:'',img:v.img,bd:v.img,lab:v.ch+' — '+v.t,go:function(){go('yt',{key:v.k,t:v.t,id:v.id,ch:v.ch,img:v.img,list:d.youtube})}}}))});
 if(d.twitch)R.push({t:'Twitch',items:[appCard('twitch','Twitch','Tous les lives',function(){go('twapp')})].concat(d.twitch.map(function(h){return {kind:'tw',login:h.login,live:true,kk:'Twitch · '+h.game,t:h.name,m:h.title,img:RL+h.img.slice(1),abs:1,bd:RL+h.img.slice(1),lab:h.name+' — '+UI.kfmt(h.viewers)+' spectateurs',go:function(){go('twlive',h)}}}))});
 (d.series||[]).forEach(function(r){if(r.items.length)RS.push({t:'Séries · '+r.t,items:r.items.map(function(x0){var x={};for(var q in x0)x[q]=x0[q];x.g=x0.ep+(x0.g?'  ·  '+x0.g:'');return {kind:'film',kk:'Série gratuite · Pluto TV',t:x.t,m:x0.ep,img:x.bg||x.img,bd:x.bg||x.img,lab:x.t,go:function(){go('film',x)}}})})});
 if(d.mus){var M=d.mus,PN=M.pays||'France';if(M.fav&&M.fav.length)R.push({t:'Tes favoris',items:M.fav.map(function(s,i){return {kind:'mus',kk:'Favori · n°'+(i+1),t:s.t,m:s.a,img:s.img,bd:s.img,lab:s.a+' — '+s.t,go:function(){go('mus',{list:M.fav,i:i,src:'Tes favoris'})}}})});[['ytmusic','YouTube Music','ytm','Top clips '+PN],['spotify','Spotify','spotify','Top 50 '+PN],['deezer','Deezer','deezer','Top Deezer '+PN]].forEach(function(c){var A=MAPPS[c[0]];
  R.push({t:c[1]+' · '+c[3],items:[appCard(c[0],c[1],c[0]=='ytmusic'?'Recherche, artistes, albums, mix':'Ouvrir l\'application',function(){go('mapp',c[0])})].concat((M[c[2]]||[]).map(function(s,i){return {kind:'mus',kk:c[1]+' · n°'+(i+1),t:s.t,m:s.a,img:s.img,bd:s.img,lab:s.a+' — '+s.t,go:function(){go('mus',{list:M[c[2]]||[],i:i,src:c[1]})}}}))})})}
 (d.films||[]).forEach(function(r){if(r.items.length)RF.push({t:r.t,items:r.items.map(function(x){return {kind:'film',kk:'Film gratuit · Pluto TV',t:x.t,m:[x.y,x.g,x.min?x.min+' min':''].filter(function(a){return a}).join('  ·  '),img:x.bg||x.img,bd:x.bg||x.img,lab:x.t,go:function(){go('film',x)}}})})});
 for(var z=0;z<Math.max(RF.length,RS.length);z++){if(RF[z])R.push(RF[z]);if(RS[z])R.push(RS[z])}
 var apps=(window.SYS&&SYS.S&&SYS.S.apps)||[];apps=apps.filter(function(a){return !/spotify|deezer|youtube ?music|tizentube/i.test(a.id+' '+a.name)});if(apps.length&&!d.flmtab&&!d.mus)R.push({t:'Applications',items:apps.map(function(a){var b=brandOf(a.id,a.name);return {kind:'app',kk:'Application',t:/tizentube/i.test(a.id)?'YouTube sans pub':a.name,m:'',brand:b,ic:a.iconPath,lab:/tizentube/i.test(a.id)?'YouTube sans pub':a.name,go:function(){go('app',a)}}})});
 if(window.RPL&&d.flmtab&&!d.tw&&!d.mus)R=RPL.merge(R,'flm');
 if(window.JF&&!d.tw&&!d.mus)R=JF.merge(R,d.flmtab?'flm':'home');
 return R}
function cardHTML(it){var h='<div class="sh"></div><div class="bx">';
 if(it.kind=='app'){var b=it.brand&&BRAND[it.brand];h+='<div class="ctr" style="background:'+(b?b.bg:'#2c2c34')+'">'+(b?brandSvg(it.brand,96):'<span style="font-size:40px;font-weight:800">'+esc(it.t)+'</span>')+'</div>'}
 else{if(it.img)h+='<i class="lz" data-src="'+esc(it.abs?it.img:img(it.img,CW,CH))+'"></i>';else h+='<div class="ctr" style="background:'+(it.col||'#2c2c34')+'"></div>';
  if(it.kind=='live'){h+='<div class="chip">'+(it.logo?'<i class="lz" data-src="'+esc(img(it.logo,78,42,'contain'))+'"></i>':'')+'</div><div class="prog"><i style="width:'+pct(it.s,it.e)+'%"></i></div>'}
  if(it.kind=='tw'&&it.live!==false)h+='<div class="lv">LIVE</div>';
  if(it.pct)h+='<div class="prog"><i style="width:'+it.pct+'%"></i></div>'}
 return '<div class="in">'+h+'</div><div class="sn"></div></div><div class="lb">'+esc(it.lab||it.t)+'</div>'}
function lazy(){/*PERF_LZ*/var pf=(window.PERF&&PERF.on)||{};clearTimeout(S.lzT);S.lzT=setTimeout(function step(){var ph=page.querySelector('i.lz');if(!ph)return;var im=new Image();im.className=ph.parentNode.className=='chip'?'':'full';
 if(pf.lzpre){ph.className='lzw';im.onload=function(){if(ph.parentNode)ph.parentNode.replaceChild(im,ph)};im.onerror=function(){if(ph.parentNode)ph.parentNode.removeChild(ph)};im.src=ph.getAttribute('data-src');S.lzT=setTimeout(step,40);return}
 im.src=ph.getAttribute('data-src');
 im.onerror=function(){this.style.visibility='hidden'};ph.parentNode.replaceChild(im,ph);S.lzT=setTimeout(step,40)},pf.lzidle?700:120)}
function rowEl(i){var st=S.R[i];if(st.el)return st;var e=UI.el('div','row');e.style.top=(ROW0+i*RH)+'px';e.innerHTML='<div class="rh">'+esc(S.rows[i].t)+'</div><div class="strip"></div>';page.appendChild(e);st.el=e;st.strip=e.lastChild;st.cards={};return st}
function syncRow(i){var st=rowEl(i),n=S.rows[i].items.length,s=Math.max(0,Math.min(st.c-1,n-4));if(st.c==0)s=0;var x=-s*PITCH;
 st.strip.style.webkitTransform='translate3d('+x+'px,0,0)';st.strip.style.transform='translate3d('+x+'px,0,0)';
 var a=Math.max(0,s-1),b=Math.min(n-1,s+5);for(var j in st.cards)if(j<a||j>b){st.strip.removeChild(st.cards[j]);delete st.cards[j]}
 for(var k=a;k<=b;k++){if(!st.cards[k]){var c=UI.el('div','cd');c.style.left=(k*PITCH)+'px';c.innerHTML=cardHTML(S.rows[i].items[k]);st.strip.appendChild(c);st.cards[k]=c}
  st.cards[k].className='cd'+(S.zone=='rows'&&i==S.r&&k==st.c?' f':'')}
 st.el.className='row'+(i<S.r?' gone':'')}
function layout(){var y=-(S.r*RH);page.style.webkitTransform='translate3d(0,'+y+'px,0)';page.style.transform='translate3d(0,'+y+'px,0)';
 for(var i=0;i<S.R.length;i++){if(i>=S.r-1&&i<=S.r+2)syncRow(i);else if(S.R[i].el&&(i<S.r-2||i>S.r+3)){page.removeChild(S.R[i].el);S.R[i].el=null}}
 root.className=S.zone=='rows'&&S.r>0?'deep':'';drawTabs();showInfo();lazy()}
function drawTabs(){var T=tabsEl.children,cs=S.src||'home';for(var i=0;i<T.length;i++)T[i].className='tab'+(S.zone=='tabs'&&i==S.tab?' f':(TABS[i].k==cs?' cur':''))}
function cur(){var row=S.rows[S.r];return row?row.items[S.R[S.r].c]:null}
function showInfo(){var it=cur();if(!it){return}
 info.querySelector('.kk').textContent=it.kk||'';info.querySelector('.tt').textContent=it.t||'';info.querySelector('.mm').textContent=it.m||'';
 var pb=info.querySelector('.pb');if(it.kind=='live'){pb.style.display='block';pb.firstChild.style.width=pct(it.s,it.e)+'%'}else if(it.pct){pb.style.display='block';pb.firstChild.style.width=it.pct+'%'}else pb.style.display='none';
 var u=it.bd?(it.abs?it.bd:img(it.bd,960,540)):'';clearTimeout(S.bdT);S.bdT=setTimeout(function(){if(u&&u!=S.lastBd){S.lastBd=u;bds[S.bdi?0:1].src=u}},450)}
function getJ(u,cb){var x=new XMLHttpRequest();x.open('GET',RL+u);x.timeout=60000;x.onload=function(){var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}if(d&&d.err)d=null;cb(d)};x.onerror=x.ontimeout=function(){cb(null)};x.send()}
function retry(src){clearTimeout(S.reT);S.reT=setTimeout(function(){if(S.on&&(S.src||'home')==src)load()},5000)}  /* un seul réessai en attente, jamais écran fermé */
function fail(src){ld.textContent=src=='mus'?'Classements musique en préparation — réessai…':'Serveur injoignable — réessai…';if(!S.rows.length){S.zone='tabs';drawTabs()}retry(src)}
function loadAvoir(){getJ('films/avoir.json',function(r){if(r&&r.length!==undefined){S.avoir=r;if(S.on&&S.data&&(S.src||'home')!='mus')render()}})}
function load(){if((S.src||'home')!='mus')loadAvoir();var src=S.src||'home';
 if(window.JF&&(src=='home'||src=='flm'))JF.load(function(ch){if(ch&&S.on&&(S.src||'home')==src&&S.data){var top=S.r==0&&S.R[0]&&!S.R[0].c;render();if(top&&S.r){S.r=0;layout()}}});
 if(window.RPL&&src=='flm')RPL.load(function(ch){if(ch&&S.on&&(S.src||'home')==src&&S.data)render()});
 if(src=='tw'){TWA.load(function(ok){if(S.src!='tw')return;if(!ok){ld.textContent='Twitch injoignable — réessai…';S.zone='tabs';drawTabs();retry('tw');return}S.data={tw:TWA.S.rows};render()});return}
 if(src=='flm'){getJ('films/pluto.json',function(F){if(S.src!='flm')return;if(!F){fail(src);return}S.data={films:F,series:[],flmtab:1};render();getJ('films/series.json',function(Se){if(S.src!='flm'||!Se||!Se.length)return;S.data={films:F,series:Se,flmtab:1};render()})});return}
 if(src=='mus'){getJ('music.json',function(M){if(S.src!='mus')return;if(!M){fail(src);return}S.data={mus:M};render()});return}
 var x=new XMLHttpRequest();x.open('GET',RL+'home.json');x.timeout=30000;
 x.onload=function(){if((S.src||'home')!=src)return;var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}if(d&&d.err)d=null;if(!d){ld.textContent='Serveur injoignable — réessai…';S.zone='tabs';drawTabs();retry(src);return}S.data=d;render()};
 x.onerror=x.ontimeout=function(){ld.textContent='Serveur injoignable — réessai…';if(!S.rows.length){S.zone='tabs';drawTabs()}retry(src)};x.send()}
function render(){var keep={};S.R.forEach(function(s,i){if(S.rows[i])keep[S.rows[i].t]=s.c});var rt=S.rows[S.r]&&S.rows[S.r].t;page.innerHTML='';S.rows=build(S.data);S.R=S.rows.map(function(r){return {c:Math.max(0,Math.min(keep[r.t]||0,r.items.length-1)),el:null}});
 for(var q=0;q<S.rows.length;q++)if(S.rows[q].t==rt)S.r=q;
 if(S.r>=S.rows.length)S.r=Math.max(0,S.rows.length-1);ld.style.display=S.rows.length?'none':'block';layout()}
/* ---------- navigation ---------- */
function go(what,arg){
 if(what=='chn'){close();CHN.open(arg);return}
if(what=='twlive'){TWA.S.alt=((S.data&&S.data.twitch)||[]).map(function(h){return {login:h.login,name:h.name,live:true,title:h.title,game:h.game,viewers:h.viewers}});close();TWA.open();TWA.fromAtv();TWA.playIt({login:arg.login,name:arg.name,live:true,title:arg.title,game:arg.game,viewers:arg.viewers});return}
 if(what=='film'){close();FLM.open();FLM.fromAtv();FLM.openDet(arg);return}
 if(what=='yt'&&window.YTV&&arg.id){close();YTV.play({id:arg.id,t:arg.t,ch:arg.ch,img:arg.img},arg.list);return}
 if(what=='yt'){close();FLM.open();FLM.play({key:arg.key,id:arg.key,t:arg.t,yt:1});return}
 if(what=='twapp'){close();TWA.open();return}
 if(what=='mus'){close();MUS.open(arg.list,arg.i,arg.src);return}
 if(what=='mapp'){var A=MAPPS[arg];if(arg=='ytmusic'&&window.YTM){close();YTM.open();return}if(arg=='ytmusic'){var L=(S.data&&S.data.mus&&S.data.mus.ytm)||[];if(L.length){close();MUS.open(L,0,'YouTube Music');return}}if(!A.id){go('app',{id:'111299001912'});return}
  try{tizen.application.launch(A.id,function(){},function(){store(A)})}catch(e){store(A)}return}
 if(what=='app'){try{tizen.application.launch(arg.id,function(){},function(){})}catch(e){UI.toast('Application indisponible ici',2500)}return}}
function store(A){try{var ac=new tizen.ApplicationControl('http://tizen.org/appcontrol/operation/view',null,null,null,[new tizen.ApplicationControlData('Sub_Menu',['detail']),new tizen.ApplicationControlData('widget_id',[A.id])]);
 tizen.application.launchAppControl(ac,'org.volt.apps',function(){},function(){UI.toast(A.n+' : application absente, installe-la depuis Samsung Apps',4000)})}catch(e){UI.toast(A.n+' : application absente, installe-la depuis Samsung Apps',4000)}}
function setSrc(k){if(S.src==k)return;S.src=k;S.r=0;S.R=[];S.data=null;S.rows=[];page.innerHTML='';ld.style.display='block';ld.textContent='Chargement…';load()}
function openTab(i){var k=TABS[i].k;if(k=='home'||k=='flm'||k=='mus'){setSrc(k);if(S.rows.length){S.zone='rows';layout()}return}close();
 if(k=='guide'&&window.GUIDE2)GUIDE2.open();else if(k=='chn')CHN.open();else if(k=='flm')FLM.open();else if(k=='tw')TWA.open();else if(k=='search'){if(window.SRCH)SRCH.open();else{FLM.open();FLM.fromAtv();FLM.search()}}else if(k=='set')SYS.openSet();else if(k=='ytv'){if(window.YTV)YTV.open();else ATV.open()}}
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);if(BK&&e.preventDefault)e.preventDefault();
 if(k>=48&&k<=57){close();CHN.open(null,true);CHN.key(e);return}
 if(S.zone=='tabs'){if(k==37&&S.tab>0){S.tab--;drawTabs()}else if(k==39&&S.tab<TABS.length-1){S.tab++;drawTabs()}else if(k==40||BK){if(BK&&(S.src||'home')!='home'){S.tab=0;setSrc('home');drawTabs();return}if(BK)return;if(S.rows.length){S.zone='rows';layout()}}else if(k==13)openTab(S.tab);return}
 if(!S.rows.length){S.zone='tabs';for(var q=0;q<TABS.length;q++)if(TABS[q].k==(S.src||'home'))S.tab=q;drawTabs();if(k==13)openTab(S.tab);else if(k==37&&S.tab>0){S.tab--;drawTabs()}else if(k==39&&S.tab<TABS.length-1){S.tab++;drawTabs()}return}
 var st=S.R[S.r];if(!st)return;var n=S.rows[S.r].items.length;
 if(k==37){if(st.c>0){st.c--;syncRow(S.r);showInfo();lazy()}}
 else if(k==39){if(st.c<n-1){st.c++;syncRow(S.r);showInfo();lazy()}}
 else if(k==38){if(S.r>0){S.r--;layout()}else{S.zone='tabs';for(var q=0;q<TABS.length;q++)if(TABS[q].k==(S.src||'home'))S.tab=q;layout()}}
 else if(k==40){if(S.r<S.rows.length-1){S.r++;layout()}}
 else if(k==13){var it=cur();if(it&&it.go)it.go()}
 else if(BK){if(S.r>0){S.r=0;layout()}else{S.zone='tabs';for(var q=0;q<TABS.length;q++)if(TABS[q].k==(S.src||'home'))S.tab=q;layout()}}}
function open(){if(!root)mk();S.on=true;root.style.display='block';UI.showTop(false);try{var v=document.getElementById('v');v.pause();v.removeAttribute('src');v.load()}catch(e){}
 if(S.data)render();load();clearInterval(S.rt);S.rt=setInterval(function(){if(S.on)load()},120000)}
function close(){S.on=false;clearInterval(S.rt);clearTimeout(S.reT);if(root)root.style.display='none'}
return {render:function(){if(S.data)render()},open:open,close:close,key:key,get on(){return S.on},S:S}})();
