/* Sav TV : accueil + réglages (même style que Twitch). ES5, Tizen 3. */
var SYS=(function(){
var RL=UI.RL,SELF='SavTVlive1.savtv',TT='xvvl3S1TT1.TizenTubeStandalone';
var HIDE=/^(org\.tizen\.(?!browser)|org\.volt\.|ContentServiceManager|d75857a5|SavTVlive1|4ovn894vo9|fJLSz0Iz7m)/;
var S={on:false,mode:'home',apps:[],hero:[],st:null,sleep:0};var root,shelf,heroT;
function say(t,ms){UI.toast(t,ms)}
function relay(path,cb){var x=new XMLHttpRequest();x.open('GET',RL+path);x.timeout=35000;x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb&&cb(x.status==200,r)};x.onerror=x.ontimeout=function(){cb&&cb(false,null)};x.send()}
function key(k,label){say(label+'…',4000);relay('key/'+k,function(ok){say(ok?label:'Relais du PC injoignable',ok?1500:5000)})}
function launch(id,name){say('Ouverture de '+UI.esc(name)+'…',3000);try{tizen.application.launch(id,function(){},function(){relay('launch/'+id,function(ok){if(!ok)say('Impossible d\'ouvrir '+UI.esc(name),4000)})})}catch(e){relay('launch/'+id)}}
function st(path,label){say(label+'…',5000);relay('st/'+path,function(ok,r){if(ok&&r){S.st=r;say(label,1500);if(S.on&&S.mode=='set')shelf.set(setRows(),true)}else say('SmartThings injoignable (relais du PC éteint ?)',4000)})}
function netinfo(){var out=[];function show(){say(out.join('<br>'),8000)}
 try{tizen.systeminfo.getPropertyValue('WIFI_NETWORK',function(w){out.push('Wi-Fi '+UI.esc(w.ssid)+' · IP '+w.ipAddress+' · signal '+Math.round(w.signalStrength*100)+' %');show()},function(){say('Infos réseau indisponibles',3000)})}catch(e){say('Infos réseau indisponibles',3000)}}
function sleepSet(){var o=[0,30,60,90,120],i=(o.indexOf(S.sleep)+1)%o.length;S.sleep=o[i];relay('sleep/'+S.sleep,function(ok){say(ok?(S.sleep?'Extinction dans '+S.sleep+' min':'Minuterie désactivée'):'Relais du PC injoignable',2500);if(S.mode=='set')shelf.set(setRows(),true)})}
function I(t,icon,fn,x){var o={t:t,icon:icon,fn:fn};for(var k in x||{})o[k]=x[k];return o}
function watchLive(it){close();TWA.open();TWA.playIt({login:it.login,name:it.name,live:true,title:it.title,game:it.game,viewers:it.viewers})}
function homeRows(){var R=[];
 if(S.hero.length)R.push({kind:'hero',items:S.hero.map(function(h){return {kick:'EN DIRECT SUR TWITCH',t:h.name,s:(h.game?h.game+'  ·  ':'')+UI.kfmt(h.viewers)+' spectateurs',d:h.title,bg:RL+h.bg.slice(1),thumb:RL+h.thumb.slice(1),fn:function(){watchLive(h)}}})});
 R.push({kind:'big',t:'Sav TV',items:[I('Chaînes TV','tv',function(){close();window.SAVIPTV&&SAVIPTV()},{bg:'g_tv.jpg',s:'500 chaînes gratuites'}),I('Twitch','gamepad-2',function(){close();TWA.open()},{bg:'g_tw.jpg',s:'Lives FR'}),
  I('Films','film',function(){close();FLM.open()},{bg:'g_film.jpg',s:'Gratuit · où regarder'}),I('YouTube','youtube',function(){launch(TT,'YouTube sans pub')},{bg:'g_yt.jpg',s:'Sans pub'}),(window.SAVTV_PLATFORM=='androidtv'?null:I('Antenne','radio-tower',function(){st('samsungvd.mediaInputSource/setInputSource/dtv','TV')},{bg:'g_ant.jpg',s:'TNT'})),
  I('Réglages','sliders-horizontal',function(){openSet()},{bg:'g_set.jpg',s:'Image, son, entrées'})].filter(function(x){return x})});
 if(S.apps.length)R.push({kind:'app',t:'Applications',items:S.apps.map(function(a){return {t:/tizentube/i.test(a.id)?'YouTube sans pub':a.name,brand:brandOf(a.id,a.name),wm:/arte/i.test(a.name)?'arte':null,icon:a.iconPath,fn:function(){launch(a.id,a.name)}}})});
 return R}
function setRows(){var T0=S.st||{},R=[];
 function modes(list,cur,cap,cmd,icon,lab){return list.map(function(m){return I(m,icon,function(){st(cap+'/'+cmd+'/'+encodeURIComponent(m),lab+' : '+m)},{on:m==cur})})}
 if(T0.pictures)R.push({kind:'tile',t:'Mode image',n:T0.picture?'actuel : '+T0.picture:'',items:modes(T0.pictures,T0.picture,'custom.picturemode','setPictureMode','image','Mode image')});
 if(T0.sounds)R.push({kind:'tile',t:'Mode son',n:T0.sound?'actuel : '+T0.sound:'',items:modes(T0.sounds,T0.sound,'custom.soundmode','setSoundMode','music','Mode son')});
 var ins=(T0.inputs||[{id:'dtv'},{id:'HDMI1'}]).map(function(x){var n=x.id=='dtv'?'Antenne TV':x.id.replace('HDMI','HDMI ');return I(n,x.id=='dtv'?'radio-tower':'cable',function(){st('samsungvd.mediaInputSource/setInputSource/'+x.id,'Entrée : '+n)},{on:x.id==T0.input})});
 ins.push(I('Toutes les sources','list',function(){key('KEY_SOURCE','Sources')}));R.push({kind:'tile',t:'Entrée',items:ins});
 R.push({kind:'tile',t:'Son',n:T0.volume!=null?'volume '+T0.volume+(T0.mute=='muted'?' · muet':''):'',items:[I('Volume −','volume-1',function(){st('audioVolume/volumeDown','Volume −')}),I('Volume +','volume-2',function(){st('audioVolume/volumeUp','Volume +')}),
  I(T0.mute=='muted'?'Rétablir le son':'Couper le son','volume-x',function(){st('audioMute/'+(S.st&&S.st.mute=='muted'?'unmute':'mute'),'Son')},{on:T0.mute=='muted'}),I('Lecture','play',function(){st('mediaPlayback/play','Lecture')}),I('Pause','pause',function(){st('mediaPlayback/pause','Pause')})]});
 R.push({kind:'tile',t:'Télé',items:[I(S.sleep?'Veille dans '+S.sleep+' min':'Minuterie de veille','timer',sleepSet,{on:!!S.sleep}),I('Infos réseau','info',netinfo),I('Guide des chaînes','calendar',function(){key('KEY_GUIDE','Guide')}),
  I('Réglages Samsung','settings',function(){key('KEY_MENU','Réglages Samsung')}),I('Éteindre','power',function(){st('switch/off','Extinction')})]});
 if(window.SAVTV_PLATFORM=='androidtv'){R=[];R.push({kind:'tile',t:'Sav TV',items:[I('Serveur Sav TV','server',function(){try{SAVTV_ANDROID.settings()}catch(e){UI.toast('Indisponible',2000)}}),I('Infos réseau','info',netinfo)]})}
 if(window.FOYER)R.unshift(FOYER.setRow(I));
 if(window.AIDE)R.unshift(AIDE.row(I));
 if(window.TELEC)R.splice((window.AIDE?1:0)+(window.FOYER?1:0),0,TELEC.row(I));
 if(window.SUBST)R.splice((window.AIDE?1:0)+(window.FOYER?1:0)+(window.TELEC?1:0),0,SUBST.row(I));   /* subst_hooks */
 return R}
function loadApps(cb){S.apps=[];try{tizen.application.getAppsInfo(function(L){var seen={};L.forEach(function(a){if(a.show===false||HIDE.test(a.id)||!a.name||seen[a.name])return;seen[a.name]=1;S.apps.push({id:a.id,name:a.name,iconPath:a.iconPath})});
 S.apps.sort(function(a,b){var P=['Netflix','TizenTube','YouTube','Prime','Apple','ARTE'];function p(x){for(var i=0;i<P.length;i++)if(x.name.indexOf(P[i])>=0)return i;return 99}return p(a)-p(b)||a.name.localeCompare(b.name)});cb();try{if(window.ATV&&ATV.on&&ATV.S.data&&ATV.render)ATV.render()}catch(e){}},function(){cb()})}catch(e){cb()}}
function mk(){root=UI.el('div','scr');root.id='sys';document.body.appendChild(root);shelf=new UI.Shelf(root,{top:190})}
function render(keep){shelf.set(S.mode=='home'?homeRows():setRows(),keep)}
function open(){if(!root)mk();S.on=true;S.mode='home';root.style.display='block';UI.showTop(true);try{var v=document.getElementById('v');v.pause();v.removeAttribute('src');v.load()}catch(e){}
 render();relay('hero.json',function(ok,r){if(ok&&r&&r.length&&S.on){S.hero=r;if(S.mode=='home')render(false)}});
 loadApps(function(){if(S.on&&S.mode=='home')render(true)});relay('st/state',function(ok,r){if(ok&&r)S.st=r});
 relay('state',function(ok,r){if(ok&&r)S.sleep=r.sleep?[30,60,90,120].filter(function(x){return x>=r.sleep})[0]||r.sleep:0});
 clearInterval(heroT);heroT=setInterval(function(){if(S.on&&S.mode=='home')shelf.heroNext()},9000)}
function openSet(t){if(!root)mk();if(!S.on){S.on=true;root.style.display='block';UI.showTop(true)}S.mode='set';render();if(t)goto(t);
 relay('st/state',function(ok,r){if(ok&&r&&S.on&&S.mode=='set'){S.st=r;render(true);if(t)goto(t)}})}
function goto(t){var rows=shelf.rows;for(var i=0;i<rows.length;i++)if(rows[i].t==t){shelf.r=i;shelf.layout();return}}
function close(){S.on=false;clearInterval(heroT);if(root)root.style.display='none';UI.showTop(false)}
function key_(e){var k=e.keyCode;if(k==10009||k==461||k==8||k==27){e.preventDefault&&e.preventDefault();close();ATV.open();return}shelf.key(k)}
function preload(){loadApps(function(){})}
return {preload:preload,goto:function(t){openSet(t)},open:open,openSet:openSet,close:close,key:key_,render:function(k){if(S.on)render(k)},get on(){return S.on},S:S}})();
