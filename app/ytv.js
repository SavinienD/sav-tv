/* Sav TV : « YouTube sans pub » (Accueil, Chaînes, Recherche, Historique + lecteur). Données : relais /yt/* (ytv.py) ;
   lecture : relais /tw/y_<hex>/ (flux vidéo direct, sans pub). ES5 strict, style Apple TV identique à l'accueil, rangées virtualisées.
   Intégration : <script src="ytv.js"> AVANT keys.js. YTV prend ses touches en capture quand il est ouvert et se ferme tout seul
   si un autre écran s'ouvre (ATV/CHN/FLM/TWA/SYS/JF.open enveloppés). */
var YTV=(function(){
var RL=UI.RL,esc=UI.esc,CW=420,CH=236,PITCH=460,ROW0=620,RH=380;
var TABS=[{t:'Accueil',k:'home'},{t:'Chaînes',k:'chs'},{t:'Recherche',k:'search'},{t:'Historique',k:'hist'}];
var XI={captions:'<rect width="18" height="14" x="3" y="5" rx="2" ry="2"/><path d="M7 15h4M15 15h2M7 11h2M13 11h4"/>',
 'delete':'<path d="M10 5a2 2 0 0 0-1.344.519l-6.328 5.74a1 1 0 0 0 0 1.481l6.328 5.741A2 2 0 0 0 10 19h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2z"/><path d="m12 9 6 6"/><path d="m18 9-6 6"/>',
 'skip-forward':'<polygon points="5 4 15 12 5 20 5 4"/><line x1="19" x2="19" y1="5" y2="19"/>',
 trash:'<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
 space:'<path d="M22 17v1c0 .5-.5 1-1 1H3c-.5 0-1-.5-1-1v-1"/>',
 x:'<path d="M18 6 6 18"/><path d="m6 6 12 12"/>'};
for(var q0 in XI)if(!ICON[q0])ICON[q0]=XI[q0];
var KEYS=['a','b','c','d','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z','\'','-','1','2','3','4','5','6','7','8','9','0','é','è','à','ç'];
var S={on:false,view:'home',zone:'rows',tab:0,r:0,rows:[],R:[],bdi:0,lastBd:'',pos:{},stack:[],home:null,favs:[],sug:[],ch:null,HL:[],
 q:'',sugs:[],res:[],resC:'',kr:0,kc:0,si:0,ri:0,sz:'kb',ret:null};
var root,page,tabsEl,info,bds,clk,ld,sr,pl;
/* ---------- utilitaires ---------- */
function img(u,w,h,m){return u?RL+'img?m='+(m||'cover')+'&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function getJ(u,cb,to){var x=new XMLHttpRequest();x.open('GET',RL+u);x.timeout=to||30000;x.onload=function(){var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}if(d&&d.err)d=null;cb(d,x.status)};x.onerror=x.ontimeout=function(){cb(null,0)};x.send()}
function logT(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent(t));x.send()}catch(e){}}
function hexKey(id){var h='';for(var i=0;i<id.length;i++)h+=('0'+id.charCodeAt(i).toString(16)).slice(-2);return 'y_'+h}
function fmtT(s){s=Math.max(0,Math.floor(s||0));var h=Math.floor(s/3600),m=Math.floor(s%3600/60),x=s%60;return (h?h+':'+('0'+m).slice(-2):m)+':'+('0'+x).slice(-2)}
function tr(e,x,y){var v='translate3d('+x+'px,'+y+'px,0)';e.style.webkitTransform=v;e.style.transform=v}
/* ---------- historique local (par télé) ---------- */
function Hload(){try{S.HL=JSON.parse(localStorage.getItem('yt_hist')||'[]')}catch(e){S.HL=[]}if(!S.HL.length&&S.HL.length!==0)S.HL=[]}
function Hsave(){try{localStorage.setItem('yt_hist',JSON.stringify(S.HL.slice(0,80)))}catch(e){}}
function Hget(id){for(var i=0;i<S.HL.length;i++)if(S.HL[i].id==id)return S.HL[i];return null}
function Hput(x,pos){var o=null;for(var i=0;i<S.HL.length;i++)if(S.HL[i].id==x.id){o=S.HL.splice(i,1)[0];break}
 o=o||{};o.id=x.id;o.t=x.t||o.t||'';o.ch=x.ch||o.ch||'';o.cid=x.cid||o.cid||'';o.img=x.img||o.img||'';o.d=x.d||o.d||'';o.s=x.s||o.s||0;if(pos!=null)o.pos=Math.floor(pos);o.ts=Date.now();S.HL.unshift(o);Hsave();return o}
function pct(id){var o=Hget(id);if(!o||!o.s||!o.pos)return 0;return Math.max(3,Math.min(100,Math.round(o.pos*100/o.s)))}
function resume(){return S.HL.filter(function(o){return o.pos>20&&o.s&&o.pos<o.s-25}).slice(0,20)}
function isFav(cid){for(var i=0;i<S.favs.length;i++)if(S.favs[i].id==cid)return true;return false}
/* ---------- éléments ---------- */
function vI(x,kk,list){return {kind:'v',x:x,id:x.id,kk:kk||('YouTube · '+(x.ch||'')),t:x.t,m:[x.d,x.v,x.p].filter(function(a){return a}).join('  ·  '),img:x.img,lab:x.t,list:list}}
function cI(c,kk){return {kind:'c',c:c,kk:kk||'Chaîne',t:c.n||'Chaîne',m:c.subs||'',av:c.av,lab:c.n,go:function(){openChan(c)}}}
function aI(icon,t,m,fn){return {kind:'a',icon:icon,kk:'',t:t,m:m||'',lab:t,go:fn}}
function css(){var s=document.createElement('style');s.textContent="#ytv{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;background:#000;color:#fff;display:none;z-index:60;font-family:Inter,Helvetica,Arial,sans-serif}#ytv .bd{position:absolute;left:0;top:0;width:1920px;height:1080px;opacity:0;-webkit-transition:opacity .5s;transition:opacity .5s}#ytv .bd.v{opacity:1}#ytv .gr{position:absolute;left:0;top:0;width:1920px;height:1080px}#ytv .dim{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#000;opacity:0;-webkit-transition:opacity .3s;transition:opacity .3s}#ytv.deep .dim{opacity:.55}#ytv.srch .dim{opacity:.82}#ytv .brand{position:absolute;left:96px;top:56px;height:56px;line-height:56px;font-size:30px;font-weight:800;letter-spacing:-.5px;white-space:nowrap;-webkit-transition:opacity .25s;transition:opacity .25s}#ytv .brand svg{vertical-align:-11px;margin-right:12px}#ytv .brand small{font-size:20px;font-weight:700;color:rgba(255,255,255,.6);margin-left:10px;letter-spacing:1px;text-transform:uppercase}#ytv.deep .brand,#ytv.deep .clk{opacity:0}#ytv .tabs{position:absolute;left:50%;top:44px;height:68px;padding:6px;border-radius:34px;background:rgba(48,48,56,.72);white-space:nowrap;-webkit-transform:translate3d(-50%,0,0);transform:translate3d(-50%,0,0);-webkit-transition:opacity .25s,-webkit-transform .3s cubic-bezier(.2,.9,.3,1.1);transition:opacity .25s,transform .3s cubic-bezier(.2,.9,.3,1.1)}#ytv.deep .tabs{opacity:0;-webkit-transform:translate3d(-50%,-30px,0);transform:translate3d(-50%,-30px,0)}#ytv .tab{display:inline-block;height:56px;line-height:56px;padding:0 30px;border-radius:28px;font-size:26px;font-weight:600;color:rgba(255,255,255,.72);-webkit-transition:-webkit-transform .2s;transition:transform .2s}#ytv .tab.cur{color:#fff;background:rgba(255,255,255,.16)}#ytv .tab.f{background:#fff;color:#111;-webkit-transform:scale(1.06);transform:scale(1.06)}#ytv .clk{position:absolute;right:96px;top:58px;font-size:30px;font-weight:600;color:rgba(255,255,255,.85);-webkit-transition:opacity .25s;transition:opacity .25s}#ytv .info{position:absolute;left:96px;top:292px;width:1180px;-webkit-transition:opacity .25s;transition:opacity .25s}#ytv .info .kk{font-size:22px;font-weight:800;letter-spacing:2px;color:rgba(255,255,255,.8);text-transform:uppercase;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytv .info .tt{margin-top:10px;font-size:62px;font-weight:800;letter-spacing:-1.5px;line-height:70px;max-height:140px;overflow:hidden}#ytv .info .mm{margin-top:14px;font-size:26px;font-weight:600;color:rgba(255,255,255,.7);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytv .info .pb{margin-top:18px;width:360px;height:6px;border-radius:3px;background:rgba(255,255,255,.25);overflow:hidden;display:none}#ytv .info .pb i{display:block;height:6px;background:#fff;border-radius:3px}#ytv .info .av{position:absolute;left:0;top:-150px;width:120px;height:120px;border-radius:60px;display:none}#ytv .page{position:absolute;left:0;top:0;width:1920px;-webkit-transition:-webkit-transform .32s cubic-bezier(.2,.85,.25,1);transition:transform .32s cubic-bezier(.2,.85,.25,1)}#ytv .row{position:absolute;left:0;width:1920px;height:380px;-webkit-transition:opacity .25s;transition:opacity .25s}#ytv .row.gone{opacity:0}#ytv .rh{position:absolute;left:96px;top:0;font-size:26px;font-weight:600;color:rgba(255,255,255,.75);white-space:nowrap}#ytv .strip{position:absolute;left:96px;top:46px;-webkit-transition:-webkit-transform .3s cubic-bezier(.2,.85,.25,1);transition:transform .3s cubic-bezier(.2,.85,.25,1)}#ytv .cd{position:absolute;top:0;width:420px;height:236px}#ytv .cd .in{position:absolute;left:0;top:0;width:420px;height:236px;-webkit-transition:-webkit-transform .26s cubic-bezier(.2,.9,.3,1.15);transition:transform .26s cubic-bezier(.2,.9,.3,1.15)}#ytv .cd .sh{position:absolute;left:-70px;top:-70px;width:560px;height:376px;background:url(assets/atv_shadow.png);display:none}#ytv .cd .bx{position:absolute;left:0;top:0;width:420px;height:236px;border-radius:12px;overflow:hidden;background:#24242b}#ytv .cd .bx img.full{display:block;width:420px;height:236px}#ytv .cd .sn{position:absolute;left:0;top:0;width:420px;height:236px;border-radius:12px;background:url(assets/atv_sheen.png);background-size:100% 100%;display:none}#ytv .cd .lb{position:absolute;left:0;top:262px;width:460px;font-size:24px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:none}#ytv .cd.f .in{-webkit-transform:scale(1.1);transform:scale(1.1)}#ytv .cd.f .sh,#ytv .cd.f .sn,#ytv .cd.f .lb{display:block}#ytv .du{position:absolute;right:12px;bottom:12px;height:32px;line-height:32px;padding:0 10px;border-radius:7px;background:rgba(0,0,0,.78);font-size:20px;font-weight:700}#ytv .prog{position:absolute;left:0;right:0;bottom:0;height:6px;background:rgba(255,255,255,.3)}#ytv .prog i{display:block;height:6px;background:#ff3b3b}#ytv .cc{position:absolute;left:0;top:0;width:420px;height:236px;background:#2a2a33;text-align:center}#ytv .cc img.av{position:absolute;left:135px;top:22px;width:150px;height:150px;border-radius:75px;display:block}#ytv .cc .cn{position:absolute;left:16px;right:16px;bottom:16px;font-size:24px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytv .cc .st{position:absolute;right:14px;top:12px;color:#ffd23f}#ytv .act{position:absolute;left:0;top:0;width:420px;height:236px;background:#2c2c34}#ytv .act .ai{position:absolute;left:36px;top:34px;color:#fff}#ytv .act .at{position:absolute;left:36px;right:24px;bottom:58px;font-size:30px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytv .act .as{position:absolute;left:36px;right:24px;bottom:26px;font-size:20px;font-weight:600;color:rgba(255,255,255,.6);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytv .cd.f .act{background:#fff;color:#111}#ytv .cd.f .act .ai{color:#111}#ytv .cd.f .act .as{color:rgba(0,0,0,.6)}#ytv .ld{position:absolute;left:96px;top:660px;font-size:26px;color:rgba(255,255,255,.6)}#ytv .sr{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none}#ytv.srch .sr{display:block}#ytv.srch .page,#ytv.srch .info,#ytv.srch .ld{display:none}#ytv .rs .cd.f .lb{display:none}#ytv .sr .qb{position:absolute;left:96px;top:134px;width:1728px;height:88px;border-radius:22px;background:rgba(255,255,255,.1);padding:0 34px;font-size:44px;font-weight:700;line-height:88px;white-space:nowrap;overflow:hidden}#ytv .sr .qb svg{vertical-align:-8px;margin-right:22px;opacity:.7}#ytv .sr .qb .ph{color:rgba(255,255,255,.4)}#ytv .sr .qb .cr{display:inline-block;width:3px;height:52px;background:#fff;vertical-align:-8px;margin-left:3px;-webkit-animation:ytb 1s steps(1) infinite;animation:ytb 1s steps(1) infinite}@-webkit-keyframes ytb{50%{opacity:0}}@keyframes ytb{50%{opacity:0}}#ytv .kb{position:absolute;left:96px;top:250px;width:620px;height:470px}#ytv .kb .k{position:absolute;width:80px;height:60px;line-height:60px;border-radius:12px;text-align:center;font-size:30px;font-weight:700;color:rgba(255,255,255,.85);background:rgba(255,255,255,.07)}#ytv .kb .k.w{font-size:22px}#ytv .kb .k svg{vertical-align:-6px}#ytv .kb .k.f{background:#fff;color:#111;-webkit-transform:scale(1.12);transform:scale(1.12)}#ytv .sg{position:absolute;left:780px;top:250px;width:1044px}#ytv .sg .s{height:56px;line-height:56px;padding:0 26px;margin-bottom:8px;border-radius:14px;font-size:30px;font-weight:600;color:rgba(255,255,255,.8);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytv .sg .s svg{vertical-align:-6px;margin-right:16px;opacity:.6}#ytv .sg .s.f{background:#fff;color:#111}#ytv .rs{position:absolute;left:0;top:752px;width:1920px;height:328px}#ytv .rs .rh{top:0;right:96px;overflow:hidden;text-overflow:ellipsis}#ytv .rs .rh b{color:#fff;font-weight:800}#ytv .rs .strip{top:44px}#ytp{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;z-index:61;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff;overflow:hidden}#ytp .lo{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#000;-webkit-transition:opacity .45s;transition:opacity .45s}#ytp .lo img{position:absolute;left:0;top:0;width:1920px;height:1080px;opacity:.55}#ytp .lo .lt{position:absolute;left:96px;bottom:150px;width:1500px;font-size:58px;font-weight:800;letter-spacing:-1px;line-height:66px;max-height:132px;overflow:hidden}#ytp .lo .lc{position:absolute;left:96px;bottom:96px;font-size:28px;font-weight:600;color:rgba(255,255,255,.8)}#ytp .lo .sp{position:absolute;left:930px;top:470px;width:60px;height:60px;border-radius:30px;border:6px solid rgba(255,255,255,.25);border-top-color:#fff;-webkit-animation:ytr .9s linear infinite;animation:ytr .9s linear infinite}@-webkit-keyframes ytr{to{-webkit-transform:rotate(360deg)}}@keyframes ytr{to{transform:rotate(360deg)}}#ytp .osd{position:absolute;left:0;top:0;width:1920px;height:1080px;background:url(assets/atv_grad.png);background-size:100% 100%;opacity:0;-webkit-transition:opacity .35s;transition:opacity .35s}#ytp.o .osd{opacity:1}#ytp .osd .ok{position:absolute;left:96px;bottom:238px;font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.8);white-space:nowrap}#ytp .osd .ot{position:absolute;left:96px;bottom:170px;width:1700px;font-size:50px;font-weight:800;letter-spacing:-1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytp .osd .bar{position:absolute;left:96px;right:96px;bottom:104px;height:8px;border-radius:4px;background:rgba(255,255,255,.28)}#ytp .osd .bar i{position:absolute;left:0;top:0;height:8px;border-radius:4px;background:#fff}#ytp .osd .bar b{position:absolute;top:-8px;width:24px;height:24px;margin-left:-12px;border-radius:12px;background:#fff;display:none}#ytp .osd .tm{position:absolute;left:96px;bottom:52px;font-size:24px;font-weight:700;color:rgba(255,255,255,.85)}#ytp .osd .tr{position:absolute;right:96px;bottom:52px;font-size:24px;font-weight:700;color:rgba(255,255,255,.85)}#ytp .osd .hi{position:absolute;left:50%;bottom:52px;width:1100px;margin-left:-550px;text-align:center;font-size:21px;font-weight:600;color:rgba(255,255,255,.6)}#ytp .osd .sk{position:absolute;bottom:124px;margin-left:-70px;width:140px;text-align:center;font-size:26px;font-weight:800;display:none}#ytp .pz{position:absolute;left:910px;top:490px;width:100px;height:100px;border-radius:50px;background:rgba(0,0,0,.55);display:none}#ytp .pz svg{position:absolute;left:30px;top:30px}#ytp .sub{position:absolute;left:160px;right:160px;bottom:90px;text-align:center;-webkit-transition:bottom .3s;transition:bottom .3s}#ytp.o .sub{bottom:260px}#ytp .sub span{display:inline-block;max-width:1600px;margin-top:6px;padding:4px 16px;border-radius:6px;background:rgba(0,0,0,.72);font-size:42px;font-weight:600;line-height:54px}#ytp .nx{position:absolute;right:96px;bottom:150px;width:560px;height:430px;border-radius:18px;background:rgba(20,20,26,.92);display:none}#ytp .nx .nk{position:absolute;left:28px;top:22px;font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.7)}#ytp .nx img{position:absolute;left:28px;top:64px;width:504px;height:284px;border-radius:12px}#ytp .nx .nt{position:absolute;left:28px;right:28px;top:362px;font-size:26px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#ytp .nx .nc{position:absolute;left:28px;right:28px;top:396px;font-size:20px;color:rgba(255,255,255,.65)}#ytp .up{position:absolute;left:0;bottom:0;width:1920px;height:470px;background:-webkit-linear-gradient(top,rgba(0,0,0,0),rgba(0,0,0,.85) 40%);background:linear-gradient(to bottom,rgba(0,0,0,0),rgba(0,0,0,.85) 40%);display:none}#ytp .up .rh{position:absolute;left:96px;top:70px;font-size:26px;font-weight:700;color:rgba(255,255,255,.85)}#ytp .up .strip{position:absolute;left:96px;top:120px;-webkit-transition:-webkit-transform .3s;transition:transform .3s}#ytp .up .cd{position:absolute;top:0;width:420px;height:236px}#ytp .up .cd .bx{position:absolute;left:0;top:0;width:420px;height:236px;border-radius:12px;overflow:hidden;background:#24242b;-webkit-transition:-webkit-transform .2s;transition:transform .2s}#ytp .up .cd .bx img{display:block;width:420px;height:236px}#ytp .up .cd .lb{position:absolute;left:0;top:252px;width:420px;font-size:22px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.7)}#ytp .up .cd.f .bx{-webkit-transform:scale(1.08);transform:scale(1.08);box-shadow:0 0 0 5px #fff}#ytp .up .cd.f .lb{color:#fff}#ytv.fast .page,#ytv.fast .strip,#ytv.fast .row,#ytv.fast .cd .in,#ytv.fast .tabs,#ytv.fast .brand,#ytv.fast .clk,#ytv.fast .info,#ytv.fast .dim,#ytv.fast .bd{-webkit-transition:none;transition:none}";document.head.appendChild(s)}
function mk(){css();root=UI.el('div','');root.id='ytv';
 root.innerHTML='<img class="bd"><img class="bd"><img class="gr" src="assets/atv_grad.png"><div class="dim"></div><div class="info"><img class="av"><div class="kk"></div><div class="tt"></div><div class="mm"></div><div class="pb"><i></i></div></div><div class="page"></div><div class="ld">Chargement…</div>'+
  '<div class="sr"><div class="qb"></div><div class="kb"></div><div class="sg"></div><div class="rs"><div class="rh"></div><div class="strip"></div></div></div>'+
  '<div class="brand">'+brandSvg('youtube',44)+'YouTube<small>sans pub</small></div><div class="tabs"></div><div class="clk"></div>';
 document.body.appendChild(root);page=root.querySelector('.page');tabsEl=root.querySelector('.tabs');info=root.querySelector('.info');bds=root.querySelectorAll('img.bd');clk=root.querySelector('.clk');ld=root.querySelector('.ld');sr=root.querySelector('.sr');
 for(var i=0;i<2;i++){bds[i].onload=function(){var o=bds[S.bdi];if(this===o)return;this.className='bd v';o.className='bd';S.bdi=S.bdi?0:1};bds[i].onerror=function(){}}
 tabsEl.innerHTML=TABS.map(function(t){return '<div class="tab">'+t.t+'</div>'}).join('');
 function tick(){var d=new Date();clk.textContent=('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}tick();setInterval(tick,15000);
 kbBuild();
 pl=UI.el('div','');pl.id='ytp';pl.innerHTML='<div class="sub"></div><div class="osd"><div class="ok"></div><div class="ot"></div><div class="bar"><i></i><b></b></div><div class="sk"></div><div class="tm"></div><div class="hi"></div><div class="tr"></div></div>'+
  '<div class="pz">'+ic('pause',40,'#fff')+'</div><div class="nx"><div class="nk"></div><img><div class="nt"></div><div class="nc"></div></div><div class="up"><div class="rh">À suivre</div><div class="strip"></div></div><div class="lo"><img><div class="sp"></div><div class="lt"></div><div class="lc"></div></div>';
 document.body.appendChild(pl);
 V().addEventListener('ended',function(){if(P.on&&!P.end&&V().currentTime>1)ended()});V().addEventListener('error',function(){if(P.on&&!P.end)onErr('error')})}
/* ---------- rangées (même moteur que l'accueil Apple TV) ---------- */
function cardHTML(it){var h='<div class="sh"></div><div class="bx">';
 if(it.kind=='v'||it.kind=='p'){h+=it.img?'<i class="lz full" data-src="'+esc(img(it.img,CW,CH))+'"></i>':'';if(it.x&&it.x.d)h+='<div class="du">'+esc(it.x.d)+'</div>';var p=pct(it.id)||(it.x&&it.x.rp>2&&it.x.rp<98?it.x.rp:0);if(p)h+='<div class="prog"><i style="width:'+p+'%"></i></div>'}
 else if(it.kind=='c'){h+='<div class="cc">'+(it.av?'<i class="lz av" data-src="'+esc(img(it.av,150,150))+'"></i>':'')+'<div class="cn">'+esc(it.t)+'</div>'+(isFav(it.c.id)?'<div class="st">'+ic('star',30,'#ffd23f')+'</div>':'')+'</div>'}
 else h+='<div class="act"><div class="ai">'+ic(it.icon||'play',56)+'</div><div class="at">'+esc(it.t)+'</div><div class="as">'+esc(it.m||'')+'</div></div>';
 return '<div class="in">'+h+'</div><div class="sn"></div></div><div class="lb">'+esc(it.kind=='v'?it.lab:'')+'</div>'}
function lazy(scope){clearTimeout(S.lzT);S.lzT=setTimeout(function step(){var ph=(scope||root).querySelector('i.lz');if(!ph){if(!scope&&S.view=='search')lazy(sr);return}var im=new Image();im.className=ph.className.replace('lz ','');im.src=ph.getAttribute('data-src');
 im.onerror=function(){this.style.visibility='hidden'};ph.parentNode.replaceChild(im,ph);S.lzT=setTimeout(step,40)},120)}
function rowTop(i){return ROW0+i*RH}
function rowEl(i){var st=S.R[i];if(st.el)return st;var e=UI.el('div','row');e.style.top=rowTop(i)+'px';e.innerHTML='<div class="rh">'+esc(S.rows[i].t)+'</div><div class="strip"></div>';page.appendChild(e);st.el=e;st.strip=e.lastChild;st.cards={};return st}
function syncRow(i){var st=rowEl(i),n=S.rows[i].items.length,s=Math.max(0,Math.min(st.c-1,n-4));if(st.c==0)s=0;tr(st.strip,-s*PITCH,0);
 var a=Math.max(0,s-1),b=Math.min(n-1,s+5);for(var j in st.cards)if(j<a||j>b){st.strip.removeChild(st.cards[j]);delete st.cards[j]}
 for(var k=a;k<=b;k++){if(!st.cards[k]){var c=UI.el('div','cd');c.style.left=(k*PITCH)+'px';c.innerHTML=cardHTML(S.rows[i].items[k]);st.strip.appendChild(c);st.cards[k]=c}
  st.cards[k].className='cd'+(S.zone=='rows'&&i==S.r&&k==st.c?' f':'')}
 st.el.className='row'+(i<S.r?' gone':'')}
function layout(){tr(page,0,-(S.r*RH));
 for(var i=0;i<S.R.length;i++){if(i>=S.r-1&&i<=S.r+2)syncRow(i);else if(S.R[i].el&&(i<S.r-2||i>S.r+3)){page.removeChild(S.R[i].el);S.R[i].el=null}}
 root.className=(S.view=='search'?'srch':(S.zone=='rows'&&S.r>0?'deep':''))+(S.fast?' fast':'');drawTabs();showInfo();lazy()}
function drawTabs(){var T=tabsEl.children,cv=S.tabView||'home';for(var i=0;i<T.length;i++)T[i].className='tab'+(S.zone=='tabs'&&i==S.tab?' f':(TABS[i].k==cv?' cur':''))}
function cur(){var row=S.rows[S.r];return row&&S.R[S.r]?row.items[S.R[S.r].c]:null}
function setBd(u){clearTimeout(S.bdT);S.bdT=setTimeout(function(){if(u&&u!=S.lastBd){S.lastBd=u;bds[S.bdi?0:1].src=u}},420)}
function showInfo(){var it=cur(),av=info.querySelector('.av');if(!it){info.style.opacity=0;return}info.style.opacity=1;var I=it.info||it;
 info.querySelector('.kk').textContent=I.kk||'';info.querySelector('.tt').textContent=I.t||'';info.querySelector('.mm').textContent=I.m||'';
 var pb=info.querySelector('.pb'),p=it.kind=='v'?pct(it.id):0;pb.style.display=p?'block':'none';if(p)pb.firstChild.style.width=p+'%';
 var A=I.av||(it.kind=='c'&&it.av);if(A){av.src=img(A,120,120);av.style.display='block'}else av.style.display='none';
 var bd=I.bd||(it.kind=='v'&&it.img)||(it.kind=='c'&&it.c.img);if(bd)setBd(img(bd,960,540));pf(it)}
/* pré-résolution du flux : l'attente imposée par YouTube s'écoule pendant qu'on lit le titre */
function pf(it){clearTimeout(S.pfT);if(!it||it.kind!='v')return;S.pfT=setTimeout(function(){getJ('yt/warm?id='+it.id,function(){},8000)},450)}
function itId(it){return it?(it.id||(it.c&&it.c.id)||it.t||''):''}
function setRows(rows,keepKey){var p=S.pos[keepKey]||{r:0,c:{}};S.rows=rows;page.innerHTML='';
 S.R=rows.map(function(r){var q=p.c[r.t],c=0;if(q){c=q.c||0;if(q.id)for(var j=0;j<r.items.length;j++)if(itId(r.items[j])==q.id){c=j;break}}return {c:Math.max(0,Math.min(c,r.items.length-1)),el:null}});
 var ri=p.r||0;if(p.rt)for(var i=0;i<rows.length;i++)if(rows[i].t==p.rt){ri=i;break}
 S.r=Math.max(0,Math.min(ri,rows.length-1));ld.style.display=rows.length?'none':'block';layout()}
function savePos(){var c={};S.rows.forEach(function(r,i){if(S.R[i])c[r.t]={c:S.R[i].c,id:itId(r.items[S.R[i].c])}});S.pos[S.view+(S.view=='chan'&&S.ch?S.ch.ch.id:'')]={r:S.r,rt:S.rows[S.r]?S.rows[S.r].t:'',c:c}}
/* ---------- écrans ---------- */
function homeRows(){var R=[],L=resume(),d=S.home;
 if(L.length)R.push({t:'Reprendre',items:L.map(function(x){return vI(x,'Reprendre · '+(x.ch||''))})});
 if(d&&d.rows)d.rows.forEach(function(r){R.push({t:r.t,items:r.items.map(function(x){return vI(x,(r.k=='news'?'Actualités · ':r.k=='trend'?'Tendance · ':'YouTube · ')+(x.ch||''))})})});
 if(d&&!d.rows.length)R.push({t:'Préparation',items:[aI('clock','Préparation de l\'accueil…','Première ouverture : les chaînes se chargent',function(){})]});
 return R}
function chsRows(){var R=[];R.push({t:'Vos chaînes favorites',items:S.favs.map(function(c){return cI(c,'Chaîne favorite')}).concat([aI('search','Trouver une chaîne','Recherche, puis OK sur la chaîne',function(){show('search')})])});
 var g={},order=[];(S.sug||[]).forEach(function(c){if(!g[c.th]){g[c.th]=[];order.push(c.th)}g[c.th].push(c)});
 order.forEach(function(th){R.push({t:'Suggestions · '+th,items:g[th].map(function(c){return cI(c,'Suggestion · '+th)})})});return R}
function histRows(){var R=[],rep=resume();if(rep.length)R.push({t:'Reprendre',items:rep.map(function(x){return vI(x,'Reprendre · '+(x.ch||''))})});
 if(S.HL.length)R.push({t:'Déjà vu',items:S.HL.map(function(x){return vI(x,'Déjà vu · '+(x.ch||''))})});
 R.push({t:'Gérer',items:[aI('trash','Effacer l\'historique','Sur cette télé seulement',function(){S.HL=[];Hsave();UI.toast('Historique effacé',2000);show('hist')})]});return R}
function chanRows(){var c=S.ch,R=[];if(!c)return R;var f=isFav(c.ch.id),ch=c.ch,V=c.items.map(function(x){return vI(x,'YouTube · '+ch.n)});
 var I={kk:'Chaîne YouTube'+(f?' · favorite':''),t:ch.n,m:[ch.subs,ch.h].filter(function(a){return a}).join('  ·  '),av:ch.av,bd:V.length?V[0].img:''};
 var A=[aI('play','Lire la dernière vidéo',V.length?V[0].t:'',function(){if(V.length)playIt(V[0],V,0)}),
  aI('star',f?'Dans vos favoris':'Ajouter aux favoris',f?'OK pour retirer':'Ses vidéos arrivent dans « Vos chaînes »',function(){toggleFav(ch)})];A.forEach(function(a){a.info=I});
 R.push({t:ch.n+(ch.subs?'  ·  '+ch.subs:''),items:A});
 if(V.length)R.push({t:'Vidéos récentes',items:V,more:1});return R}
function rowsFor(v){var xr=window.YTC&&YTC.rows(v);if(xr)return xr;return v=='home'?homeRows():v=='chs'?chsRows():v=='hist'?histRows():v=='chan'?chanRows():[]}
function render(keep){if(S.view=='search')return;if(keep)savePos();setRows(rowsFor(S.view),S.view+(S.view=='chan'&&S.ch?S.ch.ch.id:''))}
function show(v,noPush){if(S.view!='search'&&S.rows.length)savePos();if(!noPush&&S.view!=v&&(v=='chan'||v=='pl'||S.view=='chan'||S.view=='pl'))S.stack.push(S.view);
 S.view=v;if(v!='chan'&&v!='pl')S.tabView=v;for(var i=0;i<TABS.length;i++)if(TABS[i].k==S.tabView)S.tab=i;
 if(v=='search'){S.zone='search';root.className='srch';drawTabs();srDraw();return}
 S.zone='rows';render();if(v=='home'||v=='chs')loadHome();if(window.YTC)YTC.shown(v)}
function loadHome(){getJ('yt/home.json',function(d){if(!d){if(!S.home){ld.textContent='Serveur injoignable — réessai…';setTimeout(function(){if(S.on&&!S.home)loadHome()},5000)}return}
 var sig=(d.rows||[]).map(function(r){return r.t+':'+r.items.map(function(x){return x.id}).join(',')}).join('|')+'#'+(d.favs||[]).map(function(f){return f.id}).join(',')+'#'+(d.sug||[]).length;
 var first=!S.home;S.home=d;S.favs=d.favs||[];S.sug=d.sug||[];if(sig!=S.hsig){S.hsig=sig;if(first)render(true);else softRender()}
 if(d.ready<20&&(S.hN=(S.hN||0)+1)<6){clearTimeout(S.hT);S.hT=setTimeout(function(){if(S.on)loadHome()},15000)}})}
/* mise à jour des rangées sans jamais bouger l'écran sous les doigts : on attend 3 s sans touche (bug Y2) */
function softRender(){clearTimeout(S.srT);if(!S.on||P.on||Date.now()-(S.lk||0)<3000){S.srT=setTimeout(softRender,1500);return}if(S.view=='home'||S.view=='chs')render(true)}
function openChan(c){S.ch={ch:{id:c.id,n:c.n||'',av:c.av||'',subs:c.subs||''},items:[],c:''};show('chan');ld.style.display='block';ld.textContent='Chargement de la chaîne…';
 getJ('yt/channel.json?id='+c.id,function(d){if(!d||!S.ch||S.ch.ch.id!=c.id){if(!d)UI.toast('Chaîne indisponible',2500);return}
  d.ch.n=d.ch.n||c.n;var first=!S.pos['chan'+c.id];S.ch={ch:d.ch,items:d.items||[],c:d.c||''};if(S.view=='chan'){S.zone='rows';setRows(chanRows(),'chan'+c.id);if(first&&S.rows.length>1&&S.r==0){S.r=1;layout()}}})}
function moreChan(){var c=S.ch;if(!c||!c.c||S.ldMore)return;S.ldMore=1;getJ('yt/channel.json?id='+c.ch.id+'&c='+encodeURIComponent(c.c),function(d){S.ldMore=0;if(!d||S.ch!==c)return;
 var seen={};c.items.forEach(function(x){seen[x.id]=1});(d.items||[]).forEach(function(x){if(!seen[x.id])c.items.push(x)});c.c=d.c||'';if(S.view=='chan')render(true)})}
function toggleFav(ch){var f=isFav(ch.id),u=f?'yt/favs.json?del='+ch.id:'yt/favs.json?add='+encodeURIComponent(JSON.stringify({id:ch.id,n:ch.n,av:ch.av}));
 getJ(u,function(d){if(!d){UI.toast('Impossible (serveur injoignable)',2500);return}S.favs=d;UI.toast(f?'Retirée de vos favoris':'Ajoutée à vos favoris',1800);if(S.home)S.home.favs=d;render(true)})}
/* ---------- recherche (clavier à l'écran + suggestions) ---------- */
function kbBuild(){var kb=sr.querySelector('.kb'),h='';for(var i=0;i<KEYS.length;i++)h+='<div class="k" style="left:'+((i%7)*88)+'px;top:'+(Math.floor(i/7)*68)+'px">'+esc(KEYS[i])+'</div>';
 h+='<div class="k w" style="left:0;top:408px;width:256px">'+ic('space',30)+' Espace</div><div class="k w" style="left:264px;top:408px;width:168px">'+ic('delete',30)+'</div><div class="k w" style="left:440px;top:408px;width:168px">Effacer</div>';kb.innerHTML=h}
function kbIdx(){return S.kr<6?S.kr*7+S.kc:KEYS.length+(S.kc<3?0:S.kc<5?1:2)}
function srDraw(){var qb=sr.querySelector('.qb');qb.innerHTML=ic('search',40)+(S.q?esc(S.q):'<span class="ph">Rechercher sur YouTube</span>')+(S.sz=='kb'?'<span class="cr"></span>':'');
 var K=sr.querySelectorAll('.kb .k'),fi=S.zone=='search'&&S.sz=='kb'?kbIdx():-1;for(var i=0;i<K.length;i++)K[i].className='k'+(i>=KEYS.length?' w':'')+(i==fi?' f':'');
 var sg=sr.querySelector('.sg');sg.innerHTML=S.sugs.map(function(s,i){return '<div class="s'+(S.zone=='search'&&S.sz=='sug'&&i==S.si?' f':'')+'">'+ic('search',28)+esc(s)+'</div>'}).join('');
 srRes()}
function srRes(){var rs=sr.querySelector('.rs'),st=rs.querySelector('.strip'),n=S.res.length,fo=S.zone=='search'&&S.sz=='res'&&S.res[S.ri];
 rs.querySelector('.rh').innerHTML=fo?'<b>'+esc(fo.t)+'</b>'+(fo.m?'  ·  '+esc(fo.m):'')+(fo.kind=='v'&&fo.x.ch?'  ·  '+esc(fo.x.ch):''):esc(n?'Résultats pour « '+S.lastQ+' »':(S.lastQ&&!S.busy?'Aucun résultat pour « '+S.lastQ+' »':(S.busy?'Recherche…':'Tape quelques lettres : les résultats arrivent ici')));
 var s=Math.max(0,Math.min(S.ri-1,n-4));if(S.ri==0)s=0;tr(st,-s*PITCH,0);var a=Math.max(0,s-1),b=Math.min(n-1,s+5);S.rc=S.rc||{};
 for(var j in S.rc)if(j<a||j>b||!S.res[j]||S.rc[j].it!==S.res[j]){if(S.rc[j].parentNode)st.removeChild(S.rc[j]);delete S.rc[j]}
 for(var k=a;k<=b;k++){if(!S.rc[k]){var c=UI.el('div','cd');c.style.left=(k*PITCH)+'px';c.innerHTML=cardHTML(S.res[k]);c.it=S.res[k];st.appendChild(c);S.rc[k]=c}S.rc[k].className='cd'+(fo&&k==S.ri?' f':'')}
 if(S.sz=='res'&&S.res[S.ri]){var it=S.res[S.ri];if(it.kind=='v'&&it.img)setBd(img(it.img,960,540));pf(it)}lazy(sr)}
function typed(){S.ri=0;srDraw();clearTimeout(S.sgT);clearTimeout(S.qT);var q=S.q.replace(/^\s+|\s+$/g,'');if(!q){S.sugs=[];srDraw();return}
 S.sgT=setTimeout(function(){getJ('yt/suggest.json?q='+encodeURIComponent(q),function(d){if(d&&S.q.replace(/^\s+|\s+$/g,'')==q){S.sugs=d.slice(0,7);if(S.si>=S.sugs.length)S.si=0;srDraw()}},8000)},250);
 S.qT=setTimeout(function(){doSearch(q)},1100)}
function doSearch(q,more){if(!q)return;if(!more){S.lastQ=q;S.busy=1;srRes()}var tok=S.qTok=(S.qTok||0)+1;
 getJ('yt/search.json?q='+encodeURIComponent(q)+(more?'&c='+encodeURIComponent(S.resC):''),function(d){if(tok!=S.qTok)return;S.busy=0;S.ldMore=0;if(!d){if(!more)UI.toast('Recherche impossible',2500);srRes();return}
  var L=(d.items||[]).map(function(x){return x.type=='ch'?cI(x,'Chaîne · résultat'):vI(x,'Résultat · '+(x.ch||''))});
  if(more){var seen={};S.res.forEach(function(it){seen[it.id||it.c.id]=1});L.forEach(function(it){if(!seen[it.id||it.c.id])S.res.push(it)})}else{S.res=L;S.ri=0;S.rc={};sr.querySelector('.rs .strip').innerHTML=''}
  S.resC=d.c||'';srRes()},20000)}
function srKey(k,e){var BK=(k==10009||k==27);
 if(k>=48&&k<=57&&S.sz!='res'){S.q+=String.fromCharCode(k);typed();return}
 if(k>=65&&k<=90&&!e.ctrlKey&&!e.altKey){S.q+=String.fromCharCode(k+32);typed();return}if(k==32){S.q+=' ';typed();return}
 if(k==8&&S.sz!='res'){S.q=S.q.slice(0,-1);typed();return}
 if(BK){closeOrBack();return}
 if(S.sz=='kb'){
  if(k==37){if(S.kc>0){S.kc--;if(S.kr==6)S.kc=S.kc<3?0:S.kc<5?3:5}}
  else if(k==39){if(S.kr==6){S.kc=S.kc<3?3:S.kc<5?5:7}else S.kc++;if(S.kc>6){S.kc=6;if(S.sugs.length){S.sz='sug';S.si=Math.min(S.kr,S.sugs.length-1)}}}
  else if(k==38){if(S.kr>0)S.kr--;else{S.zone='tabs';drawTabs();srDraw();return}}
  else if(k==40){if(S.kr<6){S.kr++;if(S.kr==6)S.kc=S.kc<3?0:S.kc<5?3:5}else if(S.res.length){S.sz='res'}}
  else if(k==13){var i=kbIdx();if(i<KEYS.length)S.q+=KEYS[i];else if(i==KEYS.length)S.q+=' ';else if(i==KEYS.length+1)S.q=S.q.slice(0,-1);else S.q='';typed();return}
  srDraw();return}
 if(S.sz=='sug'){if(k==38){if(S.si>0)S.si--;else{S.zone='tabs';drawTabs()}}else if(k==40){if(S.si<S.sugs.length-1)S.si++;else if(S.res.length)S.sz='res'}else if(k==37){S.sz='kb';S.kc=6;S.kr=Math.min(S.si,5)}
  else if(k==13){S.q=S.sugs[S.si];clearTimeout(S.qT);clearTimeout(S.sgT);doSearch(S.q);S.sz='res';S.ri=0}srDraw();return}
 if(S.sz=='res'){if(k==37){if(S.ri>0)S.ri--}else if(k==39){if(S.ri<S.res.length-1)S.ri++;if(S.ri>=S.res.length-4&&S.resC&&!S.ldMore){S.ldMore=1;doSearch(S.lastQ,1)}}
  else if(k==38){S.sz=S.sugs.length?'sug':'kb';if(S.sz=='kb')S.kr=6}
  else if(k==13){var it=S.res[S.ri];if(it){if(it.kind=='v')playIt(it,S.res.filter(function(z){return z.kind=='v'}),-1);else if(it.go)it.go()}return}
  srDraw();return}}
/* ---------- lecteur ---------- */
var P={on:false};
function V(){return document.getElementById('v')}
function playIt(it,list,idx){var x=it.x||it;if(list&&idx<0){idx=0;for(var i=0;i<list.length;i++)if((list[i].id||list[i].x.id)==x.id)idx=i}
 var h=Hget(x.id),pos=(h&&h.pos>20&&(!h.s||h.pos<h.s-25))?h.pos:0;if(!pos&&!h&&x.rp>2&&x.rp<95&&x.s)pos=Math.floor(x.s*x.rp/100);start(x,pos,list||null,idx||0,S.view)}
function start(x,pos,list,idx,from){var v=V(),tok=(P.tok||0)+1;stopV();
 pos=Math.floor(pos||0);P={on:true,x:x,t0:pos,list:list,idx:idx,from:from||P.from,tok:tok,dur:x.s||0,t:Date.now(),sub:null,subOn:null,up:false,nx:null,last:-1,stall:0,rel:null};
 if(root)root.style.display='none';pl.style.display='block';pl.className='';
 var lo=pl.querySelector('.lo');lo.style.opacity=1;lo.style.display='block';var li=lo.querySelector('img');li.style.visibility='hidden';li.onload=function(){this.style.visibility='visible'};li.src=img(x.img,1280,720);
 lo.querySelector('.lt').textContent=x.t||'';lo.querySelector('.lc').textContent=(x.ch||'')+(pos>20?'  ·  reprise à '+fmtT(pos):'');
 pl.querySelector('.nx').style.display='none';pl.querySelector('.up').style.display='none';pl.querySelector('.sub').innerHTML='';pl.querySelector('.pz').style.display='none';
 osdFill();Hput(x,pos);
 getJ('yt/warm?id='+x.id+'&wait=1',function(w){if(tok!=P.tok)return;if(!w){fail('Vidéo indisponible');return}P.w=w;if(w.dur)P.dur=w.dur;
  if(P.subOn==null)P.subOn=!!(w.sub&&(w.skind=='manual'||w.skind=='trad'||S.subPref));if(P.subOn&&w.sub)loadSub();
  var key=hexKey(x.id);getJ('tw/'+key+'/start?t='+Math.floor(P.t0),function(d,st){if(tok!=P.tok)return;if(st!=200){fail('Lecture impossible (relais)');return}
   var tk='';try{tk=localStorage.getItem('savtv_tok')||''}catch(e){}v.src=(S.home&&S.home.api>=2)?RL+'yt/hls/'+key+'.m3u8?d='+Math.floor(P.dur||0)+'&t='+P.t0+'&s='+tok+'_'+Date.now()+(tk?'&tok='+encodeURIComponent(tk):''):RL+'tw/'+key+'/index.m3u8';try{v.play()}catch(e){}},30000)},45000);
 v.addEventListener('playing',function pg(){v.removeEventListener('playing',pg);if(tok!=P.tok)return;lo.style.opacity=0;setTimeout(function(){if(tok==P.tok)lo.style.display='none'},500);
  logT('yt_play '+x.id+' '+(Date.now()-P.t)+'ms mode='+(P.w&&P.w.mode)+' attente='+(P.w&&P.w.wait)+' resolu='+(P.w&&P.w.ms)+'ms '+(P.w&&P.w.h)+'p t='+Math.floor(P.t0));osd(3500)});
 clearInterval(P.iv);P.iv=setInterval(tick,500);
 getJ('yt/video.json?id='+x.id,function(d){if(tok==P.tok&&d){P.rel=d.related||[];if(!x.ch&&d.ch){x.ch=d.ch;x.cid=d.cid}osdFill()}},20000)}
function fail(t){UI.toast(t,3500);stopPlay(true)}
function stopV(){var v=V();clearInterval(P.iv);try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}}
function cpos(){var v=V();return P.t0+(v.currentTime||0)}
function savePl(){if(!P.on||!P.x)return;var p=cpos(),d=P.dur;if(window.YTC)YTC.prog(P.x.id,p,d);if(d&&p>=d-25)p=0;var o=Hput(P.x,p);if(d)o.s=d;Hsave()}
/* flux cassé (ex. fin de fichier illisible) : près de la fin -> vidéo suivante, sinon relance 2 fois à la même position */
function onErr(why){if(!P.on||P.end||P.oe)return;P.oe=1;var p=cpos();logT('yt_err '+P.x.id+' '+why+' p='+Math.floor(p)+' dur='+P.dur);
 if(P.dur&&P.dur-p<30){ended();return}var re=(P.re||0)+1;if(re>2){fail('Lecture interrompue');return}var x=P.x,L=P.list,ix=P.idx,fr=P.from;start(x,p+1,L,ix,fr);P.re=re}
function tick(){if(!P.on)return;var v=V(),p=cpos();if(P.sub&&P.subOn)subDraw(p);if(v.error&&!P.end){onErr('error');return}
 if(v.currentTime>1&&!v.paused&&Math.abs(p-P.last)<0.05&&P.stall>=16&&!P.end){onErr('bloqué');return}
 if(pl.className.indexOf('o')>=0||P.seek!=null)osdBar();
 if(Date.now()-(P.sv||0)>5000){P.sv=Date.now();if(v.currentTime>1)savePl()}
 if(P.dur&&v.currentTime>1){if(Math.abs(p-P.last)<0.05&&!v.paused)P.stall++;else P.stall=0;P.last=p;
  if(p>=P.dur-0.6||(p>=P.dur-4&&P.stall>=4))ended();else if(P.dur-p<12&&!P.nx&&!P.up)nxShow(false)}}
function nextItem(){var L=P.list;if(L&&P.idx+1<L.length){var it=L[P.idx+1];return {x:it.x||it,list:L,idx:P.idx+1}}
 var R=(P.rel||[]).filter(function(r){var h=Hget(r.id);return !(h&&h.pos===0&&h.s)});if(R.length)return {x:R[0],list:null,idx:0};return null}
function nxShow(final){var n=nextItem(),b=pl.querySelector('.nx');if(!n){P.nx=null;return}P.nx=n;b.querySelector('.nk').textContent=final?'À suivre dans 8 s · OK':'À suivre';
 b.querySelector('img').src=img(n.x.img,504,284);if(!final)getJ('yt/warm?id='+n.x.id,function(){},8000);b.querySelector('.nt').textContent=n.x.t;b.querySelector('.nc').textContent=(n.x.ch||'')+(n.x.d?'  ·  '+n.x.d:'');b.style.display='block'}
function ended(){if(P.end)return;P.end=1;savePl();var o=Hput(P.x,0);o.w=1;Hsave();nxShow(true);if(!P.nx){stopPlay();return}var n=8,b=pl.querySelector('.nx .nk');
 P.cd=setInterval(function(){n--;if(!P.on){clearInterval(P.cd);return}b.textContent='À suivre dans '+n+' s · OK';if(n<=0){clearInterval(P.cd);var x=P.nx;start(x.x,0,x.list,x.idx,P.from)}},1000)}
function osdFill(){var x=P.x;if(!x)return;var o=pl.querySelector('.osd');o.querySelector('.ok').textContent='YouTube'+(x.ch?' · '+x.ch:'')+(P.w&&P.w.h?'  ·  '+P.w.h+'p'+(P.w.fps>30?P.w.fps:''):'');o.querySelector('.ot').textContent=x.t||'';
 o.querySelector('.hi').textContent='OK pause  ·  ◀ ▶ avancer/reculer  ·  ▲ sous-titres'+(P.subOn?' (activés)':'')+'  ·  ▼ à suivre';osdBar()}
function osdBar(){var o=pl.querySelector('.osd'),p=P.seek!=null?P.seek:cpos(),d=P.dur||0,w=d?Math.min(100,p*100/d):0;o.querySelector('.bar i').style.width=w+'%';
 var bb=o.querySelector('.bar b'),sk=o.querySelector('.sk');bb.style.display=P.seek!=null?'block':'none';bb.style.left=w+'%';sk.style.display=P.seek!=null?'block':'none';sk.style.left=(96+w*17.28)+'px';sk.textContent=fmtT(p);
 o.querySelector('.tm').textContent=fmtT(p);o.querySelector('.tr').textContent=d?'−'+fmtT(d-p):''}
function osd(ms){pl.className='o';osdBar();clearTimeout(P.oT);P.oT=setTimeout(function(){if(P.on&&!V().paused&&P.seek==null&&!P.up)pl.className=''},ms||4000)}
function loadSub(){if(P.sub||P.subL)return;P.subL=1;var tok=P.tok;getJ('yt/subs.json?id='+P.x.id,function(d){if(tok!=P.tok)return;P.subL=0;if(d&&d.cues&&d.cues.length){P.sub=d.cues;P.skind=d.kind}
 else if(d&&d.err){P.sub=null;if(P.subOn)UI.toast('Sous-titres momentanément indisponibles (YouTube limite) : réessaie avec ▲ dans un moment',3500);P.subOn=false;osdFill()}
 else{P.sub=[];if(P.subOn)UI.toast('Pas de sous-titres français pour cette vidéo',2500)}},20000)}
function subDraw(p){var ms=p*1000,C=P.sub,lo=0,hi=C.length-1,i=-1,el=pl.querySelector('.sub');while(lo<=hi){var m=(lo+hi)>>1;if(C[m][0]<=ms){i=m;lo=m+1}else hi=m-1}
 var L=[];for(var j=Math.max(0,i-3);j<=i;j++)if(j>=0&&C[j][1]+300>=ms)L.push(C[j][2]);L=L.slice(-2);var h=L.map(function(t){return '<span>'+esc(t)+'</span>'}).join('<br>');if(el.innerHTML!=h)el.innerHTML=h}
function subToggle(){P.subOn=!P.subOn;S.subPref=P.subOn;var el=pl.querySelector('.sub');if(!P.subOn)el.innerHTML='';else{loadSub();if(P.sub&&!P.sub.length)UI.toast('Pas de sous-titres français pour cette vidéo',2500)}
 UI.toast(ic('captions',30)+'  Sous-titres '+(P.subOn?'activés'+(P.skind=='asr'||(P.w&&P.w.skind=='asr')?' (automatiques)':P.skind=='trad'||(P.w&&P.w.skind=='trad')?' (traduits)':''):'désactivés'),1800);osdFill()}
function seekBy(d){var v=V();if(P.seek==null)P.seek=cpos();var n=(P.sn||0)+1,now=Date.now();if(now-(P.st||0)>700)n=1;P.sn=n;P.st=now;var step=n>8?60:n>4?30:10;
 P.seek=Math.max(0,Math.min(P.seek+d*step,P.dur?P.dur-15:1e9));osd(5000);clearTimeout(P.skT);P.skT=setTimeout(function(){var t=P.seek;P.seek=null;P.sn=0;if(Math.abs(t-cpos())<2){osd();return}
  savePl();var x=P.x;start(x,t,P.list,P.idx,P.from);P.subOn=null},900)}
function upShow(){var L=[],n=nextItem();if(P.list)for(var i=P.idx+1;i<P.list.length&&L.length<12;i++)L.push(P.list[i].x||P.list[i]);(P.rel||[]).forEach(function(r){if(L.length<20)L.push(r)});
 if(!L.length){UI.toast('Rien à suivre pour l\'instant',2000);return}P.up=L;P.ui=0;pl.querySelector('.up').style.display='block';upDraw();osd(60000)}
function upDraw(){var st=pl.querySelector('.up .strip'),s=Math.max(0,Math.min(P.ui-1,P.up.length-4));tr(st,-s*PITCH,0);clearTimeout(P.upT);var fx=P.up[P.ui];P.upT=setTimeout(function(){if(P.up&&fx)getJ('yt/warm?id='+fx.id,function(){},8000)},450);
 st.innerHTML=P.up.map(function(x,i){return i<s-1||i>s+5?'':'<div class="cd'+(i==P.ui?' f':'')+'" style="left:'+(i*PITCH)+'px"><div class="bx"><img src="'+esc(img(x.img,CW,CH))+'"></div><div class="lb">'+esc(x.t)+'</div></div>'}).join('')}
function upHide(){P.up=false;pl.querySelector('.up').style.display='none';osd()}
function stopPlay(err){if(!P.on)return;if(!err)savePl();clearInterval(P.cd);clearTimeout(P.skT);P.on=false;P.tok=(P.tok||0)+1;stopV();pl.style.display='none';
 if(S.ret){var r=S.ret;S.ret=null;close();if(r=='atv'&&window.ATV)ATV.open();return}
 root.style.display='block';if(S.view=='search'){srDraw()}else render(true)}
function plKey(k,e){var v=V(),BK=(k==10009||k==8||k==27);
 if(P.up){if(k==37&&P.ui>0){P.ui--;upDraw()}else if(k==39&&P.ui<P.up.length-1){P.ui++;upDraw()}else if(k==13){var x=P.up[P.ui];upHide();savePl();var L=P.list,ix=-1;if(L)for(var i=0;i<L.length;i++)if((L[i].id||(L[i].x&&L[i].x.id))==x.id)ix=i;var h=Hget(x.id);start(x,h&&h.pos>20&&(!h.s||h.pos<h.s-25)?h.pos:0,ix>=0?L:null,ix>=0?ix:0,P.from)}else if(BK||k==38||k==40)upHide();osd(60000);if(!P.up)osd();return}
 if(P.end&&P.nx){if(k==13){clearInterval(P.cd);var n=P.nx;start(n.x,0,n.list,n.idx,P.from);return}if(BK){clearInterval(P.cd);stopPlay();return}}
 if(BK){stopPlay();return}
 if(k==13||k==415||k==19||k==10252){if(P.nx&&!P.end&&pl.querySelector('.nx').style.display=='block'&&k==13&&pl.className.indexOf('o')<0){}
  if(v.paused){try{v.play()}catch(x){}pl.querySelector('.pz').style.display='none';osd()}else{v.pause();pl.querySelector('.pz').style.display='block';pl.className='o';clearTimeout(P.oT)}return}
 if(k==37||k==412){seekBy(-1);return}if(k==39||k==417){seekBy(1);return}
 if(k==38){subToggle();osd();return}if(k==40){upShow();return}
 if(k==413){stopPlay();return}osd()}
/* ---------- touches, ouverture, fermeture ---------- */
function closeOrBack(){if(S.view=='chan'||S.view=='pl'){var b=S.stack.pop()||'home';show(b,true);return}
 if(S.view!='home'){show('home',true);return}close();if(window.ATV)ATV.open()}
function key(e){var k=e.keyCode,BK=(k==10009||k==8||k==27);if((BK||k==8)&&e.preventDefault)e.preventDefault();
 if(window.YTC&&YTC.key(k))return;if(P.on){plKey(k,e);return}
 var now=Date.now();if(now-(S.lk||0)<260&&!S.fast){S.fast=1;root.className+=' fast'}S.lk=now;clearTimeout(S.fT);S.fT=setTimeout(function(){S.fast=0;root.className=root.className.replace(/ fast/g,'')},450);
 if(S.zone=='tabs'){if(k==37&&S.tab>0){S.tab--;drawTabs()}else if(k==39&&S.tab<TABS.length-1){S.tab++;drawTabs()}
  else if(k==13){S.zone=TABS[S.tab].k=='search'?'search':'rows';show(TABS[S.tab].k,true);if(TABS[S.tab].k=='search'){S.sz='kb';srDraw()}}
  else if(k==40){if(S.view=='search'){S.zone='search';S.sz='kb';S.kr=0;drawTabs();srDraw()}else if(S.rows.length){S.zone='rows';layout()}}
  else if(BK){if(S.view!='home'){S.tab=0;show('home',true);S.zone='tabs';drawTabs()}else{close();if(window.ATV)ATV.open()}}return}
 if(S.view=='search'){srKey(k,e);return}
 if(!S.rows.length){if(BK){closeOrBack();return}if(k==38){S.zone='tabs';drawTabs()}return}
 var st=S.R[S.r],row=S.rows[S.r],n=row.items.length;
 if(k==37){if(st.c>0){st.c--;syncRow(S.r);showInfo();lazy()}}
 else if(k==39){if(st.c<n-1){st.c++;syncRow(S.r);showInfo();lazy()}if(row.more&&st.c>=n-4)moreChan()}
 else if(k==38){if(S.r>0){S.r--;layout()}else{S.zone='tabs';layout()}}
 else if(k==40){if(S.r<S.rows.length-1){S.r++;layout()}}
 else if(k==13){var it=cur();if(!it)return;if(it.kind=='v'){var L=row.items.filter(function(z){return z.kind=='v'});playIt(it,L,-1)}else if(it.go)it.go()}
 else if(BK){if(S.r>0&&S.view!='chan'&&S.view!='pl'){S.r=0;layout()}else closeOrBack()}}
function open(view){if(!root)mk();Hload();S.on=true;if(window.YTC)YTC.vopen();root.style.display='block';UI.showTop(false);try{var v=V();v.pause();v.removeAttribute('src');v.load()}catch(e){}
 S.stack=[];show(view||S.tabView||'home',true);if(!S.home)loadHome()}
function close(){if(P.on){savePl();P.on=false;P.tok=(P.tok||0)+1;stopV();clearInterval(P.cd)}S.on=false;if(root)root.style.display='none';if(pl)pl.style.display='none'}
/* lecture directe depuis un autre écran (rangée YouTube de l'accueil) : RETOUR ramène à l'accueil */
function playFrom(x,list){if(!root)mk();Hload();S.on=true;S.ret='atv';UI.showTop(false);var L=list&&list.length?list:null,ix=0;if(L)for(var i=0;i<L.length;i++)if(L[i].id==x.id)ix=i;
 var h=Hget(x.id);start(x,h&&h.pos>20&&(!h.s||h.pos<h.s-25)?h.pos:0,L,ix,'atv');if(!S.home)loadHome()}
/* touches en capture (avant keys.js et index.html) ; les touches « globales » (couleurs, Source, Menu…) passent */
var GL={};try{['ColorF0Red','ColorF1Green','ColorF2Yellow','ColorF3Blue','Source','Tools','Menu','Info','Guide','ChannelList','ChannelUp','ChannelDown','E-Manual','Search'].forEach(function(n){try{var g=tizen.tvinputdevice.getKey(n);if(g)GL[g.code]=1}catch(e){}})}catch(e){}
try{['MediaPlay','MediaPause','MediaPlayPause','MediaStop','MediaFastForward','MediaRewind'].forEach(function(n){try{tizen.tvinputdevice.registerKey(n)}catch(e){}})}catch(e){}
document.addEventListener('keydown',function(e){var bn=document.getElementById('g2bn');if(!S.on||GL[e.keyCode]||(bn&&bn.style.display=='block'&&[13,37,39,8,27,461,10009,65376].indexOf(e.keyCode)>=0))return;e.stopImmediatePropagation();if(e.preventDefault&&(e.keyCode<48||e.keyCode>90))e.preventDefault();try{key(e)}catch(x){logT('JSERR ytv key '+x)}},true);
/* un autre écran s'ouvre -> YouTube se ferme (sans modifier les autres fichiers) */
function wrapAll(){['ATV','CHN','FLM','TWA','SYS','JF','GUIDE2','SRCH','AIDE','FOYER','MUS'].forEach(function(n){var O=window[n];if(!O)return;['open','openSet','openDet','play','welcome'].forEach(function(m){var f=O[m];if(typeof f!='function'||f._ytv)return;var g=function(){if(S.on)close();return f.apply(O,arguments)};g._ytv=1;O[m]=g})})}wrapAll();document.addEventListener('DOMContentLoaded',wrapAll);  /* GUIDE2, AIDE, SRCH... chargés après ytv.js : enveloppés au DOMContentLoaded */
return {X:function(){return {S:S,TABS:TABS,tabsEl:tabsEl,vI:vI,cI:cI,aI:aI,show:show,render:render,layout:layout,drawTabs:drawTabs,openChan:openChan,playIt:playIt,resume:resume,Hsave:Hsave}},open:open,close:close,key:key,play:playFrom,_render:function(){render(true)},jump:function(t){if(P.on)start(P.x,t,P.list,P.idx,P.from)},get on(){return S.on},S:S,P:function(){return P}}})();
