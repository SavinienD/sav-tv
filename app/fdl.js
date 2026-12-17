/* Sav TV — téléchargements gratuits de l'appli PC (Arte, france.tv, YouTube officiel, domaine public) vus sur la télé.
   Rangée « Téléchargements en cours » en tête de l'accueil et de Films et séries, fiche avec progression, lecture pendant le
   téléchargement (HLS des segments déjà prêts : /fdl/v/<job>/i.m3u8), puis bascule vers Jellyfin quand le film est rangé.
   ES5 strict (Tizen 3.0 = Chrome 47). Données : relais /fdl/jobs.json (lu chez films_pc). */
var FDL=(function(){
'use strict';
var RL=UI.RL,esc=UI.esc,ROW='Téléchargements en cours';
var S={on:false,mode:'',L:[],sig:'',t:0,ld:0,tm:0,job:null,bi:0,P:null,tok:0};
var det,osd;
function V(){return document.getElementById('v')}
function tk(u){var T='';try{T=localStorage.getItem('savtv_tok')||''}catch(e){}return T?u+(u.indexOf('?')<0?'?':'&')+'tok='+encodeURIComponent(T):u}
function img(u,w,h){return u?RL+'img?m=cover&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function clock(s){s=Math.max(0,Math.floor(s||0));var h=Math.floor(s/3600),m=Math.floor(s/60)%60,z=s%60;return (h?h+':'+(m<10?'0':''):'')+m+':'+(z<10?'0':'')+z}
function dur(s){s=Math.round((s||0)/60);var h=Math.floor(s/60),m=s%60;return h?h+' h'+(m?' '+(m<10?'0':'')+m:''):m+' min'}
function find(id){for(var i=0;i<S.L.length;i++)if(S.L[i].job==id)return S.L[i];return null}
function run(j){return j&&!j.fin}
/* ---------- données ---------- */
function load(cb){if(S.ld||Date.now()<(S.off||0)){cb&&cb(false);return}S.ld=1;var x=new XMLHttpRequest();x.open('GET',RL+'fdl/jobs.json');x.timeout=8000;
 x.onload=function(){S.ld=0;var r=null;if(x.status==404)S.off=Date.now()+300000;/* relais sans /fdl : on repasse dans 5 min */
  if(x.status==200)try{r=JSON.parse(x.responseText)}catch(e){}if(!r||!r.L){cb&&cb(false);return}
  var sig=r.L.map(function(j){return j.job+(j.fin?'f':'')}).join(','),ch=sig!=S.sig;S.sig=sig;S.L=r.L;S.t=Date.now();cb&&cb(ch)};
 x.onerror=x.ontimeout=function(){S.ld=0;cb&&cb(false)};x.send()}
function kk(j){return j.etat=='ok'?'Téléchargé · prêt sur la télé':j.etat=='erreur'?'Téléchargement impossible':'Téléchargement en cours · '+(j.src||'')}
function mm(j){return j.etape+(run(j)&&j.lisible?'  ·  regardable maintenant':'')}
function card(j){return {kind:'film',fdl:j.job,kk:kk(j),t:j.t,m:mm(j),img:j.bd||j.poster,bd:j.bd||j.poster,pct:j.etat=='ok'?100:Math.max(1,j.pct||0),lab:lab(j),go:function(){openDet(j.job)}}}
function lab(j){return j.t+' · '+(j.etat=='ok'?'prêt':j.etat=='erreur'?'erreur':run(j)&&j.etat!='telechargement'?j.etape:(j.pct||0)+' %')}
function rows(){var L=S.L.filter(function(j){return j.etat!='annule'});return L.length?[{t:ROW,items:L.map(card)}]:[]}
/* ATV.build appelle JF.merge(R,'home'|'flm') : notre rangée passe en tête */
if(window.JF&&JF.merge){var om=JF.merge;JF.merge=function(R,w){R=om(R,w);var D=rows();return D.length?D.concat(R.filter(function(r){return r.t!=ROW})):R}}
if(window.JF&&JF.load){var ol=JF.load;JF.load=function(cb){var n=2,ch=false;function k(c){ch=ch||c;if(--n==0&&cb)cb(ch)}load(k);ol.call(JF,k)}}
/* mise à jour sur place (toutes les 5 s, seulement si l'accueil est visible) : pas de nouveau rendu tant que la liste ne change pas */
function patchAtv(){var A=window.ATV&&ATV.S;if(!A||!A.rows)return;var ri=-1;for(var i=0;i<A.rows.length;i++)if(A.rows[i].t==ROW)ri=i;
 if(ri<0)return;var row=A.rows[ri],st=A.R[ri];
 for(var k=0;k<row.items.length;k++){var it=row.items[k],j=find(it.fdl);if(!j)continue;var c=card(j);it.kk=c.kk;it.m=c.m;it.pct=c.pct;it.lab=c.lab;
  var el=st&&st.cards&&st.cards[k];if(el){var p=el.querySelector('.prog i');if(p)p.style.width=c.pct+'%';var lb=el.querySelector('.lb');if(lb)lb.textContent=c.lab}}
 if(A.zone=='rows'&&A.r==ri){var inf=document.querySelector('#atv .info'),it2=row.items[st.c];if(inf&&it2){inf.querySelector('.kk').textContent=it2.kk;inf.querySelector('.mm').textContent=it2.m;var pb=inf.querySelector('.pb');pb.style.display='block';pb.firstChild.style.width=it2.pct+'%'}}}
function tick(){if(document.hidden)return;
 if(S.on){load(function(){if(S.mode=='det')drawDet();else if(S.mode=='play')follow()});return}
 var A=window.ATV;if(!A||!A.on||!A.S||A.S.zone=='tabs'&&!A.S.rows.length)return;var src=A.S.src||'home';if(src!='home'&&src!='flm')return;
 load(function(ch){if(!A.on)return;if(ch)A.render();else patchAtv()})}
setInterval(function(){var now=Date.now();if(now-S.tm<(S.on?2900:4900))return;S.tm=now;tick()},1000);
/* ---------- styles ---------- */
function css(){var s=document.createElement('style');s.textContent=
'#fdet,#fosd{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;font-family:Inter,Helvetica,Arial,sans-serif;color:#f2f2f5;overflow:hidden}'+
'#fdet{z-index:88;background:#0b0b10}#fdet .bdi{position:absolute;left:0;top:0;width:1920px;height:1080px;opacity:.55}'+
'#fdet .g{position:absolute;left:0;top:0;width:1920px;height:1080px;background:-webkit-linear-gradient(left,rgba(11,11,16,.97) 0,rgba(11,11,16,.82) 45%,rgba(11,11,16,.2) 100%)}'+
'#fdet .tx{position:absolute;left:120px;top:250px;width:1100px}#fdet .k{font-size:26px;font-weight:700;color:#8fd3ff;letter-spacing:1px;text-transform:uppercase}'+
'#fdet h1{font-size:76px;font-weight:800;margin:14px 0 8px;line-height:1.05}#fdet .y{font-size:28px;color:#b9b9c6}'+
'#fdet .et{font-size:40px;font-weight:700;margin-top:56px}#fdet .et.err{color:#ff8a8a}#fdet .et.ok{color:#5be39a}'+
'#fdet .pg{position:relative;height:14px;border-radius:7px;background:rgba(255,255,255,.16);margin-top:22px;overflow:hidden}'+
'#fdet .pg i,#fdet .pg b{position:absolute;left:0;top:0;height:14px;border-radius:7px}#fdet .pg i{background:#fff}#fdet .pg b{background:rgba(91,227,154,.55)}'+
'#fdet .in{font-size:26px;color:#b9b9c6;margin-top:16px;min-height:34px}'+
'#fdet .bts{margin-top:52px;height:96px}#fdet .bt{display:inline-block;height:84px;line-height:84px;padding:0 44px;margin-right:22px;border-radius:14px;font-size:32px;font-weight:700;background:rgba(255,255,255,.14);color:#fff}'+
'#fdet .bt.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.06);transform:scale(1.06)}#fdet .bt.off{opacity:.38}'+
'#fdet .po{position:absolute;right:150px;top:200px;width:440px;height:660px;border-radius:18px;box-shadow:0 20px 60px rgba(0,0,0,.6)}'+
'#fosd{z-index:89;background:transparent}#fosd .tp{position:absolute;left:0;top:0;width:1920px;height:220px;background:-webkit-linear-gradient(top,rgba(0,0,0,.75),rgba(0,0,0,0))}'+
'#fosd .tt{position:absolute;left:90px;top:60px;font-size:44px;font-weight:800}#fosd .st{position:absolute;left:90px;top:122px;font-size:26px;color:#cfcfda}'+
'#fosd .bo{position:absolute;left:0;bottom:0;width:1920px;height:260px;background:-webkit-linear-gradient(bottom,rgba(0,0,0,.8),rgba(0,0,0,0))}'+
'#fosd .bar{position:absolute;left:90px;bottom:120px;width:1740px;height:10px;border-radius:5px;background:rgba(255,255,255,.22)}'+
'#fosd .bar b,#fosd .bar i{position:absolute;left:0;top:0;height:10px;border-radius:5px}#fosd .bar b{background:rgba(255,255,255,.4)}#fosd .bar i{background:#fff}'+
'#fosd .c1,#fosd .c2{position:absolute;bottom:68px;font-size:28px;color:#e6e6ee}#fosd .c1{left:90px}#fosd .c2{right:90px}'+
'#fosd .hi{position:absolute;left:0;width:1920px;text-align:center;bottom:22px;font-size:22px;color:#a9a9b8}'+
'#fosd.h .tp,#fosd.h .bo,#fosd.h .bar,#fosd.h .c1,#fosd.h .c2,#fosd.h .hi,#fosd.h .st,#fosd.h .tt{display:none}'+
'#fosd .wt{position:absolute;left:0;top:470px;width:1920px;text-align:center;font-size:34px;font-weight:700;display:none;text-shadow:0 2px 8px #000}';
document.head.appendChild(s)}
function mk(){css();det=UI.el('div','');det.id='fdet';osd=UI.el('div','');osd.id='fosd';document.body.appendChild(det);document.body.appendChild(osd)}
/* ---------- fiche ---------- */
function btns(j){var B=[];if(!j)return [{k:'back',t:'Retour'}];
 if(j.etat=='ok'&&j.jid)B.push({k:'jf',t:'▶  Regarder'});
 else if(j.lisible)B.push({k:'play',t:'▶  Regarder maintenant'});
 else if(run(j))B.push({k:'wait',t:'▶  Regarder maintenant',off:1});
 B.push({k:'back',t:'Retour'});return B}
function openDet(id){if(!det)mk();try{ATV.close()}catch(e){}S.on=true;S.mode='det';S.job=id;S.bi=0;UI.showTop(false);osd.style.display='none';det.style.display='block';det.innerHTML='';drawDet();S.tm=0}
function drawDet(){if(S.mode!='det')return;var j=find(S.job),B=btns(j);if(S.bi>=B.length)S.bi=B.length-1;
 if(!det.firstChild||det.getAttribute('data-j')!=S.job){det.setAttribute('data-j',S.job);var bd=j&&(j.bd||j.poster);
  det.innerHTML=(bd?'<img class="bdi" src="'+esc(img(bd,1280,720))+'">':'')+'<div class="g"></div>'+(j&&j.poster?'<img class="po" src="'+esc(img(j.poster,440,660))+'">':'')+
   '<div class="tx"><div class="k"></div><h1></h1><div class="y"></div><div class="et"></div><div class="pg"><b></b><i></i></div><div class="in"></div><div class="bts"></div></div>'}
 var q=function(s){return det.querySelector(s)};
 if(!j){q('.k').textContent='Téléchargement';q('h1').textContent='Terminé ou annulé';q('.et').textContent='';q('.in').textContent='Retrouve le film dans « Ma vidéothèque ».'}
 else{q('.k').textContent='Téléchargement · '+(j.src||'');q('h1').textContent=j.t;q('.y').textContent=[j.y,j.dur?dur(j.dur):''].filter(function(a){return a}).join('  ·  ');
  var e=q('.et');e.textContent=j.etape;e.className='et'+(j.etat=='erreur'?' err':j.etat=='ok'?' ok':'');
  q('.pg i').style.width=(j.etat=='ok'?100:j.pct||0)+'%';q('.pg b').style.width=(j.dur&&j.pos_dl?Math.min(100,j.pos_dl*100/j.dur):0)+'%';
  q('.in').textContent=j.etat=='erreur'?'Relance le téléchargement depuis l\'appli « Films & séries » du PC (une autre source si besoin).':j.etat=='ok'?(j.jid?'Le film est dans ta vidéothèque.':'Le film arrive dans « Ma vidéothèque » dans un instant.'):
   j.lisible?'Déjà regardable : '+dur(j.pos_dl)+(j.dur?' sur '+dur(j.dur):'')+' — la suite arrive pendant que tu regardes.':'Regardable dans quelques secondes…'}
 q('.bts').innerHTML=B.map(function(b,i){return '<span class="bt'+(i==S.bi?' f':'')+(b.off?' off':'')+'">'+esc(b.t)+'</span>'}).join('')}
function closeDet(){S.on=false;S.mode='';S.job=null;if(det)det.style.display='none';try{ATV.open()}catch(e){}}
function keyDet(k,BK){var j=find(S.job),B=btns(j);
 if(BK){closeDet();return}
 if(k==37&&S.bi>0){S.bi--;drawDet()}else if(k==39&&S.bi<B.length-1){S.bi++;drawDet()}
 else if(k==13){var b=B[S.bi];if(!b||b.off)return;if(b.k=='back')closeDet();else if(b.k=='jf')toJf(j,0);else if(b.k=='play')play(j,0)}}
/* ---------- lecture pendant le téléchargement ---------- */
function toJf(j,t){S.on=false;S.mode='';if(det)det.style.display='none';if(osd)osd.style.display='none';stopV();try{JF.play({id:j.jid,t:j.t,ty:'Movie',y:j.y,bd:j.bd},t||0)}catch(e){UI.toast('Lecture impossible',3000)}}
function stopV(){var v=V();S.tok++;clearTimeout(S.oT);try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}}
function play(j,t){S.mode='play';det.style.display='none';UI.showTop(false);try{if(window.CHN&&CHN.on)CHN.close()}catch(e){}
 osd.innerHTML='<div class="tp"></div><div class="tt">'+esc(j.t)+'</div><div class="st"></div><div class="wt">Chargement de la suite…</div><div class="bo"></div><div class="bar"><b></b><i></i></div><div class="c1"></div><div class="c2"></div><div class="hi">OK : pause  ·  ◀ ▶ : 10 s  ·  RETOUR : fiche</div>';
 osd.style.display='block';osd.className='';S.P={job:j.job,n:0,t:t||0,wait:0};load_(t||0)}
function load_(t){var j=find(S.P.job),v=V(),tok=++S.tok;if(!j)return;S.P.n=j.nseg||0;S.P.d=j.pos_dl||0;S.P.t=t;S.P.seekTo=t>1?t:0;S.P.tries=0;
 v.src=tk(RL+'fdl/v/'+j.job+'/i.m3u8?n='+S.P.n);try{v.load()}catch(e){}
 var go=function(){v.removeEventListener('loadedmetadata',go);if(tok!=S.tok)return;trySeek();try{var p=v.play();if(p&&p.catch)p.catch(function(){})}catch(e){}};
 v.addEventListener('loadedmetadata',go);osdShow()}
/* reprise au même endroit après rechargement : Tizen ignore parfois le premier saut (comme JF.trySeek) */
function trySeek(){var P=S.P,v=V();if(!P||!P.seekTo)return;if(Math.abs((v.currentTime||0)-P.seekTo)<3){P.seekTo=0;return}if(++P.tries>5){P.seekTo=0;return}try{v.currentTime=P.seekTo}catch(e){}}
V().addEventListener('canplay',function(){if(S.mode=='play')trySeek()});V().addEventListener('playing',function(){if(S.mode=='play')trySeek()});
function avail(){var j=S.P&&find(S.P.job);return j?(j.pos_dl||0):0}
function pos(){var v=V();return S.P&&S.P.wait?S.P.t:(v.currentTime||0)}
/* toutes les 3 s : suite téléchargée -> playlist rechargée avant la fin ; film rangé -> Jellyfin */
function follow(){var P=S.P,v=V(),j=P&&find(P.job);if(!P)return;
 if(!j){toast_('Téléchargement terminé : retrouve le film dans « Ma vidéothèque »');stopP();return}
 if(j.etat=='ok'&&j.jid){UI.toast('Téléchargement terminé : lecture depuis ta vidéothèque',3500);toJf(j,pos());return}
 if(j.etat=='erreur'&&!j.lisible){UI.toast(j.etape,5000);stopP();return}
 var d=v.duration;if(!isFinite(d))d=0;var left=d?d-(v.currentTime||0):0,more=(j.nseg||0)>P.n;
 /* peu de rechargements (chacun coûte une courte mise en mémoire) : quand la fin approche ET qu'il y a nettement plus, ou au dernier moment */
 if(more&&(P.wait||(d&&left<25&&((j.pos_dl||0)-P.d>=60||j.etat!='telechargement'||left<8)))){P.wait=0;load_(v.currentTime||P.t)}
 bar()}
function stopP(){S.P=null;stopV();osd.style.display='none';S.mode='det';det.style.display='block';det.removeAttribute('data-j');drawDet()}
function toast_(t){UI.toast(t,4000)}
function bar(){if(!S.P||!osd)return;var j=find(S.P.job),v=V(),c=pos(),D=j&&j.dur||v.duration||0,q=osd.querySelector('.bar i');if(!q)return;
 q.style.width=(D?Math.min(100,c*100/D):0)+'%';osd.querySelector('.bar b').style.width=(D?Math.min(100,avail()*100/D):0)+'%';
 osd.querySelector('.c1').textContent=clock(c);osd.querySelector('.c2').textContent=D?clock(D):'';
 osd.querySelector('.st').textContent=j?j.etape+'  ·  regardable jusqu\'à '+clock(avail()):'';osd.querySelector('.wt').style.display=S.P.wait?'block':'none'}
function osdShow(){if(!osd)return;osd.className='';bar();clearTimeout(S.oT);S.oT=setTimeout(function(){if(S.mode=='play'&&!V().paused&&!(S.P&&S.P.wait))osd.className='h'},4000)}
function seek(dir){var v=V(),a=avail(),c=v.currentTime||0,t=Math.max(0,Math.min(c+dir*10,Math.max(0,a-4)));if(t<a-4&&(v.duration||0)<t+2&&S.P){load_(t);return}try{v.currentTime=t}catch(e){}osdShow()}
function keyPlay(k,BK){var v=V();if(BK||k==413){stopP();return}
 if(k==13||k==415||k==19||k==10252){if(v.paused){try{var p=v.play();if(p&&p.catch)p.catch(function(){})}catch(e){}}else v.pause();osdShow();return}
 if(k==37||k==412){seek(-1);return}if(k==39||k==417){seek(1);return}osdShow()}
/* fin de la playlist alors que la suite se télécharge : attente puis reprise au même endroit */
V().addEventListener('ended',function(){if(S.mode!='play'||!S.P)return;var j=find(S.P.job);if(j&&j.etat=='ok'&&j.jid){toJf(j,0);return}
 if(j&&run(j)){S.P.wait=1;S.P.t=V().currentTime||S.P.t;osdShow();S.tm=0}else stopP()});
V().addEventListener('waiting',function(){if(S.mode=='play')osdShow()});
/* touches : avant les autres écrans quand la fiche ou le lecteur est ouvert */
window.addEventListener('keydown',function(e){if(!S.on)return;var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);
 e.stopImmediatePropagation();if(e.preventDefault)e.preventDefault();if(S.mode=='play')keyPlay(k,BK);else if(S.mode=='det')keyDet(k,BK)},true);
return {rows:rows,load:load,openDet:openDet,get on(){return S.on},S:S}})();
