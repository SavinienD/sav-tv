/* Sav TV — lecteur façon Netflix pour les films et séries Jellyfin (jf.js).
   Calque (titre en haut, barre et boutons en bas) qui s'efface après 4 s, panneaux Audio et sous-titres,
   Luminosité, Vitesse, Épisodes, Infos ; avance/recul avec indicateur ; carte « Épisode suivant ».
   ES5 strict (Tizen 3.0 = Chrome 47). Animations : transform/opacity seulement ; barre mise à jour 4 fois/s au plus.
   Branché sur jf.js par des crochets : JF.api (fonctions internes) et LECT.begin/info/show/key/ended/end/subArg/audArg. */
var LECT=(function(){
var L={act:false,x:null,info:null,item:null,eps:null,nx:null,vis:false,zone:1,bi:0,B:[],panel:'',pc:0,pi:[0,0,0],pr:0,ez:1,esn:null,ei:0,
 seek:null,hold:0,lastK:0,seekT:0,hT:0,kT:0,tk:0,lastS:-1,lastD:-1,card:false,cardOff:false,cd:10,cdS:-1,ov:{},rate:1,tok:0};
var R={},RATES=[0.75,1,1.25,1.5],TW=1560,TZ=/Tizen/.test(navigator.userAgent);   /* Samsung : vitesse != 1 = son coupé ; filtre CSS sur la vidéo = écran bleu */
var LMIN=TZ?30:50,LMAX=TZ?100:150;
function V(){return document.getElementById('v')}
function A(){return window.JF&&JF.api}
function S(){return JF.S}
function esc(s){return UI.esc(s)}
function ls(k,d){try{var v=localStorage.getItem(k);return v==null?d:v}catch(e){return d}}
function lss(k,v){try{localStorage.setItem(k,String(v))}catch(e){}}
var PR={lum:+ls('lect_lum',100)||100,con:+ls('lect_con',100)||100};   /* taille et fond des sous-titres : subst.js */
function clock(s){s=Math.max(0,Math.floor(s||0));var h=Math.floor(s/3600),m=Math.floor(s/60)%60,z=s%60;return (h?h+':'+(m<10?'0':''):'')+m+':'+(z<10?'0':'')+z}
function tf(e,t){e.style.webkitTransform=t;e.style.transform=t}
function svg(p,s){return '<svg width="'+s+'" height="'+s+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+p+'</svg>'}
var P_={play:'<path d="M7 4.5v15l12-7.5z" fill="currentColor"/>',pause:'<rect x="6" y="4" width="4" height="16" rx="1" fill="currentColor"/><rect x="14" y="4" width="4" height="16" rx="1" fill="currentColor"/>',
 rw:'<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><text x="12.4" y="15.4" font-size="7" font-weight="800" text-anchor="middle" fill="currentColor" stroke="none" font-family="Arial">10</text>',
 ff:'<path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><text x="11.6" y="15.4" font-size="7" font-weight="800" text-anchor="middle" fill="currentColor" stroke="none" font-family="Arial">10</text>',
 as:'<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M7 9h3M13 9h4M7 13h7"/>',
 lum:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
 spd:'<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
 nx:'<path d="M5 4.5v15l10-7.5z" fill="currentColor"/><path d="M19 5v14"/>',
 eps:'<rect x="2" y="7" width="15" height="13" rx="2"/><path d="M6 3h14a2 2 0 0 1 2 2v12"/>',
 inf:'<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',chk:'<path d="M20 6 9 17l-5-5"/>'};
/* ---------- styles ---------- */
function css(){var s=document.createElement('style'),G='linear-gradient(',W='-webkit-linear-gradient(';s.textContent=
'#josd{visibility:hidden!important}'+
'#lect,#lpan,#lsk,#lnx,#ldim{position:absolute;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff;opacity:0;-webkit-transition:opacity .3s;transition:opacity .3s;display:none}'+
'#lect{left:0;top:0;width:1920px;height:1080px;z-index:88}#lect.on,#lpan.on,#lsk.on,#lnx.on{opacity:1}'+
'#lect .gt{position:absolute;left:0;top:0;width:1920px;height:330px;background:'+W+'top,rgba(0,0,0,.82),rgba(0,0,0,0));background:'+G+'to bottom,rgba(0,0,0,.82),rgba(0,0,0,0))}'+
'#lect .gb{position:absolute;left:0;top:600px;width:1920px;height:480px;background:'+W+'bottom,rgba(0,0,0,.9),rgba(0,0,0,0));background:'+G+'to top,rgba(0,0,0,.9),rgba(0,0,0,0))}'+
'#lect .tt{position:absolute;left:96px;top:62px;width:1500px}#lect .tt .k{font-size:24px;font-weight:700;letter-spacing:3px;text-transform:uppercase;color:rgba(255,255,255,.6);margin-bottom:6px}'+
'#lect .tt .n{font-size:54px;line-height:64px;font-weight:800;letter-spacing:-1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#lect .tt .e{margin-top:6px;font-size:32px;line-height:42px;font-weight:600;color:rgba(255,255,255,.86);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#lect .pg{position:absolute;left:96px;top:872px;width:1728px;height:10px}#lect .tr{position:absolute;left:0;top:0;width:'+TW+'px;height:10px;border-radius:5px;background:rgba(255,255,255,.28);overflow:hidden}'+
'#lect .fl{position:absolute;left:0;top:0;width:'+TW+'px;height:10px;background:#e50914;-webkit-transform-origin:0 0;transform-origin:0 0;-webkit-transform:scaleX(0);transform:scaleX(0)}'+
'#lect .kn{position:absolute;left:-13px;top:-8px;width:26px;height:26px;border-radius:13px;background:#e50914;-webkit-transition:width .15s;transition:width .15s}#lect .kn i{display:block;width:26px;height:26px;border-radius:13px;background:#e50914;-webkit-transition:-webkit-transform .15s;transition:transform .15s}'+
'#lect.z0 .kn i{-webkit-transform:scale(1.45);transform:scale(1.45);background:#fff}#lect.z0 .tr{background:rgba(255,255,255,.45)}'+
'#lect .pv{position:absolute;left:-80px;top:-74px;width:160px;height:52px;line-height:52px;border-radius:10px;background:rgba(20,20,20,.9);text-align:center;font-size:28px;font-weight:800;opacity:0}#lect .pv.on{opacity:1}'+
'#lect .c2{position:absolute;left:'+(TW+24)+'px;top:-16px;width:'+(1728-TW-24)+'px;text-align:right;font-size:30px;line-height:42px;font-weight:700}'+
'#lect .c1{position:absolute;left:0;top:26px;font-size:24px;font-weight:600;color:rgba(255,255,255,.72)}'+
'#lect .rw{position:absolute;left:96px;top:936px;width:1728px;height:80px}'+
'#lect .b{position:absolute;top:0;width:76px;height:76px;border-radius:38px;color:rgba(255,255,255,.86);-webkit-transition:-webkit-transform .15s;transition:transform .15s}#lect .b svg{position:absolute;left:19px;top:19px}'+
'#lect .b.f{background:#fff;color:#111;-webkit-transform:scale(1.14);transform:scale(1.14)}'+
'#lect .lb{position:absolute;left:0;top:1028px;width:400px;margin-left:-200px;text-align:center;font-size:24px;font-weight:700;white-space:nowrap;opacity:0}#lect .lb.on{opacity:1}'+
'#lect .pz{position:absolute;left:900px;top:480px;width:120px;height:120px;border-radius:60px;background:rgba(0,0,0,.5);opacity:0;-webkit-transition:opacity .2s;transition:opacity .2s}#lect .pz svg{position:absolute;left:32px;top:32px}#lect.p .pz{opacity:1}'+
'#ldim{left:0;top:0;width:1920px;height:1080px;background:#000;z-index:1;-webkit-transition:none;transition:none}'+
'#lsk{top:420px;width:240px;height:240px;margin-left:-120px;border-radius:120px;background:rgba(0,0,0,.55);z-index:89;text-align:center;-webkit-transition:opacity .25s;transition:opacity .25s}'+
'#lsk svg{display:block;margin:44px auto 6px}#lsk .v{font-size:40px;font-weight:800;line-height:48px}#lsk .t{font-size:24px;font-weight:600;color:rgba(255,255,255,.8)}'+
'#lsk .mb{position:fixed;left:0;top:1074px;height:6px}'+
'#lpan{left:0;top:0;width:1920px;height:1080px;z-index:90;background:rgba(10,10,12,.88)}'+
'#lpan .h1{position:absolute;font-size:36px;font-weight:800}#lpan .ls{position:absolute;width:560px}'+
'#lpan .it{position:relative;height:68px;line-height:68px;padding-left:64px;margin-bottom:6px;border-radius:8px;font-size:30px;font-weight:600;color:rgba(255,255,255,.55);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border:3px solid transparent}'+
'#lpan .it.s{color:#fff}#lpan .it svg{position:absolute;left:18px;top:20px;display:none}#lpan .it.s svg{display:block}#lpan .it.f{border-color:#fff;color:#fff;background:rgba(255,255,255,.1)}'+
'#lpan .st{position:absolute;left:300px;top:930px;width:1400px;white-space:nowrap;font-size:28px;font-weight:600;color:rgba(255,255,255,.7)}#lpan .st b{display:inline-block;width:40px}'+
'#lpan .ch{display:inline-block;height:58px;line-height:52px;padding:0 26px;margin-left:12px;border-radius:29px;border:3px solid rgba(255,255,255,.25);color:rgba(255,255,255,.7);font-weight:700}#lpan .ch.s{background:rgba(255,255,255,.22);color:#fff}#lpan .ch.f{border-color:#fff;background:#fff;color:#111}'+
'#lpan.lo{background:transparent}#lpan .bx{position:absolute;left:460px;top:640px;width:1000px;padding:34px 44px;border-radius:24px;background:rgba(18,18,22,.98)}'+
'#lpan .rg{position:relative;height:96px;border-radius:14px;border:3px solid transparent;margin-bottom:8px}#lpan .rg.f{border-color:#fff;background:rgba(255,255,255,.08)}'+
'#lpan .rg .lt{position:absolute;left:28px;top:28px;font-size:30px;font-weight:700}#lpan .rg .sl{position:absolute;left:290px;top:42px;width:480px;height:10px;border-radius:5px;background:rgba(255,255,255,.25);overflow:hidden}'+
'#lpan .rg .sl i{display:block;width:480px;height:10px;background:#fff;-webkit-transform-origin:0 0;transform-origin:0 0}#lpan .rg .vl{position:absolute;right:28px;top:28px;font-size:30px;font-weight:800}'+
'#lpan .rg .hn{position:absolute;left:290px;top:62px;font-size:18px;color:rgba(255,255,255,.5)}'+
'#lpan .sp{display:inline-block;width:200px;height:120px;margin-right:16px;border-radius:16px;border:3px solid transparent;text-align:center;font-size:30px;font-weight:700;color:rgba(255,255,255,.6);padding-top:20px}'+
'#lpan .sp i{display:block;width:18px;height:18px;margin:0 auto 18px;border-radius:9px;border:3px solid rgba(255,255,255,.6)}#lpan .sp.s{color:#fff}#lpan .sp.s i{background:#fff;border-color:#fff}#lpan .sp.f{border-color:#fff;background:rgba(255,255,255,.1)}'+
'#lpan .sn{position:absolute;left:96px;top:520px;white-space:nowrap}#lpan .sn span{display:inline-block;height:56px;line-height:56px;padding:0 28px;margin-right:12px;border-radius:28px;font-size:26px;font-weight:700;color:rgba(255,255,255,.6)}'+
'#lpan .sn span.s{background:rgba(255,255,255,.18);color:#fff}#lpan .sn span.f{background:#fff;color:#111}'+
'#lpan .es{position:absolute;left:96px;top:620px;-webkit-transition:-webkit-transform .3s;transition:transform .3s}#lpan .ec{position:absolute;top:0;width:384px}'+
'#lpan .ec .im{position:relative;width:384px;height:216px;border-radius:10px;overflow:hidden;background:#24242b;border:4px solid transparent;-webkit-transition:-webkit-transform .2s;transition:transform .2s}#lpan .ec .im img{display:block;width:384px;height:216px}'+
'#lpan .ec.f .im{border-color:#fff;-webkit-transform:scale(1.06);transform:scale(1.06)}#lpan .ec .pr{position:absolute;left:12px;right:12px;bottom:10px;height:5px;background:rgba(255,255,255,.3)}#lpan .ec .pr i{display:block;height:5px;background:#e50914}'+
'#lpan .ec .cu{position:absolute;left:10px;top:10px;padding:0 10px;height:30px;line-height:30px;border-radius:6px;background:#e50914;font-size:17px;font-weight:800}'+
'#lpan .ec .n{margin-top:16px;font-size:24px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.7)}#lpan .ec.f .n{color:#fff}'+
'#lpan .ec .o{margin-top:6px;font-size:19px;line-height:27px;height:81px;overflow:hidden;color:rgba(255,255,255,.5)}'+
'#lpan .if{position:absolute;left:96px;top:150px;width:1150px}#lpan .if .n{font-size:60px;font-weight:800;letter-spacing:-1px;line-height:70px}#lpan .if .e{font-size:32px;font-weight:700;margin-top:10px}'+
'#lpan .if .m{margin-top:20px;font-size:26px;font-weight:600;color:rgba(255,255,255,.7)}#lpan .if .m b{display:inline-block;padding:0 9px;margin-left:8px;border:2px solid rgba(255,255,255,.5);border-radius:6px;font-size:19px;line-height:28px}'+
'#lpan .if .d{margin-top:24px;font-size:28px;line-height:42px;color:rgba(255,255,255,.85);max-height:336px;overflow:hidden}#lpan .if .c{margin-top:22px;font-size:23px;line-height:34px;color:rgba(255,255,255,.55)}'+
'#lpan .hi{position:absolute;left:96px;top:1010px;font-size:22px;color:rgba(255,255,255,.45)}'+
'#lnx{right:96px;top:816px;width:720px;height:226px;border-radius:14px;background:rgba(24,24,28,.95);z-index:89;overflow:hidden;-webkit-transition:opacity .3s,-webkit-transform .3s;transition:opacity .3s,transform .3s}#lnx.up{-webkit-transform:translate3d(0,-190px,0);transform:translate3d(0,-190px,0)}'+
'#lnx .im{position:absolute;left:20px;top:30px;width:256px;height:144px;border-radius:8px;background:#2a2a30;overflow:hidden}#lnx .im img{display:block;width:256px;height:144px}'+
'#lnx .k{position:absolute;left:300px;top:20px;font-size:20px;font-weight:700;letter-spacing:1px;text-transform:uppercase;color:rgba(255,255,255,.6)}'+
'#lnx .n{position:absolute;left:300px;top:52px;width:400px;font-size:27px;line-height:34px;font-weight:800;max-height:68px;overflow:hidden}'+
'#lnx .bt{position:absolute;left:300px;top:126px;height:46px;line-height:46px;padding:0 22px;border-radius:8px;background:#fff;color:#111;font-size:22px;font-weight:800}#lnx .bt svg{vertical-align:-4px;margin-right:8px}'+
'#lnx .ig{position:absolute;left:300px;top:180px;line-height:30px;white-space:nowrap;font-size:20px;color:rgba(255,255,255,.5)}'+
'#lnx .cb{position:absolute;left:0;bottom:0;width:720px;height:6px;background:#e50914;-webkit-transform-origin:0 0;transform-origin:0 0;-webkit-transition:-webkit-transform .25s linear;transition:transform .25s linear}'+
'body #jsub{bottom:84px;-webkit-transition:-webkit-transform .3s;transition:transform .3s}body #jsub.lhid{opacity:0}body #jsub.lup2{-webkit-transform:translate3d(0,-420px,0);transform:translate3d(0,-420px,0)}body #jsub.lpv{z-index:91;-webkit-transform:translate3d(0,-190px,0);transform:translate3d(0,-190px,0)}body #jsub.lup{-webkit-transform:translate3d(0,-250px,0);transform:translate3d(0,-250px,0)}';
document.head.appendChild(s)}
function mk(id,cls){var e=document.createElement('div');e.id=id;if(cls)e.className=cls;document.body.appendChild(e);return e}
function build(){css();R.root=mk('lect');R.root.innerHTML='<div class="gt"></div><div class="gb"></div><div class="tt"></div><div class="pz">'+svg(P_.pause,56)+'</div>'+
 '<div class="pg"><div class="tr"><div class="fl"></div></div><div class="kn"><i></i><div class="pv"></div></div><div class="c1"></div><div class="c2"></div></div><div class="rw"></div><div class="lb"></div>';
 R.tt=R.root.querySelector('.tt');R.fl=R.root.querySelector('.fl');R.kn=R.root.querySelector('.kn');R.pv=R.root.querySelector('.pv');R.c1=R.root.querySelector('.c1');R.c2=R.root.querySelector('.c2');R.rw=R.root.querySelector('.rw');R.lb=R.root.querySelector('.lb');
 R.dim=document.createElement('div');R.dim.id='ldim';var v=V();if(v&&v.parentNode)v.parentNode.insertBefore(R.dim,v.nextSibling);else document.body.appendChild(R.dim);
 R.sk=mk('lsk');R.pan=mk('lpan');R.nx=mk('lnx');
 var v2=V();if(v2&&!v2._lect){v2._lect=1;v2.addEventListener('pause',function(){if(L.act){drawPP();show(true)}});v2.addEventListener('play',function(){if(L.act){drawPP();arm()}});
  v2.addEventListener('playing',function(){if(L.act&&L.rate!=1&&v2.playbackRate!=L.rate)try{v2.playbackRate=L.rate}catch(e){}})}}
function on(e,b){if(b){e.style.display='block';e.offsetWidth;e.className=(e.className.replace(/\bon\b/g,'')+' on').replace(/^\s+/,'')}else{e.className=e.className.replace(/\s*\bon\b/g,'');clearTimeout(e._h);e._h=setTimeout(function(){if(e.className.indexOf('on')<0)e.style.display='none'},320)}}
/* ---------- titre, boutons ---------- */
function epLab(x){return x.sn!=null&&x.en!=null?'S'+x.sn+':E'+x.en:(x.se||'')}
function drawTitle(){var x=L.x;if(!x)return;var ep=x.ty=='Episode';
 R.tt.innerHTML=ep?'<div class="k">Série</div><div class="n">'+esc(x.ser||'')+'</div><div class="e">'+esc([epLab(x),x.t].filter(function(a){return a}).join(' · '))+'</div>':'<div class="k">Film</div><div class="n">'+esc(x.t||'')+'</div>'+(x.y?'<div class="e">'+esc(x.y)+'</div>':'')}
function btns(){var x=L.x,B=[{id:'pp'},{id:'rw',l:'Reculer de 10 s'},{id:'ff',l:'Avancer de 10 s'}],G=[{id:'as',l:'Audio et sous-titres'},{id:'lum',l:'Luminosité'}];if(!TZ)G.push({id:'spd',l:'Vitesse ('+String(L.rate).replace('.',',')+'x)'});
 if(L.nx)G.push({id:'nx',l:'Épisode suivant'});if(x&&x.ty=='Episode'&&L.eps)G.push({id:'eps',l:'Épisodes'});G.push({id:'inf',l:'Infos'});
 for(var i=0;i<B.length;i++)B[i].x=i*108;for(var j=0;j<G.length;j++)G[j].x=1728-76-(G.length-1-j)*108;return B.concat(G)}
function drawBtns(keep){var cur=L.B[L.bi]&&L.B[L.bi].id;L.B=btns();if(keep&&cur)for(var i=0;i<L.B.length;i++)if(L.B[i].id==cur)L.bi=i;if(L.bi>=L.B.length)L.bi=L.B.length-1;
 R.rw.innerHTML=L.B.map(function(b,i){return '<div class="b" style="left:'+b.x+'px">'+svg(b.id=='pp'?P_.pause:P_[b.id],38)+'</div>'}).join('');drawPP();focusDraw()}
function drawPP(){var b=R.rw&&R.rw.firstChild,v=V();if(!b)return;var p=v.paused&&!!(S().P&&S().P.started);b.innerHTML=svg(p?P_.play:P_.pause,38);L.B[0].l=p?'Lecture':'Pause';
 R.root.className=R.root.className.replace(/\s*\bp\b/g,'')+(p?' p':'');if(L.bi==0)focusDraw()}
function focusDraw(){var E=R.rw.childNodes;for(var i=0;i<E.length;i++)E[i].className='b'+(L.zone==1&&i==L.bi?' f':'');
 R.root.className=R.root.className.replace(/\s*\bz0\b/g,'')+(L.zone==0?' z0':'');var b=L.B[L.bi];
 if(L.zone==1&&b){R.lb.textContent=b.l||'';tf(R.lb,'translate3d('+(96+b.x+38)+'px,0,0)');R.lb.className='lb on'}else R.lb.className='lb'}
/* ---------- barre ---------- */
function drawBar(){var a=A(),s=S();if(!a||!s.P)return;var d=a.dur(),c=L.seek!=null?L.seek:a.pos(),p=d?Math.max(0,Math.min(1,c/d)):0;
 tf(R.fl,'scaleX('+p.toFixed(4)+')');tf(R.kn,'translate3d('+Math.round(p*TW)+'px,0,0)');
 var sec=Math.floor(c);if(sec!=L.lastS||d!=L.lastD){L.lastS=sec;L.lastD=d;R.c2.textContent=d?'−'+clock(d-c):'';R.c1.textContent=clock(c)+(d?' / '+clock(d):'')}
 if(L.seek!=null){R.pv.textContent=clock(L.seek);if(R.pv.className!='pv on')R.pv.className='pv on'}else if(R.pv.className!='pv')R.pv.className='pv'}
function subCls(){var sb=document.getElementById('jsub');if(sb)sb.className=L.act?((L.vis&&!L.panel?(L.card?'lup2':'lup'):'')+(L.panel=='as'&&L.pc==2?' lpv':(L.panel?' lhid':''))).replace(/^\s+/,''):''}
function setVis(b){L.vis=b;if(b){L.lastS=-1;drawBar();drawPP();focusDraw()}on(R.root,b);if(L.card)R.nx.className='on'+(b?' up':'');subCls()}
function arm(){clearTimeout(L.hT);L.hT=setTimeout(function(){var v=V();if(L.act&&!L.panel&&L.seek==null&&!v.paused&&L.vis)setVis(false)},4000)}
function show(stay){if(!L.act||L.panel)return;if(!L.vis){L.zone=1;L.bi=0;setVis(true)}if(stay)clearTimeout(L.hT);else arm()}
/* ---------- avance / recul ---------- */
function seekKey(dir,ind){var a=A(),s=S(),v=V(),now=Date.now();if(!s.P||!s.P.started)return;L.hold=now-L.lastK<320?L.hold+1:0;L.lastK=now;
 var step=L.hold<5?10:L.hold<12?30:L.hold<25?60:180,d=a.dur(),base=L.seek!=null?L.seek:(v.currentTime||0);
 if(L.seek==null)L.sk0=base;L.seek=Math.max(0,Math.min(base+dir*step,d?d-3:base+dir*step));
 if(ind)skDraw(dir);else drawBar();clearTimeout(L.seekT);L.seekT=setTimeout(commit,L.hold?650:450)}
function commit(){var a=A(),s=S(),v=V(),p=L.seek;L.seek=null;L.hold=0;if(p==null||!s.P)return;s.P.seekTo=0;try{v.currentTime=p}catch(e){}s.ci=-1;a.cue();a.prog('progress',p);
 setTimeout(function(){on(R.sk,false)},500);if(L.vis){drawBar();arm()}}
function skDraw(dir){var a=A(),d=a.dur(),df=Math.round(L.seek-L.sk0),p=d?L.seek/d:0;
 R.sk.innerHTML=svg(df<0?P_.rw.replace(/>10</,'><'):P_.ff.replace(/>10</,'><'),64)+'<div class="v">'+(df<0?'−':'+')+Math.abs(df)+' s</div><div class="t">'+clock(L.seek)+(d?' / '+clock(d):'')+'</div>'+
  '<div class="mb" style="width:'+Math.round(1920*Math.max(0,Math.min(1,p)))+'px;background:#e50914"></div>';
 R.sk.style.left=(df<0?560:1360)+'px';on(R.sk,true)}
/* ---------- luminosité ---------- */
function applyLum(){var v=V(),f=[];if(!v)return;if(TZ){if(PR.lum>100)PR.lum=100;PR.con=100}if(!TZ&&L.act&&PR.lum>100)f.push('brightness('+(PR.lum/100)+')');if(!TZ&&L.act&&PR.con!=100)f.push('contrast('+(PR.con/100)+')');var fs=f.join(' ');
 if(v.style.webkitFilter!==fs)v.style.webkitFilter=fs;if(v.style.filter!==fs)v.style.filter=fs;
 if(R.dim){var o=L.act&&PR.lum<100?(1-PR.lum/100):0;R.dim.style.display=o?'block':'none';R.dim.style.opacity=o.toFixed(2)}}
/* ---------- carte épisode suivant ---------- */
function cardShow(){var n=L.nx,a=A();if(!n)return;L.card=true;L.cd=10;L.cdS=-1;
 R.nx.innerHTML='<div class="im">'+(n.still||n.th?'<img src="'+esc(a.img(n.still||n.th,256,144))+'">':'')+'</div><div class="k">Épisode suivant</div><div class="n">'+esc([epLab(n),n.t].filter(function(z){return z}).join(' · '))+'</div>'+
  '<div class="bt">'+svg(P_.play,22)+'<span>Lecture dans 10 s</span></div><div class="ig">OK : lancer · RETOUR : ignorer</div><div class="cb"></div>';
 R.nx.style.display='block';R.nx.offsetWidth;R.nx.className='on'+(L.vis?' up':'');subCls();R.cb=R.nx.querySelector('.cb');R.cdt=R.nx.querySelector('.bt span');tf(R.cb,'scaleX(1)')}
function cardHide(){if(!L.card)return;L.card=false;on(R.nx,false);subCls()}
function cardTick(v){if(!L.card||v.paused)return;L.cd-=0.25;tf(R.cb,'scaleX('+Math.max(0,L.cd/10).toFixed(3)+')');var s=Math.ceil(L.cd);if(s!=L.cdS){L.cdS=s;R.cdt.textContent=s>0?'Lecture dans '+s+' s':'Lecture…'}if(L.cd<=0)playNext()}
function playNext(){var n=L.nx,a=A();if(!n||!a)return;cardHide();closePanel(true);a.start(n,n.pos>60&&!n.pl&&(n.pct||0)<95?n.pos:0,false)}
/* ---------- boucle 4 fois/s ---------- */
function tick(){if(!L.act)return;var a=A(),s=S(),v=V();if(!a||!s.P||!s.P.started)return;if(L.vis&&!L.panel)drawBar();
 var d=a.dur(),c=a.pos(),near=!!L.nx&&!L.cardOff&&d>120&&d-c<=40&&d-c>0.3;
 if(near&&!L.card)cardShow();else if(!near&&L.card)cardHide();cardTick(v)}
/* ---------- panneaux ---------- */
function curSub(){var q=L.info;if(!q||A().subPref()=='none')return -1;return q.sub!=null?q.sub:-1}
function auds(){var q=L.info||{};if(q.auds&&q.auds.length)return q.auds;var lg=q.alang||(L.item&&L.item.alang)||'';return [{i:-1,l:(LG[lg]||lg||'Piste d\'origine'),fixed:1}]}
var LG={fre:'Français',fra:'Français',fr:'Français',eng:'Anglais',en:'Anglais',spa:'Espagnol',ger:'Allemand',deu:'Allemand',ita:'Italien',jpn:'Japonais',por:'Portugais'};
function curAud(){var q=L.info||{},A_=auds();if(q.aud!=null)return q.aud;for(var i=0;i<A_.length;i++)if(A_[i].def)return A_[i].i;return A_[0].i}
function subsL(){return [{i:-1,l:'Désactivés'}].concat((L.info&&L.info.subs)||[])}
function STY(){var P=window.SUBST?SUBST.presets:[],o=[];for(var i=0;i<P.length;i++)o.push({c:P[i][0],l:P[i][1]});if(P.length)o.push({l:'Personnaliser…'});return o}   /* style commun : subst.js */
function openPanel(k){var a=A();clearTimeout(L.hT);L.panel=k;if(L.vis){L.vis=false;on(R.root,false)}subCls();
 if(k=='as'){var Au=auds(),Su=subsL(),ca=curAud(),cs=curSub();L.pc=1;L.pi=[0,0,0];for(var i=0;i<Au.length;i++)if(Au[i].i==ca)L.pi[0]=i;for(var j=0;j<Su.length;j++)if(Su[j].i==cs)L.pi[1]=j}
 if(k=='lum')L.pr=0;if(k=='spd'){L.pr=1;for(var r=0;r<RATES.length;r++)if(RATES[r]==L.rate)L.pr=r}
 if(k=='eps'){var x=L.x;L.esn=x.sn;L.ez=1;L.ei=0;var E=epsOf(L.esn);for(var e=0;e<E.length;e++)if(E[e].id==x.id)L.ei=e}
 R.pan.className=(k=='lum'||k=='spd')?'lo':'';drawPanel();R.pan.style.display='block';R.pan.offsetWidth;R.pan.className+=' on'}
function closePanel(quiet){if(!L.panel)return;L.panel='';on(R.pan,false);if(!quiet&&L.act){L.zone=1;setVis(true);arm()}else subCls()}
function item(cls,txt,f,s){return '<div class="it'+(s?' s':'')+(f?' f':'')+'">'+svg(P_.chk,26)+esc(txt)+'</div>'}
function win(n,i,max){var a=Math.max(0,Math.min(i-Math.floor(max/2),n-max));return [a,Math.min(n,a+max)]}
function drawPanel(){var k=L.panel,h='';if(!k)return;
 if(k=='as'){var Au=auds(),Su=subsL(),ca=curAud(),cs=curSub(),w0=win(Au.length,L.pi[0],9),w1=win(Su.length,L.pi[1],9);
  h='<div class="h1" style="left:300px;top:150px">Audio</div><div class="ls" style="left:280px;top:230px">';
  for(var i=w0[0];i<w0[1];i++){var a=Au[i];h+=item('',a.l+(a.ch?' · '+a.ch:'')+(a.t?' · '+a.t:''),L.pc==0&&L.pi[0]==i,a.i==ca)}
  h+='</div><div class="h1" style="left:1060px;top:150px">Sous-titres</div><div class="ls" style="left:1040px;top:230px;width:620px">';
  for(var j=w1[0];j<w1[1];j++){var s=Su[j];h+=item('',s.l,L.pc==1&&L.pi[1]==j,s.i==cs)}
  var cs_=window.SUBST?SUBST.get():'',St=STY(),pr_=St.filter(function(o){return o.c==cs_}).length;
  h+='</div><div class="st">Style'+St.map(function(o,n){return '<span class="ch'+((o.c?o.c==cs_:!pr_)?' s':'')+(L.pc==2&&L.pi[2]==n?' f':'')+'">'+esc(o.l)+'</span>'}).join('')+'</div>'+
   '<div class="hi" style="left:300px">◀ ▶ ▲ ▼ : choisir  ·  OK : valider  ·  RETOUR : fermer</div>'}
 else if(k=='lum'){var rg=function(n,lab,v,lo,hi){return '<div class="rg'+(L.pr==n?' f':'')+'"><div class="lt">'+lab+'</div><div class="sl"><i style="-webkit-transform:scaleX('+((v-lo)/(hi-lo))+');transform:scaleX('+((v-lo)/(hi-lo))+')"></i></div><div class="vl">'+v+' %</div></div>'};
  h='<div class="bx">'+rg(0,'Luminosité',PR.lum,LMIN,LMAX)+(TZ?'<div class="rg'+(L.pr==1?' f':'')+'" style="height:72px"><div class="lt" style="top:16px;font-size:24px;opacity:.75">Plus lumineux ou plus contrasté : Mode image de la télé (bouton bleu, hors lecture)</div></div>':rg(1,'Contraste',PR.con,50,150))+'<div class="rg'+(L.pr==2?' f':'')+'" style="height:72px"><div class="lt" style="top:16px">Réinitialiser (100 %)</div></div>'+
   '<div style="font-size:21px;color:rgba(255,255,255,.5);margin-top:10px">◀ ▶ : régler  ·  ▲ ▼ : changer de ligne  ·  RETOUR : fermer  ·  réglage gardé pour tous les films</div></div>'}
 else if(k=='spd'){h='<div class="bx" style="top:760px"><div style="font-size:32px;font-weight:800;margin-bottom:24px">Vitesse de lecture</div>'+RATES.map(function(r,n){return '<div class="sp'+(r==L.rate?' s':'')+(L.pr==n?' f':'')+'"><i></i>'+String(r).replace('.',',')+'x'+(r==1?' (normale)':'')+'</div>'}).join('')+'</div>'}
 else if(k=='eps'){var E=epsOf(L.esn),SN=seasons(),a2=A();h='<div class="h1" style="left:96px;top:420px">'+esc(L.x.ser||'Épisodes')+'</div><div class="sn">'+SN.map(function(n){return '<span class="'+(n==L.esn?(L.ez==0?'f':'s'):'')+'">Saison '+n+'</span>'}).join('')+'</div><div class="es">';
  var lo=Math.max(0,L.ei-2),hi=Math.min(E.length-1,L.ei+5);for(var e=lo;e<=hi;e++){var p=E[e];h+='<div class="ec'+(L.ez==1&&e==L.ei?' f':'')+'" style="left:'+(e*420)+'px"><div class="im">'+(p.still||p.th?'<img src="'+esc(a2.img(p.still||p.th,384,216))+'">':'')+
   (p.id==L.x.id?'<div class="cu">EN COURS</div>':'')+(p.pct&&!p.pl?'<div class="pr"><i style="width:'+p.pct+'%"></i></div>':'')+'</div><div class="n">'+esc((p.en!=null?p.en+'. ':'')+p.t)+'</div><div class="o">'+esc([p.min?p.min+' min':'',p.d||''].filter(function(z){return z}).join(' · '))+'</div></div>'}
  h+='</div><div class="hi">◀ ▶ : épisode  ·  ▲ : saisons  ·  OK : regarder  ·  RETOUR : fermer</div>'}
 else if(k=='inf'){var x=L.item||L.x,ep=x.ty=='Episode',m=[];if(ep&&epLab(x))m.push(epLab(x));if(x.y)m.push(x.y);if(x.g)m.push(x.g);if(x.min)m.push(x.min+' min');
  h='<div class="if"><div class="n">'+esc(ep?x.ser:x.t)+'</div>'+(ep?'<div class="e">'+esc(x.t)+'</div>':'')+'<div class="m">'+esc(m.join('  ·  '))+((x.tech||[]).concat(x.r?[String(x.r).replace(/^FR-/,'')]:[])).map(function(b){return '<b>'+esc(b)+'</b>'}).join('')+'</div>'+
   '<div class="d">'+esc(x.d||'Pas de résumé.')+'</div>'+(x.dir||x.cast?'<div class="c">'+esc([x.dir?'Réalisation : '+x.dir:'',x.cast?'Avec '+x.cast:''].filter(function(z){return z}).join('   ·   '))+'</div>':'')+'</div><div class="hi">RETOUR : fermer</div>'}
 R.pan.innerHTML=h;if(k=='eps'){var es=R.pan.querySelector('.es'),E2=epsOf(L.esn);tf(es,'translate3d('+(-Math.max(0,Math.min(L.ei-1,E2.length-4))*420)+'px,0,0)')}}
function seasons(){var E=L.eps||[],o=[],seen={};for(var i=0;i<E.length;i++){var n=E[i].sn;if(n!=null&&!seen[n]){seen[n]=1;o.push(n)}}return o}
function epsOf(sn){return (L.eps||[]).filter(function(e){return e.sn==sn})}
function restart(){var a=A(),s=S();if(!s.P)return;a.start(s.P.x,a.pos(),s.P.hls)}
function ov(){var id=L.x.id;return L.ov[id]||(L.ov[id]={})}
function pickAud(au){if(au.fixed||au.i==curAud()){closePanel();return}ov().aud=au.i;lss('lect_aud',au.lg||'');UI.toast('Audio : '+esc(au.l),1800);closePanel(true);restart()}
function pickSub(su){var a=A(),q=L.info,x=L.x;if(!q)return;if(su.i==curSub())return;
 if(su.i<0){a.setSubPref('none');ov().sub='none';if(q.burn){closePanel(true);restart();return}a.cue();drawPanel();UI.toast('Sous-titres désactivés',1400);return}
 a.setSubPref(/^fr/.test(su.lg||'')?'fr':(su.lg||'fr'));ov().sub=su.i;
 if(!su.txt||q.burn){UI.toast('Sous-titres : '+esc(su.l)+'…',1800);closePanel(true);restart();return}
 var tok=L.tok;q.sub=su.i;q.subu='jf/sub/'+x.id+'/'+q.ms+'/'+su.i+'.json';drawPanel();
 a.get(q.subu,function(c){if(tok!=L.tok||L.info!==q||!c)return;var s=S();s.cues=c;s.ci=-1;a.cue()},40000);UI.toast('Sous-titres : '+esc(su.l),1400)}
function pickSty(o){if(!o||!window.SUBST)return;if(o.c){SUBST.set(o.c,true);subCls();drawPanel();return}
 var v=V(),run=!v.paused,x=L.x||{},it=L.item||{},bd=x.bd||it.bd||x.th||'';if(run)v.pause();
 SUBST.open({bd:bd?A().img(bd,1920,1080):'',back:function(){if(L.act&&run&&v.paused)toggle();subCls();drawPanel()}})}
function keyPanel(k,BK){var p=L.panel;
 if(BK){closePanel();return}
 if(p=='as'){var n=[auds().length,subsL().length,STY().length];
  if(L.pc<2){if(k==38&&L.pi[L.pc]>0)L.pi[L.pc]--;else if(k==40){if(L.pi[L.pc]<n[L.pc]-1)L.pi[L.pc]++;else if(n[2]){L.pc=2;L.pi[2]=L.pc2||0}}else if(k==37&&L.pc==1){L.pc=0}else if(k==39&&L.pc==0){L.pc=1}
   else if(k==13){if(L.pc==0)return pickAud(auds()[L.pi[0]]);return pickSub(subsL()[L.pi[1]])}}
  else{if(k==37&&L.pi[2]>0)L.pi[2]--;else if(k==39&&L.pi[2]<n[2]-1)L.pi[2]++;else if(k==38){L.pc2=L.pi[2];L.pc=1}else if(k==13)return pickSty(STY()[L.pi[2]])}
  for(var c=0;c<2;c++)L.pi[c]=Math.max(0,Math.min(L.pi[c],n[c]-1));drawPanel();subCls();return}
 if(p=='lum'){if(k==38&&L.pr>0)L.pr--;else if(k==40&&L.pr<2)L.pr++;else if((k==37||k==39)&&L.pr<2){var key=L.pr?'con':'lum';if(TZ&&key=='con')return;PR[key]=Math.max(key=='lum'?LMIN:50,Math.min(key=='lum'?LMAX:150,PR[key]+(k==39?10:-10)));lss('lect_'+key,PR[key]);applyLum()}
  else if(k==13&&L.pr==2){PR.lum=100;PR.con=100;lss('lect_lum',100);lss('lect_con',100);applyLum()}else if(k==13)closePanel();drawPanel();return}
 if(p=='spd'){if(k==37&&L.pr>0)L.pr--;else if(k==39&&L.pr<RATES.length-1)L.pr++;else if(k==13){setRate(RATES[L.pr]);closePanel();return}drawPanel();return}
 if(p=='eps'){var E=epsOf(L.esn),SN=seasons(),si=SN.indexOf(L.esn);
  if(L.ez==0){if(k==37&&si>0){L.esn=SN[si-1];L.ei=0}else if(k==39&&si<SN.length-1){L.esn=SN[si+1];L.ei=0}else if(k==40||k==13)L.ez=1}
  else{if(k==37&&L.ei>0)L.ei--;else if(k==39&&L.ei<E.length-1)L.ei++;else if(k==38&&SN.length>1)L.ez=0;else if(k==13&&E[L.ei]){var e=E[L.ei];if(e.id==L.x.id){closePanel();return}closePanel(true);A().start(e,e.pos>60&&!e.pl?e.pos:0,false);return}}
  drawPanel();return}
 if(p=='inf'){if(k==13)closePanel();return}}
function setRate(r){var v=V();if(TZ)r=1;L.rate=r;try{v.defaultPlaybackRate=r;v.playbackRate=r}catch(e){}UI.toast('Vitesse : '+String(r).replace('.',',')+'x',1400);drawBtns(true)}
function toggle(){var v=V(),s=S();if(!s.P||!s.P.info)return;if(v.paused){try{var pr=v.play();if(pr&&pr.catch)pr.catch(function(){})}catch(e){}}else v.pause()}
function act(b){if(!b)return;var id=b.id;
 if(id=='pp')toggle();else if(id=='rw'||id=='ff'){seekKey(id=='rw'?-1:1,false)}else if(id=='nx')playNext();else openPanel(id)}
/* ---------- touches (rend true si traitée ; sinon jf.js garde la main) ---------- */
function key(e,k,BK){if(!L.act)return false;
 if(L.panel){keyPanel(k,BK);return true}
 if(BK){if(L.card){L.cardOff=true;cardHide();return true}return false}
 if(k==413)return false;
 if(k==415||k==19||k==10252){toggle();show(V().paused);return true}
 if(k==412||k==417){seekKey(k==412?-1:1,!L.vis);if(L.vis)arm();return true}
 if(!L.vis){if(k==37||k==39){seekKey(k==37?-1:1,true);return true}
  if(k==13&&L.card){playNext();return true}
  if(k==13){toggle();show(true);return true}
  show(false);return true}
 arm();
 if(L.zone==0){if(k==37||k==39)seekKey(k==37?-1:1,false);else if(k==40){if(L.seek!=null){clearTimeout(L.seekT);commit()}L.zone=1;focusDraw()}else if(k==13){if(L.seek!=null){clearTimeout(L.seekT);commit()}else toggle()}return true}
 if(k==37&&L.bi>0){L.bi--;focusDraw()}else if(k==39&&L.bi<L.B.length-1){L.bi++;focusDraw()}else if(k==38){L.zone=0;focusDraw()}else if(k==13)act(L.B[L.bi]);return true}
/* ---------- crochets jf.js ---------- */
function begin(x,t){if(!R.root)build();var same=L.x&&L.x.id==x.id;L.act=true;L.x=x;L.info=null;
 if(!same){L.item=null;L.nx=null;L.eps=null;L.cardOff=false;cardHide();L.tok++;meta(x)}
 closePanel(true);drawTitle();L.zone=1;L.bi=0;drawBtns();L.vis=false;setVis(true);arm();applyLum();
 var v=V();try{v.defaultPlaybackRate=L.rate;v.playbackRate=L.rate}catch(e){}clearInterval(L.tk);L.tk=setInterval(tick,250)}
function meta(x){var a=A(),tok=L.tok;a.get('jf/item/'+x.id+'.json',function(r){if(tok!=L.tok||!r)return;L.item=r;var sid=x.sid||r.sid;if(!x.sid&&sid&&x.ty=='Episode')eps(sid,tok)});if(x.ty=='Episode'&&x.sid)eps(x.sid,tok)}
function eps(sid,tok){if(L.epsReq==tok)return;L.epsReq=tok;A().get('jf/episodes/'+sid+'.json',function(E){if(tok!=L.tok||!E||!E.length)return;L.eps=E;L.nx=null;
 for(var i=0;i<E.length;i++)if(E[i].id==L.x.id){L.nx=E[i+1]||null;if(L.x.sn==null)L.x.sn=E[i].sn}drawBtns(true)})}
function info(r,x){L.info=r;if(L.panel)drawPanel();subCls()}
function end(){if(!L.act)return;L.act=false;clearInterval(L.tk);clearTimeout(L.hT);clearTimeout(L.seekT);L.seek=null;L.vis=false;L.panel='';L.card=false;
 var E=[R.root,R.pan,R.sk,R.nx];for(var i=0;i<E.length;i++){E[i].className='';E[i].style.display='none'}applyLum();subCls();
 var v=V();try{v.defaultPlaybackRate=1;v.playbackRate=1}catch(e){}}
function ended(P){if(L.act&&L.nx&&!L.cardOff&&P&&P.x&&L.x&&P.x.id==L.x.id){playNext();return true}return false}
function subArg(x){var o=L.ov[x.id];return o&&o.sub!=null?String(o.sub):A().subPref()}
function audArg(x){var o=L.ov[x.id];if(o&&o.aud!=null)return '&aud='+o.aud;var p=ls('lect_aud','');return /^[a-z]{2,3}$/.test(p)?'&aud='+p:''}
return {begin:begin,info:info,show:show,key:key,ended:ended,end:end,subArg:subArg,audArg:audArg,L:L,PR:PR}})();
