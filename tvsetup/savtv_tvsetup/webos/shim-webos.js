/* Sav TV — adaptateur LG webOS (ES5, webOS 3+ / Chrome 38+).
   Chargé par le lanceur (boot/index.html -> shim.js) AVANT l'appli : la même appli web que sur la
   Samsung (Tizen) tourne sans modification. Fournit :
   - RETOUR (461) -> touche Retour Tizen (10009) ; à la racine de l'accueil -> sortie (webOS.platformBack) ;
   - CH+/CH- (33/34) -> 427/428 ; couleurs (403-406) et média (415, 19, 413, 412, 417) gardent leurs codes ;
   - un objet `tizen` minimal (touches, lancement d'applis LG, adresse réseau) ;
   - le blocage des commandes du relais qui pilotent la télé SAMSUNG (st/, key/, sleep/, launch/) ;
   - window.SAVTV_SHIM = {platform, getIp, ready, exit, luna} pour le lanceur. */
(function(){
'use strict';
if(window.__SAVTV_WEBOS)return;
window.__SAVTV_WEBOS=true;window.SAVTV_PLATFORM='webos';
var APP_ID='fr.savinien.savtv';
function later(f){setTimeout(f,0)}
function log(t){try{console.log('[savtv-webos] '+t)}catch(e){}}

/* ---------- appels luna (comme webOSTV.js : PalmServiceBridge) ---------- */
var calls=[];
function luna(uri,params,cb){var B=window.PalmServiceBridge,b,done=false;
 function fin(r){if(done)return;done=true;var i=calls.indexOf(b);if(i>=0)calls.splice(i,1);if(cb)cb(r)}
 if(!B){later(function(){fin(null)});return}
 try{b=new B();calls.push(b);
  b.onservicecallback=function(msg){var r=null;try{r=JSON.parse(msg)}catch(e){}fin(r)};
  b.call(uri,JSON.stringify(params||{}))}catch(e){later(function(){fin(null)})}
 setTimeout(function(){fin(null)},8000)}

function exitApp(){
 try{if(window.webOS&&webOS.platformBack){webOS.platformBack();return}}catch(e){}
 try{if(window.PalmSystem&&PalmSystem.platformBack){PalmSystem.platformBack();return}}catch(e){}
 try{window.close()}catch(e){}}
function hideApp(){exitApp()}

/* ---------- touches : codes webOS -> codes Tizen ---------- */
var KEYS={ColorF0Red:403,ColorF1Green:404,ColorF2Yellow:405,ColorF3Blue:406,ChannelUp:427,ChannelDown:428,Info:457,Guide:458,
 MediaPlay:415,MediaPause:19,MediaStop:413,MediaFastForward:417,MediaRewind:412,MediaRecord:416,MediaPlayPause:10252,Exit:10182};
for(var d=0;d<10;d++)KEYS[String(d)]=48+d;
var REMAP={461:10009,33:427,34:428};
function keyObj(n){return KEYS[n]!=null?{name:n,code:KEYS[n]}:null}
function fire(type,code){var t=document.activeElement||document.body||document.documentElement,e;
 try{e=new KeyboardEvent(type,{bubbles:true,cancelable:true})}catch(x){e=document.createEvent('Event');e.initEvent(type,true,true)}
 try{Object.defineProperty(e,'keyCode',{get:function(){return code}});Object.defineProperty(e,'which',{get:function(){return code}})}catch(x){}
 e.__savtv=1;t.dispatchEvent(e);return e.defaultPrevented}

/* racine = accueil Sav TV, barre d'onglets, onglet Accueil, aucun écran ouvert (même règle que l'adaptateur Android) */
function openMods(){var o=[],O=['CHN','FLM','TWA','SYS','JF','MUS'];for(var k in window){if(/^[A-Z]{2,5}$/.test(k)&&O.indexOf(k)<0)O.push(k)}
 for(var i=0;i<O.length;i++){if(O[i]=='ATV')continue;try{var m=window[O[i]];if(m&&typeof m.key=='function'&&m.on)o.push(O[i])}catch(e){}}return o}
function atRoot(){try{
 if(typeof window.ATV=='undefined')return true;
 if(openMods().length)return false;
 var A=window.ATV;if(!A.on)return false;var f=document.activeElement;if(f&&/^(INPUT|TEXTAREA)$/.test(f.tagName))return false;
 return A.S.zone=='tabs'&&(A.S.src||'home')=='home'}catch(e){return false}}
function back(){if(atRoot()){log('RETOUR à la racine : sortie');exitApp();return 'exit'}fire('keydown',10009);fire('keyup',10009);return 'ok'}

function onKey(e){if(e.__savtv)return;var k=e.keyCode||e.which,to=REMAP[k];if(!to)return;
 if(e.stopImmediatePropagation)e.stopImmediatePropagation();if(e.preventDefault)e.preventDefault();
 if(e.type=='keydown'){if(k==461)back();else fire('keydown',to)}
 else if(e.type=='keyup'&&k!=461)fire('keyup',to)}
window.addEventListener('keydown',onKey,true);window.addEventListener('keyup',onKey,true);

/* ---------- applis : identifiants Tizen utilisés par l'appli -> identifiants LG ---------- */
var APPS={
 'xvvl3S1TT1.TizenTubeStandalone':['youtube.leanback.v4'],'9Ur5IzDKqV.TizenYouTube':['youtube.leanback.v4'],
 'RN1MCdNq8t.Netflix':['netflix'],'Y6A54cEa22.AppleTV':['com.apple.appletv'],'org.tizen.ignition':['amazon'],
 'MCmYXNxgcu.DisneyPlus':['com.disney.disneyplus-prod'],'aLlph042JZ.arte':['arte'],'3201606009684':['spotify-beehive'],
 '3201608010191':['deezer'],'pluto':['com.pluto.tv','pluto.tv'],'ytmusic':['youtube.leanback.v4']};
var SAM={'111299001912':'9Ur5IzDKqV.TizenYouTube','3201907018807':'RN1MCdNq8t.Netflix','11101200001':'RN1MCdNq8t.Netflix','3201910019365':'org.tizen.ignition',
 '3201512006785':'org.tizen.ignition','3201901017640':'MCmYXNxgcu.DisneyPlus','3201807016597':'Y6A54cEa22.AppleTV','3201808016802':'pluto'};
for(var sid in SAM)APPS[sid]=APPS[SAM[sid]];
var KW=[[/tizentube|youtube/i,'9Ur5IzDKqV.TizenYouTube'],[/netflix/i,'RN1MCdNq8t.Netflix'],[/disney/i,'MCmYXNxgcu.DisneyPlus'],[/prime|amazon|ignition/i,'org.tizen.ignition'],
 [/apple ?tv/i,'Y6A54cEa22.AppleTV'],[/arte/i,'aLlph042JZ.arte'],[/spotify/i,'3201606009684'],[/deezer/i,'3201608010191'],[/pluto/i,'pluto']];
function ids(id){id=String(id);var ext=window.SAVTV_WEBOS_APPS&&window.SAVTV_WEBOS_APPS[id];if(ext)return [].concat(ext);
 if(APPS[id])return APPS[id];
 for(var i=0;i<KW.length;i++)if(KW[i][0].test(id))return APPS[KW[i][1]];
 return [id]}
function launch(id,ok,err){var L=ids(id),i=0;
 (function next(){if(i>=L.length){log('appli introuvable : '+id);if(err)err({name:'NotFoundError',message:String(id)});return}
  var a=L[i++];luna('luna://com.webos.applicationManager/launch',{id:a},function(r){if(r&&r.returnValue)ok&&ok();else next()})})()}
function AppCtl(op,uri,mime,cat,data){this.operation=op;this.uri=uri;this.mime=mime;this.category=cat;this.data=data||[]}
function AppCtlData(key,value){this.key=key;this.value=value}

/* ---------- réseau ---------- */
function netStatus(cb){luna('luna://com.palm.connectionmanager/getStatus',{},function(r){
 var w=r&&r.wifi,e=r&&r.wired,ip='',kind='';
 if(e&&e.state=='connected'&&e.ipAddress){ip=e.ipAddress;kind='ethernet'}
 if(w&&w.state=='connected'&&w.ipAddress){ip=w.ipAddress;kind='wifi'}
 cb({ip:ip,kind:kind,ssid:(w&&w.ssid)||'',raw:r})})}

var tz={
 tvinputdevice:{getSupportedKeys:function(){var o=[];for(var n in KEYS)o.push(keyObj(n));return o},getKey:keyObj,
  registerKey:function(){},unregisterKey:function(){},registerKeyBatch:function(a,ok){if(ok)later(ok)},unregisterKeyBatch:function(a,ok){if(ok)later(ok)}},
 application:{
  getAppsInfo:function(ok,err){luna('luna://com.webos.applicationManager/listLaunchPoints',{},function(r){
   var L=r&&r.launchPoints;if(!L){if(err)err({name:'NotSupportedError',message:'listLaunchPoints'});return}
   var out=[],seen={};for(var i=0;i<L.length;i++){var a=L[i];if(!a||!a.id||seen[a.id]||a.id==APP_ID||a.visible===false)continue;seen[a.id]=1;
    out.push({id:a.id,name:a.title||a.id,iconPath:a.icon||a.largeIcon||'',show:true,version:''})}
   ok(out)})},
  launch:function(id,ok,err){launch(id,ok,err)},
  launchAppControl:function(ac,appId,ok,err){var id=appId,D=ac&&ac.data||[];for(var i=0;i<D.length;i++)if(D[i].key=='widget_id'&&D[i].value&&D[i].value.length)id=D[i].value[0];
   launch(id,ok,err)},
  getCurrentApplication:function(){return {appInfo:{id:'SavTVlive1.savtv',name:'Sav TV',packageId:'SavTVlive1'},exit:exitApp,hide:hideApp}}},
 ApplicationControl:AppCtl,ApplicationControlData:AppCtlData,
 systeminfo:{getPropertyValue:function(p,ok,err){netStatus(function(n){
  var want=String(p).toUpperCase();
  if(!n.ip||(want=='ETHERNET_NETWORK'&&n.kind!='ethernet')){if(err)err({name:'NotSupportedError'});return}
  ok({ssid:n.ssid||(n.kind=='ethernet'?'Ethernet':'réseau local'),ipAddress:n.ip,signalStrength:1,status:'ON',ipMode:'DHCP'})})},
  getCapability:function(){return null}},
 tvaudiocontrol:{getVolume:function(){return 0},isMute:function(){return false},setVolumeChangeListener:function(){},unsetVolumeChangeListener:function(){}}};
if(!window.tizen)window.tizen=tz;

/* ---------- relais : ne jamais piloter la télé Samsung depuis cette télé ---------- */
var SAMSUNG=/^\/(st|key|sleep|launch)(\/|$)/;
function relayHosts(){var h=[],s=[window.SAVTV_BOOT_SERVER];try{s.push(localStorage.getItem('savtv_server'))}catch(e){}
 for(var i=0;i<s.length;i++){var m=/^https?:\/\/([^\/?#]+)/i.exec(s[i]||'');if(m)h.push(m[1].toLowerCase())}return h}
function blockedUrl(u){try{var a=document.createElement('a');a.href=String(u);
 var host=(a.host||'').toLowerCase(),path=a.pathname.charAt(0)=='/'?a.pathname:'/'+a.pathname;
 return relayHosts().indexOf(host)>=0&&SAMSUNG.test(path)}catch(e){return false}}
var XO=XMLHttpRequest.prototype.open,XS=XMLHttpRequest.prototype.send;
XMLHttpRequest.prototype.open=function(m,u){this.__savBlk=blockedUrl(u);if(this.__savBlk)log('bloqué (télé Samsung) : '+u);return XO.apply(this,arguments)};
XMLHttpRequest.prototype.send=function(){if(!this.__savBlk)return XS.apply(this,arguments);var x=this;
 later(function(){function ev(n){try{var e=document.createEvent('Event');e.initEvent(n,false,false);x.dispatchEvent(e)}catch(z){}}ev('error');ev('loadend')})};

/* ---------- pour le lanceur ---------- */
window.SAVTV_SHIM={platform:'webos',
 getIp:function(cb){netStatus(function(n){cb(n.ip||'')})},
 ready:function(srv){log('appli chargée depuis '+srv);try{document.documentElement.className+=' savtv-webos'}catch(e){}},
 exit:exitApp,luna:luna,back:back,atRoot:atRoot,blockedUrl:blockedUrl,keys:KEYS};
log('adaptateur webOS chargé');
})();
