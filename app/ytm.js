/* Sav TV : « YouTube Music » (Accueil, Recherche, Récents ; pages artiste, album, playlist, humeur ; lecteur avec file d'attente, mix sans fin).
   Données : relais /yt/m/* (ytm.py, Innertube music.youtube.com sans compte). Lecture : /yt/warm + /tw/y_<hex>/start + /yt/hls (sans pub).
   ES5 strict, style Apple TV (même moteur de rangées que l'accueil). La musique continue quand on quitte le lecteur pour naviguer (barre « En cours »).
   Intégration : <script src="ytm.js"> après ytv.js et AVANT keys.js ; YTM.open() (onglet Musique, carte « YouTube Music »). */
var YTM=(function(){
var RL=UI.RL,esc=UI.esc,CW=280,PITCH=316,ROW0=560,RH=430,VIS=6;
var TABS=[{t:'Accueil',k:'home'},{t:'Recherche',k:'search'},{t:'Récents',k:'hist'}];
var XI={shuffle:'<path d="m18 14 4 4-4 4"/><path d="m18 2 4 4-4 4"/><path d="M2 18h1.973a4 4 0 0 0 3.3-1.7l5.454-7.6a4 4 0 0 1 3.3-1.7H22"/><path d="M2 6h1.972a4 4 0 0 1 3.6 2.2"/><path d="M22 18h-6.041a4 4 0 0 1-3.3-1.8l-.359-.45"/>',
 radio:'<path d="M4.9 19.1C1 15.2 1 8.8 4.9 4.9"/><path d="M7.8 16.2c-2.3-2.3-2.3-6.1 0-8.5"/><circle cx="12" cy="12" r="2"/><path d="M16.2 7.8c2.3 2.3 2.3 6.1 0 8.5"/><path d="M19.1 4.9C23 8.8 23 15.1 19.1 19"/>',
 'list-music':'<path d="M21 15V6"/><path d="M18.5 18a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z"/><path d="M12 12H3"/><path d="M16 6H3"/><path d="M12 18H3"/>',
 'skip-forward':'<polygon points="5 4 15 12 5 20 5 4"/><line x1="19" x2="19" y1="5" y2="19"/>',
 'delete':'<path d="M10 5a2 2 0 0 0-1.344.519l-6.328 5.74a1 1 0 0 0 0 1.481l6.328 5.741A2 2 0 0 0 10 19h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2z"/><path d="m12 9 6 6"/><path d="m18 9-6 6"/>',
 space:'<path d="M22 17v1c0 .5-.5 1-1 1H3c-.5 0-1-.5-1-1v-1"/>',
 trash:'<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
 'audio-lines':'<path d="M2 10v3"/><path d="M6 6v11"/><path d="M10 3v18"/><path d="M14 8v7"/><path d="M18 5v13"/><path d="M22 10v3"/>'};
for(var q0 in XI)if(!ICON[q0])ICON[q0]=XI[q0];
var KEYS=['a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z','\'','-','1','2','3','4','5','6','7','8','9','0','é','è','à','ç'];
var S={on:false,view:'home',tabView:'home',zone:'rows',tab:0,r:0,rows:[],R:[],bdi:0,lastBd:'',pos:{},stack:[],home:null,page:null,
 q:'',sugs:[],res:[],lastQ:'',kr:0,kc:0,si:0,ri:0,sz:'kb'};
var root,page,tabsEl,info,bds,clk,ld,sr,mini,pl;
/* ---------- utilitaires ---------- */
function img(u,w,h,m){return u?RL+'img?m='+(m||'cover')+'&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function getJ(u,cb,to){var x=new XMLHttpRequest();x.open('GET',RL+u);x.timeout=to||30000;x.onload=function(){var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}if(d&&d.err)d=null;cb(d,x.status)};x.onerror=x.ontimeout=function(){cb(null,0)};x.send()}
function logT(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent(t));x.send()}catch(e){}}
function hexKey(id){var h='';for(var i=0;i<id.length;i++)h+=('0'+id.charCodeAt(i).toString(16)).slice(-2);return 'y_'+h}
function fmtT(s){s=Math.max(0,Math.floor(s||0));var h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return (h?h+':'+('0'+m).slice(-2):m)+':'+('0'+x).slice(-2)}
function tr(e,x,y){var v='translate3d('+x+'px,'+y+'px,0)';e.style.webkitTransform=v;e.style.transform=v}
function V(){return document.getElementById('v')}
function lsGet(k,d){try{var v=JSON.parse(localStorage.getItem(k)||'null');return v==null?d:v}catch(e){return d}}
function lsSet(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
function slim(x){var o={k:'t',id:x.id,t:x.t,a:x.a||'',aid:x.aid||'',al:x.al||'',alid:x.alid||'',d:x.d||'',s:x.s||0,img:x.img||''};if(x.np)o.np=1;return o}
function ok(x){return x&&!x.np}
/* ---------- éléments ---------- */
var KK={t:'Titre',al:'Album',pl:'Playlist',ar:'Artiste',mood:'Ambiance'};
function meta(x){if(x.k=='t')return [x.a,x.al,x.d,x.np?'Réservé à YouTube Music Premium':''].filter(function(a){return a}).join('  ·  ');if(x.k=='al')return [x.typ&&x.typ!='Album'?x.typ:'',x.a,x.y].filter(function(a){return a}).join('  ·  ');if(x.k=='ar')return x.sub||'';if(x.k=='pl')return x.a||'';return ''}
function sub(x){if(x.k=='t')return x.a||x.d||'';if(x.k=='al')return [x.y,x.a].filter(function(a){return a}).join(' · ')||x.typ||'';if(x.k=='ar')return x.sub||'Artiste';if(x.k=='pl')return x.a||'Playlist';return ''}
function it(x,kk,list){return {kind:x.k,x:x,id:x.id,kk:kk||(x.clip?'Clip':KK[x.k]||''),t:x.t,m:meta(x),img:x.img,list:list}}
function act(icon,t,m,fn){return {kind:'act',icon:icon,kk:'',t:t,m:m||'',go:fn}}
function css(){var s=document.createElement('style');s.textContent="#ytm{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;background:#000;color:#fff;display:none;z-index:60;font-family:Inter,Helvetica,Arial,sans-serif}#ytm .bd{position:absolute;left:0;top:0;width:1920px;height:1080px;opacity:0;-webkit-transition:opacity .5s;transition:opacity .5s}#ytm .bd.v{opacity:.75}#ytm .gr{position:absolute;left:0;top:0;width:1920px;height:1080px}#ytm .dim{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#000;opacity:.25;-webkit-transition:opacity .3s;transition:opacity .3s}#ytm.deep .dim{opacity:.6}#ytm.srch .dim{opacity:.85}#ytm .brand{position:absolute;left:96px;top:56px;height:56px;line-height:56px;font-size:30px;font-weight:800;letter-spacing:-.5px;white-space:nowrap;-webkit-transition:opacity .25s;transition:opacity .25s}#ytm .brand svg{vertical-align:-11px;margin-right:12px}#ytm.deep .brand,#ytm.deep .clk{opacity:0}#ytm.np .clk{display:none}#ytm.np .tabs{left:43%}#ytm .tabs{position:absolute;left:50%;top:44px;height:68px;padding:6px;border-radius:34px;background:rgba(48,48,56,.72);white-space:nowrap;-webkit-transform:translate3d(-50%,0,0);transform:translate3d(-50%,0,0);-webkit-transition:opacity .25s,-webkit-transform .3s;transition:opacity .25s,transform .3s}#ytm.deep .tabs{opacity:0;-webkit-transform:translate3d(-50%,-30px,0);transform:translate3d(-50%,-30px,0)}#ytm .tab{display:inline-block;height:56px;line-height:56px;padding:0 30px;border-radius:28px;font-size:26px;font-weight:600;color:rgba(255,255,255,.72)}#ytm .tab.cur{color:#fff;background:rgba(255,255,255,.16)}#ytm .tab.f{background:#fff;color:#111;-webkit-transform:scale(1.06);transform:scale(1.06)}#ytm .tab.np{color:#ff4f6e}#ytm .tab.np.f{color:#111}#ytm .clk{position:absolute;right:96px;top:58px;font-size:30px;font-weight:600;color:rgba(255,255,255,.85);-webkit-transition:opacity .25s;transition:opacity .25s}#ytm .info{position:absolute;left:96px;top:250px;width:1300px;-webkit-transition:opacity .25s;transition:opacity .25s}#ytm .info .kk{font-size:22px;font-weight:800;letter-spacing:2px;color:rgba(255,255,255,.8);text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytm .info .tt{margin-top:10px;font-size:64px;font-weight:800;letter-spacing:-1.5px;line-height:72px;max-height:144px;overflow:hidden}#ytm .info .mm{margin-top:14px;font-size:26px;font-weight:600;color:rgba(255,255,255,.72);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytm .info .ds{margin-top:12px;width:1100px;font-size:22px;line-height:32px;color:rgba(255,255,255,.6);max-height:64px;overflow:hidden}#ytm .page{position:absolute;left:0;top:0;width:1920px;-webkit-transition:-webkit-transform .32s cubic-bezier(.2,.85,.25,1);transition:transform .32s cubic-bezier(.2,.85,.25,1)}#ytm .row{position:absolute;left:0;width:1920px;height:430px;-webkit-transition:opacity .25s;transition:opacity .25s}#ytm .row.gone{opacity:0}#ytm .rh{position:absolute;left:96px;top:0;font-size:26px;font-weight:600;color:rgba(255,255,255,.78);white-space:nowrap}#ytm .strip{position:absolute;left:96px;top:46px;-webkit-transition:-webkit-transform .3s cubic-bezier(.2,.85,.25,1);transition:transform .3s cubic-bezier(.2,.85,.25,1)}#ytm .cd{position:absolute;top:0;width:280px;height:370px}#ytm .cd .in{position:absolute;left:0;top:0;width:280px;height:280px;-webkit-transition:-webkit-transform .24s cubic-bezier(.2,.9,.3,1.15);transition:transform .24s cubic-bezier(.2,.9,.3,1.15)}#ytm .cd .bx{position:absolute;left:0;top:0;width:280px;height:280px;border-radius:10px;overflow:hidden;background:#24242b}#ytm .cd.ar .bx{border-radius:140px}#ytm .cd .bx img.full{display:block;width:280px;height:280px}#ytm .cd .sn{position:absolute;left:0;top:0;width:280px;height:280px;border-radius:10px;background:url(assets/atv_sheen.png);background-size:100% 100%;display:none}#ytm .cd.ar .sn{border-radius:140px}#ytm .cd.f .in{-webkit-transform:scale(1.1);transform:scale(1.1)}#ytm .cd.f .sn{display:block}#ytm .cd.f .bx{box-shadow:0 18px 40px rgba(0,0,0,.6)}#ytm .cd .lb{position:absolute;left:0;top:300px;width:280px;font-size:22px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.85)}#ytm .cd .sb{position:absolute;left:0;top:330px;width:280px;font-size:19px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.5)}#ytm .cd.ar .lb,#ytm .cd.ar .sb{text-align:center}#ytm .cd.f .lb{color:#fff}#ytm .du{position:absolute;right:10px;bottom:10px;height:30px;line-height:30px;padding:0 9px;border-radius:7px;background:rgba(0,0,0,.75);font-size:19px;font-weight:700}#ytm .nb{position:absolute;left:10px;top:10px;min-width:40px;height:40px;line-height:40px;padding:0 8px;border-radius:20px;background:rgba(0,0,0,.7);font-size:20px;font-weight:800;text-align:center}#ytm .mo{position:absolute;left:0;top:0;width:280px;height:280px;background:#2c2c34}#ytm .mo i{position:absolute;left:0;top:0;width:12px;height:280px}#ytm .mo b{position:absolute;left:36px;right:20px;bottom:30px;font-size:32px;font-weight:800;line-height:38px}#ytm .act{position:absolute;left:0;top:0;width:280px;height:280px;background:#2c2c34}#ytm .act .ai{position:absolute;left:32px;top:32px}#ytm .act .at{position:absolute;left:32px;right:20px;bottom:30px;font-size:30px;font-weight:800;line-height:36px;max-height:108px;overflow:hidden}#ytm .cd.f .act{background:#fff;color:#111}#ytm .ld{position:absolute;left:96px;top:640px;font-size:26px;color:rgba(255,255,255,.6)}#ytm .mini{position:absolute;right:96px;top:46px;height:64px;line-height:64px;padding:0 28px 0 18px;border-radius:32px;background:rgba(30,30,38,.92);font-size:22px;font-weight:700;white-space:nowrap;max-width:560px;overflow:hidden;text-overflow:ellipsis;display:none;z-index:3}#ytm .mini svg{vertical-align:-7px;margin-right:12px;color:#ff4f6e}#ytm .sr{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none}#ytm.srch .sr{display:block}#ytm.srch .page,#ytm.srch .info,#ytm.srch .ld{display:none}#ytm .sr .qb{position:absolute;left:96px;top:134px;width:1728px;height:88px;border-radius:22px;background:rgba(255,255,255,.1);padding:0 34px;font-size:44px;font-weight:700;line-height:88px;white-space:nowrap;overflow:hidden}#ytm .sr .qb svg{vertical-align:-8px;margin-right:22px;opacity:.7}#ytm .sr .qb .ph{color:rgba(255,255,255,.4)}#ytm .sr .qb .cr{display:inline-block;width:3px;height:52px;background:#fff;vertical-align:-8px;margin-left:3px}#ytm .kb{position:absolute;left:96px;top:240px;width:620px;height:410px}#ytm .kb .k{position:absolute;width:80px;height:52px;line-height:52px;border-radius:12px;text-align:center;font-size:30px;font-weight:700;color:rgba(255,255,255,.85);background:rgba(255,255,255,.07)}#ytm .kb .k.w{font-size:22px}#ytm .kb .k svg{vertical-align:-6px}#ytm .kb .k.f{background:#fff;color:#111;-webkit-transform:scale(1.12);transform:scale(1.12)}#ytm .sg{position:absolute;left:780px;top:240px;width:1044px}#ytm .sg .s{height:56px;line-height:56px;padding:0 26px;margin-bottom:8px;border-radius:14px;font-size:30px;font-weight:600;color:rgba(255,255,255,.8);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytm .sg .s svg{vertical-align:-6px;margin-right:16px;opacity:.6}#ytm .sg .s.f{background:#fff;color:#111}#ytm .rs{position:absolute;left:0;top:664px;width:1920px;height:416px}#ytm .rs .strip{top:42px}#ytm .rs .rh{top:0;right:96px;overflow:hidden;text-overflow:ellipsis}#ytm .rs .rh b{color:#fff;font-weight:800}#ytm.fast .page,#ytm.fast .strip,#ytm.fast .row,#ytm.fast .cd .in,#ytm.fast .tabs,#ytm.fast .brand,#ytm.fast .clk,#ytm.fast .info,#ytm.fast .dim,#ytm.fast .bd{-webkit-transition:none;transition:none}#ytmp{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;z-index:61;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff;overflow:hidden}#ytmp .bg{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#0b0b10}#ytmp .bg img{position:absolute;left:0;top:0;width:1920px;height:1080px;opacity:.35}#ytmp .bg i{position:absolute;left:0;top:0;width:1920px;height:1080px;background:url(assets/atv_grad.png);background-size:100% 100%}#ytmp.clip .bg,#ytmp.clip .art,#ytmp.clip .tx{display:none}#ytmp .art{position:absolute;left:150px;top:190px;width:560px;height:560px;border-radius:16px;overflow:hidden;background:#24242b;box-shadow:0 30px 80px rgba(0,0,0,.6)}#ytmp .art img{display:block;width:560px;height:560px}#ytmp .tx{position:absolute;left:800px;top:250px;width:1000px}#ytmp .tx .k{font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.7);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytmp .tx .t{margin-top:14px;font-size:66px;font-weight:800;letter-spacing:-1.5px;line-height:74px;max-height:148px;overflow:hidden}#ytmp .tx .a{margin-top:14px;font-size:32px;font-weight:700;color:rgba(255,255,255,.85);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytmp .tx .al{margin-top:8px;font-size:24px;font-weight:600;color:rgba(255,255,255,.55);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytmp .tx .bar{margin-top:44px;width:1000px;height:8px;border-radius:4px;background:rgba(255,255,255,.25)}#ytmp .tx .bar i{display:block;height:8px;border-radius:4px;background:#fff;width:0}#ytmp .tx .tm{margin-top:12px;font-size:22px;font-weight:700;color:rgba(255,255,255,.7)}#ytmp .tx .tm span{float:right}#ytmp .tx .st{margin-top:26px;font-size:24px;font-weight:700;color:#ff4f6e;height:30px}#ytmp .tx .nx{margin-top:22px;font-size:22px;color:rgba(255,255,255,.6);line-height:34px}#ytmp .tx .nx b{color:rgba(255,255,255,.85);font-weight:700}#ytmp .hi{position:absolute;left:0;right:0;bottom:44px;text-align:center;font-size:21px;font-weight:600;color:rgba(255,255,255,.55)}#ytmp.clip .hi{opacity:0}#ytmp.clip.o .hi{opacity:1}#ytmp .ck{position:absolute;left:96px;bottom:110px;font-size:34px;font-weight:800;text-shadow:0 2px 8px rgba(0,0,0,.8);display:none}#ytmp.clip.o .ck{display:block}#ytmp .q{position:absolute;left:0;bottom:0;width:1920px;height:460px;background:-webkit-linear-gradient(top,rgba(0,0,0,0),rgba(0,0,0,.9) 35%);background:linear-gradient(to bottom,rgba(0,0,0,0),rgba(0,0,0,.9) 35%);display:none}#ytmp .q .rh{position:absolute;left:96px;top:60px;font-size:26px;font-weight:700;color:rgba(255,255,255,.85)}#ytmp .q .strip{position:absolute;left:96px;top:110px;-webkit-transition:-webkit-transform .3s;transition:transform .3s}#ytmp .q .cd{position:absolute;top:0;width:240px;height:320px}#ytmp .q .cd .bx{width:240px;height:240px;border-radius:10px;overflow:hidden;background:#24242b;-webkit-transition:-webkit-transform .2s;transition:transform .2s}#ytmp .q .cd .bx img{display:block;width:240px;height:240px}#ytmp .q .cd .lb{margin-top:12px;width:240px;font-size:20px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.7)}#ytmp .q .cd.cu .bx{box-shadow:0 0 0 4px #ff4f6e}#ytmp .q .cd.f .bx{-webkit-transform:scale(1.08);transform:scale(1.08);box-shadow:0 0 0 5px #fff}#ytmp .q .cd.f .lb{color:#fff}#ytmp .pz{position:absolute;left:390px;top:430px;width:80px;height:80px;border-radius:40px;background:rgba(0,0,0,.6);display:none}#ytmp .pz svg{position:absolute;left:22px;top:22px}#ytm .cd.np .bx{opacity:.35}#ytm .cd.np.f .bx{opacity:.6}#ytm .pr{position:absolute;left:10px;bottom:10px;height:30px;line-height:30px;padding:0 10px;border-radius:7px;background:rgba(0,0,0,.8);font-size:18px;font-weight:800;color:#ffd23f}#ytmp .q .cd.np .bx{opacity:.35}";document.head.appendChild(s)}
function mk(){css();root=UI.el('div','');root.id='ytm';
 root.innerHTML='<img class="bd"><img class="bd"><img class="gr" src="assets/atv_grad.png"><div class="dim"></div><div class="info"><div class="kk"></div><div class="tt"></div><div class="mm"></div><div class="ds"></div></div><div class="page"></div><div class="ld">Chargement…</div>'+
  '<div class="sr"><div class="qb"></div><div class="kb"></div><div class="sg"></div><div class="rs"><div class="rh"></div><div class="strip"></div></div></div>'+
  '<div class="brand">'+brandSvg('ytmusic',44)+'YouTube Music</div><div class="tabs"></div><div class="clk"></div><div class="mini"></div>';
 document.body.appendChild(root);page=root.querySelector('.page');tabsEl=root.querySelector('.tabs');info=root.querySelector('.info');bds=root.querySelectorAll('img.bd');clk=root.querySelector('.clk');ld=root.querySelector('.ld');sr=root.querySelector('.sr');mini=root.querySelector('.mini');
 for(var i=0;i<2;i++){bds[i].onload=function(){var o=bds[S.bdi];if(this===o)return;this.className='bd v';o.className='bd';S.bdi=S.bdi?0:1};bds[i].onerror=function(){}}
 function tick(){var d=new Date();clk.textContent=('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}tick();setInterval(tick,15000);
 kbBuild();
 pl=UI.el('div','');pl.id='ytmp';pl.innerHTML='<div class="bg"><img><i></i></div><div class="art"><img></div><div class="pz">'+ic('pause',36,'#fff')+'</div>'+
  '<div class="tx"><div class="k"></div><div class="t"></div><div class="a"></div><div class="al"></div><div class="bar"><i></i></div><div class="tm"><b></b><span></span></div><div class="st"></div><div class="nx"></div></div>'+
  '<div class="ck"></div><div class="hi"></div><div class="q"><div class="rh">À suivre</div><div class="strip"></div></div>';
 document.body.appendChild(pl);
 V().addEventListener('ended',function(){if(P.on&&!P.end&&V().currentTime>1)ended()});V().addEventListener('error',function(){if(P.on&&!P.end)onErr('error')})}
function drawTabs(){var T=tabsEl.children,h='';var L=TABS.slice();if(P.on)L.push({t:'En cours',k:'np'});S.TL=L;if(S.tab>L.length-1)S.tab=L.length-1;
 if(T.length!=L.length){tabsEl.innerHTML=L.map(function(t){return '<div class="tab">'+(t.k=='np'?ic('audio-lines',24)+' ':'')+t.t+'</div>'}).join('');T=tabsEl.children}
 for(var i=0;i<T.length;i++)T[i].className='tab'+(L[i].k=='np'?' np':'')+(S.zone=='tabs'&&i==S.tab?' f':(L[i].k==S.tabView&&S.view!='page'?' cur':''))}
/* ---------- rangées ---------- */
function cardHTML(it){var x=it.x||{},h='<div class="in"><div class="bx">';
 if(it.kind=='act')h+='<div class="act"><div class="ai">'+ic(it.icon||'play',56)+'</div><div class="at">'+esc(it.t)+'</div></div>';
 else if(it.kind=='mood')h+='<div class="mo"><i style="background:'+esc(x.col||'#ff4f6e')+'"></i><b>'+esc(x.t)+'</b></div>';
 else{h+=it.img?'<i class="lz full" data-src="'+esc(img(it.img,CW,CW))+'"></i>':'<div class="act"><div class="ai">'+ic('music',56)+'</div></div>';
  if(it.n)h+='<div class="nb">'+it.n+'</div>';if(it.kind=='t'&&x.d)h+='<div class="du">'+esc(x.d)+'</div>';if(x.np)h+='<div class="pr">Premium</div>'}
 h+='</div><div class="sn"></div></div>';
 if(it.kind!='act'&&it.kind!='mood')h+='<div class="lb">'+esc(it.t)+'</div><div class="sb">'+esc(sub(x))+'</div>';else if(it.m)h+='<div class="sb" style="top:300px">'+esc(it.m)+'</div>';
 return h}
function lazy(scope){clearTimeout(S.lzT);S.lzT=setTimeout(function step(){var ph=(scope||root).querySelector('i.lz');if(!ph){if(!scope&&S.view=='search')lazy(sr);return}var im=new Image();im.className=ph.className.replace('lz ','');im.src=ph.getAttribute('data-src');
 im.onerror=function(){this.style.visibility='hidden'};ph.parentNode.replaceChild(im,ph);S.lzT=setTimeout(step,35)},110)}
function rowEl(i){var st=S.R[i];if(st.el)return st;var e=UI.el('div','row');e.style.top=(ROW0+i*RH)+'px';e.innerHTML='<div class="rh">'+esc(S.rows[i].t)+'</div><div class="strip"></div>';page.appendChild(e);st.el=e;st.strip=e.lastChild;st.cards={};return st}
function syncRow(i){var st=rowEl(i),n=S.rows[i].items.length,s=Math.max(0,Math.min(st.c-1,n-(VIS-1)));if(st.c==0)s=0;tr(st.strip,-s*PITCH,0);
 var a=Math.max(0,s-1),b=Math.min(n-1,s+VIS);for(var j in st.cards)if(j<a||j>b){st.strip.removeChild(st.cards[j]);delete st.cards[j]}
 for(var k=a;k<=b;k++){var it=S.rows[i].items[k];if(!st.cards[k]){var c=UI.el('div','cd');c.style.left=(k*PITCH)+'px';c.innerHTML=cardHTML(it);st.strip.appendChild(c);st.cards[k]=c}
  st.cards[k].className='cd'+(it.kind=='ar'?' ar':'')+(it.x&&it.x.np?' np':'')+(S.zone=='rows'&&i==S.r&&k==st.c?' f':'')}
 st.el.className='row'+(i<S.r?' gone':'')}
function layout(){tr(page,0,-(S.r*RH));
 for(var i=0;i<S.R.length;i++){if(i>=S.r-1&&i<=S.r+2)syncRow(i);else if(S.R[i].el&&(i<S.r-2||i>S.r+3)){page.removeChild(S.R[i].el);S.R[i].el=null}}
 root.className=(S.view=='search'?'srch':(S.zone=='rows'&&S.r>0?'deep':''))+(S.fast?' fast':'');drawTabs();showInfo();lazy();drawMini()}
function cur(){var row=S.rows[S.r];return row&&S.R[S.r]?row.items[S.R[S.r].c]:null}
function setBd(u){clearTimeout(S.bdT);S.bdT=setTimeout(function(){if(u&&u!=S.lastBd){S.lastBd=u;bds[S.bdi?0:1].src=u}},420)}
function showInfo(){var it=cur(),I=(it&&it.info)||it;if(!I){info.style.opacity=0;return}info.style.opacity=1;
 info.querySelector('.kk').textContent=I.kk||'';info.querySelector('.tt').textContent=I.t||'';info.querySelector('.mm').textContent=I.m||'';info.querySelector('.ds').textContent=I.ds||'';
 var bd=I.bd||(it&&it.img);if(bd)setBd(img(bd,960,540));pf(it)}
function pf(it){clearTimeout(S.pfT);if(!it||it.kind!='t'||(it.x&&it.x.np))return;S.pfT=setTimeout(function(){getJ('yt/warm?id='+it.id,function(){},8000)},400)}
function itId(it){return it?(it.id||it.t||''):''}
function setRows(rows,key){var p=S.pos[key]||{r:0,c:{}};S.rows=rows;page.innerHTML='';
 S.R=rows.map(function(r){var q=p.c[r.t],c=0;if(q){c=q.c||0;if(q.id)for(var j=0;j<r.items.length;j++)if(itId(r.items[j])==q.id){c=j;break}}return {c:Math.max(0,Math.min(c,r.items.length-1)),el:null}});
 var ri=p.r||0;if(p.rt)for(var i=0;i<rows.length;i++)if(rows[i].t==p.rt){ri=i;break}
 S.r=Math.max(0,Math.min(ri,rows.length-1));ld.style.display=rows.length?'none':'block';layout()}
function posKey(){return S.view=='page'&&S.page?'p:'+S.page.k+':'+S.page.id:S.view}
function savePos(){var c={};S.rows.forEach(function(r,i){if(S.R[i])c[r.t]={c:S.R[i].c,id:itId(r.items[S.R[i].c])}});S.pos[posKey()]={r:S.r,rt:S.rows[S.r]?S.rows[S.r].t:'',c:c}}
/* ---------- écrans ---------- */
function rowsOf(L,kk){return L.map(function(x){return it(x,kk?kk(x):null)})}
function homeRows(){var R=[],d=S.home,Q=lsGet('ytm_q',null),H=lsGet('ytm_hist',[]),rows=(d&&d.rows)||[];
 var A=[act('search','Rechercher','Artiste, album, titre',function(){S.tab=1;show('search')})];
 if(Q&&Q.list&&Q.list.length)A.push(act('play','Reprendre','« '+(Q.list[Q.i]||{}).t+' »',resumeQ));
 if(H.length)A.push(act('radio','Mix de vos écoutes','À partir de « '+H[0].t+' »',function(){radioFrom(H[0])}));
 if(rows.length&&/^Classements/.test(rows[0].t)){A=A.concat(rows[0].items.map(function(x){return it(x,'Classement · France')}));rows=rows.slice(1)}
 R.push({t:'YouTube Music',items:A});
 if(H.length)R.push({t:'Écoutés récemment',items:rowsOf(H.slice(0,20),function(){return 'Écouté récemment'})});
 rows.forEach(function(r){R.push({t:r.t,items:r.items.map(function(x){return it(x,null)})})});
 if(!d)R.push({t:'Chargement',items:[act('clock','Chargement…','',function(){})]});
 return R}
function histRows(){var R=[],Q=lsGet('ytm_q',null),H=lsGet('ytm_hist',[]),A=[];
 if(Q&&Q.list&&Q.list.length)A.push(act('play','Reprendre la file','« '+(Q.list[Q.i]||{}).t+' » · '+(Q.ctx||''),resumeQ));
 A.push(act('trash','Effacer l\'historique','Sur cette télé seulement',function(){lsSet('ytm_hist',[]);lsSet('ytm_q',null);UI.toast('Historique effacé',2000);show('hist',true)}));
 R.push({t:'Récents',items:A});
 if(H.length){R.push({t:'Titres écoutés',items:rowsOf(H,function(){return 'Écouté récemment'})});
  var seen={},AR=[];H.forEach(function(x){if(x.aid&&!seen[x.aid]){seen[x.aid]=1;AR.push({k:'ar',id:x.aid,t:(x.a||'').split(',')[0],sub:'Artiste écouté',img:''})}});
  if(AR.length)R.push({t:'Artistes écoutés',items:AR.slice(0,20).map(function(x){var i=it(x,'Artiste écouté');i.img=(function(){for(var j=0;j<H.length;j++)if(H[j].aid==x.id)return H[j].img;return ''})();return i})})}
 return R}
function pageRows(){var p=S.page,d=p&&p.d,R=[];if(!d)return R;
 if(p.k=='ar'){var h=d.head||{},I={kk:'Artiste',t:h.t,m:h.sub,ds:h.desc,bd:h.img},A=[];
  if(h.shuffle)A.push(act('shuffle','Lecture aléatoire','Tous ses titres',function(){playRadio(h.shuffle.v,h.shuffle.list,'Aléatoire · '+h.t)}));
  if(h.radio)A.push(act('radio','Mix '+h.t,'Ses titres et des artistes proches',function(){playRadio(h.radio.v,h.radio.list,'Mix · '+h.t)}));
  A.forEach(function(a){a.info=I});if(A.length)R.push({t:h.t,items:A});
  (d.rows||[]).forEach(function(r){var tl=r.items.filter(function(x){return x.k=='t'&&ok(x)});R.push({t:r.t,items:r.items.map(function(x){var i=it(x,r.t+' · '+h.t);if(x.k=='t')i.list=tl;return i}),more:r.more})});return R}
 if(p.k=='mood'){(d.rows||[]).forEach(function(r){R.push({t:r.t,items:rowsOf(r.items)})});return R}
 var hd=d.head||{},TA=d.tracks||[],T=TA.filter(ok),K=p.k=='al'?'Album':(p.k=='rd'?'Mix':'Playlist'),I2={kk:K+(hd.n?' · '+hd.n:''),t:hd.t||p.t,m:[hd.a,hd.sub&&hd.sub!=hd.a?hd.sub:''].filter(function(a){return a}).join('  ·  '),ds:hd.desc,bd:hd.img},B=[];
 if(!T.length&&TA.length)B.push(act('info','Réservé à Premium','Ces titres ne sont lisibles qu\'avec YouTube Music Premium',function(){UI.toast('Titres réservés à YouTube Music Premium',3000)}));
 if(T.length){B.push(act('play','Lire',T.length+' titres'+(TA.length>T.length?' lisibles sur '+TA.length:''),function(){playList(T,0,K+' · '+(hd.t||p.t))}));
  B.push(act('shuffle','Aléatoire','Ordre mélangé',function(){var L=T.slice();for(var i=L.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),t=L[i];L[i]=L[j];L[j]=t}playList(L,0,K+' · '+(hd.t||p.t)+' (aléatoire)')}));
  B.push(act('radio','Mix','À partir de « '+T[0].t+' »',function(){radioFrom(T[0])}))}
 if(hd.aid)B.push(act('users',(hd.a||'Artiste').split(',')[0],'Page de l\'artiste',function(){openPage({k:'ar',id:hd.aid,t:hd.a})}));
 B.forEach(function(a){a.info=I2});R.push({t:hd.t||p.t,items:B});
 if(TA.length)R.push({t:'Titres'+(TA.length>T.length?' · '+(TA.length-T.length)+' réservés à Premium':''),items:TA.map(function(x,n){var i=it(x,K+' · '+(hd.t||p.t));i.n=n+1;i.list=T;return i})});
 return R}
function rowsFor(v){var xr=window.YTC&&YTC.mrows(v);if(xr)return xr;return v=='home'?homeRows():v=='hist'?histRows():v=='page'?pageRows():[]}
function render(keep){if(S.view=='search')return;if(keep)savePos();setRows(rowsFor(S.view),posKey())}
function show(v,noPush){if(S.view!='search'&&S.rows.length)savePos();if(v!='page')S.tabView=v;
 for(var i=0;i<TABS.length;i++)if(TABS[i].k==S.tabView)S.tab=i;S.view=v;
 if(v=='search'){S.zone='search';S.sz='kb';root.className='srch';drawTabs();srDraw();return}
 S.zone='rows';render();if(v=='home'&&!S.home)loadHome();if(window.YTC)YTC.mshown(v)}
function loadHome(){ld.textContent='Chargement…';getJ('yt/m/home.json',function(d){if(!d){if(!S.home){ld.textContent='YouTube Music injoignable — réessai…';setTimeout(function(){if(S.on&&!S.home)loadHome()},6000)}return}
 var first=!S.home;S.home=d;if(d.pend&&window.YTC)YTC.mretry();if(S.on&&S.view=='home'){render(!first);if(first&&S.R[0]){for(var i=0;i<S.rows[0].items.length;i++)if(S.rows[0].items[i].kind!='act'){S.R[0].c=i;break}layout()}}},45000)}
/* pages : artiste (ar), album (al), playlist (pl), mix (rd), humeur (mood) */
function openPage(x){if(S.view!='search'&&S.rows.length)savePos();S.stack.push({view:S.view,page:S.page});
 var k=x.k=='mood'?'mood':x.k;S.page={k:k,id:x.id,t:x.t,d:null};S.view='page';S.zone='rows';S.rows=[];page.innerHTML='';ld.style.display='block';ld.textContent='Chargement de « '+(x.t||'')+' »…';
 info.querySelector('.kk').textContent=KK[x.k]||'';info.querySelector('.tt').textContent=x.t||'';info.querySelector('.mm').textContent='';info.querySelector('.ds').textContent='';info.style.opacity=1;if(x.img)setBd(img(x.img,960,540));
 root.className='';drawTabs();var pg=S.page;
 var u=k=='ar'?'yt/m/artist.json?id='+encodeURIComponent(x.id):k=='al'?'yt/m/album.json?id='+encodeURIComponent(x.id):k=='mood'?'yt/m/mood.json?p='+encodeURIComponent(x.id)+'&t='+encodeURIComponent(x.t||''):'yt/m/playlist.json?id='+encodeURIComponent(x.id);
 getJ(u,function(d){if(S.page!==pg)return;if(!d){ld.textContent='Indisponible pour l\'instant';UI.toast('Page indisponible (YouTube Music)',2500);return}pg.d=d;
  render();var w=null;((d.tracks||[]).concat((d.rows||[]).length?d.rows[0].items:[])).forEach(function(z){if(!w&&z&&z.k=='t'&&ok(z))w=z});if(w)getJ('yt/warm?id='+w.id,function(){},8000)},40000)}
function back(){var s=S.stack.pop();if(!s){show(S.tabView||'home',true);return}S.page=s.page;if(s.view=='search'){S.view='search';S.zone='search';S.sz='res';root.className='srch';drawTabs();srDraw();return}S.view=s.view;S.zone='rows';render()}
function choose(it2,row){if(!it2)return;if(it2.kind=='act'){it2.go();return}var x=it2.x;
 if(x.k=='t'&&x.np){UI.toast('« '+esc(x.t)+' » est réservé à YouTube Music Premium',3000);return}
 if(x.k=='t'){var L=(it2.list||(row?row.items.filter(function(z){return z.kind=='t'}).map(function(z){return z.x}):[])).filter(ok);
  if(S.view=='search'||!L||L.length<2){radioFrom(x);return}var ix=0;for(var i=0;i<L.length;i++)if(L[i].id==x.id)ix=i;playList(L,ix,(row&&row.t)||'');return}
 openPage(x)}
/* ---------- recherche ---------- */
function kbBuild(){var kb=sr.querySelector('.kb'),h='';for(var i=0;i<KEYS.length;i++)h+='<div class="k" style="left:'+((i%7)*88)+'px;top:'+(Math.floor(i/7)*58)+'px">'+esc(KEYS[i])+'</div>';
 h+='<div class="k w" style="left:0;top:348px;width:256px">'+ic('space',30)+' Espace</div><div class="k w" style="left:264px;top:348px;width:168px">'+ic('delete',30)+'</div><div class="k w" style="left:440px;top:348px;width:168px">Effacer</div>';kb.innerHTML=h}
function kbIdx(){return S.kr<6?S.kr*7+S.kc:KEYS.length+(S.kc<3?0:S.kc<5?1:2)}
function srDraw(){var qb=sr.querySelector('.qb');qb.innerHTML=ic('search',40)+(S.q?esc(S.q):'<span class="ph">Artiste, album, titre, playlist…</span>')+(S.sz=='kb'?'<span class="cr"></span>':'');
 var K=sr.querySelectorAll('.kb .k'),fi=S.sz=='kb'&&S.zone=='search'?kbIdx():-1;for(var i=0;i<K.length;i++)K[i].className='k'+(i>=KEYS.length?' w':'')+(i==fi?' f':'');
 sr.querySelector('.sg').innerHTML=S.sugs.map(function(s,i){return '<div class="s'+(S.zone=='search'&&S.sz=='sug'&&i==S.si?' f':'')+'">'+ic('search',28)+esc(s)+'</div>'}).join('');srRes();drawMini()}
function srRes(){var rs=sr.querySelector('.rs'),st=rs.querySelector('.strip'),n=S.res.length,fo=S.zone=='search'&&S.sz=='res'&&S.res[S.ri];
 rs.querySelector('.rh').innerHTML=fo?'<b>'+esc(fo.kk)+'</b>  ·  '+esc(fo.t)+(fo.m?'  ·  '+esc(fo.m):''):esc(n?'Résultats pour « '+S.lastQ+' »':(S.lastQ&&!S.busy?'Aucun résultat pour « '+S.lastQ+' »':(S.busy?'Recherche…':'Tape quelques lettres : les résultats arrivent ici')));
 var s=Math.max(0,Math.min(S.ri-1,n-(VIS-1)));if(S.ri==0)s=0;tr(st,-s*PITCH,0);var a=Math.max(0,s-1),b=Math.min(n-1,s+VIS);S.rc=S.rc||{};
 for(var j in S.rc)if(j<a||j>b||!S.res[j]||S.rc[j].it!==S.res[j]){if(S.rc[j].parentNode)st.removeChild(S.rc[j]);delete S.rc[j]}
 for(var k=a;k<=b;k++){if(!S.rc[k]){var c=UI.el('div','cd');c.style.left=(k*PITCH)+'px';c.innerHTML=cardHTML(S.res[k]);c.it=S.res[k];st.appendChild(c);S.rc[k]=c}S.rc[k].className='cd'+(S.res[k].kind=='ar'?' ar':'')+(S.res[k].x&&S.res[k].x.np?' np':'')+(fo&&k==S.ri?' f':'')}
 if(fo&&fo.img)setBd(img(fo.img,960,540));if(fo)pf(fo);lazy(sr)}
function typed(){S.ri=0;srDraw();clearTimeout(S.sgT);clearTimeout(S.qT);var q=S.q.replace(/^\s+|\s+$/g,'');if(!q){S.sugs=[];srDraw();return}
 S.sgT=setTimeout(function(){getJ('yt/m/suggest.json?q='+encodeURIComponent(q),function(d){if(d&&S.q.replace(/^\s+|\s+$/g,'')==q){S.sugs=d.slice(0,6);if(S.si>=S.sugs.length)S.si=0;srDraw()}},8000)},250);
 S.qT=setTimeout(function(){doSearch(q)},1100)}
function doSearch(q){if(!q)return;S.lastQ=q;S.busy=1;srRes();var tok=S.qTok=(S.qTok||0)+1;
 getJ('yt/m/search.json?q='+encodeURIComponent(q),function(d){if(tok!=S.qTok)return;S.busy=0;if(!d){UI.toast('Recherche impossible',2500);srRes();return}
  var L=[];if(d.top)L.push(it(d.top,'Meilleur résultat · '+(KK[d.top.k]||'')));
  (d.rows||[]).forEach(function(r){r.items.forEach(function(x){L.push(it(x,r.t.replace(/s$/,'')))})});
  S.res=L;S.ri=0;S.rc={};sr.querySelector('.rs .strip').innerHTML='';srRes()},25000)}
function srKey(k,e){var BK=(k==10009||k==461||k==27);
 if(k>=48&&k<=57&&S.sz!='res'){S.q+=String.fromCharCode(k);typed();return}
 if(k>=65&&k<=90&&!e.ctrlKey&&!e.altKey){S.q+=String.fromCharCode(k+32);typed();return}if(k==32){S.q+=' ';typed();return}
 if(k==8&&S.sz!='res'){S.q=S.q.slice(0,-1);typed();return}
 if(BK||k==8){if(S.stack.length){back();return}show('home',true);return}
 if(S.sz=='kb'){
  if(k==37){if(S.kc>0){S.kc--;if(S.kr==6)S.kc=S.kc<3?0:S.kc<5?3:5}}
  else if(k==39){if(S.kr==6){S.kc=S.kc<3?3:S.kc<5?5:7}else S.kc++;if(S.kc>6){S.kc=6;if(S.sugs.length){S.sz='sug';S.si=Math.min(S.kr,S.sugs.length-1)}}}
  else if(k==38){if(S.kr>0)S.kr--;else{S.zone='tabs';drawTabs();srDraw();return}}
  else if(k==40){if(S.kr<6){S.kr++;if(S.kr==6)S.kc=S.kc<3?0:S.kc<5?3:5}else if(S.res.length)S.sz='res'}
  else if(k==13){var i=kbIdx();if(i<KEYS.length)S.q+=KEYS[i];else if(i==KEYS.length)S.q+=' ';else if(i==KEYS.length+1)S.q=S.q.slice(0,-1);else S.q='';typed();return}
  srDraw();return}
 if(S.sz=='sug'){if(k==38){if(S.si>0)S.si--;else{S.zone='tabs';drawTabs()}}else if(k==40){if(S.si<S.sugs.length-1)S.si++;else if(S.res.length)S.sz='res'}else if(k==37){S.sz='kb';S.kc=6;S.kr=Math.min(S.si,5)}
  else if(k==13){S.q=S.sugs[S.si];clearTimeout(S.qT);clearTimeout(S.sgT);doSearch(S.q);S.sz='res';S.ri=0}srDraw();return}
 if(S.sz=='res'){if(k==37){if(S.ri>0)S.ri--}else if(k==39){if(S.ri<S.res.length-1)S.ri++}else if(k==38){S.sz=S.sugs.length?'sug':'kb';if(S.sz=='kb')S.kr=6}
  else if(k==13){var x=S.res[S.ri];if(x)choose(x,null);return}srDraw();return}}
/* ---------- lecteur musique ---------- */
var P={on:false,vis:false};
/* play() : Chrome récent renvoie une promesse rejetée si la source change (télémétrie JSERR inutile) ; Tizen 3 ne renvoie rien */
function pl0(v){try{var q=v.play();if(q&&q['catch'])q['catch'](function(){})}catch(e){}}
function Hput(x){var H=lsGet('ytm_hist',[]).filter(function(o){return o.id!=x.id});H.unshift(slim(x));lsSet('ytm_hist',H.slice(0,60))}
function saveQ(){if(!P.on||!P.list)return;lsSet('ytm_q',{list:P.list.slice(Math.max(0,P.i-20),P.i+120).map(slim),i:Math.min(P.i,20),ctx:P.ctx,pos:Math.floor(cpos()),c:P.c||''})}
function resumeQ(){var Q=lsGet('ytm_q',null);if(!Q||!Q.list||!Q.list.length)return;playList(Q.list,Q.i||0,Q.ctx||'Reprise',Q.pos||0);P.c=Q.c||''}
function playList(L,ix,ctx,pos){if(!pl)mk();P.list=L.map(slim);P.i=Math.max(0,Math.min(ix||0,P.list.length-1));if(!ok(P.list[P.i])){var j=idx(1);if(j<0){UI.toast('Titre réservé à YouTube Music Premium',3000);return}P.i=j}
 P.ctx=ctx||'';P.c='';P.ext=0;P.dir=1;P.ua=Date.now();P.nsk=0;startCur(pos||0);showPlayer()}
/* prochain titre lisible dans le sens d (1 suivant, -1 précédent), -1 s'il n'y en a pas */
function idx(d){for(var j=P.i+d;j>=0&&j<P.list.length;j+=d)if(ok(P.list[j]))return j;return -1}
function radioFrom(x){playList([x],0,'Mix · '+x.t);var tok=P.tok;getJ('yt/m/radio.json?v='+encodeURIComponent(x.id),function(d){if(!P.on||!d||!d.tracks)return;
 var seen={};P.list.forEach(function(t){seen[t.id]=1});d.tracks.forEach(function(t){if(!seen[t.id]&&ok(t)){seen[t.id]=1;P.list.push(slim(t))}});P.c=d.c||'';plDraw();if(P.up)upDraw()},20000)}
function playRadio(v,list,ctx){UI.toast('Préparation du '+(/^Aléatoire/.test(ctx)?'mélange':'mix')+'…',2500);getJ('yt/m/radio.json?v='+encodeURIComponent(v||'')+'&list='+encodeURIComponent(list||''),function(d){
 if(!S.on)return;if(!d||!d.tracks||!d.tracks.length){UI.toast('Mix indisponible pour l\'instant',2500);return}UI.toast('',0);playList(d.tracks,0,ctx);P.c=d.c||''},25000)}
function cpos(){var v=V();return (P.t0||0)+(v.currentTime||0)}
function stopV(){var v=V();clearInterval(P.iv);try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}}
function startCur(pos,sk){var x=P.list[P.i];if(!x)return;if(!sk)P.nsk=0;var v=V(),tok=(P.tok||0)+1;stopV();
 P.on=true;P.x=x;P.tok=tok;P.t0=Math.floor(pos||0);P.dur=x.s||0;P.t=Date.now();P.end=0;P.oe=0;P.last=-1;P.stall=0;P.pref='';P.w=null;P.re=P.re0||0;P.re0=0;
 Hput(x);plDraw();if(P.t0>0&&P.dur&&P.t0>=P.dur-10){ended(sk);return}setSt('Chargement…');
 getJ('yt/warm?id='+x.id+'&wait=1',function(w,st0){if(tok!=P.tok)return;if(!w){if(st0==410)x.np=1;skip(st0==410?'Réservé à YouTube Music Premium':'Titre indisponible');return}P.w=w;if(w.dur)P.dur=w.dur;if(P.t0>0&&P.dur&&P.t0>=P.dur-10){P.end=0;ended(sk);return}
  var key=hexKey(x.id);getJ('tw/'+key+'/start?t='+P.t0,function(d,st){if(tok!=P.tok)return;if(st!=200){skip('Lecture impossible (relais)');return}
   var tk='';try{tk=localStorage.getItem('savtv_tok')||''}catch(e){}v.src=RL+'yt/hls/'+key+'.m3u8?d='+Math.floor(P.dur||0)+'&t='+P.t0+'&s=m'+tok+'_'+Date.now()+(tk?'&tok='+encodeURIComponent(tk):'');pl0(v)},30000)},45000);
 v.addEventListener('playing',function pg(){v.removeEventListener('playing',pg);if(tok!=P.tok)return;setSt('');logT('ytm_play '+x.id+' '+(Date.now()-P.t)+'ms depuis_action='+(P.ua?(Date.now()-P.ua)+'ms':'-')+' sautes='+(P.nsk||0)+' mode='+(P.w&&P.w.mode)+' attente='+(P.w&&P.w.wait)+' t='+P.t0);P.ua=0;
  var n=P.list[idx(1)];if(n&&!P.pref){P.pref=n.id;getJ('yt/warm?id='+n.id,function(){},8000)}});
 clearInterval(P.iv);P.iv=setInterval(tick,500);drawTabs();drawMini()}
function skip(t){P.nsk=(P.nsk||0)+1;if(P.nsk>12){UI.toast('Trop de titres indisponibles : lecture arrêtée',3000);stopPlay();return}
 var d=P.dir<0?-1:1,j=idx(d);if(j<0&&d<0){d=1;P.dir=1;j=idx(1)}
 if(Date.now()-(P.skT0||0)>4000){UI.toast(t+' : '+(d<0?'titre précédent':'titre suivant'),2500);P.skT0=Date.now()}
 if(j>=0){P.i=j;startCur(0,1);return}
 P.end=0;ended(1)}
function setSt(t){var e=pl&&pl.querySelector('.st');if(e)e.textContent=t||''}
function tick(){if(!P.on)return;var v=V(),p=cpos();if(v.error&&!P.end){onErr('error');return}
 if(v.currentTime>1&&!v.paused&&Math.abs(p-P.last)<0.05&&P.stall>=16&&!P.end){onErr('bloqué');return}
 if(P.vis)plBar();if(!P.vis&&S.on)drawMini();
 if(Date.now()-(P.sv||0)>5000){P.sv=Date.now();if(v.currentTime>1)saveQ()}
 if(P.dur&&v.currentTime>1){if(Math.abs(p-P.last)<0.05&&!v.paused)P.stall++;else P.stall=0;P.last=p;
  if(P.dur-p<30&&!P.pref){var n=P.list[idx(1)];if(n){P.pref=n.id;getJ('yt/warm?id='+n.id,function(){},8000)}else extend(function(){})}
  if(p>=P.dur-0.6||(p>=P.dur-4&&P.stall>=4))ended()}}
function onErr(why){if(!P.on||P.end||P.oe)return;P.oe=1;var p=cpos();logT('ytm_err '+P.x.id+' '+why+' p='+Math.floor(p)+' dur='+P.dur);
 if(P.dur&&P.dur-p<30){ended();return}var re=(P.re||0)+1;if(re>2){skip('Lecture interrompue');return}P.re0=re;startCur(p+1)}
/* fin de file : suite du mix (continuation), sinon mix du dernier titre — la musique ne s'arrête pas */
function extend(cb){if(P.ext)return cb(false);P.ext=1;var last=P.list[P.list.length-1];for(var q=P.list.length-1;q>=0;q--)if(ok(P.list[q])){last=P.list[q];break}var u=P.c?'yt/m/radio.json?c='+encodeURIComponent(P.c):'yt/m/radio.json?v='+encodeURIComponent(last.id);
 getJ(u,function(d){P.ext=0;if(!d||!d.tracks){cb(false);return}var seen={},n=0;P.list.forEach(function(t){seen[t.id]=1});d.tracks.forEach(function(t){if(!seen[t.id]&&ok(t)){seen[t.id]=1;P.list.push(slim(t));n++}});P.c=d.c||'';
  if(P.list.length>400){var cut=Math.min(P.i,P.list.length-400);P.list.splice(0,cut);P.i-=cut}if(P.up)upDraw();cb(n>0)},20000)}
function ended(sk){if(P.end)return;P.end=1;P.dir=1;saveQ();var j=idx(1);if(j>=0){P.i=j;startCur(0,sk);return}
 setSt('Suite du mix…');extend(function(r){if(!P.on)return;var k=idx(1);if(r&&k>=0){P.i=k;startCur(0,sk)}else{UI.toast('Fin de la file d\'attente',3000);stopPlay()}})}
function next(){P.dir=1;P.ua=Date.now();var j=idx(1);if(j>=0){P.i=j;startCur(0);return}P.end=0;ended()}
function prev(){P.dir=-1;P.ua=Date.now();var j=idx(-1);if(cpos()>5||j<0){startCur(0);return}P.i=j;startCur(0)}
function seekBy(d){if(P.seek==null)P.seek=cpos();var n=(P.sn||0)+1,now=Date.now();if(now-(P.st||0)>700)n=1;P.sn=n;P.st=now;var step=n>6?30:10;
 P.seek=Math.max(0,Math.min(P.seek+d*step,P.dur?P.dur-3:1e9));setSt('→ '+fmtT(P.seek));plBar();clearTimeout(P.skT);P.skT=setTimeout(function(){var t=P.seek;P.seek=null;P.sn=0;if(Math.abs(t-cpos())<2){setSt('');return}startCur(t)},900)}
function plDraw(){if(!pl||!P.x)return;var x=P.x;pl.querySelector('.bg img').src=img(x.img,1280,720);var ai=pl.querySelector('.art img');ai.style.visibility='hidden';ai.onload=function(){this.style.visibility='visible'};ai.src=img(x.img,560,560);
 pl.querySelector('.k').textContent=(P.ctx||'YouTube Music')+'  ·  '+(P.i+1)+' / '+P.list.length;pl.querySelector('.t').textContent=x.t;pl.querySelector('.a').textContent=x.a||'';pl.querySelector('.al').textContent=x.al||'';
 pl.querySelector('.ck').textContent=x.t+(x.a?' — '+x.a:'');
 var N=P.list.slice(P.i+1).filter(ok).slice(0,3);pl.querySelector('.nx').innerHTML=N.length?'À suivre : '+N.map(function(n){return '<b>'+esc(n.t)+'</b>'+(n.a?' — '+esc(n.a):'')}).join('<br>'):'À suivre : la suite du mix';
 pl.querySelector('.hi').textContent='OK pause  ·  ◀ ▶ titre précédent / suivant  ·  ▼ file d\'attente  ·  ▲ '+(pl.className.indexOf('clip')>=0?'pochette':'clip')+'  ·  RETOUR parcourir (la musique continue)';plBar()}
function plBar(){if(!pl)return;var p=P.seek!=null?P.seek:cpos(),d=P.dur||0;pl.querySelector('.bar i').style.width=(d?Math.min(100,p*100/d):0)+'%';var tm=pl.querySelector('.tm');tm.firstChild.textContent=fmtT(p);tm.lastChild.textContent=d?'−'+fmtT(d-p):''}
function showPlayer(){if(!pl)mk();P.vis=true;pl.style.display='block';if(root)root.style.display='none';plDraw();clearTimeout(P.oT);if(pl.className.indexOf('clip')>=0){pl.className='clip o';P.oT=setTimeout(function(){if(P.vis)pl.className='clip'},4000)}}
function hidePlayer(){P.vis=false;if(P.up)upHide();if(pl){pl.style.display='none';pl.className=pl.className.indexOf('clip')>=0?'clip':''}if(S.on){root.style.display='block';if(S.view=='search')srDraw();else render(true);drawMini()}}
function drawMini(){if(!mini)return;var on=P.on&&!P.vis;if(on){var v=V();mini.innerHTML=ic(v.paused?'pause':'audio-lines',26)+esc(P.x?P.x.t+(P.x.a?' — '+P.x.a:''):'');mini.style.display='block'}else mini.style.display='none';
 var c=root.className.replace(/ ?np/g,'');root.className=on?c+' np':c}
function stopPlay(){if(!P.on)return;saveQ();clearInterval(P.cd);clearTimeout(P.skT);P.on=false;P.tok=(P.tok||0)+1;stopV();if(P.vis)hidePlayer();drawTabs();drawMini()}
function upShow(){P.up=true;P.ui=Math.min(P.i+1,P.list.length-1);pl.querySelector('.q').style.display='block';pl.querySelector('.nx').style.visibility='hidden';upDraw()}
function upHide(){P.up=false;if(pl){pl.querySelector('.q').style.display='none';pl.querySelector('.nx').style.visibility=''}}
function upDraw(){var st=pl.querySelector('.q .strip'),n=P.list.length,s=Math.max(0,Math.min(P.ui-2,n-7));tr(st,-s*270,0);var h='';
 for(var i=Math.max(0,s-1);i<Math.min(n,s+9);i++){var x=P.list[i];h+='<div class="cd'+(i==P.i?' cu':'')+(x.np?' np':'')+(i==P.ui?' f':'')+'" style="left:'+(i*270)+'px"><div class="bx"><img src="'+esc(img(x.img,240,240))+'"></div><div class="lb">'+(i==P.i?'▶ ':'')+esc(x.t)+(x.np?' · Premium':'')+'</div></div>'}
 st.innerHTML=h;pl.querySelector('.q .rh').textContent='File d\'attente  ·  '+(P.ui+1)+' / '+n+'  ·  '+P.list[P.ui].t+(P.list[P.ui].a?' — '+P.list[P.ui].a:'');if(P.ui>=n-3&&!P.ext)extend(function(){});clearTimeout(P.upT);var fx=P.list[P.ui];P.upT=setTimeout(function(){if(P.up&&fx&&fx.id!=P.pref)getJ('yt/warm?id='+fx.id,function(){},8000)},500)}
function plKey(k,e){var v=V(),BK=(k==10009||k==461||k==8||k==27);
 if(P.up){if(k==37&&P.ui>0){P.ui--;upDraw()}else if(k==39&&P.ui<P.list.length-1){P.ui++;upDraw()}else if(k==13){var j=P.ui;upHide();if(j!=P.i){if(!ok(P.list[j])){UI.toast('Titre réservé à YouTube Music Premium',2500);return}P.i=j;P.dir=1;P.ua=Date.now();startCur(0)}}else if(BK||k==38||k==40)upHide();return}
 if(BK){hidePlayer();return}
 if(k==13||k==415||k==19||k==10252){if(v.paused){pl0(v);pl.querySelector('.pz').style.display='none';setSt('')}else{v.pause();pl.querySelector('.pz').style.display='block';setSt('Pause')}return}
 if(k==37||k==10232){prev();return}if(k==39||k==10233){next();return}
 if(k==412){seekBy(-1);return}if(k==417){seekBy(1);return}
 if(k==40){upShow();return}
 if(k==38){if(pl.className.indexOf('clip')>=0){pl.className='';plDraw()}else{pl.className='clip o';plDraw();clearTimeout(P.oT);P.oT=setTimeout(function(){if(P.vis&&pl.className.indexOf('clip')>=0)pl.className='clip'},4000)}return}
 if(k==413){stopPlay();return}
 if(pl.className.indexOf('clip')>=0){pl.className='clip o';clearTimeout(P.oT);P.oT=setTimeout(function(){if(P.vis)pl.className='clip'},4000)}}
/* ---------- touches, ouverture, fermeture ---------- */
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);if(BK&&e.preventDefault)e.preventDefault();
 if(P.on&&P.vis){plKey(k,e);return}
 if(P.on){if(k==415||k==19||k==10252){var v=V();if(v.paused)pl0(v);else v.pause();drawMini();return}if(k==10233){next();return}if(k==10232){prev();return}if(k==413){stopPlay();return}}
 var now=Date.now();if(now-(S.lk||0)<260&&!S.fast){S.fast=1;root.className+=' fast'}S.lk=now;clearTimeout(S.fT);S.fT=setTimeout(function(){S.fast=0;root.className=root.className.replace(/ fast/g,'')},450);
 if(S.zone=='tabs'){var L=S.TL||TABS;if(k==37&&S.tab>0){S.tab--;drawTabs()}else if(k==39&&S.tab<L.length-1){S.tab++;drawTabs()}
  else if(k==13){var tt=L[S.tab];if(!tt){S.tab=L.length-1;drawTabs();return}var tk=tt.k;if(tk=='np'){showPlayer();return}S.stack=[];show(tk,true)}
  else if(k==40){if(S.view=='search'){S.zone='search';S.sz='kb';S.kr=0;drawTabs();srDraw()}else if(S.rows.length){S.zone='rows';layout()}}
  else if(BK){if(S.view=='page'){back();return}if(S.view!='home'){S.tab=0;show('home',true);S.zone='tabs';drawTabs()}else leave()}return}
 if(S.view=='search'){srKey(k,e);return}
 if(!S.rows.length){if(BK){if(S.view=='page')back();else leave();return}if(k==38){S.zone='tabs';drawTabs()}return}
 var st=S.R[S.r],row=S.rows[S.r],n=row.items.length;
 if(k==37){if(st.c>0){st.c--;syncRow(S.r);showInfo();lazy()}}
 else if(k==39){if(st.c<n-1){st.c++;syncRow(S.r);showInfo();lazy()}}
 else if(k==38){if(S.r>0){S.r--;layout()}else{S.zone='tabs';layout()}}
 else if(k==40){if(S.r<S.rows.length-1){S.r++;layout()}}
 else if(k==13)choose(cur(),row);
 else if(BK){if(S.view=='page'){back();return}if(S.r>0){S.r=0;layout()}else if(S.view!='home'){show('home',true)}else leave()}}
function leave(){close();if(window.ATV)ATV.open()}
function open(view){if(!root)mk();S.on=true;root.style.display='block';UI.showTop(false);if(!P.on){try{var v=V();v.pause();v.removeAttribute('src');v.load()}catch(e){}}
 if(window.YTC)YTC.mopen();S.stack=[];S.page=null;show(view||'home',true);if(!S.home)loadHome()}
function close(){if(P.on)stopPlay();S.on=false;P.vis=false;if(root)root.style.display='none';if(pl)pl.style.display='none'}
var GL={};try{['ColorF0Red','ColorF1Green','ColorF2Yellow','ColorF3Blue','Source','Tools','Menu','Info','Guide','ChannelList','ChannelUp','ChannelDown','E-Manual'].forEach(function(n){try{var g=tizen.tvinputdevice.getKey(n);if(g)GL[g.code]=1}catch(e){}})}catch(e){}
try{['MediaPlay','MediaPause','MediaPlayPause','MediaStop','MediaFastForward','MediaRewind','MediaTrackNext','MediaTrackPrevious'].forEach(function(n){try{tizen.tvinputdevice.registerKey(n)}catch(e){}})}catch(e){}
document.addEventListener('keydown',function(e){if(!S.on||GL[e.keyCode])return;e.stopImmediatePropagation();if(e.preventDefault&&(e.keyCode<48||e.keyCode>90))e.preventDefault();try{key(e)}catch(x){logT('JSERR ytm key '+x)}},true);
/* un autre écran s'ouvre -> YouTube Music se ferme (enveloppe posée au chargement puis après 'load' pour les scripts chargés après ytm.js) */
function wrapAll(){['ATV','CHN','FLM','TWA','SYS','JF','YTV','MUS','SRCH','GUIDE2','FOYER','RPL','AIDE'].forEach(function(n){var O=window[n];if(!O)return;['open','openSet','play','openDet'].forEach(function(m){var f=O[m];if(typeof f!='function'||f.__ytm)return;var g=function(){if(S.on)close();return f.apply(O,arguments)};g.__ytm=1;O[m]=g})})}
wrapAll();window.addEventListener('load',function(){setTimeout(wrapAll,0)});
return {X:function(){return {S:S,TABS:TABS,it:it,act:act,render:render,show:show,drawTabs:drawTabs,loadHome:loadHome}},open:open,close:close,key:key,playList:playList,radio:radioFrom,get on(){return S.on},S:S,P:function(){return P},jump:function(t){if(P.on)startCur(t)}}})();
