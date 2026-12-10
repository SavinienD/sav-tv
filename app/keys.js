/* Sav TV : touches de la télécommande -> nos menus, barre de volume Sav TV. */
(function(){
var RL=UI.RL,ok=[],ko=[],K={};
function reg(n){try{tizen.tvinputdevice.registerKey(n);ok.push(n);var k=tizen.tvinputdevice.getKey(n);if(k)K[k.code]=n}catch(e){ko.push(n)}}
try{var sup=tizen.tvinputdevice.getSupportedKeys().map(function(k){return k.name});
 ['ColorF0Red','ColorF1Green','ColorF2Yellow','ColorF3Blue','ChannelUp','ChannelDown','ChannelList','PreviousChannel','Info','Tools','Source','Menu','Guide','Caption','Search','E-Manual','3D','PictureSize','Teletext',
  'MediaPlayPause','MediaPlay','MediaPause','MediaStop','MediaFastForward','MediaRewind','MediaTrackNext','MediaTrackPrevious','MediaRecord',
  '0','1','2','3','4','5','6','7','8','9','Minus'].forEach(function(n){if(sup.indexOf(n)>=0)reg(n);else ko.push(n+'?')});
 var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent('keys ok='+ok.join(',')+' ko='+ko.join(',')));x.send()}catch(e){}
function v(){return document.getElementById('v')}
function act(n,e){
 if(n=='Search'&&window.SRCH){closeAll();SRCH.open();return true}
 if(n=='ColorF0Red'){closeAll();ATV.open();return true}
 if(n=='ColorF1Green'){closeAll();TWA.open();return true}
 if(n=='ColorF2Yellow'){closeAll();CHN.open(null,true);return true}
 if(n=='ColorF3Blue'||n=='Tools'||n=='Menu'){closeAll();SYS.openSet('Mode image');return true}
 if(n=='Source'){closeAll();SYS.openSet('Entrée');return true}
 if((n=='ChannelUp'||n=='ChannelDown')&&!CHN.on&&!(window.GUIDE2&&GUIDE2.on)){closeAll();CHN.open(null,true);return true}
 if(n=='Guide'&&window.GUIDE2){closeAll();GUIDE2.open();return true}
 if(n=='Info'||n=='Guide'||n=='ChannelList'){if(CHN.on)return false;closeAll();CHN.open();return true}
 if((FLM.on||(window.MUS&&MUS.on))&&/^Media/.test(n))return false;if(n=='MediaPlayPause'||n=='MediaPlay'||n=='MediaPause'){var V=v();if(V&&V.src){if(V.paused||n=='MediaPlay')V.play();else V.pause()}return true}
 if(n=='MediaStop'){var V2=v();if(V2)V2.pause();return true}
 return false}
function closeAll(){try{if(window.GUIDE2&&GUIDE2.on)GUIDE2.close()}catch(e){}try{if(window.AIDE&&AIDE.on)AIDE.close()}catch(e){}try{if(window.FOYER&&FOYER.on)FOYER.close()}catch(e){}try{if(window.MUS&&MUS.on)MUS.close()}catch(e){}try{if(window.DL&&DL.on)DL.close()}catch(e){}try{if(window.JF&&JF.on)JF.close()}catch(e){}try{if(window.RPL&&RPL.on)RPL.close()}catch(e){}try{if(CHN.on)CHN.close()}catch(e){}try{if(FLM.on)FLM.close()}catch(e){}try{if(TWA.on)TWA.close()}catch(e){}try{if(SYS.on)SYS.close()}catch(e){}try{if(ATV.on)ATV.close()}catch(e){}try{if(window.SRCH)SRCH.close()}catch(e){}try{if(window.YTV&&YTV.on)YTV.close()}catch(e){}}
document.addEventListener('keydown',function(e){var n=K[e.keyCode];if(n&&act(n,e)){e.stopImmediatePropagation();e.preventDefault()}},true);
/* Barre de volume Sav TV (la barre Samsung reste aussi : non désactivable) */
var bar;function showVol(){try{var a=tizen.tvaudiocontrol,vol=a.getVolume(),m=a.isMute();
 if(!bar){bar=document.createElement('div');bar.style.cssText='position:absolute;right:60px;top:60px;width:420px;padding:22px 26px;border-radius:18px;background:#1e1e28;color:#fff;font:600 28px Inter,Helvetica,Arial;z-index:99;transition:opacity .3s';document.body.appendChild(bar)}
 bar.innerHTML=(m?'\uD83D\uDD07 Muet':'\uD83D\uDD0A Volume '+vol)+'<div style="margin-top:14px;height:12px;border-radius:6px;background:rgba(255,255,255,.15)"><div style="height:12px;border-radius:6px;width:'+(m?0:vol)+'%;background:#FF4F6E"></div></div>';
 bar.style.opacity=1;clearTimeout(bar.t);bar.t=setTimeout(function(){bar.style.opacity=0},2500)}catch(e){}}
try{tizen.tvaudiocontrol.setVolumeChangeListener(function(){showVol()})}catch(e){}
window.SAVKEYS={act:act,closeAll:closeAll,ok:ok,ko:ko,showVol:showVol};
})();
