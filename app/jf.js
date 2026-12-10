/* Sav TV — Jellyfin (films et séries du PC) : rangées Apple TV, fiche, saisons/épisodes, lecteur avec reprise et sous-titres.
   ES5 strict (Tizen 3.0 = Chrome 47). Tout passe par le relais (/jf/...) : aucune clé Jellyfin dans l'appli. */
var JF=(function(){
var RL=UI.RL,esc=UI.esc;
var S={on:false,mode:'',D:null,dt:0,ld:0,wait:[],x:null,it:null,from:'',zone:0,bi:0,si:0,ei:0,eps:[],B:[],P:null,cues:null,ci:-1,seek:null,hold:0,lastK:0,tok:0,pT:0,oT:0,sT:0};
var det,osd,sb,spin,PF=/Tizen/.test(navigator.userAgent)?'tizen':/Android/.test(navigator.userAgent)?'android':'web';
if(window.ICON&&!ICON.captions)ICON.captions='<rect width="18" height="14" x="3" y="5" rx="2" ry="2"/><path d="M7 15h4M15 15h2M7 11h2M13 11h4"/>';
function V(){return document.getElementById('v')}
function tk(u){var T='';try{T=localStorage.getItem('savtv_tok')||''}catch(e){}return T?u+(u.indexOf('?')<0?'?':'&')+'tok='+encodeURIComponent(T):u}  /* serveur public : la balise vidéo n'envoie pas X-SavTV-Token */
function get(p,cb,to){var x=new XMLHttpRequest();x.open('GET',RL+p);x.timeout=to||25000;x.onload=function(){var r=null;if(x.status==200)try{r=JSON.parse(x.responseText)}catch(e){}cb(r)};x.onerror=x.ontimeout=function(){cb(null)};x.send()}
function img(u,w,h,m){return u?RL+'img?m='+(m||'cover')+'&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function tlog(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent('jf '+t));x.send()}catch(e){}}
function dur(min){if(!min)return '';var h=Math.floor(min/60),m=min%60;return h?(h+' h'+(m?' '+(m<10?'0':'')+m:'')):m+' min'}
function clock(s){s=Math.max(0,Math.floor(s||0));var h=Math.floor(s/3600),m=Math.floor(s/60)%60,z=s%60;return (h?h+':'+(m<10?'0':''):'')+m+':'+(z<10?'0':'')+z}
function rest(l){return (l>=60?dur(l):l+' min')+' restantes'}
function nz(a){return a.filter(function(v){return v!==''&&v!=null&&v!==0})}
function subPref(){try{return localStorage.getItem('jf_sub')||'fr'}catch(e){return 'fr'}}
function setSubPref(v){try{localStorage.setItem('jf_sub',v)}catch(e){}}
/* ---------- reprise Pluto (positions déjà notées par FLM dans localStorage pos_<id>) ---------- */
function plist(){try{return JSON.parse(localStorage.getItem('jf_pluto')||'[]')}catch(e){return []}}
function seen(x){if(!x||x.jf||x.live||x.yt||!x.id||x.offers||x.id=='arte')return;var L=plist().filter(function(y){return y.id!=x.id}),y={};
 for(var k in x)if(typeof x[k]=='string'||typeof x[k]=='number')y[k]=x[k];y.ts=Date.now();L.unshift(y);try{localStorage.setItem('jf_pluto',JSON.stringify(L.slice(0,30)))}catch(e){}}
function prep(){return plist().filter(function(x){var p=+localStorage.getItem('pos_'+x.id)||0;return p>60&&(!x.min||p<x.min*60-120)})}
function pcard(x){var p=+localStorage.getItem('pos_'+x.id)||0;return {kind:'film',kk:'Reprendre · Pluto TV',t:x.t,m:nz([x.y,x.g,x.min?rest(Math.max(1,x.min-Math.round(p/60))):'']).join('  ·  '),
 img:x.bg||x.img,bd:x.bg||x.img,pct:x.min?Math.min(100,Math.round(p*100/(x.min*60))):0,lab:x.t,go:function(){try{ATV.close()}catch(e){}FLM.open();FLM.fromAtv();FLM.openDet(x)}}}
/* ---------- rangées pour l'accueil Apple TV (ATV) ---------- */
function acard(x,ctx){var ep=x.ty=='Episode',ser=x.ty=='Series',left=x.min&&x.pos?Math.max(1,x.min-Math.round(x.pos/60)):0,kk;
 if(ctx=='rep')kk=(x.pos?'Reprendre':'À suivre')+(ep?' · '+x.ser:'');else if(ctx=='new')kk='Ajouté récemment'+(ep?' · '+x.ser:'');else kk=ser?'Ma série':'Mon film';
 var m=ep?nz([x.se,x.t,left?rest(left):dur(x.min)]):nz([x.y,x.g,ser?(x.nep?x.nep+' épisodes':''):(left?rest(left):dur(x.min))]);
 return {kind:'film',kk:kk,t:ep?x.ser:x.t,m:m.join('  ·  '),img:ep&&ctx=='rep'?(x.still||x.th||x.bd):(x.th||x.bd||x.img),bd:x.bd||x.th||x.still,pct:x.pct||0,lab:ep?x.ser+' — '+x.se+' '+x.t:x.t,go:function(){openFrom(x)}}}
function rows(where){var D=S.D,R=[];
 if(where=='home'){var rep=(D?D.resume:[]).map(function(x){return {k:(x.lp||0)*1000,c:acard(x,'rep')}}).concat(prep().map(function(x){return {k:x.ts||0,c:pcard(x)}}));
  rep.sort(function(a,b){return b.k-a.k});if(rep.length)R.push({t:'Reprendre',items:rep.map(function(a){return a.c})});
  if(D&&D.latest.length)R.push({t:'Ajoutés récemment',items:D.latest.map(function(x){return acard(x,'new')})})}
 else if(where=='flm'&&D){if(D.movies.length)R.push({t:'Mes films',items:D.movies.map(function(x){return acard(x,'mine')})});if(D.series.length)R.push({t:'Mes séries',items:D.series.map(function(x){return acard(x,'mine')})})}
 return R}
/* ATV.build -> JF.merge(R,'home'|'flm') : nos rangées en tête ; la rangée « Reprendre » existante (Pluto) est fusionnée dans la nôtre. */
function merge(R,where){var J=rows(where),old=null,out=[];if(!J.length)return R;
 for(var i=0;i<R.length;i++){if(R[i].t=='Reprendre'&&!old)old=R[i];else out.push(R[i])}
 if(old){var rp=null;for(var j=0;j<J.length;j++)if(J[j].t=='Reprendre')rp=J[j];if(!rp){rp={t:'Reprendre',items:[]};J.unshift(rp)}
  var have={};rp.items.forEach(function(c){have[c.t]=1});old.items.forEach(function(c){if(!have[c.t]){have[c.t]=1;rp.items.push(c)}})}
 return J.concat(out)}
function sig(d){return d?JSON.stringify([d.resume,d.latest,d.movies.length,d.series.length]):''}
function load(cb){if(Date.now()-S.dt<8000){cb&&cb(false);return}S.wait.push(cb);if(S.ld)return;S.ld=1;
 get('jf/home.json',function(r){S.ld=0;var ch=false;if(r&&r.ok){ch=sig(r)!=sig(S.D);S.D=r;S.dt=Date.now()}var W=S.wait;S.wait=[];W.forEach(function(f){if(f)f(ch)})})}
/* ---------- styles ---------- */
function css(){var s=document.createElement('style');s.textContent=
'#jdet,#josd{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;font-family:Inter,Helvetica,Arial,sans-serif;color:#f2f2f5;overflow:hidden}'+
'#jdet{z-index:86;background:#0b0b10}#jdet .bdi{position:absolute;left:0;top:0;width:1920px;height:1080px}#jdet .g1{position:absolute;left:0;top:0;width:1920px;height:1080px}'+
'#jdet .g2{position:absolute;left:0;bottom:0;width:1920px;height:560px;background:-webkit-linear-gradient(top,rgba(11,11,16,0),rgba(11,11,16,.92) 55%,#0b0b10);background:linear-gradient(to bottom,rgba(11,11,16,0),rgba(11,11,16,.92) 55%,#0b0b10);display:none}#jdet.ser .g2{display:block}'+
'#jdet .tx{position:absolute;left:96px;top:250px;width:1240px}#jdet.ser .tx{top:110px}#jdet .k{font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.8);margin-bottom:14px}'+
'#jdet .lg{display:block;max-width:620px;max-height:210px;margin-bottom:8px}#jdet .t{font-size:78px;font-weight:800;letter-spacing:-2px;line-height:86px;max-height:172px;overflow:hidden}'+
'#jdet .m{margin-top:16px;font-size:25px;font-weight:600;color:#c9c9d3;white-space:nowrap}#jdet .m b{display:inline-block;padding:0 9px;margin-left:6px;border:2px solid rgba(255,255,255,.55);border-radius:6px;font-size:19px;line-height:28px;font-weight:800;color:#fff;vertical-align:2px}'+
'#jdet .d{margin-top:18px;width:1080px;font-size:25px;line-height:37px;color:rgba(255,255,255,.78);max-height:111px;overflow:hidden}#jdet .bt{margin-top:28px;white-space:nowrap}'+
'#jdet .fb{display:inline-block;height:68px;line-height:68px;padding:0 34px;margin:0 16px 16px 0;border-radius:34px;background:rgba(255,255,255,.16);font-size:26px;font-weight:800;color:#fff;-webkit-transition:-webkit-transform .15s;transition:transform .15s}'+
'#jdet .fb svg{vertical-align:-6px;margin-right:12px}#jdet .fb.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.06);transform:scale(1.06)}'+
'#jdet .cr{margin-top:6px;width:1180px;font-size:21px;line-height:32px;color:rgba(255,255,255,.55);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#jdet .sn{position:absolute;left:96px;top:640px;white-space:nowrap;display:none}#jdet.ser .sn{display:block}'+
'#jdet .sp{display:inline-block;height:52px;line-height:52px;padding:0 26px;margin-right:12px;border-radius:26px;font-size:23px;font-weight:700;color:rgba(255,255,255,.7)}#jdet .sp.c{background:rgba(255,255,255,.16);color:#fff}#jdet .sp.f{background:#fff;color:#0b0b10}'+
'#jdet .ep{position:absolute;left:0;top:724px;width:1920px;height:356px;display:none}#jdet.ser .ep{display:block}#jdet .es{position:absolute;left:96px;top:0;-webkit-transition:-webkit-transform .3s cubic-bezier(.2,.85,.25,1);transition:transform .3s cubic-bezier(.2,.85,.25,1)}'+
'#jdet .ec{position:absolute;top:0;width:384px}#jdet .ec .im{position:relative;width:384px;height:216px;border-radius:12px;overflow:hidden;background:#24242b;-webkit-transition:-webkit-transform .22s;transition:transform .22s}'+
'#jdet .ec .im img{display:block;width:384px;height:216px}#jdet .ec.f .im{-webkit-transform:scale(1.08);transform:scale(1.08);box-shadow:0 18px 40px rgba(0,0,0,.6)}'+
'#jdet .ec .pr{position:absolute;left:14px;right:14px;bottom:12px;height:5px;border-radius:3px;background:rgba(255,255,255,.3);overflow:hidden}#jdet .ec .pr i{display:block;height:5px;background:#fff}'+
'#jdet .ec .vu{position:absolute;right:12px;top:12px;height:28px;line-height:28px;padding:0 10px;border-radius:6px;background:rgba(0,0,0,.6);font-size:16px;font-weight:800}'+
'#jdet .ec .n{margin-top:18px;font-size:22px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.65)}#jdet .ec.f .n{color:#fff}#jdet .ec .o{margin-top:4px;font-size:18px;line-height:26px;max-height:52px;overflow:hidden;color:rgba(255,255,255,.45);display:none}#jdet .ec.f .o{display:block}'+
'#jdet .emp{position:absolute;left:96px;top:20px;font-size:24px;color:rgba(255,255,255,.5)}'+
'#josd{z-index:88;background:transparent}#josd .tp{position:absolute;left:0;top:0;width:1920px;height:300px;background:-webkit-linear-gradient(top,rgba(0,0,0,.75),rgba(0,0,0,0));background:linear-gradient(to bottom,rgba(0,0,0,.75),rgba(0,0,0,0));-webkit-transition:opacity .35s;transition:opacity .35s}'+
'#josd .bo{position:absolute;left:0;bottom:0;width:1920px;height:380px;background:-webkit-linear-gradient(bottom,rgba(0,0,0,.8),rgba(0,0,0,0));background:linear-gradient(to top,rgba(0,0,0,.8),rgba(0,0,0,0));-webkit-transition:opacity .35s;transition:opacity .35s}'+
'#josd .bar,#josd .c1,#josd .c2,#josd .hi{-webkit-transition:opacity .35s;transition:opacity .35s}#josd.h .tp,#josd.h .bo,#josd.h .bar,#josd.h .c1,#josd.h .c2,#josd.h .hi{opacity:0}#josd .a{position:absolute;left:96px;top:64px;width:1500px;font-size:48px;font-weight:800;letter-spacing:-1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#josd .a small{display:block;margin-top:6px;font-size:25px;font-weight:600;letter-spacing:0;color:rgba(255,255,255,.75)}'+
'#josd .bar{position:absolute;left:96px;right:96px;bottom:150px;height:8px;border-radius:4px;background:rgba(255,255,255,.28)}#josd .bar i{position:absolute;left:0;top:0;height:8px;border-radius:4px;background:#fff}'+
'#josd .bar u{position:absolute;top:-38px;width:4px;height:46px;margin-left:-2px;background:#fff;display:none;border-radius:2px}#josd .bar u span{position:absolute;left:-60px;top:-44px;width:124px;text-align:center;font-size:26px;font-weight:800;text-decoration:none}'+
'#josd .c1,#josd .c2{position:absolute;bottom:100px;font-size:24px;font-weight:700;color:rgba(255,255,255,.85)}#josd .c1{left:96px}#josd .c2{right:96px}'+
'#josd .hi{position:absolute;left:96px;right:96px;bottom:52px;text-align:center;font-size:21px;font-weight:600;color:rgba(255,255,255,.55)}#josd .pz{position:absolute;left:910px;top:490px;width:100px;height:100px;border-radius:50px;background:rgba(0,0,0,.45);display:none}#josd .pz svg{position:absolute;left:26px;top:26px}#josd.p .pz{display:block}'+
'#jsub{position:absolute;left:160px;right:160px;bottom:84px;text-align:center;z-index:87;display:none;font-family:Inter,Helvetica,Arial,sans-serif;font-size:46px;font-weight:600;line-height:64px;color:#fff;text-shadow:0 0 6px #000,0 2px 3px #000;-webkit-transition:bottom .3s;transition:bottom .3s}'+
'#jsub span{background:rgba(0,0,0,.62);padding:2px 16px;border-radius:6px;-webkit-box-decoration-break:clone;box-decoration-break:clone}#jsub.up{bottom:250px}'+
'#jspin{position:absolute;left:920px;top:500px;width:80px;height:80px;border-radius:40px;border:6px solid rgba(255,255,255,.18);border-top-color:#fff;z-index:89;display:none;-webkit-animation:r .9s linear infinite;animation:r .9s linear infinite}';
document.head.appendChild(s)}
function mk(){css();det=UI.el('div','');det.id='jdet';document.body.appendChild(det);osd=UI.el('div','h');osd.id='josd';document.body.appendChild(osd);
 sb=UI.el('div','');sb.id='jsub';document.body.appendChild(sb);spin=UI.el('div','');spin.id='jspin';document.body.appendChild(spin);vev()}
/* ---------- fiche ---------- */
function openFrom(x){try{if(window.YTV&&YTV.on&&YTV.close)YTV.close()}catch(e_y){}try{ATV.close()}catch(e){}S.from='atv';openDet(x)}
function openDet(x){if(!det)mk();S.on=true;S.mode='det';S.x=x;S.it=x;S.zone=0;S.bi=0;S.si=0;S.ei=0;S.eps=[];S.seas=null;UI.showTop(false);det.style.display='block';drawDet(true);refresh()}
function refresh(){var x=S.x,id=x.id;get('jf/item/'+id+'.json',function(r){if(!r||S.x!==x)return;S.it=r;
 if(r.ty=='Series'){var L=r.seasons||[],nx=r.next,k=0;for(var i=0;i<L.length;i++)if(nx&&L[i].sn==nx.sn)k=i;if(S.seas==null){S.si=k}S.seas=L;loadEps(nx)}if(S.mode=='det')drawDet(true)})}
function loadEps(nx){var r=S.it,L=S.seas||[];if(!L.length){S.eps=[];drawEps();return}var s=L[S.si],x=S.x;
 get('jf/episodes/'+r.id+'.json?s='+s.id,function(E){if(S.x!==x||!E)return;S.eps=E;if(nx){for(var i=0;i<E.length;i++)if(E[i].id==nx.id)S.ei=i}if(S.ei>=E.length)S.ei=0;drawEps()})}
function subLabel(r){var fr=(r.subs||[]).filter(function(s){return /^fr/.test(s.lg)}).length;if(subPref()=='none')return 'Sous-titres : aucun';return fr?'Sous-titres : français':'Sous-titres FR : indisponibles'}
function btns(){var r=S.it,B=[],ic_=function(n){return ic(n,28)};
 if(r.ty=='Series'){var nx=r.next;if(nx)B.push({h:ic_('play')+(nx.pos>60?'Reprendre '+nx.se:'Lecture '+nx.se),fn:function(){play(nx,nx.pos>60?nx.pos:0)}});
  else B.push({h:ic_('play')+'Lecture',fn:function(){if(S.eps.length)play(S.eps[0],0)}});
  B.push({h:ic_('captions')+(subPref()=='none'?'Sous-titres : aucun':'Sous-titres : français'),fn:toggleSubPref})}
 else{var p=r.pos||0;if(p>60&&!r.pl)B.push({h:ic_('play')+'Reprendre à '+clock(p),fn:function(){play(r,p)}});B.push({h:ic_(p>60&&!r.pl?'rotate-ccw':'play')+(p>60&&!r.pl?'Depuis le début':'Lecture'),fn:function(){play(r,0)}});
  if(r.subs)B.push({h:ic_('captions')+subLabel(r),fn:toggleSubPref});
  if(r.ty=='Episode'&&r.sid)B.push({h:ic_('list')+'Tous les épisodes',fn:function(){openDet({id:r.sid,ty:'Series',t:r.ser,bd:r.bd,th:r.th,logo:r.logo})}})}
 return B}
function toggleSubPref(){setSubPref(subPref()=='none'?'fr':'none');UI.toast(subPref()=='none'?'Sous-titres désactivés':'Sous-titres français activés',1600);drawDet()}
function drawDet(full){if(S.mode!='det'||!det)return;var r=S.it,ser=r.ty=='Series',B=btns();S.B=B;if(S.bi>=B.length)S.bi=B.length-1;if(S.bi<0)S.bi=0;
 if(full||!det.firstChild){var bd=r.bd||r.th||r.still||r.img;
  var meta=[];if(r.ty=='Episode')meta.push(r.se);if(r.y)meta.push(r.y+(ser&&r.end&&r.end!=r.y?'–'+r.end:''));if(r.g)meta.push(r.g);if(ser&&r.nep)meta.push(r.nep+' épisodes');else if(r.min)meta.push(dur(r.min));
  var badges=(r.tech||[]).concat(r.r?[r.r.replace(/^FR-/,'')]:[]);
  det.className=ser?'ser':'';
  det.innerHTML=(bd?'<img class="bdi" src="'+esc(img(bd,1280,720))+'">':'')+'<img class="g1" src="assets/atv_grad.png"><div class="g2"></div><div class="tx"><div class="k">'+esc(r.ty=='Episode'?(r.ser||'Série'):(ser?'Ma série':'Mon film'))+'</div>'+
   (r.logo&&r.ty!='Episode'?'<img class="lg" src="'+esc(img(r.logo,620,210,'contain'))+'" onerror="this.style.display=\'none\';this.nextSibling.style.display=\'block\'"><div class="t" style="display:none">'+esc(r.t)+'</div>':'<div class="t">'+esc(r.t)+'</div>')+
   '<div class="m">'+esc(meta.join('  ·  '))+badges.map(function(b){return '<b>'+esc(b)+'</b>'}).join('')+(r.note?'<span style="margin-left:18px">★ '+String(r.note).replace('.',',')+'</span>':'')+'</div>'+
   '<div class="d">'+esc(r.d||'')+'</div><div class="bt"></div>'+(r.dir||r.cast?'<div class="cr">'+esc(nz([r.dir?'Réalisation : '+r.dir:'',r.cast?'Avec '+r.cast:'']).join('   ·   '))+'</div>':'')+'</div>'+
   '<div class="sn"></div><div class="ep"><div class="es"></div></div>'}
 det.querySelector('.bt').innerHTML=B.map(function(b,i){return '<div class="fb'+(S.zone==0&&i==S.bi?' f':'')+'">'+b.h+'</div>'}).join('');
 if(ser){var L=S.seas||[];det.querySelector('.sn').innerHTML=L.map(function(s,i){return '<div class="sp'+(i==S.si?(S.zone==1?' f':' c'):'')+'">'+esc(s.t)+'</div>'}).join('');drawEps()}}
function drawEps(){if(!det||S.mode!='det'||S.it.ty!='Series')return;var es=det.querySelector('.es');if(!es)return;var E=S.eps;
 if(!E.length){es.innerHTML='<div class="emp">'+(S.seas&&!S.seas.length?'Aucun épisode':'Chargement des épisodes…')+'</div>';return}
 var a=Math.max(0,S.ei-2),b=Math.min(E.length-1,S.ei+5),h='';
 for(var i=a;i<=b;i++){var e=E[i];h+='<div class="ec'+(S.zone==2&&i==S.ei?' f':'')+'" style="left:'+(i*420)+'px"><div class="im">'+(e.still||e.th?'<img src="'+esc(img(e.still||e.th,384,216))+'">':'')+(e.pct&&!e.pl?'<div class="pr"><i style="width:'+e.pct+'%"></i></div>':'')+(e.pl?'<div class="vu">VU</div>':'')+'</div><div class="n">'+esc((e.en!=null?e.en+'. ':'')+e.t)+'</div><div class="o">'+esc(nz([dur(e.min),e.d]).join(' · '))+'</div></div>'}
 es.innerHTML=h;var sx=-Math.max(0,Math.min(S.ei-1,E.length-4))*420;es.style.webkitTransform='translate3d('+sx+'px,0,0)';es.style.transform='translate3d('+sx+'px,0,0)'}
function closeDet(){det.style.display='none';S.on=false;S.mode='';if(S.from=='atv'){S.from='';try{ATV.open()}catch(e){}}else{try{ATV.open()}catch(e){}}}
function keyDet(k,BK){var r=S.it,ser=r.ty=='Series';
 if(BK){closeDet();return}
 if(S.zone==0){if(k==37&&S.bi>0){S.bi--;drawDet()}else if(k==39&&S.bi<S.B.length-1){S.bi++;drawDet()}else if(k==40&&ser&&S.seas&&S.seas.length){S.zone=S.seas.length>1?1:2;drawDet()}else if(k==13&&S.B[S.bi])S.B[S.bi].fn();return}
 if(S.zone==1){if(k==37&&S.si>0){S.si--;S.ei=0;S.eps=[];drawDet();clearTimeout(S.sT);S.sT=setTimeout(function(){loadEps(null)},300)}else if(k==39&&S.si<S.seas.length-1){S.si++;S.ei=0;S.eps=[];drawDet();clearTimeout(S.sT);S.sT=setTimeout(function(){loadEps(null)},300)}
  else if(k==38){S.zone=0;drawDet()}else if((k==40||k==13)&&S.eps.length){S.zone=2;drawDet()}return}
 if(S.zone==2){if(k==37&&S.ei>0){S.ei--;drawEps()}else if(k==39&&S.ei<S.eps.length-1){S.ei++;drawEps()}else if(k==38){S.zone=S.seas.length>1?1:0;drawDet()}else if(k==13){var e=S.eps[S.ei];if(e)play(e,e.pos>60&&!e.pl?e.pos:0)}}}
/* ---------- lecteur ---------- */
function vev(){var v=V();if(!v||v._jf)return;v._jf=1;
 v.addEventListener('loadedmetadata',function(){if(S.mode=='play'&&S.P)trySeek()});
 v.addEventListener('canplay',function(){if(S.mode=='play'&&S.P)trySeek()});
 v.addEventListener('seeked',function(){if(S.mode=='play'&&S.P&&S.P.seekTo>1)setTimeout(trySeek,300)});
 v.addEventListener('playing',function(){var P=S.P;if(S.mode!='play'||!P)return;spin.style.display='none';osd.className=osd.className.replace(/ ?p\b/,'');trySeek();
  if(!P.started){P.started=1;var ms=Date.now()-P.st0,tok=S.tok;tlog('start '+ms+'ms '+P.info.m+(P.t?' t='+Math.floor(P.t):'')+' '+PF+' '+P.x.t);prog('start');osdShow();
   if(P.t>1)setTimeout(function(){if(tok==S.tok&&S.P)tlog('reprise cible='+Math.floor(P.t)+' ct='+Math.floor(V().currentTime||0)+' '+PF)},4000)}})
 v.addEventListener('waiting',function(){if(S.mode=='play')spin.style.display='block'});
 v.addEventListener('pause',function(){if(S.mode=='play'&&S.P&&S.P.started){osd.className+=' p';prog('progress');osdShow(true)}});
 v.addEventListener('timeupdate',function(){if(S.mode=='play'){cue();if(osd.className.indexOf('h')<0)bar()}});
 v.addEventListener('ended',function(){if(S.mode!='play'||!S.P)return;var P=S.P,d=v.duration||P.info.dur;prog('stop',d);S.P=null;nextOrBack(P)});
 v.addEventListener('error',function(){var P=S.P;if(S.mode!='play'||!P||!P.info)return;var pos=P.started?(v.currentTime||P.t):P.t;
  if(P.info.m=='DirectPlay'&&!P.hls){tlog('erreur lecture directe -> HLS '+P.x.t);start(P.x,pos,true);return}UI.toast('Lecture impossible',3500);stopP(true)})}
function play(x,t){if(!det)mk();if(S.mode!='det'){S.x=null;S.from=''}S.on=true;start(x,t||0,false)}  /* lecture directe (télécommande téléphone) : RETOUR -> accueil, pas une ancienne fiche */
function start(x,t,hls){var v=V(),tok=++S.tok;try{if(window.CHN&&CHN.on)CHN.close()}catch(e){}
 if(S.P&&S.P.info&&S.P.started)prog('stop');S.mode='play';det.style.display='none';UI.showTop(false);
 S.P={x:x,t:t,hls:hls,st0:Date.now(),started:0,info:null,seekTo:t};S.cues=null;S.ci=-1;sb.innerHTML='';sb.style.display='none';
 osd.innerHTML='<div class="tp"><div class="a">'+esc(x.ty=='Episode'?x.ser:x.t)+(x.ty=='Episode'?'<small>'+esc(nz([x.se,x.t]).join(' · '))+'</small>':'')+'</div></div><div class="bo"></div><div class="pz">'+ic('pause',48)+'</div>'+
  '<div class="bar"><i></i><u><span></span></u></div><div class="c1"></div><div class="c2"></div><div class="hi">OK : pause  ·  ◀ ▶ : 10 s (maintenir = plus vite)  ·  ▼ : sous-titres  ·  RETOUR : fiche</div>';
 osd.style.display='block';osd.className='';spin.style.display='block';if(window.LECT)LECT.begin(x,t);
 try{v.pause()}catch(e){}
 get('jf/play/'+x.id+'.json?t='+Math.floor(t)+'&sub='+(window.LECT?LECT.subArg(x):subPref())+(window.LECT?LECT.audArg(x):'')+(hls?'&hls=1':''),function(r){if(tok!=S.tok||S.mode!='play')return;
  if(!r||!r.url){spin.style.display='none';UI.toast('Lecture impossible (Jellyfin injoignable ?)',4000);stopP(false);return}
  S.P.info=r;if(window.LECT)LECT.info(r,x);if(r.subu)get(r.subu,function(c){if(tok==S.tok&&c){S.cues=c;S.ci=-1;cue()}},40000);
  v.src=tk(RL+r.url);try{v.load()}catch(e){}try{var pr=v.play();if(pr&&pr.catch)pr.catch(function(){if(tok==S.tok&&v.paused){spin.style.display='none';osd.className='p';bar()}})}catch(e){}
  clearInterval(S.pT);S.pT=setInterval(function(){if(S.mode=='play'&&S.P&&S.P.started&&!v.paused)prog('progress')},10000);clearInterval(S.cT);S.cT=setInterval(function(){if(S.mode=='play'&&S.cues)cue()},250)},30000)}
function trySeek(){var P=S.P,v=V();if(!P||!(P.seekTo>1))return;if(Math.abs((v.currentTime||0)-P.seekTo)<3){P.seekTo=0;return}
 if((P.tries=(P.tries||0)+1)>5){tlog('reprise impossible ct='+Math.floor(v.currentTime||0)+' '+PF);P.seekTo=0;return}try{v.currentTime=P.seekTo}catch(e){}}
function pos(){var v=V(),P=S.P;if(!P)return 0;return P.started?(v.currentTime||0):P.t}
function prog(ev,p){var P=S.P;if(!P||!P.info)return;var v=V(),q=P.info;if(p==null)p=pos();
 get('jf/prog?ev='+ev+'&id='+q.id+'&ms='+q.ms+'&ps='+(q.ps||'')+'&pos='+Math.floor(p)+'&pause='+(v.paused?1:0)+'&m='+q.m+'&sub='+(S.cues&&subPref()!='none'?q.sub:(q.burn?q.sub:-1)),function(){})}
function stopP(toDet){var v=V();clearInterval(S.pT);clearInterval(S.cT);clearTimeout(S.seekT);S.seek=null;if(S.P&&S.P.info&&S.P.started)prog('stop');S.P=null;S.tok++;
 try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}if(window.LECT)LECT.end();osd.style.display='none';sb.style.display='none';spin.style.display='none';S.dt=0;
 if(det&&S.x){S.mode='det';det.style.display='block';drawDet(true);refresh()}else{S.on=false;S.mode='';try{ATV.open()}catch(e){}}}
function nextOrBack(P){if(window.LECT&&LECT.ended(P))return;var x=P.x;if(x.ty=='Episode'&&S.it&&S.it.ty=='Series'&&S.eps.length){for(var i=0;i<S.eps.length-1;i++)if(S.eps[i].id==x.id){S.ei=i+1;start(S.eps[i+1],0,false);return}}stopP(true)}
function cue(){var C=S.cues;if(!C||subPref()=='none'||(S.P&&S.P.info&&S.P.info.burn)){if(sb.style.display!='none')sb.style.display='none';return}
 var t=V().currentTime||0,i=S.ci;if(i<0||i>=C.length||C[i][0]>t){var lo=0,hi=C.length-1;i=-1;while(lo<=hi){var m=(lo+hi)>>1;if(C[m][0]<=t){i=m;lo=m+1}else hi=m-1}}else{while(i+1<C.length&&C[i+1][0]<=t)i++}
 var on=i>=0&&t<=C[i][1];if(i!=S.ci||sb._on!==on){S.ci=i;sb._on=on;if(on){sb.innerHTML='<span>'+esc(C[i][2]).replace(/\n/g,'<br>')+'</span>';sb.style.display='block'}else sb.style.display='none'}}
function D_(){var v=V(),d=v.duration;return d&&isFinite(d)?d:(S.P&&S.P.info?S.P.info.dur:0)}
function bar(){if(window.LECT)return;var v=V(),d=D_(),c=pos(),q=osd.querySelector('.bar i'),u=osd.querySelector('.bar u');if(!q)return;q.style.width=(d?Math.min(100,c*100/d):0)+'%';
 osd.querySelector('.c1').textContent=clock(c);osd.querySelector('.c2').textContent=d?'−'+clock(d-c):'';
 if(S.seek!=null&&d){u.style.display='block';u.style.left=Math.min(100,S.seek*100/d)+'%';u.firstChild.textContent=clock(S.seek)}else u.style.display='none'}
function osdShow(stay){if(!osd)return;if(window.LECT){LECT.show(stay);return}osd.className=osd.className.replace(/\bh\b/,'').replace(/^\s+/,'');sb.className='up';bar();clearTimeout(S.oT);
 if(!stay)S.oT=setTimeout(function(){if(S.mode=='play'&&!V().paused&&S.seek==null){osd.className+=' h';sb.className=''}},4000)}
function seekKey(dir){var v=V(),now=Date.now();if(!S.P||!S.P.started)return;S.hold=now-S.lastK<320?S.hold+1:0;S.lastK=now;
 var step=S.hold<5?10:S.hold<12?30:S.hold<25?60:180,d=D_(),base=S.seek!=null?S.seek:(v.currentTime||0);S.seek=Math.max(0,Math.min(base+dir*step,d?d-3:base+dir*step));
 osdShow(true);bar();clearTimeout(S.seekT);S.seekT=setTimeout(function(){var p=S.seek;S.seek=null;S.hold=0;if(S.P)S.P.seekTo=0;try{v.currentTime=p}catch(e){}S.ci=-1;osdShow();prog('progress',p)},S.hold?650:400)}
function subToggle(){var P=S.P;if(!P||!P.info)return;var q=P.info,want=subPref()=='none'?'fr':'none';setSubPref(want);
 var fr=(q.subs||[]).filter(function(s){return /^fr/.test(s.lg)});
 if(want=='fr'&&!fr.length){UI.toast('Pas de sous-titres français pour ce titre',2500);return}
 if(q.burn||(want=='fr'&&!q.subu)){UI.toast(want=='none'?'Sous-titres désactivés':'Sous-titres français…',2000);start(P.x,pos(),P.hls);return}
 S.ci=-1;cue();UI.toast(want=='none'?'Sous-titres désactivés':'Sous-titres français',1600)}
function keyPlay(e,k,BK){var v=V();
 if(BK){stopP(true);return}
 if(k==13||k==415||k==19||k==10252){if(!S.P||!S.P.info)return;if(v.paused){try{var pr=v.play();if(pr&&pr.catch)pr.catch(function(){})}catch(x){}osdShow()}else{v.pause()}return}
 if(k==37||k==412){seekKey(-1);return}if(k==39||k==417){seekKey(1);return}
 if(k==40){subToggle();osdShow();return}
 if(k==413){stopP(true);return}
 osdShow()}
function close(){var v=V();if(S.mode=='play'){clearInterval(S.pT);clearInterval(S.cT);clearTimeout(S.seekT);S.seek=null;if(S.P&&S.P.info&&S.P.started)prog('stop');S.P=null;S.tok++;try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}}
 if(window.LECT)LECT.end();if(osd)osd.style.display='none';if(sb)sb.style.display='none';if(spin)spin.style.display='none';if(det)det.style.display='none';S.on=false;S.mode='';S.from='';S.x=null;S.dt=0}
document.addEventListener('visibilitychange',function(){if(document.hidden&&S.mode=='play'&&S.P&&S.P.started)prog('progress')});
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);if((BK||k==13||(k>=37&&k<=40))&&e.preventDefault)e.preventDefault();
 if(S.mode=='play'){if(window.LECT&&LECT.key(e,k,BK))return;return keyPlay(e,k,BK)}if(S.mode=='det')return keyDet(k,BK)}
/* la fiche Pluto ouverte depuis l'accueil alimente la rangée « Reprendre » */
try{var od=FLM.openDet;FLM.openDet=function(x){seen(x);return od.apply(this,arguments)}}catch(e){}
return {api:{start:start,pos:pos,stopP:stopP,prog:prog,cue:cue,dur:D_,get:get,img:img,subPref:subPref,setSubPref:setSubPref},rows:rows,merge:merge,load:load,close:close,openDet:function(x){try{if(window.YTV&&YTV.on&&YTV.close)YTV.close()}catch(e_y){}try{ATV.close()}catch(e){}S.from='atv';openDet(x)},play:play,key:key,seen:seen,get on(){return S.on},S:S}})();
