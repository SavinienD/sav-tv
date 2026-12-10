/* Sav TV — Guide TV façon Apple TV (savtv_guide) : grille chaînes x heures (lignes virtualisées), rangée « Ce soir à la télé »
   de l'accueil, rappels du foyer (OK long sur un programme à venir -> bandeau « Regarder » à l'heure dite).
   Données : relais /guide2/... (guide2.py). ES5 strict ; animations transform/opacity ; ~110 éléments DOM visibles au plus. */
var GUIDE2=(function(){
'use strict';
var RL=UI.RL,esc=UI.esc,X0=430,GW=1410,VM=150,PXM=GW/VM,Y0=388,RH=96,NV=7,BLK=10800,MINV=10800;
var S={on:false,zone:'rows',pill:0,list:[],byNum:{},P:{},blk:{},pend:{},r:0,top:0,vt0:0,ft:0,fp:null,rows:{},det:{},rap:[],rapK:{},shown:{},ce:null,ceT:0,ceP:false,openMs:0,okDown:0,okLast:0,nb:'',nbT:0,dT:0};
var root,hd,rowsEl,ruler,nowL,pills,clk,bn,bnF=0,bnR=null,bnT=0,t0=0,okT=0;
function now(){return Date.now()/1000}
function f30(t){return t-t%1800}
function hm(t){var d=new Date(t*1000);return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}
function dur(a,b){var m=Math.round((b-a)/60);return m>=60?Math.floor(m/60)+' h'+(m%60?' '+('0'+m%60).slice(-2):''):m+' min'}
function tr(e,x,y){var v='translate3d('+x+'px,'+y+'px,0)';e.style.webkitTransform=v;e.style.transform=v}
function logo(c,w,h){return c&&c.l?RL+'img?m=contain&w='+w+'&h='+h+'&u='+encodeURIComponent(c.l):''}
function getJ(u,cb,to){var x=new XMLHttpRequest();x.open('GET',RL+u);x.timeout=to||20000;x.onload=function(){var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}cb(d)};x.onerror=x.ontimeout=function(){cb(null)};x.send()}
function css(){var s=document.createElement('style');s.textContent=
'#g2{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;z-index:66;overflow:hidden;background:#0b0b10;color:#fff;font-family:Inter,Helvetica,Arial,sans-serif}'+
'#g2 .hg{position:absolute;left:0;top:0;width:1920px;height:380px;background:-webkit-linear-gradient(top,#1b1b26,#0b0b10);background:linear-gradient(#1b1b26,#0b0b10)}'+
'#g2 .im{position:absolute;right:80px;top:52px;width:448px;height:252px;border-radius:18px;background:#1f1f2a center/cover no-repeat;opacity:0;-webkit-transition:opacity .3s;transition:opacity .3s}#g2 .im.v{opacity:1}'+
'#g2 .kk{position:absolute;left:84px;top:56px;width:1240px;font-size:24px;font-weight:700;color:rgba(255,255,255,.6);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#g2 .tt{position:absolute;left:82px;top:92px;width:1240px;font-size:54px;font-weight:800;letter-spacing:-1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#g2 .mm{position:absolute;left:84px;top:166px;width:1240px;font-size:26px;font-weight:600;color:rgba(255,255,255,.78);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#g2 .ds{position:absolute;left:84px;top:208px;width:1180px;height:68px;font-size:23px;line-height:34px;color:rgba(255,255,255,.6);overflow:hidden}'+
'#g2 .clk{position:absolute;right:560px;top:52px;font-size:28px;font-weight:600;color:rgba(255,255,255,.85)}'+
'#g2 .pl{position:absolute;left:80px;top:318px;height:48px;white-space:nowrap}'+
'#g2 .pl div{display:inline-block;height:48px;line-height:48px;padding:0 18px;margin-right:8px;border-radius:24px;font-size:22px;font-weight:700;background:rgba(255,255,255,.1);color:rgba(255,255,255,.75)}'+
'#g2 .pl div.cu{background:rgba(255,255,255,.22);color:#fff}#g2 .pl div.f{background:#fff;color:#111}'+
'#g2 .ru{position:absolute;left:'+X0+'px;top:330px;width:'+GW+'px;height:40px}'+
'#g2 .ru div{position:absolute;top:0;font-size:22px;font-weight:700;color:rgba(255,255,255,.55);white-space:nowrap}'+
'#g2 .vp{position:absolute;left:0;top:'+Y0+'px;width:1920px;height:'+(1080-Y0)+'px;overflow:hidden}'+
'#g2 .rs{position:absolute;left:0;top:0;width:1920px;-webkit-transition:-webkit-transform .18s ease-out;transition:transform .18s ease-out}'+
'#g2 .r{position:absolute;left:0;width:1920px;height:'+RH+'px}'+
'#g2 .c{position:absolute;left:80px;top:4px;width:'+(X0-100)+'px;height:'+(RH-12)+'px;border-radius:14px;background:#16161e}'+
'#g2 .c:before{content:attr(data-n);position:absolute;left:18px;top:0;line-height:'+(RH-12)+'px;font-size:24px;font-weight:700;color:rgba(255,255,255,.5)}'+
'#g2 .c:after{content:attr(data-t);position:absolute;left:96px;right:12px;top:0;line-height:'+(RH-12)+'px;font-size:22px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.8)}'+
'#g2 .c.lg:after{content:""}#g2 .c img{position:absolute;left:96px;top:9px;width:150px;height:'+(RH-30)+'px;border-radius:10px;background:#fff}#g2 .r.cur .c{background:#2a2a36}'+
'#g2 .p{position:absolute;top:4px;height:'+(RH-12)+'px;padding:12px 16px 0;border-radius:14px;background:#1c1c25;font-size:25px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.92)}'+
'#g2 .p:after{content:attr(data-h);position:absolute;left:16px;top:50px;font-size:20px;font-weight:600;color:rgba(255,255,255,.5)}'+
'#g2 .p.n{background:#2a2a36}#g2 .p.o{color:rgba(255,255,255,.45)}#g2 .p.z{padding:0;font-size:0}'+
'#g2 .p.b:before{content:"";position:absolute;right:14px;top:14px;width:12px;height:12px;border-radius:6px;background:#FF4F6E}'+
'#g2 .p.f{background:#fff;color:#111}#g2 .p.f:after{color:rgba(0,0,0,.55)}'+
'#g2 .nl{position:absolute;top:'+(Y0-14)+'px;width:3px;height:'+(1080-Y0+14)+'px;margin-left:-1px;background:#FF4F6E;opacity:.9}'+
'#g2 .nb{position:absolute;right:80px;top:300px;font-size:48px;font-weight:800;display:none}'+
'#g2bn{position:fixed;right:64px;bottom:64px;width:820px;height:210px;border-radius:26px;background:rgba(24,24,32,.96);color:#fff;z-index:9500;display:none;font-family:Inter,Helvetica,Arial,sans-serif;-webkit-box-shadow:0 20px 60px rgba(0,0,0,.6);box-shadow:0 20px 60px rgba(0,0,0,.6)}'+
'#g2bn img{position:absolute;left:28px;top:28px;width:150px;height:84px;border-radius:12px;background:#fff}#g2bn .k{position:absolute;left:204px;top:26px;right:28px;font-size:22px;font-weight:700;color:#FF4F6E;white-space:nowrap}'+
'#g2bn .t{position:absolute;left:204px;top:60px;right:28px;font-size:34px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#g2bn .b{position:absolute;top:130px;height:56px;line-height:56px;padding:0 34px;border-radius:28px;font-size:24px;font-weight:700;background:rgba(255,255,255,.12)}#g2bn .b.f{background:#fff;color:#111}';
document.head.appendChild(s)}
function mk(){css();root=UI.el('div','');root.id='g2';
 root.innerHTML='<div class="hg"></div><div class="im"></div><div class="kk"></div><div class="tt"></div><div class="mm"></div><div class="ds"></div><div class="clk"></div>'+
 '<div class="pl"><div>Maintenant</div><div>Ce soir</div></div><div class="ru"></div><div class="vp"><div class="rs"></div><div class="nl"></div></div><div class="nb"></div>';
 document.body.appendChild(root);hd={im:root.querySelector('.im'),kk:root.querySelector('.kk'),tt:root.querySelector('.tt'),mm:root.querySelector('.mm'),ds:root.querySelector('.ds'),nb:root.querySelector('.nb')};
 rowsEl=root.querySelector('.rs');ruler=root.querySelector('.ru');nowL=root.querySelector('.nl');pills=root.querySelector('.pl').children;clk=root.querySelector('.clk')}
/* ---------- données ---------- */
function setList(L){S.list=L||[];S.byNum={};for(var i=0;i<S.list.length;i++)S.byNum[S.list[i].num]=i}
function lsGet(k){try{var s=localStorage.getItem(k);return s?JSON.parse(s):null}catch(e){return null}}
function lsSet(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
function saveList(L){lsSet('g2_ch',{t:now(),l:L.map(function(c){return [c.num,c.n,c.l||'']})})}
function fetchList(cb){getJ('chaines.json',function(d){if(d&&d.list&&d.list.length){saveList(d.list);if(!S.on||!S.list.length)setList(d.list)}if(cb)cb()})}
/* liste : mémoire -> liste déjà chargée par CHN -> copie locale (rafraîchie en fond) -> serveur */
function loadList(cb){if(S.list.length){cb();return}
 if(window.CHN&&CHN.S&&CHN.S.list&&CHN.S.list.length>100){setList(CHN.S.list);cb();return}
 var C=lsGet('g2_ch');if(C&&C.l&&C.l.length){setList(C.l.map(function(x){return {num:x[0],n:x[1],l:x[2]}}));cb();if(now()-C.t>3600)setTimeout(function(){fetchList()},5000);return}
 fetchList(cb)}
function merge(d){if(!d||!d.p)return;var b=d.b,k,L,P,i,p,s;
 for(k in d.p){L=d.p[k];P=S.P[k]||(S.P[k]=[]);var seen=P.k||(P.k={}),add=0;
  for(i=0;i<L.length;i++){p=L[i];s=b+p[0]*60;if(seen[s])continue;seen[s]=1;P.push([s,s+p[1]*60,p[2],p[3]||'']);add=1}
  if(add)P.sort(function(a,c){return a[0]-c[0]})}}
/* grille par blocs de 3 h ; le bloc en cours est aussi gardé en copie locale (ouverture instantanée au démarrage suivant) */
function need(a,z,cb){var b0=a-a%BLK,miss=[],b,n0=now(),C=null;for(b=b0;b<z;b+=BLK){if((!S.blk[b]||n0-S.blk[b]>1800)&&(C||(C=lsGet('g2_blk')||{}))[b]&&C[b].d&&n0-C[b].t<1800){merge(C[b].d);S.blk[b]=C[b].t}if(!S.blk[b]||n0-S.blk[b]>1800)miss.push(b)}
 if(!miss.length){if(cb)cb();return}var n=miss.length;
 miss.forEach(function(b){if(S.pend[b]){S.pend[b].push(function(){if(--n==0&&cb)cb()});return}S.pend[b]=[];
  getJ('guide2/grid.json?b='+b+'&h=3',function(d){var W=S.pend[b]||[];delete S.pend[b];if(d&&d.p){merge(d);if(d.t){S.blk[b]=now();keep(b,d)}}if(--n==0&&cb)cb();for(var i=0;i<W.length;i++)W[i]()})})}
function keep(b,d){var n=now();if(b+BLK<=n-3600||b>n+4*3600)return;var C=lsGet('g2_blk')||{},k,K=[];for(k in C)if(+k+BLK>n-3600&&+k!=b)K.push(+k);K.sort();var O={};K.slice(-2).forEach(function(x){O[x]=C[x]});O[b]={t:n,d:d};lsSet('g2_blk',O)}
function progsOf(num){return S.P[num]||[]}
function at(num,t){var L=progsOf(num);for(var i=0;i<L.length;i++)if(L[i][0]<=t&&L[i][1]>t)return L[i];return null}
function chAt(i){return S.list[i]}
/* ---------- rendu ---------- */
function cellsHTML(c){var L=progsOf(c.num),h='',a=S.vt0,z=S.vt0+VM*60,n=now(),any=0,i,p,x0,x1;
 for(i=0;i<L.length;i++){p=L[i];if(p[1]<=a||p[0]>=z)continue;any=1;
  x0=X0+Math.max(0,(p[0]-a)/60*PXM);x1=X0+Math.min(GW,(p[1]-a)/60*PXM);var w=Math.round(x1-x0)-8;if(w<6)continue;
  var cl='p'+(p[0]<=n&&p[1]>n?' n':'')+(p[1]<=n?' o':'')+(S.rapK[c.num+'_'+p[0]]?' b':'')+(w<70?' z':'')+(S.fp&&S.fp[0]==p[0]&&S.fc==c.num&&S.zone=='rows'?' f':'');
  h+='<div class="'+cl+'" data-s="'+p[0]+'" data-h="'+(w>150?hm(p[0])+' – '+hm(p[1]):'')+'" style="left:'+Math.round(x0)+'px;width:'+w+'px">'+(w<70?'':esc(p[2]))+'</div>'}
 if(!any)h='<div class="p o'+(S.fc==c.num&&S.zone=='rows'?' f':'')+'" data-s="0" data-h="" style="left:'+X0+'px;width:'+(GW-8)+'px">'+(S.pend[S.vt0-S.vt0%BLK]?'…':'Pas d\'information sur ce programme')+'</div>';
 return h}
function rowEl(i){var R=S.rows[i],c=chAt(i);if(!c)return null;
 if(!R){var e=UI.el('div','r');e.style.top=(i*RH)+'px';var lg=logo(c,150,RH-30);
  e.innerHTML='<div class="c'+(lg?' lg':'')+'" data-n="'+c.num+'" data-t="'+esc(c.n)+'">'+(lg?'<img src="'+esc(lg)+'">':'')+'</div>';
  if(lg)e.firstChild.firstChild.onerror=function(){this.parentNode.className='c';this.style.display='none'};
  R=S.rows[i]={el:e,v:-1};rowsEl.appendChild(e)}
 return R}
function fillRow(i,force){var R=rowEl(i);if(!R)return;var key=S.vt0+'|'+(S.fc==chAt(i).num?S.fp&&S.fp[0]:'')+'|'+S.zone;if(!force&&R.v===key)return;R.v=key;
 var c=R.el.firstChild;while(c.nextSibling)R.el.removeChild(c.nextSibling);R.el.insertAdjacentHTML('beforeend',cellsHTML(chAt(i)));R.el.className='r'+(i==S.r?' cur':'')}
function drawRuler(){var h='',t=S.vt0;for(var k=0;k<=VM/30;k++){var x=Math.round((t+k*1800-S.vt0)/60*PXM);if(x>GW-60)break;h+='<div style="left:'+(x+10)+'px">'+hm(t+k*1800)+'</div>'}ruler.innerHTML=h;nowLine()}
function nowLine(){var x=(now()-S.vt0)/60*PXM;if(x<0||x>GW){nowL.style.display='none';return}nowL.style.display='block';nowL.style.left=Math.round(X0+x)+'px'}
function layout(force){var a=Math.max(0,S.top-1),z=Math.min(S.list.length-1,S.top+NV),i;
 for(var k in S.rows){i=+k;if(i<a||i>z){rowsEl.removeChild(S.rows[k].el);delete S.rows[k]}}
 for(i=a;i<=z;i++)fillRow(i,force);tr(rowsEl,0,-S.top*RH);
 for(var q=0;q<pills.length;q++)pills[q].className=S.zone=='top'&&S.pill==q?'f':(q==S.pill?'cu':'');
 showInfo()}
function evening(){var d=new Date();d.setHours(21,0,0,0);var t=d.getTime()/1000;if(now()>t+2.5*3600)t+=86400;return t}
function showInfo(){var c=chAt(S.r),p=S.fp,n=now();if(!c)return;
 var when=!p?'':(p[0]<=n&&p[1]>n?'En cours':p[1]<=n?'Terminé':(new Date(p[0]*1000).getDate()!=new Date().getDate()?'Demain':'Aujourd\'hui')+' à '+hm(p[0]));
 hd.kk.textContent=c.num+'  '+c.n+(when?'   ·   '+when:'');hd.tt.textContent=p?p[2]:c.n;
 hd.mm.textContent=p?hm(p[0])+' – '+hm(p[1])+'   ·   '+dur(p[0],p[1])+(p[3]?'   ·   '+p[3]:'')+(S.rapK[c.num+'_'+p[0]]?'   ·   Rappel prévu':''):'Pas d\'information sur ce programme';
 hd.ds.textContent='';hd.im.className='im';clearTimeout(S.dT);if(!p)return;var k=c.num+'_'+p[0];
 S.dT=setTimeout(function(){var D=S.det[k];if(D){detail(k,D);return}getJ('guide2/prog.json?num='+c.num+'&s='+p[0],function(d){S.det[k]=d||{};if(S.on)detail(k,S.det[k])})},260)}
function detail(k,D){var c=chAt(S.r);if(!c||!S.fp||k!=c.num+'_'+S.fp[0])return;hd.ds.textContent=D.desc||'';
 if(D.img){var u=RL+'img?m=cover&w=448&h=252&u='+encodeURIComponent(D.img),im=new Image();im.onload=function(){if(S.fp&&k==chAt(S.r).num+'_'+S.fp[0]){hd.im.style.backgroundImage='url('+u+')';hd.im.className='im v'}};im.src=u}}
/* ---------- focus ---------- */
function pick(t){var c=chAt(S.r);S.fc=c?c.num:0;S.fp=c?at(c.num,Math.max(t,S.vt0)):null;if(S.fp||!c)return;var L=progsOf(c.num),z=S.vt0+VM*60;for(var i=0;i<L.length;i++)if(L[i][1]>S.vt0&&L[i][0]<z){S.fp=L[i];return}}
function fit(){var p=S.fp,z=S.vt0+VM*60;if(!p)return false;var o=S.vt0;
 if(p[0]>=z-20*60)S.vt0=f30(p[0])-1800;else if(p[1]<=S.vt0+5*60||(p[0]<S.vt0&&S.ft<S.vt0))S.vt0=Math.max(f30(p[0]),minV());
 if(S.vt0!=o){drawRuler();layout(true);need(S.vt0,S.vt0+(VM+60)*60,function(){if(S.on)layout(true)});return true}return false}
function minV(){return f30(now())-MINV}
function moveV(d){var i=Math.max(0,Math.min(S.list.length-1,S.r+d));if(i==S.r)return;S.r=i;if(S.r<S.top)S.top=S.r;if(S.r>S.top+NV-1)S.top=S.r-NV+1;pick(S.ft);layout(false)}
function shiftV(t){S.vt0=Math.min(Math.max(minV(),t),f30(now())+30*3600);S.ft=S.vt0;drawRuler();pick(S.ft);layout(true);need(S.vt0,S.vt0+(VM+60)*60,function(){if(S.on){pick(S.ft);layout(true)}})}
function moveH(d){var c=chAt(S.r);if(!c)return;var L=progsOf(c.num),p=S.fp,i,q=null;
 if(!p){if(d<0&&S.vt0<=minV())return;shiftV(S.vt0+d*3600);return}
 for(i=0;i<L.length;i++)if(L[i][0]==p[0]){q=L[i+d]||null;break}
 if(q&&d<0&&q[1]<=minV())q=null;
 if(!q){if(d>0&&p[1]>S.vt0+VM*60)shiftV(S.vt0+3600);return}
 S.fp=q;S.ft=d<0?Math.max(q[0],minV()):q[0];if(!fit())layout(true)}
function prime(t){var c=chAt(S.r),L=c?progsOf(c.num):[];for(var i=0;i<L.length;i++)if(L[i][0]>=t-900&&L[i][0]<t+3000&&L[i][1]-L[i][0]>=2100){S.fp=L[i];S.ft=Math.max(L[i][0],S.vt0);return}pick(t)}
function jumpTime(t,num,pr){S.vt0=Math.max(minV(),f30(t)-(t-f30(t)<600?1800:0));S.ft=Math.max(t,S.vt0);if(num!=null&&S.byNum[num]!=null){S.r=S.byNum[num];S.top=Math.max(0,Math.min(S.r-2,S.list.length-NV))}
 var pk=function(){if(pr)prime(t);else pick(S.ft)};drawRuler();pk();layout(true);need(S.vt0,S.vt0+(VM+60)*60,function(){if(S.on){pk();layout(true)}})}
/* ---------- actions ---------- */
function watch(num){close();try{if(window.ATV&&ATV.on)ATV.close()}catch(e){}CHN.open(num)}
function okShort(){var c=chAt(S.r),p=S.fp,n=now();if(!c)return;if(!p||(p[0]<=n+60&&p[1]>n)){watch(c.num);return}
 if(p[1]<=n){UI.toast('Programme terminé — OK sur un programme en cours pour regarder',2500);return}
 UI.toast(S.rapK[c.num+'_'+p[0]]?'Rappel prévu à '+hm(p[0])+' — maintiens OK pour l\'annuler':'Maintiens OK pour être prévenu à '+hm(p[0]),2800)}
function okLong(){var c=chAt(S.r),p=S.fp,n=now();if(!c)return;if(!p||p[0]<=n+60){okShort();return}var k=c.num+'_'+p[0],on=!S.rapK[k];
 if(on)S.rapK[k]=1;else delete S.rapK[k];fillRow(S.r,true);showInfo();
 UI.toast(on?'Rappel enregistré : '+hm(p[0])+' · '+esc(c.n)+' — '+esc(p[2]):'Rappel annulé',3000);
 getJ('guide2/rappels/'+(on?'ajouter?num='+c.num+'&s='+p[0]+'&e='+p[1]+'&t='+encodeURIComponent(p[2])+'&n='+encodeURIComponent(c.n):'retirer?num='+c.num+'&s='+p[0]),function(L){if(L&&L.length!==undefined)setRap(L);else UI.toast('Rappel non enregistré (serveur injoignable)',3000)})}
function setRap(L){S.rap=L||[];S.rapK={};for(var i=0;i<S.rap.length;i++)S.rapK[S.rap[i].num+'_'+S.rap[i].s]=1;if(S.on)layout(true)}
function syncRap(){getJ('guide2/rappels.json',function(L){if(L&&L.length!==undefined)setRap(L)})}
/* ---------- bandeau de rappel (par-dessus tout) ---------- */
function checkRap(){if(bn&&bn.style.display=='block')return;var n=now();
 for(var i=0;i<S.rap.length;i++){var r=S.rap[i];if(n>=r.s-60&&n<r.e&&!S.shown[r.k]){S.shown[r.k]=1;showBn(r);return}}}
function showBn(r){if(!bn){if(!root)css();bn=UI.el('div','');bn.id='g2bn';document.body.appendChild(bn)}bnR=r;bnF=0;var c=S.list[S.byNum[r.num]]||{l:''};
 bn.innerHTML=(c.l?'<img src="'+esc(logo(c,150,84))+'">':'')+'<div class="k">RAPPEL · '+hm(r.s)+' · '+esc(r.num+' '+r.n)+'</div><div class="t">'+esc(r.t)+'</div><div class="b f" style="left:204px">Regarder</div><div class="b" style="left:420px">Plus tard</div>';
 bn.style.display='block';clearTimeout(bnT);bnT=setTimeout(hideBn,60000);
 getJ('guide2/rappels/retirer?num='+r.num+'&s='+r.s,function(L){if(L&&L.length!==undefined)setRap(L)})}
function hideBn(){if(bn)bn.style.display='none';bnR=null;clearTimeout(bnT)}
function bnFocus(i){bnF=i;var B=bn.querySelectorAll('.b');B[0].className='b'+(i==0?' f':'');B[1].className='b'+(i==1?' f':'')}
document.addEventListener('keydown',function(e){if(!bnR||!bn||bn.style.display!='block')return;var k=e.keyCode,used=true;
 if(k==37)bnFocus(0);else if(k==39)bnFocus(1);else if(k==13||k==65376){var r=bnR;hideBn();if(bnF==0){closeAll();CHN.open(r.num)}}else if(k==10009||k==461||k==8||k==27)hideBn();else used=false;
 if(used){e.stopImmediatePropagation();e.preventDefault()}},true);
function closeAll(){['FOYER','MUS','JF','SRCH','FLM','TWA','SYS','ATV','YTV','GUIDE2'].forEach(function(n){var O=window[n];try{if(O&&O.on&&O.close)O.close()}catch(e){}})}
document.addEventListener('keyup',function(e){if(!S.on||(e.keyCode!=13&&e.keyCode!=65376)||!S.okDown)return;clearTimeout(okT);S.okDown=0;if(S.zone=='rows')okShort()},true);
/* ---------- touches ---------- */
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);if(BK&&e.preventDefault)e.preventDefault();if(e.preventDefault&&k>=37&&k<=40)e.preventDefault();
 if(k>=48&&k<=57&&S.zone=='rows'){S.nb=(S.nb+(k-48)).slice(-3);hd.nb.textContent=S.nb;hd.nb.style.display='block';clearTimeout(S.nbT);S.nbT=setTimeout(function(){var i=S.byNum[+S.nb];hd.nb.style.display='none';S.nb='';if(i!=null){S.r=i;S.top=Math.max(0,Math.min(i-2,S.list.length-NV));pick(S.ft);layout(false)}else UI.toast('Chaîne introuvable',2000)},1200);return}
 if(S.zone=='top'){if(k==37&&S.pill>0){S.pill--;layout(false)}else if(k==39&&S.pill<pills.length-1){S.pill++;layout(false)}else if(k==40){S.zone='rows';layout(true)}else if(k==13||k==65376){S.zone='rows';jumpTime(S.pill==0?now():evening(),null,S.pill==1)}else if(BK){close();ATV.open()}return}
 if(k==13||k==65376){var tn=Date.now(),rep=e.repeat||tn-S.okLast<300;S.okLast=tn;if(!rep&&!S.okDown){S.okDown=tn;S.okLong=false;clearTimeout(okT);okT=setTimeout(function(){if(S.okDown){S.okDown=0;okLong()}},650)}return}
 if(k==38){if(S.r==0){S.zone='top';layout(true)}else moveV(-1)}else if(k==40)moveV(1);else if(k==37)moveH(-1);else if(k==39)moveH(1);
 else if(k==427||k==33)moveV(-NV);else if(k==428||k==34)moveV(NV);else if(BK){S.zone='top';layout(true)}}
/* ---------- ouverture ---------- */
function pnow(){return window.performance&&performance.now?performance.now():Date.now()}
function open(o){try{if(window.YTV&&YTV.on&&YTV.close)YTV.close()}catch(e_y){}t0=pnow();S.openMs=0;S.tm={};if(!root)mk();S.on=true;root.style.display='block';S.zone='rows';
 try{UI.showTop(false)}catch(e){}try{var v=document.getElementById('v');if(v&&v.src&&!(window.CHN&&CHN.on)){v.pause()}}catch(e){}
 var tick=function(){var d=new Date();clk.textContent=('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2);if(S.on&&S.list.length)nowLine()};tick();clearInterval(S.ck);S.ck=setInterval(tick,30000);
 var t=o&&o.t?o.t:now(),vt=Math.max(minV(),f30(t)-(t-f30(t)<600?1800:0)),wait=2,ready=false;
 /* liste des chaînes et grille demandées en parallèle ; 1er rendu dès la liste, rendu complet dès la grille */
 function fin(){if(--wait||!S.on)return;if(!S.list.length){hd.tt.textContent='Guide indisponible — serveur injoignable';return}if(!ready)first();pick(S.ft);layout(true);
  requestAnimationFrame(function(){requestAnimationFrame(function(){if(!S.openMs)S.openMs=Math.round(pnow()-t0)})});need(S.vt0+(VM+60)*60,S.vt0+(VM+240)*60)}
 function first(){ready=true;var num=o&&o.num!=null?o.num:+localStorage.getItem('chnum')||1;if(S.byNum[num]==null)num=S.list[0].num;S.pill=o&&o.t&&o.t>now()+3600?1:0;
  S.r=S.byNum[num];S.top=Math.max(0,Math.min(S.r-2,S.list.length-NV));S.vt0=vt;S.ft=Math.max(t,S.vt0);
  pills[1].textContent=evening()-now()>12*3600?'Demain soir':'Ce soir';drawRuler();pick(S.ft);layout(true)}
 loadList(function(){S.tm.list=Math.round(pnow()-t0);if(S.on&&S.list.length&&wait==2)first();fin()});
 need(vt,vt+(VM+60)*60,function(){S.tm.grid=Math.round(pnow()-t0);fin()})}
function close(){S.on=false;clearInterval(S.ck);S.okDown=0;clearTimeout(okT);if(root)root.style.display='none'}
/* ---------- rangée « Ce soir à la télé » de l'accueil (ATV) ---------- */
function atvRow(R){var n=now();if(!S.ceP&&(!S.ce||n-S.ceT>600)){S.ceP=true;getJ('guide2/cesoir.json',function(d){S.ceP=false;if(d&&d.items){S.ce=d;S.ceT=now();try{if(window.ATV&&ATV.on)ATV.render()}catch(e){}}})}
 var d=S.ce;if(!d||!d.items||!d.items.length)return R;
 R.push({t:d.j?'Demain soir à la télé':'Ce soir à la télé',items:d.items.map(function(x){var live=x.s<=n&&x.e>n;
  return {kind:'live',kk:(live?'En cours':d.j?'Demain soir':'Ce soir')+' · '+x.num+' '+x.n+' · '+hm(x.s),t:x.t,m:hm(x.s)+' – '+hm(x.e)+(x.cat?'   ·   '+x.cat:'')+'   ·   '+dur(x.s,x.e),s:x.s,e:x.e,img:x.img,logo:x.l,col:x.col,bd:x.img,lab:hm(x.s)+' · '+x.n+' — '+x.t,
   go:function(){try{ATV.close()}catch(e){}if(x.s<=now()&&x.e>now())CHN.open(x.num);else open({num:x.num,t:x.s})}}})});return R}
/* au démarrage : rappels du foyer, contrôle toutes les 15 s, resynchronisation toutes les 5 min ; liste + grille préchargées */
setTimeout(function(){syncRap();setInterval(checkRap,15000);setInterval(syncRap,300000)},4000);
setTimeout(function(){loadList(function(){var t=now();need(f30(t)-MINV,f30(t)+(VM+60)*60)})},7000);
return {open:open,close:close,key:key,atvRow:atvRow,syncRap:syncRap,checkRap:checkRap,showBn:showBn,get on(){return S.on},S:S}})();
