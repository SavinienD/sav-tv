/* Sav TV — après une mise à jour du serveur, l'appli se recharge toute seule : champ rel de /version, lu au plus toutes les 5 min.
   Seulement sur les menus (aucun lecteur ni son, aucune saisie, télécommande au repos depuis 20 s), sinon dès le retour aux menus. ES5. */
var MAJ=(function(){
var P=300000,IDLE=20000,GAP=600000,SCR=['GUIDE2','FOYER','RPL','SRCH','DL','JF','MUS','AIDE','FLM','CHN','TWA','YTV','YTM','TELEC'];
function now(){return new Date().getTime()}
var S={rel:'',want:'',t:0,k:now(),busy:false};
function on(o){try{return !!(o&&o.on)}catch(e){return false}}
function poll(){var n=now();if(S.busy||n-S.t<P)return;S.t=n;S.busy=true;var x=new XMLHttpRequest();
 function done(v){S.busy=false;if(!v||!v.rel)return;if(!S.rel)S.rel=v.rel;else if(v.rel!=S.rel)S.want=v.rel}
 try{x.open('GET',UI.RL+'version?maj=1');x.timeout=10000;x.onload=function(){var v=null;try{if(x.status==200)v=JSON.parse(x.responseText)}catch(e){}done(v)};x.onerror=x.ontimeout=function(){done(null)};x.send()}catch(e){done(null)}}
function playing(){var L=document.querySelectorAll('video,audio');
 for(var i=0;i<L.length;i++){var m=L[i];if((m.currentSrc||m.getAttribute('src'))&&!m.paused&&!m.ended)return true}
 try{if(window.LECT&&LECT.L&&LECT.L.act)return true}catch(e){}
 try{if(window.YTV&&YTV.P&&YTV.P().on)return true}catch(e){}
 try{if(window.YTM&&YTM.P&&YTM.P().on)return true}catch(e){}
 return false}
function menus(){if(!on(window.ATV)&&!on(window.SYS))return false;
 for(var i=0;i<SCR.length;i++)if(on(window[SCR[i]]))return false;
 var a=document.activeElement;if(document.getElementById('srvset')||(a&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)))return false;
 return !playing()&&now()-S.k>=IDLE}
function tick(){poll();if(!S.want||!menus())return;var l=0;try{l=+localStorage.getItem('savtv_maj_t')||0}catch(e){}
 if(Math.abs(now()-l)<GAP)return;   /* jamais deux rechargements en 10 min */
 try{localStorage.setItem('savtv_maj_t',String(now()))}catch(e){}S.want='';location.reload()}
document.addEventListener('keydown',function(){S.k=now()},true);
setTimeout(tick,15000);setInterval(tick,5000);
return {S:S,menus:menus,tick:tick}})();
