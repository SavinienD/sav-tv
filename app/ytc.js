/* Sav TV : compte YouTube (connexion par code comme l'appli YouTube des télés) pour l'onglet YouTube (ytv.js) et YouTube Music (ytm.js).
   Données : relais /yt/a/* (ytc.py). Les jetons restent sur le PC : la télé ne voit que le code à afficher et les rangées.
   Avec compte : Accueil = recommandations, Abonnements (fil + chaînes), Bibliothèque (À regarder plus tard, « J'aime », playlists), Historique YouTube,
   Compte (Se déconnecter) ; reprise à la position donnée par YouTube ; historique remonté à YouTube pendant la lecture.
   Sans compte : onglets d'origine + « Se connecter ». ES5 strict. Intégration : <script src="ytc.js"> après ytm.js (crochets yt_compte_hooks.py). */
var YTC=(function(){
var RL=UI.RL,esc=UI.esc;
var XI={user:'<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
 'log-out':'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/>',
 'log-in':'<path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" x2="3" y1="12" y2="12"/>',
 'refresh-cw':'<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
 shuffle:'<path d="m18 14 4 4-4 4"/><path d="m18 2 4 4-4 4"/><path d="M2 18h1.973a4 4 0 0 0 3.3-1.7l5.454-7.6a4 4 0 0 1 3.3-1.7H22"/><path d="M2 6h1.972a4 4 0 0 1 3.6 2.2"/><path d="M22 18h-6.041a4 4 0 0 1-3.3-1.8l-.359-.45"/>',
 'list-video':'<path d="M12 12H3"/><path d="M16 6H3"/><path d="M12 18H3"/><path d="m16 12 5 3-5 3v-6Z"/>',
 smartphone:'<rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/>',
 check:'<path d="M20 6 9 17l-5-5"/>',
 trash:'<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>'};
for(var q0 in XI)if(!ICON[q0])ICON[q0]=XI[q0];
function lsGet(k,d){try{var v=localStorage.getItem(k);return v?JSON.parse(v):d}catch(e){return d}}
function lsSet(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}
var A=lsGet('ytc_a',{on:false}),C={},LD={},ov=null,O={on:false},PR={id:''},NOOP=function(){};
function getJ(u,cb,to){var x=new XMLHttpRequest();x.open('GET',RL+u);x.timeout=to||20000;x.onload=function(){var d=null;if(x.status==200)try{d=JSON.parse(x.responseText)}catch(e){}if(d&&d.err)d=null;cb(d,x.status)};x.onerror=x.ontimeout=function(){cb(null,0)};x.send()}
function logT(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent(t));x.send()}catch(e){}}
function X(){return window.YTV&&YTV.X?YTV.X():null}
function M(){return window.YTM&&YTM.X?YTM.X():null}
function first(n){return (n||'').split(' ')[0]||'Compte'}
/* ---------- état du compte (relais : /yt/a/status.json, local, < 50 ms) ---------- */
function status(cb){getJ('yt/a/status.json',function(d){var ch=false;if(d&&d.on!=null){ch=(!!d.on)!=(!!A.on)||(d.name||'')!=(A.name||'');A=d;lsSet('ytc_a',{on:!!d.on,name:d.name||'',h:d.h||'',av:d.av||'',mode:d.mode||''});if(ch){C={};LD={}}}if(cb)cb(ch)},8000)}
/* ---------- onglets de YouTube ---------- */
function vTabs(){var x=X();if(!x||!x.tabsEl)return;var L=A.on?[{t:'Accueil',k:'home'},{t:'Abonnements',k:'subs'},{t:'Bibliothèque',k:'lib'},{t:'Recherche',k:'search'},{t:'Historique',k:'hist'},{t:first(A.name),k:'acct'}]
  :[{t:'Accueil',k:'home'},{t:'Chaînes',k:'chs'},{t:'Recherche',k:'search'},{t:'Historique',k:'hist'},{t:'Se connecter',k:'acct'}];
 var sig=L.map(function(t){return t.k+':'+t.t}).join('|');if(sig==C.tsig&&x.tabsEl.children.length==L.length)return;C.tsig=sig;
 var T=x.TABS;T.length=0;for(var i=0;i<L.length;i++)T.push(L[i]);
 if(!C.css6){C.css6=1;var st=document.createElement('style');st.textContent='#ytv .tabs.n6 .tab{padding:0 22px}#ytv[data-acc="1"] .brand small{display:none}';document.head.appendChild(st)}
 x.tabsEl.className='tabs'+(L.length>5?' n6':'');var rt=x.tabsEl.parentNode;if(rt)rt.setAttribute('data-acc',A.on?'1':'0');
 x.tabsEl.innerHTML=L.map(function(t){return '<div class="tab">'+(t.k=='acct'?ic(A.on?'user':'log-in',24)+' ':'')+esc(t.t)+'</div>'}).join('');
 var S=x.S,okv=false,j;for(j=0;j<L.length;j++)if(L[j].k==S.tabView)okv=true;if(!okv&&S.view!='chan'&&S.view!='pl')S.tabView='home';for(j=0;j<L.length;j++)if(L[j].k==(S.tabView||'home'))S.tab=j;x.drawTabs()}
function vopen(){vTabs();status(function(ch){vTabs();var x=X();if(ch&&x&&x.S.on&&x.S.view!='search'){var v=x.S.view;if(!A.on&&(v=='subs'||v=='lib'))v='home';x.show(v=='chan'||v=='pl'?'home':v,true)}})}
/* ---------- éléments ---------- */
function plI(x,p){return {kind:'p',x:{id:p.id,img:p.img,d:p.n||'',t:p.t},id:'pl:'+p.id,kk:'Playlist'+(p.ch?' · '+p.ch:''),t:p.t,m:p.n||'',img:p.img,bd:p.img,lab:p.t,go:function(){openPl(p)}}}
function mapItems(x,L,kk){var out=[];for(var i=0;i<L.length;i++){var z=L[i],t=z.type||'v';if(t=='v')out.push(x.vI(z,kk+(z.ch||'')));else if(t=='pl')out.push(plI(x,z));else if(t=='ch')out.push(x.cI(z,'Abonnement'))}return out}
function loadingRow(x,t){return [{t:t,items:[x.aI('clock','Chargement…','Ton compte YouTube',NOOP)]}]}
function resumeRow(x){var L=x.resume();return L.length?[{t:'Reprendre',items:L.map(function(z){return x.vI(z,'Reprendre · '+(z.ch||''))})}]:[]}
function rows(v){var x=X();if(!x)return null;
 if(v=='acct')return acctRows(x);
 if(v=='pl')return plRows(x);
 if(!A.on)return null;var d=C[v],R;
 if(v=='home'){if(!d||!d.rows||!d.rows.length)return null;R=resumeRow(x);d.rows.forEach(function(r){R.push({t:r.t,items:mapItems(x,r.items,'Pour toi · ')})});return R}
 if(v=='subs'){if(!d||(!d.rows&&!d.chans))return loadingRow(x,'Abonnements');R=[];var ch=(d.chans||[]).map(function(c){return x.cI(c,'Abonnement')});
  (d.rows||[]).forEach(function(r,i){R.push({t:r.t,items:mapItems(x,r.items,'Abonnements · ')});if(i==0&&ch.length)R.push({t:'Vos abonnements · '+ch.length+' chaînes',items:ch})});
  if(!(d.rows||[]).length&&ch.length)R.push({t:'Vos abonnements · '+ch.length+' chaînes',items:ch});if(!R.length)R.push({t:'Abonnements',items:[x.aI('search','Aucun abonnement','Abonne-toi à des chaînes sur YouTube',NOOP)]});return R}
 if(v=='lib'){if(!d||!d.rows)return loadingRow(x,'Bibliothèque');R=[];d.rows.forEach(function(r){var it=mapItems(x,r.items,r.t+' · ');
   if(r.k=='WL'||r.k=='LL')it.push(x.aI('list-video','Tout voir',r.t,(function(k,t){return function(){openPl({id:k,t:t})}})(r.k,r.t)));R.push({t:r.t,items:it})});
  if(!R.length)R.push({t:'Bibliothèque',items:[x.aI('list-video','Bibliothèque vide','Rien à regarder plus tard ni de playlist',NOOP)]});return R}
 if(v=='hist'){if(!d||!d.rows)return null;R=resumeRow(x);d.rows.forEach(function(r){R.push({t:r.t,items:mapItems(x,r.items,'Historique · ')})});
  R.push({t:'Gérer',items:[x.aI('trash','Effacer l\'historique local','Positions de reprise de cette télé (l\'historique YouTube reste sur ton compte)',function(){x.S.HL=[];x.Hsave();UI.toast('Historique local effacé',2000);x.render(true)})]});return R}
 return null}
function acctRows(x){var R=[];
 if(A.on){var I={kk:'Compte YouTube'+(A.mode=='cookies'?' · cookies du navigateur':''),t:A.name||'Compte YouTube',m:[A.h,'Connecté : recommandations, abonnements, bibliothèque et YouTube Music'].filter(function(a){return a}).join('  ·  '),av:A.av};
  var me={kind:'c',c:{id:'',n:A.name||'Compte',av:A.av||'',subs:A.h||''},kk:I.kk,t:I.t,m:I.m,av:A.av,lab:A.name,info:I,go:function(){UI.toast('Connecté : '+esc(A.name||''),2000)}};
  var rf=x.aI('refresh-cw','Actualiser','Recommandations, abonnements, bibliothèque',function(){C={};LD={};UI.toast('Actualisation…',1500);status(function(){vTabs()})});
  var lo=x.aI('log-out','Se déconnecter','Retire le compte de Sav TV (jetons effacés du PC)',function(){if(Date.now()-(C.lo||0)>4000){C.lo=Date.now();UI.toast('OK encore une fois pour te déconnecter',3500);return}
   getJ('yt/a/logout.json',function(d){if(!d){UI.toast('Déconnexion impossible (serveur injoignable)',2500);return}A={on:false};lsSet('ytc_a',A);C={};LD={};vTabs();UI.toast('Compte YouTube déconnecté',2500);var y=X();if(y){y.S.tab=0;y.show('home',true)}})});
  rf.info=I;lo.info=I;R.push({t:'Compte YouTube',items:[me,rf,lo]});return R}
 var I2={kk:'Compte YouTube',t:'Connecte ton YouTube',m:A.err?'Session expirée : reconnecte-toi':'Tes recommandations, abonnements, playlists et ta musique, comme l\'appli YouTube'};
 var li=x.aI('log-in','Se connecter','Avec un code sur youtube.com/activate',openLogin);li.info=I2;var wi=x.aI('smartphone','Comment ça marche ?','Un code s\'affiche ; tu le saisis sur ton téléphone',function(){UI.toast('Les jetons restent sur le PC de Sav TV, jamais sur la télé',3500)});wi.info=I2;
 R.push({t:'Compte YouTube',items:[li,wi]});return R}
function openPl(p){var x=X();if(!x)return;C.plp=p;x.show('pl')}
function plRows(x){var p=C.plp;if(!p)return [];var d=C['pl:'+p.id],R=[],V=d?d.items.map(function(z){return x.vI(z,(d.t||p.t)+' · '+(z.ch||''))}):[];
 var I={kk:'Playlist'+(d?' · '+V.length+' vidéos':''),t:p.t||(d&&d.t)||'Playlist',m:p.ch||'',bd:p.img||(V.length?V[0].img:'')},Aa=[];
 if(!d)Aa.push(x.aI('clock','Chargement…',p.t,NOOP));
 else if(!V.length)Aa.push(x.aI('list-video','Playlist vide','',NOOP));
 else{Aa.push(x.aI('play','Tout lire',V.length+' vidéos',function(){x.playIt(V[0],V,0)}));Aa.push(x.aI('shuffle','Aléatoire','Ordre mélangé',function(){var L=V.slice();for(var i=L.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),t=L[i];L[i]=L[j];L[j]=t}x.playIt(L[0],L,0)}))}
 Aa.forEach(function(a){a.info=I});R.push({t:p.t||(d&&d.t)||'Playlist',items:Aa});if(V.length)R.push({t:'Vidéos',items:V});return R}
/* ---------- chargements (relais : cache, jamais plus de 1,5 s ; {pend:1} -> nouvel essai) ---------- */
function sigOf(d){try{return JSON.stringify(d.rows||d.items||[]).length+':'+(d.chans||[]).length+':'+((d.rows&&d.rows[0]&&d.rows[0].items[0]&&d.rows[0].items[0].id)||'')}catch(e){return ''}}
function rerender(v,n){var x=X();if(!x||!x.S.on||x.S.view!=v)return;var S=x.S,fresh=S.r==0&&(!S.R[0]||S.R[0].c==0);
 /* pas encore bougé (1re rangée, 1re carte) : tout de suite, depuis le début des nouvelles rangées (sinon « Gérer » d'avant resterait focalisée) ;
    sinon on attend 2,5 s sans touche pour ne pas bouger l'écran sous les doigts */
 if(fresh){delete S.pos[v];x.render(false);return}
 if(Date.now()-(S.lk||0)<2500&&(n||0)<10){setTimeout(function(){rerender(v,(n||0)+1)},1500);return}x.render(true)}
function load(v,n){var key=v=='pl'?'pl:'+C.plp.id:v,u=v=='pl'?'yt/a/pl.json?id='+encodeURIComponent(C.plp.id):'yt/a/'+v+'.json';if(LD[key])return;LD[key]=1;
 getJ(u,function(d){LD[key]=0;if(!d)return;if(d.off){status(function(){vTabs()});return}
  if(d.pend){if((n||0)<10)setTimeout(function(){load(v,(n||0)+1)},2500);return}
  var sg=sigOf(d);if(sg==C[key+'#'])return;C[key+'#']=sg;C[key]=d;rerender(v)},20000)}
function shown(v){if(v=='acct'){status(function(ch){if(ch){vTabs();rerender('acct')}});return}if(v=='pl'&&C.plp){load('pl');return}
 if(A.on&&(v=='home'||v=='subs'||v=='lib'||v=='hist'))load(v)}
/* ---------- historique remonté à YouTube (toutes les 30 s pendant la lecture, comme l'appli officielle) ---------- */
function prog(id,p,d){if(!A.on||!id)return;var now=Date.now();
 function send(ev){getJ('yt/a/watch?id='+id+'&ev='+ev+'&t='+Math.floor(p)+'&d='+Math.floor(d||0),NOOP,8000)}
 if(PR.id!=id){PR={id:id,t:now,last:p};send('start');return}
 if(now-PR.t>=30000||Math.abs(p-PR.last)>45){PR.t=now;PR.last=p;send(d&&p>=d-30?'end':'prog')}}
/* ---------- écran de connexion (code) ---------- */
function css(){var s=document.createElement('style');s.textContent="#ytc{position:absolute;left:0;top:0;width:1920px;height:1080px;z-index:64;display:none;color:#fff;font-family:Inter,Helvetica,Arial,sans-serif;background:#0b0b0f;overflow:hidden}"+
 "#ytc .gl{position:absolute;left:-300px;top:-420px;width:1400px;height:1400px;border-radius:700px;background:radial-gradient(circle,rgba(255,0,0,.22),rgba(255,0,0,0) 65%);background:-webkit-radial-gradient(circle,rgba(255,0,0,.22),rgba(255,0,0,0) 65%)}"+
 "#ytc .br{position:absolute;left:96px;top:56px;height:56px;line-height:56px;font-size:30px;font-weight:800}#ytc .br svg{vertical-align:-11px;margin-right:12px}"+
 "#ytc .h1{position:absolute;left:160px;top:190px;width:1100px;font-size:64px;font-weight:800;letter-spacing:-1.5px;line-height:74px}"+
 "#ytc .st{position:absolute;left:160px;width:1000px}#ytc .st .n{position:absolute;left:0;top:0;width:56px;height:56px;line-height:56px;border-radius:28px;background:rgba(255,255,255,.14);text-align:center;font-size:28px;font-weight:800}"+
 "#ytc .st .t{margin-left:84px;font-size:30px;font-weight:600;line-height:42px;color:rgba(255,255,255,.82);padding-top:7px}#ytc .st .u{margin-left:84px;margin-top:8px;font-size:54px;font-weight:800;letter-spacing:-.5px;color:#fff}"+
 "#ytc .cd{position:absolute;left:244px;top:690px;height:140px;line-height:140px;padding:0 48px;border-radius:28px;background:#fff;color:#0b0b0f;font-size:88px;font-weight:800;letter-spacing:8px;white-space:nowrap}"+
 "#ytc .cd.ld{background:rgba(255,255,255,.12);color:rgba(255,255,255,.5);font-size:40px;letter-spacing:0}"+
 "#ytc .ph{position:absolute;left:1440px;top:210px;width:360px;height:640px;border-radius:56px;border:10px solid rgba(255,255,255,.18);background:rgba(255,255,255,.04)}"+
 "#ytc .ph .bar{position:absolute;left:36px;right:36px;top:70px;height:58px;line-height:58px;border-radius:29px;background:rgba(255,255,255,.12);font-size:22px;font-weight:700;text-align:center;color:rgba(255,255,255,.85)}"+
 "#ytc .ph .box{position:absolute;left:28px;right:28px;top:230px;height:88px;line-height:88px;border-radius:16px;border:3px solid #ff3b3b;font-size:27px;font-weight:800;text-align:center;letter-spacing:1px;white-space:nowrap;overflow:hidden}"+
 "#ytc .ph .bt{position:absolute;left:36px;right:36px;top:350px;height:70px;line-height:70px;border-radius:35px;background:#3ea6ff;color:#0b0b0f;font-size:26px;font-weight:800;text-align:center}"+
 "#ytc .ph .ok{position:absolute;left:0;right:0;top:480px;text-align:center;color:rgba(255,255,255,.55);font-size:22px}"+
 "#ytc .ft{position:absolute;left:160px;right:160px;bottom:70px;font-size:24px;font-weight:600;color:rgba(255,255,255,.6)}#ytc .ft b{color:#fff}"+
 "#ytc .wt{position:absolute;left:244px;top:870px;font-size:26px;font-weight:600;color:rgba(255,255,255,.75)}#ytc .wt i{display:inline-block;width:22px;height:22px;margin-right:14px;vertical-align:-3px;border-radius:11px;border:4px solid rgba(255,255,255,.25);border-top-color:#fff;-webkit-animation:ytcr .9s linear infinite;animation:ytcr .9s linear infinite}"+
 "@-webkit-keyframes ytcr{to{-webkit-transform:rotate(360deg)}}@keyframes ytcr{to{transform:rotate(360deg)}}"+
 "#ytc .ok2{position:absolute;left:0;top:380px;width:1920px;text-align:center;display:none}#ytc .ok2 .c{display:inline-block;width:150px;height:150px;line-height:150px;border-radius:75px;background:#2bb24c}#ytc .ok2 .c svg{vertical-align:-20px}"+
 "#ytc .ok2 .m{margin-top:40px;font-size:56px;font-weight:800}#ytc .ok2 .s{margin-top:14px;font-size:28px;color:rgba(255,255,255,.7)}#ytc.done .ok2{display:block}#ytc.done .h1,#ytc.done .st,#ytc.done .cd,#ytc.done .ph,#ytc.done .wt{display:none}";
 document.head.appendChild(s)}
function mkOv(){css();ov=UI.el('div','');ov.id='ytc';
 ov.innerHTML='<div class="gl"></div><div class="br">'+brandSvg('youtube',44)+'YouTube</div><div class="h1">Connecte ton compte YouTube</div>'+
  '<div class="st" style="top:340px"><div class="n">1</div><div class="t">Sur ton téléphone ou ton ordinateur, va sur</div><div class="u">youtube.com/activate</div></div>'+
  '<div class="st" style="top:540px"><div class="n">2</div><div class="t">Connecte-toi à ton compte Google, puis saisis ce code :</div></div>'+
  '<div class="cd ld">Demande du code…</div><div class="wt"></div>'+
  '<div class="ph"><div class="bar">youtube.com/activate</div><div class="box">———</div><div class="bt">Continuer</div><div class="ok">puis « Autoriser »</div></div>'+
  '<div class="ft"></div><div class="ok2"><div class="c">'+ic('check',80,'#fff')+'</div><div class="m"></div><div class="s">Tes recommandations arrivent…</div></div>';
 document.body.appendChild(ov)}
function mmss(s){s=Math.max(0,Math.floor(s));return Math.floor(s/60)+':'+('0'+s%60).slice(-2)}
function drawOv(){if(!ov)return;var cd=ov.querySelector('.cd'),wt=ov.querySelector('.wt'),ft=ov.querySelector('.ft'),bx=ov.querySelector('.ph .box');ov.className=O.st=='ok'?'done':'';
 if(O.st=='load'){cd.className='cd ld';cd.textContent='Demande du code à Google…';wt.innerHTML='';bx.textContent='———'}
 else if(O.st=='code'){var left=O.d.exp-(Date.now()-O.t0)/1000;cd.className='cd';cd.textContent=O.d.code;bx.textContent=O.d.code;wt.innerHTML='<i></i>En attente de ta validation…  ·  code valable encore '+mmss(left);if(left<=0){O.st='exp';drawOv();return}}
 else if(O.st=='exp'){cd.className='cd ld';cd.textContent='Code expiré';wt.innerHTML='OK pour un nouveau code'}
 else if(O.st=='den'){cd.className='cd ld';cd.textContent='Connexion refusée';wt.innerHTML='OK pour réessayer'}
 else if(O.st=='err'){cd.className='cd ld';cd.textContent=O.msg||'Erreur';wt.innerHTML='OK pour réessayer'}
 else if(O.st=='ok'){ov.querySelector('.ok2 .m').textContent='Connecté'+(O.name?' : '+O.name:'')}
 ft.innerHTML='Aussi possible sur <b>'+esc((O.d&&O.d.url2)||'google.com/device')+'</b>  ·  Les jetons restent sur le PC, jamais sur la télé  ·  RETOUR pour annuler'}
function openLogin(){if(!ov)mkOv();O={on:true,st:'load'};ov.style.display='block';drawOv();var me=O;
 getJ('yt/a/login/start.json',function(d){if(O!==me||!O.on)return;if(!d||!d.code){O.st='err';O.msg=(d&&d.err)||'Serveur injoignable';drawOv();return}O.d=d;O.st='code';O.t0=Date.now();drawOv();logT('ytc code affiché');poll(me)},15000);
 clearInterval(C.ovT);C.ovT=setInterval(function(){if(!O.on){clearInterval(C.ovT);return}if(O.st=='code')drawOv()},1000)}
function poll(me){clearTimeout(C.pT);C.pT=setTimeout(function(){if(O!==me||!O.on||O.st!='code')return;
 getJ('yt/a/login/poll.json',function(d){if(O!==me||!O.on)return;var s=d&&d.st;
  if(s=='ok'){O.st='ok';O.name=d.name||'';drawOv();logT('ytc compte connecté');status(function(){C={};LD={};vTabs();setTimeout(function(){closeOv();var x=X();if(x&&x.S.on){x.S.tab=0;x.show('home',true)}},2200)});return}
  if(s=='expired'||s=='none'){O.st='exp';drawOv();return}if(s=='denied'){O.st='den';drawOv();return}poll(me)},15000)},Math.max(3,(me.d&&me.d.iv)||5)*1000)}
function closeOv(){O.on=false;clearTimeout(C.pT);clearInterval(C.ovT);if(ov)ov.style.display='none'}
function key(k){if(!O.on)return false;var BK=(k==10009||k==461||k==8||k==27);if(BK){closeOv();return true}
 if(k==13&&(O.st=='exp'||O.st=='den'||O.st=='err'))openLogin();return true}
/* ---------- YouTube Music ---------- */
function mTabs(m){var T=m.TABS,has=-1;for(var i=0;i<T.length;i++)if(T[i].k=='lib')has=i;if(A.on&&has<0)T.splice(1,0,{t:'Bibliothèque',k:'lib'});if(!A.on&&has>=0){T.splice(has,1);if(m.S.tabView=='lib')m.S.tabView='home'}
 for(var j=0;j<T.length;j++)if(T[j].k==(m.S.tabView||'home'))m.S.tab=j;m.drawTabs()}
function mopen(){var m=M();if(!m)return;mTabs(m);if(m.S.home&&(!!m.S.home.acct)!=(!!A.on))m.S.home=null;
 status(function(ch){mTabs(m);if(ch){C.mlib=null;if(m.S.on){m.S.home=null;m.loadHome();if(m.S.view=='lib'&&!A.on)m.show('home',true)}}})}
function mrows(v){var m=M();if(!m||v!='lib')return null;
 if(!A.on)return [{t:'Bibliothèque',items:[m.act('log-in','Se connecter','YouTube › Se connecter',function(){if(window.YTM)YTM.close();if(window.YTV){YTV.open('acct');openLogin()}})]}];
 var d=C.mlib;if(!d||!d.rows)return [{t:'Bibliothèque',items:[m.act('clock','Chargement…','Ta bibliothèque YouTube Music',NOOP)]}];
 var R=[];d.rows.forEach(function(r){var tl=r.items.filter(function(z){return z.k=='t'});R.push({t:r.t,items:r.items.map(function(z){var i=m.it(z,r.t);if(z.k=='t')i.list=tl;return i})})});
 if(!R.length)R.push({t:'Bibliothèque',items:[m.act('list-music','Bibliothèque vide','',NOOP)]});return R}
function mshown(v){if(v!='lib'||!A.on)return;mload(0)}
function mload(n){if(LD.mlib)return;LD.mlib=1;getJ('yt/a/m/lib.json',function(d){LD.mlib=0;if(!d)return;if(d.pend){if(n<10)setTimeout(function(){mload(n+1)},2500);return}
 var sg=sigOf(d);if(sg==C['mlib#'])return;C['mlib#']=sg;C.mlib=d;var m=M();if(m&&m.S.on&&m.S.view=='lib'){if(Date.now()-(m.S.lk||0)<2500)setTimeout(function(){m.render(true)},2500);else m.render(true)}},20000)}
function mretry(n){n=n||0;if(n>8)return;clearTimeout(C.mrT);C.mrT=setTimeout(function(){getJ('yt/m/home.json',function(d){var m=M();if(!m||!d)return;if(d.pend){mretry(n+1);return}
 m.S.home=d;if(m.S.on&&m.S.view=='home')m.render(true)},45000)},3000)}
return {vopen:vopen,rows:rows,shown:shown,key:key,prog:prog,login:openLogin,mopen:mopen,mrows:mrows,mshown:mshown,mretry:mretry,get A(){return A}}})();
