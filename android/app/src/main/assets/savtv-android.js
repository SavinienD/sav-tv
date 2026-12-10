/* Sav TV — adaptateur Android TV.
   Injecté par l'APK (fr.savinien.savtv) AVANT les scripts de la page : la même appli web que sur la Samsung (Tizen)
   tourne sans modification. Fournit :
   - un objet `tizen` minimal (touches, lancement d'applis Android, infos réseau) ;
   - le blocage des commandes du relais qui pilotent la télé SAMSUNG (st/, key/, sleep/, launch/) ;
   - la lecture vidéo : lecteur natif ExoPlayer sous la page (mode « exo »), hls.js (« hlsjs ») ou <video> de la WebView (« web ») ;
   - RETOUR (10009), CH+/CH- (427/428), lecture/pause (10252…) et touches de couleur aux codes Tizen. */
(function(){
'use strict';
if(window.__SAVTV_ANDROID)return;
var B=window.SavTVAndroid;if(!B)return;
var CFG={};try{CFG=JSON.parse(B.config())||{}}catch(e){}
var MODE=CFG.player||'exo';
window.__SAVTV_ANDROID=true;window.SAVTV_PLATFORM='androidtv';
window.SAVTV_ANDROID={version:CFG.version||'',player:MODE,server:CFG.server||'',settings:function(){B.settings()},exit:function(){B.exit()}};
function later(f){setTimeout(f,0)}
function log(t){try{B.log(String(t))}catch(e){}}

/* ---------- touches : noms Tizen -> codes Tizen ---------- */
var KEYS={ColorF0Red:403,ColorF1Green:404,ColorF2Yellow:405,ColorF3Blue:406,ChannelUp:427,ChannelDown:428,ChannelList:10073,PreviousChannel:10190,
 Info:457,Tools:10135,Source:10072,Menu:18,Guide:458,Caption:10221,Search:10225,'E-Manual':10146,'3D':10199,PictureSize:10140,Teletext:10200,
 MediaPlayPause:10252,MediaPlay:415,MediaPause:19,MediaStop:413,MediaFastForward:417,MediaRewind:412,MediaTrackNext:10233,MediaTrackPrevious:10232,MediaRecord:416,
 Minus:189,Exit:10182};
for(var d=0;d<10;d++)KEYS[String(d)]=48+d;
function keyObj(n){return KEYS[n]!=null?{name:n,code:KEYS[n]}:null}

/* ---------- applis : identifiants Tizen utilisés par l'appli web -> paquets Android ---------- */
/* YouTube : SmartTube (sans pub) d'abord, puis YouTube Google TV, puis YouTube mobile */
var YT=['org.smarttube.stable','org.smarttube.beta','com.liskovsoft.smarttubetv','com.liskovsoft.smarttubetv.beta','com.teamsmart.videomanager.tv',
 'com.google.android.youtube.tv','com.google.android.youtube.googletv','com.google.android.youtube'];
var PKG={
 'xvvl3S1TT1.TizenTubeStandalone':YT,
 '9Ur5IzDKqV.TizenYouTube':YT,
 'RN1MCdNq8t.Netflix':['com.netflix.ninja'],
 'Y6A54cEa22.AppleTV':['com.apple.atve.androidtv.appletv'],
 'org.tizen.ignition':['com.amazon.amazonvideo.livingroom'],
 'MCmYXNxgcu.DisneyPlus':['com.disney.disneyplus'],
 'aLlph042JZ.arte':['tv.arte.plus7'],
 '3201606009684':['com.spotify.tv.android'],
 '3201608010191':['deezer.android.tv'],
 'pluto':['tv.pluto.android'],
 'ytmusic':['com.google.android.youtube.tvmusic','com.google.android.apps.youtube.music'],
 'tv.twitch.android.app':['tv.twitch.android.app','tv.twitch.android.viewer']};
/* identifiants numériques Samsung (Smart Hub) */
var SAM={'111299001912':'9Ur5IzDKqV.TizenYouTube','3201907018807':'RN1MCdNq8t.Netflix','11101200001':'RN1MCdNq8t.Netflix','3201910019365':'org.tizen.ignition',
 '3201512006785':'org.tizen.ignition','3201901017640':'MCmYXNxgcu.DisneyPlus','3201807016597':'Y6A54cEa22.AppleTV','3201808016802':'pluto'};
for(var sid in SAM)PKG[sid]=PKG[SAM[sid]];
/* repli par nom de marque dans l'identifiant (ex. « xxxx.TizenYouTube ») */
var KW=[[/youtube ?music|ytmusic/i,'ytmusic'],[/tizentube/i,'xvvl3S1TT1.TizenTubeStandalone'],[/youtube/i,'9Ur5IzDKqV.TizenYouTube'],[/netflix/i,'RN1MCdNq8t.Netflix'],
 [/disney/i,'MCmYXNxgcu.DisneyPlus'],[/prime|amazon|ignition/i,'org.tizen.ignition'],[/apple ?tv/i,'Y6A54cEa22.AppleTV'],[/arte/i,'aLlph042JZ.arte'],[/spotify/i,'3201606009684'],
 [/deezer/i,'3201608010191'],[/pluto/i,'pluto'],[/twitch/i,'tv.twitch.android.app'],[/plex/i,'com.plexapp.android'],[/canal/i,'com.canal.android.canal'],[/molotov/i,'tv.molotov.app']];
function isPkg(p){return /^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$/.test(String(p))}
/* utilitaires système TCL / Google sans intérêt dans la rangée « Applications » */
var HIDEAPPS=/^(com\.tcl\.(guard|smartalexa|ocean\.instructions|magiconnectfree|suspension|exhibit|t_solo|dashboard|partnercustomizer)|ar\.com\.flow|com\.mercadolibre\.|com\.google\.android\.play\.games)/;
function pkgs(id){id=String(id);var ext=window.SAVTV_ANDROID_PKG&&window.SAVTV_ANDROID_PKG[id];if(ext)return [].concat(ext);
 if(PKG[id])return PKG[id];if(isPkg(id))return [id];
 for(var i=0;i<KW.length;i++)if(KW[i][0].test(id))return PKG[KW[i][1]]||[KW[i][1]];
 return []}
function launch(id){var L=pkgs(id);for(var i=0;i<L.length;i++){try{if(B.launch(L[i]))return true}catch(e){}}return false}
function store(id){var p=pkgs(id)[0];if(!p||!isPkg(p))return false;try{return !!B.store(p)}catch(e){return false}}
function AppCtl(op,uri,mime,cat,data){this.operation=op;this.uri=uri;this.mime=mime;this.category=cat;this.data=data||[]}
function AppCtlData(key,value){this.key=key;this.value=value}
var tz={
 tvinputdevice:{getSupportedKeys:function(){var o=[];for(var n in KEYS)o.push(keyObj(n));return o},getKey:keyObj,
  registerKey:function(){},unregisterKey:function(){},registerKeyBatch:function(a,ok){if(ok)later(ok)},unregisterKeyBatch:function(a,ok){if(ok)later(ok)}},
 application:{
  getAppsInfo:function(ok,err){later(function(){var L=[];try{L=JSON.parse(B.apps())}catch(e){if(err)err(e);return}
   L=L.filter(function(a){return !HIDEAPPS.test(a.id)});
   ok(L.map(function(a){return {id:a.id,name:a.name,iconPath:'https://appassets.androidplatform.net/icon/'+encodeURIComponent(a.id)+'.png',show:true,version:a.v||''}}))})},
  launch:function(id,ok,err){if(launch(id)){if(ok)later(ok)}else{log('appli introuvable : '+id+' -> '+pkgs(id).join(','));if(!store(id)){try{B.toast('Application indisponible sur cette télé')}catch(e){}}if(err)later(function(){err({name:'NotFoundError',message:String(id)})})}},
  launchAppControl:function(ac,appId,ok,err){var id=appId,D=ac&&ac.data||[];for(var i=0;i<D.length;i++)if(D[i].key=='widget_id'&&D[i].value&&D[i].value.length)id=D[i].value[0];
   if(launch(id)||store(id)){if(ok)later(ok)}else if(err)later(function(){err({name:'NotFoundError',message:String(id)})})},
  getCurrentApplication:function(){return {appInfo:{id:'SavTVlive1.savtv',name:'Sav TV',packageId:'SavTVlive1'},exit:function(){B.exit()},hide:function(){B.background()}}}},
 ApplicationControl:AppCtl,ApplicationControlData:AppCtlData,
 systeminfo:{getPropertyValue:function(p,ok,err){later(function(){var n={};try{n=JSON.parse(B.net())}catch(e){}
  if(!n.ip){if(err)err({name:'NotSupportedError'});return}
  ok({ssid:n.ssid||(n.type=='ethernet'?'Ethernet':'réseau local'),ipAddress:n.ip,signalStrength:n.signal!=null?n.signal:1,status:'ON',ipMode:'DHCP'})})},
  getCapability:function(){return null}}};
if(!window.tizen)window.tizen=tz;

/* ---------- relais : ne jamais piloter la télé Samsung depuis cette télé ---------- */
var XO=XMLHttpRequest.prototype.open,XS=XMLHttpRequest.prototype.send;
var SAMSUNG=/^\/(st|key|sleep|launch)(\/|$)/;
function blockedUrl(u){try{var a=new URL(String(u),location.href);return a.host==location.host&&SAMSUNG.test(a.pathname)}catch(e){return false}}
XMLHttpRequest.prototype.open=function(m,u){this.__savBlk=blockedUrl(u);if(this.__savBlk)log('bloqué (télé Samsung) : '+u);return XO.apply(this,arguments)};
XMLHttpRequest.prototype.send=function(){if(!this.__savBlk)return XS.apply(this,arguments);var x=this;
 later(function(){try{x.dispatchEvent(new ProgressEvent('error'))}catch(e){}try{x.dispatchEvent(new ProgressEvent('loadend'))}catch(e){}})};
window.SAVTV_ANDROID.blockedUrl=blockedUrl;

/* ---------- vidéo ---------- */
var P=HTMLMediaElement.prototype,Dsc={};
['src','paused','currentTime','duration','readyState','error','ended'].forEach(function(n){Dsc[n]=Object.getOwnPropertyDescriptor(P,n)});
var oPlay=P.play,oPause=P.pause,oLoad=P.load,oRem=Element.prototype.removeAttribute,oSet=Element.prototype.setAttribute,oGet=Element.prototype.getAttribute;
var seq=0,NAT=null,hlsWait=[],hlsState=0,inner=0;
/* appels internes de hls.js (attache/détache la balise : src=blob:, removeAttribute) : laisser passer sans arrêter la lecture */
function hcall(f){inner++;try{return f()}finally{inner--}}
function abs(u){try{return new URL(String(u),location.href).href}catch(e){return String(u)}}
function isHls(u){return /\.m3u8(\?|#|$)|mpegurl/i.test(u)}
/* lectures « VOD par le relais » (Pluto, YouTube, q_) : la playlist grandit sans ENDLIST -> démarrer au début, pas au direct */
function fromStart(u){return /\/(tw\/[pyq]_[^\/]*\/index|yt\/hls\/[pyq]_[^\/?]*)\.m3u8/.test(u)}
function ev(el,n){try{el.dispatchEvent(new Event(n))}catch(e){}}
function cssOn(on){var h=document.documentElement;if(!h)return;var c=' savnat';h.className=h.className.replace(/\s*\bsavnat\b/g,'')+(on?c:'')}
function ensureCss(){if(document.getElementById('savtv-android-css')||!document.head)return;var s=document.createElement('style');s.id='savtv-android-css';
 s.textContent='html.savnat,html.savnat body{background:transparent!important}html.savnat video{background:transparent!important}';document.head.appendChild(s)}
function stopNat(el,silent){var s=el.__sav;if(!s)return;el.__sav=null;
 if(s.kind=='exo'){if(NAT===el){NAT=null;try{B.stop()}catch(e){}cssOn(false)}}
 else if(s.kind=='hls'){if(s.hls){var h0=s.hls;s.hls=null;hcall(function(){try{h0.destroy()}catch(e){}})}try{oRem.call(el,'src');oLoad.call(el)}catch(e){}}
 if(!silent)ev(el,'emptied')}
function webSrc(el,u){Dsc.src.set.call(el,u)}
function setSrc(el,u){u=u==null?'':String(u);
 if(inner||(el.__sav&&el.__sav.kind=='hls'&&/^blob:/i.test(u)))return webSrc(el,u);
 stopNat(el,true);var a=abs(u);
 if(u&&el.tagName=='VIDEO'&&/^https?:/i.test(a)){
  if(MODE=='exo'){var s={kind:'exo',src:a,id:++seq,paused:false,playing:false,pos:0,dur:NaN,t:Date.now(),err:null};el.__sav=s;
   if(NAT&&NAT!==el)stopNat(NAT,true);NAT=el;ensureCss();cssOn(true);try{oRem.call(el,'src');oLoad.call(el)}catch(e){}
   B.play(a,JSON.stringify({id:s.id,fromStart:fromStart(a),hls:isHls(a)}));return}
  if(MODE=='hlsjs'&&isHls(a)&&(window.MediaSource||window.ManagedMediaSource)){var s2={kind:'hls',src:a,id:++seq};el.__sav=s2;useHls(el,s2);return}}
 webSrc(el,u)}
function loadHls(cb){if(window.Hls)return cb();hlsWait.push(cb);if(hlsState)return;hlsState=1;var sc=document.createElement('script');
 sc.src='https://appassets.androidplatform.net/assets/hls.min.js';sc.onload=sc.onerror=function(){var w=hlsWait;hlsWait=[];w.forEach(function(f){f()})};
 (document.head||document.documentElement).appendChild(sc)}
function useHls(el,s){loadHls(function(){if(el.__sav!==s)return;
 if(!window.Hls||!Hls.isSupported()){el.__sav=null;webSrc(el,s.src);return}
 var h=new Hls({startPosition:fromStart(s.src)?0:-1,maxBufferLength:30,backBufferLength:30,enableWorker:true,lowLatencyMode:false,manifestLoadingMaxRetry:2});s.hls=h;
 h.on(Hls.Events.ERROR,function(e,d){if(!d||!d.fatal||el.__sav!==s)return;log('hls.js '+d.type+' '+d.details);
  if(d.type==Hls.ErrorTypes.MEDIA_ERROR&&!s.rec){s.rec=1;hcall(function(){h.recoverMediaError()});return}
  if(d.details==Hls.ErrorDetails.MANIFEST_LOAD_ERROR||d.details==Hls.ErrorDetails.MANIFEST_PARSING_ERROR){s.hls=null;hcall(function(){try{h.destroy()}catch(x){}});el.__sav=null;webSrc(el,s.src);quiet(oPlay.call(el));return}
  if(d.type==Hls.ErrorTypes.NETWORK_ERROR&&(s.net=(s.net||0)+1)<=2){h.startLoad();return}
  s.hls=null;hcall(function(){try{h.destroy()}catch(x){}});ev(el,'error')});
 hcall(function(){h.attachMedia(el)});h.loadSource(s.src);quiet(oPlay.call(el))})}
function quiet(pr){if(pr&&pr.catch)pr.catch(function(){});return pr}
/* rappels du lecteur natif : __savtvMedia(id, 'playing'|'waiting'|'pause'|'ended'|'error'|'timeupdate'|'loadedmetadata', pos, dur, msg) */
window.__savtvMedia=function(id,n,pos,dur,msg){var el=NAT,s=el&&el.__sav;if(!s||s.kind!='exo'||s.id!==id)return;
 if(pos==pos&&pos!=null)s.pos=pos;if(dur!=null)s.dur=dur;s.t=Date.now();
 if(n=='playing'){s.playing=true;s.paused=false;s.started=true}
 else if(n=='waiting')s.playing=false;
 else if(n=='pause'){s.playing=false;s.paused=true}
 else if(n=='ended'){s.playing=false;s.paused=true;s.ended=true}
 else if(n=='error'){s.playing=false;s.err={code:4,message:msg||''};log('exo erreur '+msg+' '+s.src);
  /* jamais démarré : dernier recours = <video> de la WebView (même URL) */
  if(!s.started&&!s.fb&&isHls(s.src)){var u=s.src;stopNat(el,true);el.__savFb=1;webSrc(el,u);try{quiet(oPlay.call(el))}catch(e){}return}}
 ev(el,n)};
Object.defineProperty(P,'src',{configurable:true,enumerable:true,get:function(){var s=this.__sav;return s&&!inner?s.src:Dsc.src.get.call(this)},set:function(u){setSrc(this,u)}});
Object.defineProperty(P,'paused',{configurable:true,enumerable:true,get:function(){var s=this.__sav;return s&&s.kind=='exo'?s.paused:Dsc.paused.get.call(this)}});
Object.defineProperty(P,'ended',{configurable:true,enumerable:true,get:function(){var s=this.__sav;return s&&s.kind=='exo'?!!s.ended:Dsc.ended.get.call(this)}});
Object.defineProperty(P,'readyState',{configurable:true,enumerable:true,get:function(){var s=this.__sav;return s&&s.kind=='exo'?(s.started?4:0):Dsc.readyState.get.call(this)}});
Object.defineProperty(P,'error',{configurable:true,enumerable:true,get:function(){var s=this.__sav;return s&&s.kind=='exo'?s.err:Dsc.error.get.call(this)}});
Object.defineProperty(P,'duration',{configurable:true,enumerable:true,get:function(){var s=this.__sav;return s&&s.kind=='exo'?s.dur:Dsc.duration.get.call(this)}});
Object.defineProperty(P,'currentTime',{configurable:true,enumerable:true,
 get:function(){var s=this.__sav;if(s&&s.kind=='exo')return s.pos+(s.playing?(Date.now()-s.t)/1000:0);return Dsc.currentTime.get.call(this)},
 set:function(t){var s=this.__sav;if(s&&s.kind=='exo'){s.pos=+t;s.t=Date.now();B.seek(+t);return}Dsc.currentTime.set.call(this,t)}});
P.play=function(){var s=this.__sav;if(s&&s.kind=='exo'){if(s.paused){s.paused=false;B.resume()}return Promise.resolve()}return quiet(oPlay.apply(this,arguments))};
P.pause=function(){var s=this.__sav;if(s&&s.kind=='exo'){if(!s.paused){s.paused=true;s.playing=false;B.pause();var el=this;later(function(){ev(el,'pause')})}return}return oPause.apply(this,arguments)};
P.load=function(){var s=this.__sav;if(s&&s.kind=='exo')return;return oLoad.apply(this,arguments)};
Element.prototype.removeAttribute=function(n){if(this.__sav&&!inner&&String(n).toLowerCase()=='src')stopNat(this,true);return oRem.apply(this,arguments)};
Element.prototype.setAttribute=function(n,v){if(this instanceof HTMLMediaElement&&String(n).toLowerCase()=='src'){setSrc(this,v);return}return oSet.apply(this,arguments)};
Element.prototype.getAttribute=function(n){if(this.__sav&&!inner&&String(n).toLowerCase()=='src')return this.__sav.src;return oGet.apply(this,arguments)};

/* écran allumé pendant la lecture (modes web / hls.js ; le lecteur natif le gère lui-même) */
var keep=false;function keepOn(v){if(v!==keep){keep=v;try{B.keepOn(v)}catch(e){}}}
['playing','pause','ended','error','emptied'].forEach(function(n){document.addEventListener(n,function(e){var t=e.target;if(!(t instanceof HTMLMediaElement)||(t.__sav&&t.__sav.kind=='exo'))return;keepOn(n=='playing')},true)});

/* ---------- touches venant de l'appli Android ---------- */
function fire(type,code){var t=document.activeElement||document.body||document.documentElement,e;
 try{e=new KeyboardEvent(type,{bubbles:true,cancelable:true})}catch(x){e=document.createEvent('Event');e.initEvent(type,true,true)}
 try{Object.defineProperty(e,'keyCode',{get:function(){return code}});Object.defineProperty(e,'which',{get:function(){return code}})}catch(x){}
 t.dispatchEvent(e);return e.defaultPrevented}
window.__savtvKey=function(code){var r=fire('keydown',code);fire('keyup',code);return r};
/* RETOUR : accueil déjà « à la racine » (barre d'onglets, onglet Accueil) -> quitter ; sinon touche Retour Tizen (10009) */
/* écrans connus + tout module global « XXX » qui a .on et .key (JF, MUS… et les suivants) */
function openMods(){var o=[],O=['CHN','FLM','TWA','SYS','JF','MUS'];for(var k in window){if(/^[A-Z]{2,5}$/.test(k)&&O.indexOf(k)<0)O.push(k)}
 for(var i=0;i<O.length;i++){if(O[i]=='ATV')continue;try{var m=window[O[i]];if(m&&typeof m.key=='function'&&m.on)o.push(O[i])}catch(e){}}return o}
function atRoot(){try{
 if(typeof window.ATV=='undefined')return true;
 if(openMods().length)return false;
 var A=window.ATV;if(!A.on)return false;var f=document.activeElement;if(f&&/^(INPUT|TEXTAREA)$/.test(f.tagName))return false;
 return A.S.zone=='tabs'&&(A.S.src||'home')=='home'}catch(e){return false}}
window.__savtvBack=function(){if(atRoot()){try{var A=window.ATV;log('RETOUR à la racine (zone '+(A&&A.S&&A.S.zone)+', onglet '+(A&&A.S&&(A.S.src||'home'))+')')}catch(e){}return 'exit'}__savtvKey(10009);return 'ok'};
window.__savtvState=function(){var v=document.getElementById('v');return JSON.stringify({root:atRoot(),mods:openMods(),src:v?v.src:'',paused:v?v.paused:null,mode:MODE})};
/* champs de saisie : focus() par programme n'ouvre pas le clavier sous Android -> on le demande à l'appli */
function isField(t){return t&&(t.tagName=='TEXTAREA'||(t.tagName=='INPUT'&&!/^(button|checkbox|radio|submit|range|color|file|hidden)$/i.test(t.type||'')))}
document.addEventListener('focusin',function(e){if(isField(e.target)){try{B.ime(true)}catch(x){}}},true);
document.addEventListener('focusout',function(e){if(isField(e.target)){setTimeout(function(){if(!isField(document.activeElement)){try{B.ime(false)}catch(x){}}},0)}},true);
document.addEventListener('DOMContentLoaded',function(){ensureCss();var h=document.documentElement;if(h&&!/\bsavtv-android\b/.test(h.className))h.className+=' savtv-android'});
log('adaptateur Android TV chargé (lecteur '+MODE+')');
})();
