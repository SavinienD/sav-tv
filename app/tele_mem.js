/* Télémétrie de session longue (savtv_endurance) : 1 min après le démarrage puis toutes les 10 min, une ligne « mem » dans le journal
   du relais (/log) : durée de session, tas JS (performance.memory si dispo), nœuds DOM, images, écran actif, plateforme.
   But : voir une dérive mémoire sur la Samsung (Tizen 3, 2017) et la TCL pendant des heures, ce que la télémétrie fps seule ne montre pas. ES5. */
(function(){
var T0=new Date().getTime(),N=0;
function base(){try{var s=localStorage.getItem('savtv_server');if(s)return s}catch(e){}if(/^https?:/.test(location.protocol))return location.protocol+'//'+location.host+'/';return 'http://__SAVTV_SERVER__/'}
function scr(){var L=['ATV','CHN','FLM','TWA','JF','MUS','SYS','YTV'],o=[],i,m;for(i=0;i<L.length;i++){m=window[L[i]];if(m&&m.on)o.push(L[i].toLowerCase())}return o.join(',')||'?'}
function mo(b){return Math.round(b/104857.6)/10}
function send(){N++;if(N>300)return;try{var m=window.performance&&window.performance.memory,
 t='mem up='+Math.round((new Date().getTime()-T0)/60000)+'min heap='+(m?mo(m.usedJSHeapSize)+'/'+mo(m.totalJSHeapSize)+'Mo':'na')+
 ' dom='+document.getElementsByTagName('*').length+' img='+document.images.length+' scr='+scr()+' '+(/Tizen/.test(navigator.userAgent)?'tizen':(window.SAVTV_PLATFORM||'web'));
 var x=new XMLHttpRequest();x.open('GET',base()+'log/'+encodeURIComponent(t));x.timeout=8000;x.send()}catch(e){}}
setTimeout(send,60000);setInterval(send,600000)})();
