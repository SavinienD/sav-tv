/* Sav TV — Replay gratuit Arte et France Télévisions : rangées de l'accueil (via ATV : RPL.merge / RPL.load), fiche, épisodes, lecteur.
   ES5 strict (Tizen 3.0 = Chrome 47). Tout passe par le relais (/replay/...) : flux officiels remis en HLS TS H.264 par ffmpeg (copie, sans réencodage).
   Vidéo protégée (DRM) ou indisponible : ouverture de l'appli officielle (Arte, france.tv) si elle est installée. */
var RPL=(function(){
var RL=UI.RL,esc=UI.esc;
var S={on:false,mode:'',D:null,dt:0,ld:0,wait:[],x:null,it:null,zone:0,bi:0,ei:0,B:[],P:null,tok:0,seek:null,hold:0,lastK:0,oT:0,sT:0,seekT:0,svT:0};
var det,osd,spin,TOK='';try{TOK=localStorage.getItem('savtv_tok')||''}catch(e){}
var SRC={ftv:'France TV',arte:'Arte'},APPRE={arte:/arte/i,francetv:/france ?tv|francetv|france\.tv/i};
function V(){return document.getElementById('v')}
function get(p,cb,to){var x=new XMLHttpRequest();x.open('GET',RL+p);x.timeout=to||25000;x.onload=function(){var r=null;if(x.status==200)try{r=JSON.parse(x.responseText)}catch(e){}cb(r)};x.onerror=x.ontimeout=function(){cb(null)};x.send()}
function img(u,w,h){return u?RL+'img?m=cover&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function tlog(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent('replay '+t));x.send()}catch(e){}}
function nz(a){return a.filter(function(v){return v!==''&&v!=null&&v!==0})}
function dur(min){if(!min)return '';var h=Math.floor(min/60),m=min%60;return h?(h+' h'+(m?' '+(m<10?'0':'')+m:'')):m+' min'}
function clock(s){s=Math.max(0,Math.floor(s||0));var h=Math.floor(s/3600),m=Math.floor(s/60)%60,z=s%60;return (h?h+':'+(m<10?'0':''):'')+m+':'+(z<10?'0':'')+z}
function gpos(k){try{return +localStorage.getItem('rpl_pos_'+k)||0}catch(e){return 0}}
function spos(k,p){try{localStorage.setItem('rpl_pos_'+k,String(Math.floor(p)))}catch(e){}}
function until(e){if(!e)return '';var d=typeof e=='number'?new Date(e*1000):new Date(e);if(isNaN(d.getTime()))return '';var n=(d.getTime()-Date.now())/864e5;return n>0&&n<15?'Plus que '+Math.ceil(n)+' j':''}
function kicker(x){return SRC[x.src]+(x.ch&&x.ch!='Arte'?' · '+x.ch:'')+(x.g?' · '+x.g:'')}
function meta(x){return nz([x.st,x.kind=='serie'?'Série / émission':dur(x.min),x.date?'Diffusé le '+x.date:'',until(x.end)]).join('  ·  ')}
/* ---------- rangées pour l'accueil (ATV) ---------- */
function card(x,row){var p=gpos(x.k);return {kind:'film',kk:kicker(x),t:x.t,m:meta(x),img:x.img,bd:x.bd||x.img,lab:x.t+(x.st&&x.kind=='video'?' — '+x.st:''),
 pct:p>60&&x.min?Math.min(100,Math.round(p*100/(x.min*60))):0,go:function(){openFrom(x)}}}
function rows(where){var D=S.D,R=[];if(!D||!D[where])return R;D[where].forEach(function(r){if(r.items&&r.items.length)R.push({t:r.t,items:r.items.map(function(x){return card(x,r)})})});return R}
/* ATV.build -> RPL.merge(R,'flm') : onglet Films et séries (Replay France TV, Arte, puis rangées détaillées) après les 2 premières rangées */
function merge(R,where){var J=where=='flm'?rows('home').concat(rows('flm')):rows(where);if(!J.length)return R;var at=R.length,i;
 if(where=='home'){for(i=0;i<R.length;i++)if(R[i].t=='YouTube'||R[i].t=='Twitch'||R[i].t=='Applications'){at=i;break}}else at=Math.min(2,R.length);
 return R.slice(0,at).concat(J,R.slice(at))}
function sig(d){return d?String(d.t)+':'+(d.home||[]).length+':'+(d.flm||[]).length:''}
function load(cb){if(Date.now()-S.dt<60000){cb&&cb(false);return}S.wait.push(cb);if(S.ld)return;S.ld=1;var t0=Date.now();
 get('replay/home.json',function(r){S.ld=0;var ch=false;if(r&&r.home){ch=sig(r)!=sig(S.D);S.D=r;S.dt=Date.now();tlog('rangées '+(Date.now()-t0)+'ms home='+r.home.length+' flm='+(r.flm||[]).length)}
  var W=S.wait;S.wait=[];W.forEach(function(f){if(f)f(ch)})},20000)}
/* ---------- styles ---------- */
function css(){var s=document.createElement('style');s.textContent=
'#rdet,#rosd{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;font-family:Inter,Helvetica,Arial,sans-serif;color:#f2f2f5;overflow:hidden}'+
'#rdet{z-index:86;background:#0b0b10}#rdet .bdi{position:absolute;left:0;top:0;width:1920px;height:1080px}#rdet .g1{position:absolute;left:0;top:0;width:1920px;height:1080px}'+
'#rdet .g2{position:absolute;left:0;bottom:0;width:1920px;height:560px;background:-webkit-linear-gradient(top,rgba(11,11,16,0),rgba(11,11,16,.92) 55%,#0b0b10);background:linear-gradient(to bottom,rgba(11,11,16,0),rgba(11,11,16,.92) 55%,#0b0b10);display:none}#rdet.ser .g2{display:block}'+
'#rdet .tx{position:absolute;left:96px;top:250px;width:1240px}#rdet.ser .tx{top:110px}#rdet .k{font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.8);margin-bottom:14px}'+
'#rdet .k i{display:inline-block;font-style:normal;padding:0 12px;margin-right:14px;border-radius:6px;line-height:34px;letter-spacing:1px;color:#fff}#rdet .k i.arte{background:#FA481C}#rdet .k i.ftv{background:#1f3cfa}'+
'#rdet .t{font-size:72px;font-weight:800;letter-spacing:-2px;line-height:80px;max-height:160px;overflow:hidden}'+
'#rdet .m{margin-top:16px;font-size:25px;font-weight:600;color:#c9c9d3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#rdet .d{margin-top:18px;width:1080px;font-size:25px;line-height:37px;color:rgba(255,255,255,.78);max-height:148px;overflow:hidden}#rdet.ser .d{max-height:111px}#rdet .bt{margin-top:28px;white-space:nowrap}'+
'#rdet .fb{display:inline-block;height:68px;line-height:68px;padding:0 34px;margin:0 16px 16px 0;border-radius:34px;background:rgba(255,255,255,.16);font-size:26px;font-weight:800;color:#fff;-webkit-transition:-webkit-transform .15s;transition:transform .15s}'+
'#rdet .fb svg{vertical-align:-6px;margin-right:12px}#rdet .fb.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.06);transform:scale(1.06)}'+
'#rdet .ep{position:absolute;left:0;top:640px;width:1920px;height:440px;display:none}#rdet.ser .ep{display:block}#rdet .eh{position:absolute;left:96px;top:0;font-size:28px;font-weight:800;color:rgba(255,255,255,.85)}'+
'#rdet .es{position:absolute;left:96px;top:70px;-webkit-transition:-webkit-transform .3s cubic-bezier(.2,.85,.25,1);transition:transform .3s cubic-bezier(.2,.85,.25,1)}'+
'#rdet .ec{position:absolute;top:0;width:384px}#rdet .ec .im{position:relative;width:384px;height:216px;border-radius:12px;overflow:hidden;background:#24242b;-webkit-transition:-webkit-transform .22s;transition:transform .22s}'+
'#rdet .ec .im img{display:block;width:384px;height:216px}#rdet .ec.f .im{-webkit-transform:scale(1.08);transform:scale(1.08);box-shadow:0 18px 40px rgba(0,0,0,.6)}'+
'#rdet .ec .pr{position:absolute;left:14px;right:14px;bottom:12px;height:5px;border-radius:3px;background:rgba(255,255,255,.3);overflow:hidden}#rdet .ec .pr i{display:block;height:5px;background:#fff}'+
'#rdet .ec .n{margin-top:18px;font-size:22px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.65)}#rdet .ec.f .n{color:#fff}'+
'#rdet .ec .o{margin-top:4px;font-size:18px;line-height:26px;max-height:52px;overflow:hidden;color:rgba(255,255,255,.45);display:none}#rdet .ec.f .o{display:block}#rdet .emp{position:absolute;left:96px;top:80px;font-size:24px;color:rgba(255,255,255,.5)}'+
'#rosd{z-index:88;background:transparent}#rosd .tp{position:absolute;left:0;top:0;width:1920px;height:300px;background:-webkit-linear-gradient(top,rgba(0,0,0,.75),rgba(0,0,0,0));background:linear-gradient(to bottom,rgba(0,0,0,.75),rgba(0,0,0,0))}'+
'#rosd .bo{position:absolute;left:0;bottom:0;width:1920px;height:380px;background:-webkit-linear-gradient(bottom,rgba(0,0,0,.8),rgba(0,0,0,0));background:linear-gradient(to top,rgba(0,0,0,.8),rgba(0,0,0,0))}'+
'#rosd .tp,#rosd .bo,#rosd .bar,#rosd .c1,#rosd .c2,#rosd .hi{-webkit-transition:opacity .35s;transition:opacity .35s}#rosd.h .tp,#rosd.h .bo,#rosd.h .bar,#rosd.h .c1,#rosd.h .c2,#rosd.h .hi{opacity:0}'+
'#rosd .a{position:absolute;left:96px;top:64px;width:1500px;font-size:48px;font-weight:800;letter-spacing:-1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#rosd .a small{display:block;margin-top:6px;font-size:25px;font-weight:600;letter-spacing:0;color:rgba(255,255,255,.75)}'+
'#rosd .bar{position:absolute;left:96px;right:96px;bottom:150px;height:8px;border-radius:4px;background:rgba(255,255,255,.28)}#rosd .bar i{position:absolute;left:0;top:0;height:8px;border-radius:4px;background:#fff}'+
'#rosd .bar u{position:absolute;top:-38px;width:4px;height:46px;margin-left:-2px;background:#fff;display:none;border-radius:2px}#rosd .bar u span{position:absolute;left:-60px;top:-44px;width:124px;text-align:center;font-size:26px;font-weight:800;text-decoration:none}'+
'#rosd .c1,#rosd .c2{position:absolute;bottom:100px;font-size:24px;font-weight:700;color:rgba(255,255,255,.85)}#rosd .c1{left:96px}#rosd .c2{right:96px}'+
'#rosd .hi{position:absolute;left:96px;right:96px;bottom:52px;text-align:center;font-size:21px;font-weight:600;color:rgba(255,255,255,.55)}#rosd .pz{position:absolute;left:910px;top:490px;width:100px;height:100px;border-radius:50px;background:rgba(0,0,0,.45);display:none}#rosd .pz svg{position:absolute;left:26px;top:26px}#rosd.p .pz{display:block}'+
'#rspin{position:absolute;left:920px;top:500px;width:80px;height:80px;border-radius:40px;border:6px solid rgba(255,255,255,.18);border-top-color:#fff;z-index:89;display:none;-webkit-animation:r .9s linear infinite;animation:r .9s linear infinite}';
document.head.appendChild(s)}
function mk(){css();det=UI.el('div','');det.id='rdet';document.body.appendChild(det);osd=UI.el('div','h');osd.id='rosd';document.body.appendChild(osd);spin=UI.el('div','');spin.id='rspin';document.body.appendChild(spin);vev()}
/* ---------- fiche ---------- */
function openFrom(x){try{ATV.close()}catch(e){}openDet(x)}
function openDet(x){if(!det)mk();S.on=true;S.mode='det';S.x=x;S.it=x;S.zone=0;S.bi=0;S.ei=0;UI.showTop(false);det.style.display='block';drawDet(true);
 get('replay/item.json?k='+encodeURIComponent(x.k),function(r){if(!r||S.x!==x||r.err)return;for(var q in x)if(r[q]==null||r[q]==='')r[q]=x[q];S.it=r;if(S.mode=='det')drawDet(true)},20000)}
function eps(){return (S.it&&S.it.eps)||[]}
function btns(){var r=S.it,B=[];
 if(r.kind=='serie'){var E=eps();if(E.length)B.push({h:ic('play',28)+'Lecture : '+esc(E[0].st||E[0].t),fn:function(){play(E[0],gpos(E[0].k))}})}
 else{var p=gpos(r.k);if(p>60)B.push({h:ic('play',28)+'Reprendre à '+clock(p),fn:function(){play(r,p)}});B.push({h:ic(p>60?'rotate-ccw':'play',28)+(p>60?'Depuis le début':'Lecture'),fn:function(){play(r,0)}})}
 B.push({h:ic('tv',28)+'Appli '+(r.src=='arte'?'Arte':'france.tv'),fn:function(){openApp(r.src=='arte'?'arte':'francetv','')}});return B}
function drawDet(full){if(S.mode!='det'||!det)return;var r=S.it,ser=r.kind=='serie',B=btns();S.B=B;if(S.bi>=B.length)S.bi=B.length-1;if(S.bi<0)S.bi=0;
 if(full||!det.firstChild){var bd=r.bd||r.img;det.className=ser?'ser':'';
  det.innerHTML=(bd?'<img class="bdi" src="'+esc(img(bd,1280,720))+'">':'')+'<img class="g1" src="assets/atv_grad.png"><div class="g2"></div><div class="tx"><div class="k"><i class="'+r.src+'">'+(r.src=='arte'?'ARTE':'france•tv')+'</i>'+esc(kicker(r).replace(/^[^·]*·? ?/,''))+'</div>'+
   '<div class="t">'+esc(r.t)+'</div><div class="m">'+esc(meta(r))+'</div><div class="d">'+esc(r.d||'')+'</div><div class="bt"></div></div><div class="ep"><div class="eh">Épisodes et vidéos</div><div class="es"></div></div>'}
 det.querySelector('.bt').innerHTML=B.map(function(b,i){return '<div class="fb'+(S.zone==0&&i==S.bi?' f':'')+'">'+b.h+'</div>'}).join('');if(ser)drawEps()}
function drawEps(){if(!det||S.mode!='det')return;var es=det.querySelector('.es');if(!es)return;var E=eps();
 if(!E.length){es.innerHTML='<div class="emp">'+(S.it.eps?'Aucune vidéo disponible':'Chargement…')+'</div>';return}
 var a=Math.max(0,S.ei-2),b=Math.min(E.length-1,S.ei+5),h='';
 for(var i=a;i<=b;i++){var e=E[i],p=gpos(e.k),pc=p>60&&e.min?Math.min(100,Math.round(p*100/(e.min*60))):0;
  h+='<div class="ec'+(S.zone==1&&i==S.ei?' f':'')+'" style="left:'+(i*420)+'px"><div class="im">'+(e.img?'<img src="'+esc(img(e.img,384,216))+'">':'')+(pc?'<div class="pr"><i style="width:'+pc+'%"></i></div>':'')+'</div><div class="n">'+esc(e.st||e.t)+'</div><div class="o">'+esc(nz([dur(e.min),e.date,e.d]).join(' · '))+'</div></div>'}
 es.innerHTML=h;var sx=-Math.max(0,Math.min(S.ei-1,E.length-4))*420;es.style.webkitTransform='translate3d('+sx+'px,0,0)';es.style.transform='translate3d('+sx+'px,0,0)'}
function closeDet(){det.style.display='none';S.on=false;S.mode='';try{ATV.open()}catch(e){}}
function keyDet(k,BK){var ser=S.it.kind=='serie',E=eps();
 if(BK){closeDet();return}
 if(S.zone==0){if(k==37&&S.bi>0){S.bi--;drawDet()}else if(k==39&&S.bi<S.B.length-1){S.bi++;drawDet()}else if(k==40&&ser&&E.length){S.zone=1;drawDet()}else if(k==13&&S.B[S.bi])S.B[S.bi].fn();return}
 if(k==37&&S.ei>0){S.ei--;drawEps()}else if(k==39&&S.ei<E.length-1){S.ei++;drawEps()}else if(k==38){S.zone=0;drawDet()}else if(k==13&&E[S.ei]){var e=E[S.ei];play(e,gpos(e.k)>60?gpos(e.k):0)}}
function openApp(app,why){var A=((window.SYS&&SYS.S&&SYS.S.apps)||[]).filter(function(a){return APPRE[app].test(a.id+' '+a.name)})[0],n=app=='arte'?'Arte':'france.tv';
 if(!A){UI.toast((why?esc(why)+' : ':'')+'installe l\'appli '+n+' depuis Samsung Apps',4500);return}
 if(why)UI.toast(esc(why)+' : ouverture de l\'appli '+n,3000);try{tizen.application.launch(A.id,function(){},function(){UI.toast('Appli '+n+' indisponible',3000)})}catch(e){UI.toast('Appli '+n+' indisponible ici',3000)}}
/* ---------- lecteur ---------- */
function vev(){var v=V();if(!v||v._rpl)return;v._rpl=1;
 v.addEventListener('playing',function(){var P=S.P;if(S.mode!='play'||!P)return;spin.style.display='none';osd.className=osd.className.replace(/ ?p\b/,'');
  if(!P.started){P.started=1;tlog('lecture '+(Date.now()-P.st0)+'ms '+P.x.k+(P.t0?' t='+P.t0:'')+' '+P.h+'p');osdShow()}});
 v.addEventListener('waiting',function(){if(S.mode=='play')spin.style.display='block'});
 v.addEventListener('pause',function(){if(S.mode=='play'&&S.P&&S.P.started){osd.className+=' p';save();osdShow(true)}});
 v.addEventListener('timeupdate',function(){if(S.mode=='play'&&osd.className.indexOf('h')<0)bar()});
 v.addEventListener('ended',function(){if(S.mode!='play'||!S.P)return;var P=S.P;spos(P.x.k,0);next(P)});
 v.addEventListener('error',function(){var P=S.P;if(S.mode!='play'||!P||!P.url)return;tlog('erreur lecteur '+P.x.k+' code='+(v.error&&v.error.code));UI.toast('Lecture interrompue',3500);stopP(true)})}
function play(x,t){if(!det)mk();S.on=true;start(x,t||0)}
function start(x,t){var v=V(),tok=++S.tok;try{if(window.CHN&&CHN.on)CHN.close()}catch(e){}
 S.mode='play';det.style.display='none';UI.showTop(false);S.P={x:x,t0:t,st0:Date.now(),started:0,url:'',dur:(x.min||0)*60,h:0};
 osd.innerHTML='<div class="tp"><div class="a">'+esc(x.t)+(x.st?'<small>'+esc(x.st)+'</small>':'')+'</div></div><div class="bo"></div><div class="pz">'+ic('pause',48)+'</div>'+
  '<div class="bar"><i></i><u><span></span></u></div><div class="c1"></div><div class="c2"></div><div class="hi">OK : pause  ·  ◀ ▶ : 30 s (maintenir = plus vite)  ·  RETOUR : fiche  ·  '+esc(SRC[x.src])+'</div>';
 osd.style.display='block';osd.className='';spin.style.display='block';try{v.pause()}catch(e){}bar();
 get('replay/start?k='+encodeURIComponent(x.k)+'&t='+Math.floor(t),function(r){if(tok!=S.tok||S.mode!='play')return;
  if(!r||!r.ok){spin.style.display='none';stopP(true);if(r&&r.app)openApp(r.app,r.why);else UI.toast('Lecture impossible'+(r&&r.why?' ('+esc(r.why)+')':' (relais du PC ?)'),4000);return}
  var P=S.P;P.url=RL+r.url+(TOK?'?tok='+encodeURIComponent(TOK):'');P.t0=r.t||0;P.h=r.h||0;if(r.dur)P.dur=r.dur;
  v.src=P.url;try{v.load()}catch(e){}try{var pr=v.play();if(pr&&pr.catch)pr.catch(function(){})}catch(e){}
  clearInterval(S.svT);S.svT=setInterval(function(){if(S.mode=='play'&&S.P&&S.P.started&&!v.paused)save()},5000)},45000)}
function pos(){var v=V(),P=S.P;if(!P)return 0;return P.t0+(P.started?(v.currentTime||0):0)}
function save(){var P=S.P;if(!P||!P.started)return;var p=pos();if(P.dur&&p>P.dur-60)p=0;spos(P.x.k,p)}
function stopP(toDet){var v=V();clearInterval(S.svT);clearTimeout(S.seekT);S.seek=null;save();S.P=null;S.tok++;
 try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}osd.style.display='none';spin.style.display='none';get('replay/stop',function(){});
 if(toDet&&det&&S.x){S.mode='det';det.style.display='block';drawDet(true)}else{S.on=false;S.mode='';try{ATV.open()}catch(e){}}}
function next(P){var E=eps();for(var i=0;i<E.length-1;i++)if(E[i].k==P.x.k){S.ei=i+1;start(E[i+1],0);return}stopP(true)}
function bar(){var P=S.P,d=P?P.dur:0,c=pos(),q=osd.querySelector('.bar i'),u=osd.querySelector('.bar u');if(!q)return;q.style.width=(d?Math.min(100,c*100/d):0)+'%';
 osd.querySelector('.c1').textContent=clock(c);osd.querySelector('.c2').textContent=d?'−'+clock(Math.max(0,d-c)):'';
 if(S.seek!=null&&d){u.style.display='block';u.style.left=Math.min(100,S.seek*100/d)+'%';u.firstChild.textContent=clock(S.seek)}else u.style.display='none'}
function osdShow(stay){if(!osd)return;osd.className=osd.className.replace(/\bh\b/,'').replace(/^\s+/,'');bar();clearTimeout(S.oT);
 if(!stay)S.oT=setTimeout(function(){if(S.mode=='play'&&!V().paused&&S.seek==null)osd.className+=' h'},4000)}
function seekKey(dir){var now=Date.now(),P=S.P;if(!P||!P.started)return;S.hold=now-S.lastK<320?S.hold+1:0;S.lastK=now;
 var step=S.hold<5?30:S.hold<12?60:S.hold<25?120:300,d=P.dur,base=S.seek!=null?S.seek:pos();S.seek=Math.max(0,Math.min(base+dir*step,d?d-10:base+dir*step));
 osdShow(true);bar();clearTimeout(S.seekT);S.seekT=setTimeout(function(){var p=S.seek;S.seek=null;S.hold=0;if(S.P){spos(S.P.x.k,p);start(S.P.x,p)}},S.hold?700:500)}
function keyPlay(k,BK){var v=V();
 if(BK){stopP(true);return}
 if(k==13||k==415||k==19||k==10252){if(!S.P||!S.P.started)return;if(v.paused){try{var pr=v.play();if(pr&&pr.catch)pr.catch(function(){})}catch(x){}osdShow()}else v.pause();return}
 if(k==37||k==412){seekKey(-1);return}if(k==39||k==417){seekKey(1);return}
 if(k==413){stopP(true);return}osdShow()}
function close(){var v=V();if(S.mode=='play'){clearInterval(S.svT);clearTimeout(S.seekT);S.seek=null;save();S.P=null;S.tok++;try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}get('replay/stop',function(){})}
 if(osd)osd.style.display='none';if(spin)spin.style.display='none';if(det)det.style.display='none';S.on=false;S.mode=''}
document.addEventListener('visibilitychange',function(){if(document.hidden&&S.mode=='play')save()});
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);if((BK||k==13||(k>=37&&k<=40))&&e.preventDefault)e.preventDefault();
 if(S.mode=='play')return keyPlay(k,BK);if(S.mode=='det')return keyDet(k,BK)}
return {rows:rows,merge:merge,load:load,close:close,openDet:openFrom,play:play,key:key,get on(){return S.on},S:S}})();
