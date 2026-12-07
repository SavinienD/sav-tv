/* Sav TV — Aide (Réglages › Aide) et Bienvenue au premier lancement (3 écrans, désactivable).
   Style Apple TV de l'appli : fond sombre, pilule blanche sur l'élément choisi (classe f), phrases courtes.
   Ouvert depuis la rangée « Aide » des Réglages (crochet dans sys.js) ; RETOUR revient toujours à l'écran d'avant.
   ES5 strict (Tizen 3 / Chrome 47). */
var AIDE=(function(){
'use strict';
var S={on:false,mode:'',i:0,pg:0,b:0,ret:null,wret:null,tile:0},root,menu,pane,wel,LS='savtv_bienvenue';
if(window.ICON&&!ICON['circle-help'])ICON['circle-help']='<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>';
function esc(s){return UI.esc(s)}
function andr(){return window.SAVTV_PLATFORM=='androidtv'}
function wantWelcome(){try{return localStorage.getItem(LS)!='0'}catch(e){return false}}
function setWelcome(b){try{localStorage.setItem(LS,b?'1':'0')}catch(e){}}
/* ---------- petits morceaux d'interface ---------- */
function kc(t,w){return '<span class="kc"'+(w?' style="min-width:'+w+'px"':'')+'>'+t+'</span>'}
var ARROWS='\u25B2\u25BC\u25C0\u25B6',BACK='\u21A9 RETOUR',DOT={r:'#e5243b',g:'#22b24c',y:'#f5c400',b:'#1f6fe5'};
function dot(c){return '<i class="dot" style="background:'+DOT[c]+'"></i>'}
function ln(k,t){return '<div class="ln"><div class="lk">'+k+'</div><div class="lt">'+t+'</div></div>'}
function colors(){return '<div class="cols"><span>'+dot('r')+'Accueil</span><span>'+dot('g')+'Twitch</span><span>'+dot('y')+'Chaînes TV</span><span>'+dot('b')+'Réglages</span></div>'}
function remote(){ /* télécommande dessinée (SVG), touches utiles en couleur */
 var s='<svg class="rmt" width="250" height="700" viewBox="0 0 250 700"><rect x="20" y="6" width="210" height="688" rx="105" fill="#23232c" stroke="#3a3a46" stroke-width="3"/>';
 s+='<circle cx="125" cy="70" r="18" fill="#3a3a46"/><path d="M125 60v10M117 64a11 11 0 1 0 16 0" stroke="#e5243b" stroke-width="3" fill="none" stroke-linecap="round"/>';
 if(!andr()){var cx=[71,107,143,179],cs=['r','g','y','b'];for(var i=0;i<4;i++)s+='<rect x="'+(cx[i]-14)+'" y="128" width="28" height="16" rx="8" fill="'+DOT[cs[i]]+'"/>'}
 s+='<circle cx="125" cy="260" r="88" fill="#30303b" stroke="#fff" stroke-width="3"/><circle cx="125" cy="260" r="40" fill="#fff"/><text x="125" y="271" text-anchor="middle" font-size="30" font-weight="800" fill="#111">OK</text>';
 s+='<path d="M125 186l-12 14h24zM125 334l-12-14h24zM51 260l14-12v24zM199 260l-14-12v24z" fill="#fff"/>';
 s+='<rect x="52" y="384" width="62" height="44" rx="22" fill="#fff"/><text x="83" y="414" text-anchor="middle" font-size="26" font-weight="800" fill="#111">\u21A9</text><text x="83" y="452" text-anchor="middle" font-size="16" font-weight="700" fill="#cfcfd8">RETOUR</text>';
 s+='<rect x="136" y="384" width="62" height="44" rx="22" fill="#3a3a46"/><text x="167" y="413" text-anchor="middle" font-size="22" fill="#cfcfd8">\u2302</text>';
 s+='<rect x="52" y="480" width="54" height="150" rx="27" fill="#3a3a46"/><text x="79" y="520" text-anchor="middle" font-size="26" fill="#cfcfd8">+</text><text x="79" y="562" text-anchor="middle" font-size="15" font-weight="700" fill="#cfcfd8">VOL</text><text x="79" y="608" text-anchor="middle" font-size="28" fill="#cfcfd8">\u2212</text>';
 if(!andr())s+='<rect x="144" y="480" width="54" height="150" rx="27" fill="#fff"/><text x="171" y="520" text-anchor="middle" font-size="26" font-weight="800" fill="#111">+</text><text x="171" y="562" text-anchor="middle" font-size="17" font-weight="800" fill="#111">CH</text><text x="171" y="608" text-anchor="middle" font-size="30" font-weight="800" fill="#111">\u2212</text>';
 return s+'</svg>'}
/* ---------- contenu de l'aide ---------- */
function topics(){var T=[];
 T.push({m:'La télécommande',k:'Les boutons utiles',t:'La télécommande',rmt:1,h:
  ln(kc(ARROWS,150),'Se déplacer. Ce qui est choisi grossit et s\'éclaire.')+
  ln(kc('OK',150),'Ouvrir ce qui est choisi.')+
  ln(kc(BACK,150),'Revenir à l\'écran d\'avant. En appuyant plusieurs fois, on retrouve toujours l\'accueil.')+
  (andr()?'':ln(kc('CH + / CH \u2212',150),'Changer de chaîne TV.')+ln(kc('0 \u2013 9',150),'Taper le numéro d\'une chaîne.'))+
  ln(kc('\u25B6 \u275A\u275A',150),'Mettre une vidéo en pause, puis la relancer.')+
  (andr()?'':'<div class="sub">Les boutons de couleur, partout dans Sav TV :</div>'+colors())});
 T.push({m:'Accueil',k:'Onglet',t:'Accueil',h:
  '<p>C\'est la page de départ. Tout en haut, les onglets. Pour y aller : '+kc('\u25B2')+' plusieurs fois, puis '+kc('\u25C0 \u25B6')+' et '+kc('OK')+'.</p>'+
  '<p>En dessous, des rangées d\'images :</p><ul><li><b>En direct</b> : ce qui passe en ce moment sur les chaînes TV.</li><li><b>Reprendre</b> : ce que vous avez commencé, au bon endroit.</li><li><b>À voir</b> : votre liste de films à regarder plus tard.</li><li><b>YouTube, Twitch, Applications</b> : vos vidéos et vos applis.</li></ul>'+
  '<p>Choisissez une image avec les flèches, puis '+kc('OK')+'.</p>'});
 T.push({m:'Films et séries',k:'Onglet',t:'Films et séries',h:
  '<p>Des films et des séries <b>gratuits</b>, sans abonnement.</p>'+
  '<p>'+kc('OK')+' sur une image ouvre sa fiche : <b>Regarder</b>, ou <b>Ajouter à À voir</b> pour plus tard.</p>'+
  '<p>Un film arrêté en cours de route reprend là où vous en étiez.</p>'+
  '<p>Vos vidéos personnelles (<b>Mes films</b>, <b>Mes séries</b>) apparaissent aussi ici quand il y en a.</p>'});
 T.push({m:'Musique',k:'Onglet',t:'Musique',h:
  '<p>Les chansons du moment, en clips : YouTube Music, Spotify, Deezer.</p>'+
  '<p>'+kc('OK')+' lance le clip choisi, puis les suivants s\'enchaînent tout seuls.</p>'+
  ln(kc('\u25C0 \u25B6',150),'Chanson précédente / suivante.')+ln(kc('OK',150),'Pause, puis reprise.')+ln(kc(BACK,150),'Arrêter et revenir.')});
 T.push({m:'Recherche',k:'Onglet',t:'Recherche',h:
  '<p>Pour savoir où regarder un film ou une série.</p>'+
  '<p>Écrivez le titre avec le clavier qui s\'affiche à l\'écran, puis validez.</p>'+
  '<p>Sav TV montre où le trouver en France : <b>gratuit</b>, avec un abonnement, ou en location.</p>'});
 T.push({m:'Réglages',k:'Onglet',t:'Réglages',h:
  '<p>Tout ce qui touche à la télé, sans chercher dans les menus :</p><ul><li><b>Mode image</b> et <b>Mode son</b>.</li><li><b>Entrée</b> : Antenne TV, HDMI (lecteur, console…).</li><li><b>Son</b> : volume, couper le son.</li><li><b>Télé</b> : minuterie de veille, éteindre.</li></ul>'+
  '<p>Et cette <b>Aide</b>, tout en haut des Réglages.</p>'+(andr()?'':'<p>Raccourci : le bouton '+dot('b')+' <b>bleu</b>.</p>')});
 T.push({m:'Chaînes TV',k:'Regarder la télé',t:'Chaînes TV',h:
  (andr()?'<p>Depuis l\'accueil, rangée <b>En direct</b> : choisissez une chaîne puis '+kc('OK')+'.</p>':'<p>Bouton '+dot('y')+' <b>jaune</b>, ou '+kc('CH +')+' / '+kc('CH \u2212')+', ou la rangée <b>En direct</b> de l\'accueil.</p>')+
  ln(kc('\u25B2 \u25BC',150),'Chaîne d\'avant / chaîne suivante.')+ln(kc('OK',150),'Afficher la liste des chaînes. '+kc('\u25B2 \u25BC')+' puis '+kc('OK')+' pour en choisir une.')+
  (andr()?'':ln(kc('0 \u2013 9',150),'Taper directement le numéro de la chaîne.'))+ln(kc(BACK,150),'Revenir à l\'accueil.')});
 T.push({m:'Un souci ?',k:'Pas de panique',t:'Un souci ?',h:
  '<ul><li><b>« Serveur injoignable »</b> : l\'ordinateur Sav TV doit rester allumé. Attendez une minute : Sav TV réessaie tout seul.</li>'+
  '<li><b>Une vidéo ne démarre pas</b> : '+kc(BACK)+', puis '+kc('OK')+' pour relancer. Ou essayez une autre chaîne.</li>'+
  '<li><b>Plus de son</b> : bouton Volume +, ou Réglages › Son › Rétablir le son.</li>'+
  '<li><b>Perdu ?</b> '+kc(BACK)+' plusieurs fois'+(andr()?'':', ou le bouton '+dot('r')+' rouge')+' : retour à l\'accueil.</li></ul>'});
 T.push({m:'Revoir la bienvenue',k:'Les 3 écrans du début',t:'Revoir la bienvenue',act:'wel',h:'<p>Les trois écrans du premier démarrage : les boutons, les onglets, les raccourcis.</p><p>Appuyez sur '+kc('OK')+' pour les revoir.</p>'});
 var on=wantWelcome();
 T.push({m:'Bienvenue au démarrage : '+(on?'Oui':'Non'),k:'Option',t:'Bienvenue au démarrage',act:'tog',h:'<p>'+(on?'La bienvenue s\'affichera au prochain démarrage de Sav TV.':'La bienvenue ne s\'affiche plus au démarrage.')+'</p><p>Appuyez sur '+kc('OK')+' pour '+(on?'ne plus l\'afficher.':'la réafficher.')+'</p>'});
 return T}
var PAGES=[
 {t:'Bienvenue sur Sav TV',s:'La télé, les films et la musique au même endroit. Tout se fait avec trois boutons.',b:['Suivant','Ne plus afficher']},
 {t:'En haut, les onglets',s:'Appuyez sur \u25B2 pour monter jusqu\'aux onglets, puis \u25C0 \u25B6 et OK.',b:['Suivant','Ne plus afficher']},
 {t:'Les raccourcis',s:'',b:['C\'est parti']}];
function page(i){var h='';
 if(i==0)h='<div class="g3"><div class="cx">'+kc(ARROWS)+'<b>Flèches</b><span class="d">se déplacer</span></div><div class="cx">'+kc('OK')+'<b>OK</b><span class="d">choisir, ouvrir</span></div><div class="cx">'+kc(BACK)+'<b>RETOUR</b><span class="d">revenir en arrière</span></div></div>';
 if(i==1)h='<div class="tabs"><span>Accueil</span><span>Films et séries</span><span>Musique</span><span>Recherche</span><span>Réglages</span></div><div class="lst">'+
  '<div><b>Accueil</b> la télé en direct, vos reprises, vos applis</div><div><b>Films et séries</b> des films gratuits, sans abonnement</div><div><b>Musique</b> les chansons du moment, en clips</div><div><b>Recherche</b> savoir où regarder un film</div><div><b>Réglages</b> image, son, entrées… et l\'aide</div></div>';
 if(i==2)h='<div class="lst lst2">'+(andr()?'':'<div>'+kc('CH + / CH \u2212')+' changer de chaîne TV</div><div>'+kc('0 \u2013 9')+' taper le numéro d\'une chaîne</div>')+'<div>'+kc(BACK)+' perdu ? Plusieurs appuis : retour à l\'accueil</div></div>'+(andr()?'':colors())+'<div class="lst lst2"><div class="end">Pour revoir ces explications : <b>Réglages › Aide</b></div></div>';
 return h}
/* ---------- dessin ---------- */
var CSS='#aide{position:absolute;left:0;top:0;width:1920px;height:1080px;overflow:hidden;display:none;z-index:90;color:#fff;background:#0b0b10;font-family:Inter,Helvetica,Arial,sans-serif}'+
'#aide .bg{position:absolute;left:0;top:0;width:1920px;height:1080px;background:radial-gradient(circle at 18% 0%,#2b2440 0%,#141320 42%,#0b0b10 75%)}'+
'#aide .hd{position:absolute;left:96px;top:58px;font-size:64px;font-weight:800;letter-spacing:-2px}'+
'#aide .hint{position:absolute;right:96px;top:74px;height:52px;line-height:52px;padding:0 26px;border-radius:26px;background:rgba(255,255,255,.1);font-size:24px;font-weight:600;color:rgba(255,255,255,.8)}'+
'#aide .menu{position:absolute;left:96px;top:196px;width:560px}'+
'#aide .it{height:66px;line-height:66px;padding:0 30px;margin-bottom:8px;border-radius:33px;font-size:28px;font-weight:600;color:rgba(255,255,255,.72);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;-webkit-transition:-webkit-transform .2s;transition:transform .2s}'+
'#aide .it.sep{margin-top:26px}'+
'#aide .it.cur{color:#fff;background:rgba(255,255,255,.12)}'+
'#aide .it.f{background:#fff;color:#111;-webkit-transform:scale(1.04);transform:scale(1.04)}'+
'#aide .pane{position:absolute;left:720px;top:196px;width:1104px;height:840px}'+
'#aide .kk{font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.6)}'+
'#aide .tt{margin:8px 0 26px;font-size:56px;font-weight:800;letter-spacing:-1.5px;line-height:64px}'+
'#aide .tx{font-size:30px;line-height:44px;color:rgba(255,255,255,.88)}'+
'#aide .tx.nr{width:800px}'+
'#aide .tx p{margin:0 0 22px}#aide .tx ul{margin:0 0 22px;padding:0 0 0 34px}#aide .tx li{margin:0 0 14px}#aide .tx b{color:#fff}'+
'#aide .ln{position:relative;min-height:52px;margin:0 0 18px;padding-left:190px}'+
'#aide .lk{position:absolute;left:0;top:0}'+
'#aide .lt{padding-top:4px}'+
'#aide .kc{display:inline-block;min-width:48px;height:46px;line-height:40px;padding:0 14px;border:3px solid rgba(255,255,255,.85);border-radius:14px;font-size:24px;font-weight:800;text-align:center;color:#fff;vertical-align:middle;white-space:nowrap;letter-spacing:1px}'+
'#aide .dot{display:inline-block;width:30px;height:30px;border-radius:15px;margin:0 10px 0 0;vertical-align:-5px}'+
'#aide .sub{margin:28px 0 14px;font-size:26px;color:rgba(255,255,255,.66)}'+
'#aide .cols span{display:inline-block;margin-right:24px;font-size:28px;font-weight:600;white-space:nowrap}'+
'#aide .rmt{position:absolute;right:20px;top:20px}'+
/* bienvenue */
'#aide .wel{position:absolute;left:0;top:0;width:1920px;height:1080px;text-align:center}'+
'#aide .wel .logo{position:absolute;left:880px;top:84px;width:160px;height:132px;border-radius:24px}'+
'#aide .wel .wt{position:absolute;left:0;top:250px;width:1920px;font-size:80px;font-weight:800;letter-spacing:-2.5px}'+
'#aide .wel .ws{position:absolute;left:260px;top:360px;width:1400px;font-size:32px;line-height:46px;font-weight:600;color:rgba(255,255,255,.72)}'+
'#aide .wel .wc{position:absolute;left:0;top:470px;width:1920px}'+
'#aide .g3 .cx{display:inline-block;vertical-align:top;width:380px;height:300px;margin:0 22px;border-radius:28px;background:rgba(255,255,255,.08);padding-top:56px}'+
'#aide .g3 .kc{height:84px;line-height:76px;font-size:40px;padding:0 26px;border-radius:22px}'+
'#aide .g3 b{display:block;margin-top:34px;font-size:40px;font-weight:800}#aide .g3 .d{display:block;margin-top:8px;font-size:28px;color:rgba(255,255,255,.7)}'+
'#aide .wel .tabs{display:inline-block;height:68px;padding:6px;border-radius:34px;background:rgba(48,48,56,.9);white-space:nowrap}'+
'#aide .wel .tabs span{display:inline-block;height:56px;line-height:56px;padding:0 30px;border-radius:28px;font-size:26px;font-weight:600;color:rgba(255,255,255,.8)}'+
'#aide .wel .tabs span:first-child{background:#fff;color:#111}'+
'#aide .lst{width:1100px;margin:36px auto 0;text-align:left;font-size:30px;line-height:42px;color:rgba(255,255,255,.8)}'+
'#aide .lst div{margin-bottom:10px}#aide .lst b{display:inline-block;width:300px;color:#fff}'+
'#aide .lst2{margin-top:0;font-size:32px}#aide .lst2 div{margin-bottom:26px}#aide .lst2 .kc{margin-right:24px;min-width:230px}#aide .lst2 .end{margin-top:40px;color:rgba(255,255,255,.7)}'+
'#aide .wel .cols{margin:30px auto 0;width:1100px;text-align:left}'+
'#aide .btns{position:absolute;left:0;top:890px;width:1920px;white-space:nowrap}'+
'#aide .bt{display:inline-block;height:76px;line-height:76px;padding:0 56px;margin:0 14px;border-radius:38px;background:rgba(255,255,255,.14);font-size:30px;font-weight:600;color:rgba(255,255,255,.85);-webkit-transition:-webkit-transform .2s;transition:transform .2s}'+
'#aide .bt.f{background:#fff;color:#111;-webkit-transform:scale(1.06);transform:scale(1.06)}'+
'#aide .dots{position:absolute;left:0;top:1010px;width:1920px}#aide .dots i{display:inline-block;width:12px;height:12px;border-radius:6px;margin:0 7px;background:rgba(255,255,255,.3)}#aide .dots i.v{background:#fff}';
function mk(){if(root)return;var st=document.createElement('style');st.textContent=CSS;document.head.appendChild(st);
 root=UI.el('div','');root.id='aide';root.innerHTML='<div class="bg"></div><div class="hd">Aide</div><div class="hint">'+BACK+' pour revenir</div><div class="menu"></div><div class="pane"></div><div class="wel"></div>';
 document.body.appendChild(root);menu=root.querySelector('.menu');pane=root.querySelector('.pane');wel=root.querySelector('.wel')}
function draw(){var T,i,h='';
 var aide=S.mode=='aide';root.querySelector('.hd').style.display=menu.style.display=pane.style.display=aide?'block':'none';wel.style.display=aide?'none':'block';
 root.querySelector('.hint').innerHTML=aide?BACK+' pour revenir':(S.pg>0?BACK+' écran d\'avant':BACK+' fermer');
 if(aide){T=topics();if(S.i>=T.length)S.i=T.length-1;
  for(i=0;i<T.length;i++)h+='<div class="it'+(T[i].act&&!T[i-1].act?' sep':'')+(i==S.i?' f':'')+'">'+esc(T[i].m)+'</div>';menu.innerHTML=h;
  var t=T[S.i];pane.innerHTML='<div class="kk">'+esc(t.k)+'</div><div class="tt">'+esc(t.t)+'</div><div class="tx'+(t.rmt?' nr':'')+'">'+t.h+'</div>'+(t.rmt?remote():'');return}
 var P=PAGES[S.pg];if(S.b>=P.b.length)S.b=0;
 h=(S.pg==0?'<img class="logo" src="assets/splash_logo.jpg">':'')+'<div class="wt">'+esc(P.t)+'</div>'+(P.s?'<div class="ws">'+esc(P.s)+'</div>':'')+'<div class="wc"'+(P.s?'':' style="top:400px"')+'>'+page(S.pg)+'</div><div class="btns">';
 for(i=0;i<P.b.length;i++)h+='<span class="bt'+(i==S.b?' f':'')+'">'+esc(P.b[i])+'</span>';
 h+='</div><div class="dots">';for(i=0;i<PAGES.length;i++)h+='<i'+(i==S.pg?' class="v"':'')+'></i>';wel.innerHTML=h+'</div>'}
function show(){mk();S.on=true;root.style.display='block';try{UI.showTop(false)}catch(e){}draw()}
function hide(){S.on=false;if(root)root.style.display='none'}
/* ---------- ouverture / retour ---------- */
function open(i,ret){S.ret=ret||null;S.i=i||0;S.mode='aide';show()}
function welcome(ret){S.wret=ret||null;S.mode='bienvenue';S.pg=0;S.b=0;show()}
function home(){try{ATV.open()}catch(e){}}
function endWelcome(){var r=S.wret;S.wret=null;if(r=='aide'){S.mode='aide';draw();return}hide();if(typeof r=='function')r();else home()}
function back(){if(S.mode=='bienvenue'){if(S.pg>0){S.pg--;S.b=0;draw();return}endWelcome();return}var r=S.ret;S.ret=null;hide();if(typeof r=='function')r();else home()}
function act(){if(S.mode=='bienvenue'){var lab=PAGES[S.pg].b[S.b];
  if(lab=='Suivant'){S.pg++;S.b=0;draw();return}
  if(lab=='Ne plus afficher'){setWelcome(false);endWelcome();UI.toast('La bienvenue ne s\'affichera plus.<br>Elle reste dans Réglages › Aide.',3500);return}
  setWelcome(false);endWelcome();return}
 var t=topics()[S.i];
 if(t.act=='wel'){S.wret='aide';S.mode='bienvenue';S.pg=0;S.b=0;draw();return}
 if(t.act=='tog'){var on=!wantWelcome();setWelcome(on);draw();UI.toast(on?'La bienvenue s\'affichera au prochain démarrage.':'La bienvenue ne s\'affichera plus au démarrage.',2500);return}
 if(S.i<topics().length-1){S.i++;draw()}}
function key(e){var k=e.keyCode,BK=(k==10009||k==8||k==27);if(BK&&e.preventDefault)e.preventDefault();
 if(BK){back();return}
 if(k==13){act();return}
 if(S.mode=='bienvenue'){var n=PAGES[S.pg].b.length;if(k==37&&S.b>0){S.b--;draw()}else if(k==39&&S.b<n-1){S.b++;draw()}return}
 if(k==38&&S.i>0){S.i--;draw()}else if(k==40&&S.i<topics().length-1){S.i++;draw()}}
function close(){S.ret=S.wret=null;hide()}
/* ---------- entrée « Aide » des Réglages (appelée par sys.js) ---------- */
function fromSet(tile,fn){S.tile=tile;try{SYS.close()}catch(e){}fn(function(){SYS.openSet('Aide')})}
function row(I){return {kind:'tile',t:'Aide',n:'pour bien démarrer',c:S.tile,items:[
 I('La télécommande','circle-help',function(){fromSet(0,function(r){open(0,r)})}),
 I('Les onglets','list',function(){fromSet(1,function(r){open(1,r)})}),
 I('Chaînes TV','tv',function(){fromSet(2,function(r){open(6,r)})}),
 I('Un souci ?','info',function(){fromSet(3,function(r){open(7,r)})}),
 I('Bienvenue','play',function(){fromSet(4,function(r){welcome(r)})})]}}
/* ---------- bienvenue au premier lancement ---------- */
var tries=0,touched=false;
/* montrée une fois l'accueil chargé (jamais par-dessus un écran vide), et pas si la télécommande a déjà servi */
function boot(){try{if(!wantWelcome())return;if(window.__tz&&localStorage.getItem('__qa_bienvenue')!='1')return}catch(e){return}
 if(touched||S.on||!window.ATV||!ATV.on)return;
 if(!(ATV.S.rows&&ATV.S.rows.length)||document.getElementById('srvset')||(window.FOYER&&FOYER.on)){if(tries++<120)setTimeout(boot,500);return}
 ATV.close();welcome(function(){ATV.open()})}
document.addEventListener('keydown',function(){if(!S.on)touched=true},true);
window.addEventListener('load',function(){setTimeout(boot,1700)});
return {open:open,welcome:welcome,close:close,key:key,row:row,boot:boot,get on(){return S.on},S:S}})();
