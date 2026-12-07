/* Sav TV : variantes A/B de performance de l'accueil (savtv_perf). ES5 strict (Tizen 3 / Chromium 47).
   Les drapeaux viennent du relais (GET /perf_flags.json = tv-relais/perf_flags.json, relu toutes les 60 s) : pas de réinstallation.
   Défaut = A (aucun drapeau, aucun changement visuel). Chaque drapeau pose une classe pf-<drapeau> sur <html>.
   Drapeaux : nosh (ombre, reflet, ombre du logo), nobd (fond d'écran masqué), lay (fond, dégradé et texte sur calques à part),
              notr (aucune transition dans l'accueil), lzpre (vignette insérée une fois chargée), lzidle (vignettes chargées à l'arrêt seulement),
              nowc (rangées et bandeaux sans will-change permanent), noscale (carte choisie non agrandie), noclip (coins carrés, sans découpe arrondie).
   Télémétrie : la ligne « fps TV accueil » reçoit « v=<variante> » (ui.js) ; en plus une ligne « tv: perf accueil TV|PC » par fenêtre de navigation
   (images > 50 ms et > 100 ms, et ce qui a changé dans l'accueil juste avant chacune). */
var PERF=(function(){
'use strict';
var ALL=['nosh','nobd','lay','notr','lzpre','lzidle','nowc','noscale','noclip'];
var PRE={A:[],B:['nobd'],C:['lay'],D:['nosh'],E:['notr'],F:['lzpre','lzidle'],G:['lay','nosh','lzpre','lzidle'],H:['nobd','nosh','notr','lzpre','lzidle'],I:['nowc'],J:['noscale','noclip']};
var P={v:'A',f:[],on:{},PRE:PRE,ALL:ALL,last:''},QUI=/Tizen/.test(navigator.userAgent)?'TV':'PC';
function base(){try{if(window.UI&&UI.RL)return UI.RL}catch(e){}try{var s=localStorage.getItem('savtv_server');if(s)return s}catch(e){}
 return /^https?:/.test(location.protocol)?location.protocol+'//'+location.host+'/':'http://__SAVTV_SERVER__/'}
function css(){if(document.getElementById('perfcss'))return;var s=document.createElement('style');s.id='perfcss';s.textContent=
 'html.pf-nosh #atv .cd.f .sh,html.pf-nosh #atv .cd.f .sn{display:none!important}html.pf-nosh #atv .chip{box-shadow:none!important}'+
 'html.pf-nobd #atv img.bd{display:none!important}'+
 'html.pf-lay #atv img.bd,html.pf-lay #atv .gr,html.pf-lay #atv .info{-webkit-transform:translateZ(0);transform:translateZ(0)}'+
 'html.pf-notr #atv,html.pf-notr #atv *{-webkit-transition:none!important;transition:none!important}'+
 'html.pf-nowc #atv .page,html.pf-nowc #atv .strip{will-change:auto!important}'+
 'html.pf-noscale #atv .cd.f .in{-webkit-transform:none!important;transform:none!important}'+
 'html.pf-noclip #atv .cd .bx,html.pf-noclip #atv .cd .sn{border-radius:0!important}';
 (document.head||document.documentElement).appendChild(s)}
function apply(j){var v=j&&typeof j.v=='string'?j.v.slice(0,12):'A',f=j&&j.flags&&j.flags.length!==undefined?j.flags:(PRE[v]||[]),on={},k=[],i;
 for(i=0;i<f.length;i++)if(ALL.indexOf(f[i])>=0&&!on[f[i]]){on[f[i]]=1;k.push(f[i])}
 var key=v+'|'+k.join(',');if(key==P.last)return;P.last=key;P.v=v;P.f=k;P.on=on;css();
 var h=document.documentElement,c=(' '+h.className+' ').replace(/ pf-[a-z]+/g,' ');for(i=0;i<k.length;i++)c+=' pf-'+k[i];
 h.className=c.replace(/^\s+|\s+$/g,'').replace(/\s+/g,' ');log('perf variante '+QUI+' v='+v+' f='+(k.join(',')||'-'))}
function log(t){try{var x=new XMLHttpRequest();x.open('GET',base()+'log/'+encodeURIComponent(t));x.send()}catch(e){}}
function poll(){try{var x=new XMLHttpRequest();x.open('GET',base()+'perf_flags.json');x.timeout=8000;
 x.onload=function(){var j=null;if(x.status==200)try{j=JSON.parse(x.responseText)}catch(e){}if(j)apply(j)};x.send()}catch(e){}}
/* ---------- télémétrie : images lentes et leur contexte ---------- */
var W={on:false,last:0,prev:0,n:0,l50:0,l100:0,worst:0,tags:{},cause:{}},mo=null;
function tag(t){W.tags[t]=1}
function watch(){if(mo||!window.MutationObserver)return;var a=document.getElementById('atv');if(!a)return;
 mo=new MutationObserver(function(L){if(!W.on)return;for(var i=0;i<L.length;i++){var m=L[i],t=m.target;
  if(m.type=='attributes'){if(m.oldValue===t.getAttribute(m.attributeName))continue;
   if(t.tagName=='IMG'&&/\bbd\b/.test(t.className))tag(m.attributeName=='src'?'bdsrc':'bd');else if(/\bcd\b/.test(t.className))tag('focus');else if(t.id=='atv')tag('deep');else if(/\btab\b/.test(t.className))tag('tab')}
  else if(m.type=='childList'){if(m.removedNodes.length>3)tag('render');for(var j=0;j<m.addedNodes.length;j++){var n=m.addedNodes[j];
   if(n.nodeType!=1)tag('txt');else if(n.tagName=='IMG')tag('lz');else if(/\bcd\b/.test(n.className))tag('card');else if(/\brow\b/.test(n.className))tag('row')}}
  else tag('txt')}});
 mo.observe(a,{subtree:true,childList:true,attributes:true,attributeOldValue:true,attributeFilter:['class','src'],characterData:true})}
function frame(ts){if(!W.on)return;if(W.prev){var g=ts-W.prev;if(g>W.worst)W.worst=g;
  if(g>50){W.l50++;if(g>100)W.l100++;var any=0;for(var t in W.tags){W.cause[t]=(W.cause[t]||0)+1;any=1}if(!any)W.cause['?']=(W.cause['?']||0)+1}}
 W.tags={};W.prev=ts;W.n++;
 if(ts-W.last>1200){W.on=false;if(W.n>5){var c=[];for(var q in W.cause)c.push(q+':'+W.cause[q]);
  log('perf accueil '+QUI+' v='+P.v+' f='+(P.f.join(',')||'-')+' img='+W.n+' lent50='+W.l50+' lent100='+W.l100+' pire='+Math.round(W.worst)+'ms causes='+(c.join(',')||'-'))}return}
 requestAnimationFrame(frame)}
document.addEventListener('keydown',function(){if(!(window.ATV&&ATV.on))return;watch();var now=window.performance?performance.now():Date.now();W.last=now;tag('key');
 if(!W.on){W.on=true;W.prev=0;W.n=0;W.l50=0;W.l100=0;W.worst=0;W.cause={};requestAnimationFrame(frame)}},true);
/* relu au démarrage puis toutes les 60 s, seulement sur l'accueil (qui interroge déjà home.json) : ne change rien à l'activité « télé » vue par le relais */
setTimeout(poll,300);setInterval(function(){if(!document.hidden&&window.ATV&&ATV.on)poll()},60000);
P.apply=apply;P.poll=poll;
return P})();
