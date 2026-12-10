/* Sav TV — « Mon foyer » : comptes et goûts de la maison (Twitch, YouTube, musique). ES5 pour Tizen 3.
   Données : relais /foyer/... (profil.json dans %ProgramData%\SavTV sur le PC). Aucun jeton n'arrive ici.
   API : FOYER.open(section) / close() / key(e) / on / ready() / twLogins() / langue() / twAdd(login) / musFav(item) / setRow(I) */
var FOYER=(function(){
var RL=UI.RL,esc=UI.esc;
var S={on:false,zone:'menu',m:0,i:0,top:0,P:null,stack:[],code:null,poll:null,confirm:-1,inp:null,busy:false};
var SECS=[{k:'tw',t:'Twitch',ic:'twitch'},{k:'yt',t:'YouTube',ic:'youtube'},{k:'mus',t:'Musique',ic:'music'},{k:'foy',t:'Le foyer',ic:'users'}];
var LANG={fr:'Français',en:'English',es:'Español',it:'Italiano',de:'Deutsch',pt:'Português',nl:'Nederlands',ar:'العربية'};
var PAYS=null,root,menuEl,hdrEl,listEl,inpEl,ROWH=96,VIS=7;
function J(p,cb,ms){var x=new XMLHttpRequest();x.open('GET',RL+'foyer/'+p);x.timeout=ms||20000;
 x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb(x.status>=200&&x.status<300&&r!=null,r||{err:'erreur '+x.status})};
 x.onerror=x.ontimeout=function(){cb(false,{err:'Le PC Sav TV ne répond pas'})};x.send()}
function q(o){var a=[];for(var k in o)a.push(encodeURIComponent(k)+'='+encodeURIComponent(o[k]));return a.join('&')}
function img(u,w,h){return u?RL+'img?m=cover&w='+w+'&h='+h+'&u='+encodeURIComponent(u):''}
function toast(t,ms){try{UI.toast(t,ms||2500)}catch(e){}}
function nfmt(n){if(n>=1e6)return (Math.round(n/1e5)/10+' M').replace('.',',');if(n>=1e3)return (Math.round(n/100)/10+' k').replace('.',',');return String(n)}
/* ---------- profil ---------- */
function load(cb){J('profil.json',function(ok,d){if(ok&&d&&d.twitch){S.P=d;sync()}if(cb)cb(ok)})}
function sync(){try{localStorage.setItem('twfav',JSON.stringify(S.P.twitch.streamers||[]))}catch(e){}}  /* tw.js lit encore twfav */
function ready(){return !!S.P}
function twLogins(){return S.P?(S.P.twitch.streamers||[]).slice():null}
function langue(){return (S.P&&S.P.langue)||'fr'}
function twAdd(l){J('tw/ajouter?'+q({login:l}),function(ok){if(ok)load()})}
function musFav(it){if(!it)return;J('mus/fav/ajouter?'+q({it:JSON.stringify({k:it.k||'',t:it.t||'',a:it.a||'',img:it.img||''})}),function(ok,r){
 toast(ok?'&#9733; Ajouté à tes favoris':(r.err||'Favori impossible'),2500);if(ok)load()})}
/* ---------- écran ---------- */
function css(){var s=document.createElement('style');s.textContent=
'#foy{position:absolute;left:0;top:0;width:1920px;height:1080px;z-index:90;display:none;background:#0b0b10;background:-webkit-radial-gradient(20% 0%,circle,#262236 0%,#0b0b10 60%);background:radial-gradient(circle at 20% 0%,#262236 0%,#0b0b10 60%);color:#fff;font-family:Inter,Helvetica,Arial,sans-serif;overflow:hidden}'+
'#foy .ttl{position:absolute;left:96px;top:84px;font-size:64px;font-weight:800;letter-spacing:-1.5px}#foy .ttl small{display:block;font-size:28px;font-weight:600;color:#9a9aab;letter-spacing:0;margin-top:6px;height:36px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;width:540px}'+
'#foy .mn{position:absolute;left:80px;top:300px;width:540px}'+
'#foy .mi{position:relative;height:96px;margin-bottom:14px;border-radius:22px;padding:0 0 0 104px;line-height:96px;font-size:36px;font-weight:700;color:#d7d7e0;-webkit-transition:-webkit-transform .15s,background .15s;transition:transform .15s,background .15s}'+
'#foy .mi .ic{position:absolute;left:28px;top:22px;width:52px;height:52px;line-height:52px;text-align:center}'+
'#foy .mi.sel{background:rgba(255,255,255,.08);color:#fff}#foy .mi.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.05);transform:scale(1.05);box-shadow:0 18px 40px rgba(0,0,0,.45)}'+
'#foy .pn{position:absolute;left:700px;top:84px;width:1124px;height:880px}'+
'#foy .hd{font-size:30px;line-height:1.4;color:#c9c9d3;min-height:60px}#foy .hd h3{margin:0 0 12px;font-size:44px;color:#fff;font-weight:800;letter-spacing:-.5px}'+
'#foy .code{display:inline-block;margin:18px 0 10px;padding:22px 44px;font:800 104px/1 Inter,Helvetica,Arial,sans-serif;letter-spacing:14px;background:#17141f;border:4px solid #9146FF;border-radius:28px;color:#fff}'+
'#foy .acct{position:relative;height:120px;padding-left:140px;margin-bottom:8px}#foy .acct i{position:absolute;left:0;top:0;width:120px;height:120px;border-radius:60px;background:#2a2a38 center/cover no-repeat}'+
'#foy .acct b{display:block;font-size:44px;color:#fff;padding-top:14px}#foy .acct span{font-size:28px;color:#9a9aab}'+
'#foy .ls{position:relative;margin-top:28px;overflow:hidden}'+
'#foy .r{position:relative;height:84px;margin-bottom:12px;border-radius:20px;background:rgba(255,255,255,.06);padding:0 150px 0 112px;-webkit-transition:-webkit-transform .15s,background .15s;transition:transform .15s,background .15s;white-space:nowrap}'+
'#foy .r.btn{padding-left:36px}#foy .r .av{position:absolute;left:18px;top:10px;width:64px;height:64px;border-radius:32px;background:#2a2a38 center/cover no-repeat;text-align:center;line-height:64px;color:#a98bff}'+
'#foy .r .t{font-size:32px;font-weight:700;line-height:84px;overflow:hidden;text-overflow:ellipsis}#foy .r.two .t{line-height:42px;padding-top:4px;height:46px}'+
'#foy .r .s{font-size:24px;color:#9a9aab;line-height:30px;overflow:hidden;text-overflow:ellipsis}#foy .r .e{position:absolute;right:28px;top:0;line-height:84px;font-size:26px;font-weight:700;color:#9a9aab}'+
'#foy .r.on .e{color:#2BD67B}#foy .r.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.03);transform:scale(1.03);box-shadow:0 14px 34px rgba(0,0,0,.45)}#foy .r.f .s,#foy .r.f .e{color:#55556a}'+
'#foy .r.warn.f{background:#FF4F6E;color:#fff}#foy .r.warn.f .s,#foy .r.warn.f .e{color:#fff}'+
'#foy .more{font-size:24px;color:#6f6f80;margin-top:4px;height:30px;text-align:right}'+
'#foy .hl{position:absolute;left:96px;bottom:44px;font-size:24px;color:#6f6f80}'+
'#foyi{position:absolute;left:460px;top:340px;width:1000px;padding:40px;background:#1e1e28;border-radius:28px;z-index:95;display:none;box-shadow:0 30px 80px rgba(0,0,0,.6);font-family:Inter,Helvetica,Arial,sans-serif;color:#fff}'+
'#foyi .l{font-size:32px;font-weight:700;margin-bottom:22px}#foyi input{width:100%;font:600 44px Inter,Helvetica,Arial,sans-serif;padding:18px 22px;border:3px solid #FF4F6E;border-radius:16px;box-sizing:border-box;background:#0b0b10;color:#fff}'+
'#foyi .h{font-size:24px;color:#9a9aab;margin-top:16px}';
document.head.appendChild(s)}
function mk(){css();root=document.createElement('div');root.id='foy';
 root.innerHTML='<div class="ttl">Mon foyer<small></small></div><div class="mn"></div><div class="pn"><div class="hd"></div><div class="ls"></div><div class="more"></div></div><div class="hl">▲ ▼ choisir  ·  OK valider  ·  ◄ ► menu  ·  RETOUR fermer</div>';
 document.body.appendChild(root);menuEl=root.querySelector('.mn');hdrEl=root.querySelector('.hd');listEl=root.querySelector('.ls');
 inpEl=document.createElement('div');inpEl.id='foyi';inpEl.innerHTML='<div class="l"></div><input type="text"><div class="h">OK pour valider · RETOUR pour annuler</div>';document.body.appendChild(inpEl)}
function sec(){return SECS[S.m].k}
function view(){return S.stack.length?S.stack[S.stack.length-1]:base(sec())}
function base(k){
 var P=S.P||{twitch:{streamers:[],suivis:[]},youtube:{chaines:[]},musique:{favoris:[]}},R=[],h='';
 if(!S.P)return {hdr:'<h3>Mon foyer</h3>Chargement du profil…',rows:[]};
 if(k=='tw'){var t=P.twitch,SU={};(t.suivis||[]).forEach(function(s){SU[s.login]=s});
  if(S.code){h='<h3>Connecter Twitch</h3>Sur ton téléphone ou ton ordinateur, va sur <b style="color:#fff">twitch.tv/activate</b>, connecte-toi et tape :<br><span class="code">'+esc(S.code.code)+'</span><div id="foyst">'+esc(S.code.msg||'En attente de la validation…')+'</div>';
   R.push({t:'Annuler',btn:1,go:function(){stopPoll();S.code=null;draw()}})}
  else if(t.connecte&&t.compte){h='<div class="acct"><i style="background-image:url(\''+esc(img(t.compte.img,240,240))+'\')"></i><b>'+esc(t.compte.nom||t.compte.login)+'</b><span>Compte Twitch connecté · '+(t.suivis||[]).length+' chaîne(s) suivie(s)</span></div>';
   R.push({t:'Mettre à jour les chaînes suivies',btn:1,go:function(){toast('Lecture des chaînes suivies…');J('tw/sync',function(ok,r){toast(ok&&r.ok?r.n+' chaînes suivies':(r.err||'Twitch injoignable'),3000);load(draw)},60000)}});
   R.push({t:'Déconnecter Twitch',btn:1,warn:1,confirm:'Appuie encore sur OK pour déconnecter',go:function(){J('tw/deconnecter',function(){load(draw)})}})}
  else{h='<h3>Twitch</h3>Connecte le compte Twitch de la maison : ses chaînes suivies apparaîtront dans « Tes streamers ».';R.push({t:'Connecter mon compte Twitch',btn:1,go:twConnect})}
  R.push({t:'Ajouter un streamer',s:'Rechercher une chaîne Twitch',ic:'search',go:function(){ask('Rechercher une chaîne Twitch','',function(v){search('tw',v)})}});
  (t.streamers||[]).forEach(function(l){var s=(t.details||{})[l]||SU[l]||{};R.push({t:s.nom||l,s:(s.suivi||SU[l])?'Suivi sur Twitch':'Ajouté à la main',img:s.img,ic:'twitch',e:'',warn:1,confirm:'OK pour retirer '+(s.nom||l),go:function(){J('tw/retirer?'+q({login:l}),function(){load(draw)})}})});
  if(!(t.streamers||[]).length)h+='<div style="margin-top:14px;color:#9a9aab">Aucun streamer pour l\'instant.</div>'}
 if(k=='yt'){var C=P.youtube.chaines||[];
  h='<h3>YouTube</h3>'+(C.length?C.length+' chaîne(s) dans la rangée YouTube.':'Ajoute les chaînes préférées de la maison : leurs vidéos arrivent dans la rangée YouTube.')+'<div style="font-size:24px;color:#9a9aab;margin-top:8px">Pour importer tous tes abonnements : sur le PC, ouvre Sav TV › Mon foyer et glisse le fichier subscriptions.csv.</div>';
  R.push({t:'Ajouter une chaîne',s:'Rechercher une chaîne YouTube',ic:'search',go:function(){ask('Rechercher une chaîne YouTube','',function(v){search('yt',v)})}});
  C.forEach(function(c){R.push({t:c.nom||c.id,s:c.src=='takeout'?'Importée de tes abonnements':'Ajoutée',img:c.img,ic:'youtube',warn:1,confirm:'OK pour retirer '+(c.nom||'cette chaîne'),go:function(){J('yt/retirer?'+q({id:c.id}),function(){load(draw)})}})})}
 if(k=='mus'){var M=P.musique,F=M.favoris||[];
  h='<h3>Musique</h3>Le pays choisit les tops YouTube Music, Spotify et Deezer.<div style="font-size:24px;color:#9a9aab;margin-top:8px">Pendant un morceau, appuie sur ▲ pour l\'ajouter à tes favoris.</div>';
  R.push({t:'Pays du top : '+(M.pays_nom||'France'),btn:1,e:'›',go:function(){pick('Pays du top musique',PAYS||[],M.pays_effectif,function(c){J('mus/pays?'+q({c:c}),function(ok,r){toast(ok?'Top musique : '+r.nom:(r.err||'erreur'));load(draw)})})}});
  F.forEach(function(f){R.push({t:f.t,s:f.a,img:f.img,ic:'music',warn:1,confirm:'OK pour retirer ce favori',go:function(){J('mus/fav/retirer?'+q({id:f.id}),function(){load(draw)})}})});
  if(!F.length)h+='<div style="margin-top:14px;color:#9a9aab">Pas encore de favori.</div>'}
 if(k=='foy'){h='<h3>'+esc(P.foyer||'Le foyer')+'</h3>Ces réglages valent pour toutes les télés de la maison. Tout se règle aussi sur le PC : Sav TV › Mon foyer.';
  R.push({t:'Nom du foyer : '+(P.foyer||'—'),btn:1,e:'›',go:function(){ask('Nom du foyer',P.foyer||'',function(v){J('reglages?'+q({foyer:v}),function(){load(draw)})})}});
  R.push({t:'Langue des lives Twitch : '+(LANG[P.langue]||P.langue),btn:1,e:'›',go:function(){var L=[];for(var c in LANG)L.push({c:c,nom:LANG[c]});pick('Langue des lives Twitch',L,P.langue,function(c){J('reglages?'+q({langue:c}),function(){load(draw)})})}});
  R.push({t:'Pays : '+(nomPays(P.pays)),btn:1,e:'›',go:function(){pick('Pays',PAYS||[],P.pays,function(c){J('reglages?'+q({pays:c}),function(){load(draw)})})}})}
 return {hdr:h,rows:R}}
function nomPays(c){var L=PAYS||[];for(var i=0;i<L.length;i++)if(L[i].c==c)return L[i].nom;return c||'—'}
function pick(title,L,cur,fn){S.stack.push({hdr:'<h3>'+esc(title)+'</h3>',rows:L.map(function(x){return {t:x.nom,btn:1,on:x.c==cur,e:x.c==cur?'✓':'',go:function(){S.stack.pop();S.i=0;fn(x.c);draw()}}})});S.i=0;for(var i=0;i<L.length;i++)if(L[i].c==cur)S.i=i;S.zone='panel';draw()}
function search(kind,v){if(!v)return;var vw={hdr:'<h3>Recherche…</h3>« '+esc(v)+' »',rows:[{t:'Annuler la recherche',btn:1,go:function(){S.stack=[];S.i=0;S.top=0;draw()}}]};  /* focus visible pendant l'attente */S.stack=[vw];S.i=0;S.zone='panel';draw();
 J(kind+'/cherche?'+q({q:v}),function(ok,L){if(S.stack[0]!==vw)return;if(!ok||!L||!L.length){vw.hdr='<h3>Aucun résultat</h3>« '+esc(v)+' »'+(ok?'':' · '+esc(L&&L.err||''));vw.rows=[{t:'Nouvelle recherche',btn:1,go:function(){ask(kind=='tw'?'Rechercher une chaîne Twitch':'Rechercher une chaîne YouTube',v,function(w){search(kind,w)})}}];draw();return}
  vw.hdr='<h3>Résultats</h3>« '+esc(v)+' » · OK pour ajouter';
  vw.rows=L.map(function(x){var sub=kind=='yt'?[x.pseudo,x.abonnes].filter(function(a){return a}).join(' · '):((x.abonnes!=null?nfmt(x.abonnes)+' abonnés':'')+(x.live?' · EN DIRECT':''));
   var r={t:x.nom,s:sub,img:x.img,ic:kind=='tw'?'twitch':'youtube',e:'Ajouter',go:function(){if(r.on)return;r.e='…';draw();
    J(kind=='tw'?'tw/ajouter?'+q({login:x.login}):'yt/ajouter?'+q({id:x.id,nom:x.nom,img:x.img}),function(ok,res){r.on=ok;r.e=ok?'Ajouté ✓':'Erreur';draw();toast(ok?esc(x.nom)+' ajouté':(res.err||'erreur'));if(ok)load()})}};return r});
  vw.rows.push({t:'Nouvelle recherche',btn:1,go:function(){ask(kind=='tw'?'Rechercher une chaîne Twitch':'Rechercher une chaîne YouTube',v,function(w){search(kind,w)})}});draw()},30000)}
/* ---------- Twitch : code d'appareil ---------- */
function stopPoll(){clearInterval(S.poll);S.poll=null}
function twConnect(){toast('Demande d\'un code à Twitch…');J('tw/code',function(ok,r){if(!ok||!r.code){toast(r.err||'Twitch ne répond pas',3000);return}
 S.code={until:Date.now()+(+r.expire_s||900)*1000+10000,ko:0,code:r.code,msg:'En attente de la validation… (code valable '+Math.ceil(r.expire_s/60)+' min)'};S.i=0;draw();stopPoll();
 S.poll=setInterval(function(){var C=S.code;if(!C){stopPoll();return}if(Date.now()>C.until){stopPoll();S.code=null;if(S.on)draw();return}if(C.busy)return;C.busy=1;J('tw/etat',function(ok,e){C.busy=0;if(S.code!==C)return;if(!ok){if(++C.ko>=12){stopPoll();S.code=null;toast('Le PC Sav TV ne répond pas',3000);if(S.on)draw()}return}C.ko=0;
  if(e.etat=='ok'){stopPoll();S.code=null;toast('Twitch connecté'+(e.compte?' : '+esc(e.compte.nom||e.compte.login):''),3000);load(draw);setTimeout(function(){load(draw)},4000)}
  else if(e.etat=='expire'||e.etat=='refuse'||e.etat=='aucun'){stopPoll();S.code=null;toast(e.etat=='refuse'?'Connexion refusée sur Twitch':'Le code n\'est plus valable : recommence',3000);draw()}  /* aucun = code perdu (relais redémarré) */
  else{S.code.msg='En attente de la validation… (code valable encore '+Math.ceil(e.expire_s/60)+' min)';var st=document.getElementById('foyst');if(st)st.textContent=S.code.msg}})},5000)})}
/* ---------- saisie (clavier de la télé) ---------- */
function ask(label,val,fn){S.inp={fn:fn};draw();inpEl.querySelector('.l').textContent=label;var i=inpEl.querySelector('input');i.value=val||'';inpEl.style.display='block';setTimeout(function(){try{i.focus()}catch(e){}},50)}
function endAsk(ok){if(!S.inp)return;var fn=S.inp.fn,i=inpEl.querySelector('input'),v=i.value.replace(/^\s+|\s+$/g,'');S.inp=null;inpEl.style.display='none';try{i.blur()}catch(e){}if(ok&&v)fn(v);else draw()}
/* ---------- dessin ---------- */
function draw(){if(!root)return;var P=S.P;if(S.zone=='panel'&&!P&&!S.stack.length)S.zone='menu';  /* profil pas (encore) chargé : focus sur le menu */root.querySelector('.ttl small').textContent=P&&P.foyer?P.foyer:'Comptes et goûts de la maison';
 menuEl.innerHTML=SECS.map(function(s,i){var c='mi'+(i==S.m?' sel':'')+(S.zone=='menu'&&i==S.m&&!S.inp?' f':'');var ico=(s.ic=='twitch'&&window.BRAND&&BRAND.twitch)?brandSvg('twitch',44):ic(s.ic,44);return '<div class="'+c+'"><div class="ic">'+ico+'</div>'+esc(s.t)+'</div>'}).join('');
 var v=view(),R=v.rows;hdrEl.innerHTML=v.hdr;if(S.i>=R.length)S.i=Math.max(0,R.length-1);
 var avail=880-hdrEl.offsetHeight-28-36;VIS=Math.max(2,Math.floor(avail/ROWH));
 if(S.i<S.top)S.top=S.i;if(S.i>=S.top+VIS)S.top=S.i-VIS+1;if(S.top>Math.max(0,R.length-VIS))S.top=Math.max(0,R.length-VIS);if(S.top<0)S.top=0;
 var h='';for(var j=S.top;j<Math.min(R.length,S.top+VIS);j++){var r=R[j],f=S.zone=='panel'&&j==S.i&&!S.inp,cf=f&&S.confirm==j&&r.confirm;
  var cls='r'+(r.btn?' btn':'')+(r.s||cf?' two':'')+(f?' f':'')+(r.on?' on':'')+(cf?' warn':'');
  var av=r.btn?'':'<div class="av"'+(r.img?' style="background-image:url(\''+esc(img(r.img,128,128))+'\')"':'')+'>'+(r.img?'':ic(r.ic||'star',34))+'</div>';
  h+='<div class="'+cls+'">'+av+'<div class="t">'+esc(cf?r.confirm:r.t)+'</div>'+(cf?'<div class="s">RETOUR ou ▲ ▼ pour annuler</div>':(r.s?'<div class="s">'+esc(r.s)+'</div>':''))+(r.e?'<div class="e">'+esc(r.e)+'</div>':'')+'</div>'}
 listEl.innerHTML=h;listEl.style.height=(VIS*ROWH)+'px';
 root.querySelector('.more').textContent=R.length>VIS?(S.i+1)+' / '+R.length:''}
/* ---------- ouverture / touches ---------- */
function open(k){if(!root)mk();if(!S.on){S.back=null;try{if(window.SYS&&SYS.on){S.back='sys';SYS.close()}}catch(e){}}S.on=true;root.style.display='block';S.stack=[];S.confirm=-1;S.top=0;S.i=0;
 if(k){for(var i=0;i<SECS.length;i++)if(SECS[i].k==k)S.m=i;S.zone='panel'}else S.zone='menu';
 draw();load(function(){if(S.on)draw()});if(!PAYS)J('mus/pays.json',function(ok,L){if(ok&&L&&L.length){PAYS=L;if(S.on)draw()}})}
function close(){S.on=false;S.inp=null;if(inpEl)inpEl.style.display='none';if(root)root.style.display='none';
 try{if(S.back!='sys'&&window.ATV&&ATV.on&&ATV.render)ATV.render();else if(window.SYS&&!SYS.on&&!(window.TWA&&TWA.on)&&!(window.ATV&&ATV.on))SYS.openSet('Mon foyer')}catch(e){}S.back=null}  /* RETOUR : écran d'avant, sinon Réglages */
function key(e){var k=e.keyCode;
 if(S.inp){if(k==13||k==65376){e.preventDefault&&e.preventDefault();endAsk(true)}else if(k==10009||k==461||k==65385||k==27){e.preventDefault&&e.preventDefault();endAsk(false)}return}
 var BK=(k==10009||k==461||k==8||k==27);if(e.preventDefault&&(BK||(k>=37&&k<=40)||k==13))e.preventDefault();
 var R=view().rows;
 if(BK){if(S.confirm>=0){S.confirm=-1;draw();return}if(S.stack.length){S.stack.pop();S.i=0;S.top=0;draw();return}if(S.zone=='panel'){S.zone='menu';draw();return}close();return}
 if(S.zone=='menu'){if(k==38&&S.m>0){S.m--;S.i=0;S.top=0;S.stack=[];draw()}else if(k==40&&S.m<SECS.length-1){S.m++;S.i=0;S.top=0;S.stack=[];draw()}else if((k==39||k==13)&&R.length){S.zone='panel';draw()}return}
 if(k==38||k==40){S.confirm=-1;if(k==38&&S.i>0)S.i--;else if(k==40&&S.i<R.length-1)S.i++;draw();return}
 if(k==37){S.confirm=-1;if(S.stack.length){S.stack.pop();S.i=0;S.top=0}else S.zone='menu';draw();return}
 if(k==13){var r=R[S.i];if(!r)return;if(r.confirm&&S.confirm!=S.i){S.confirm=S.i;draw();return}S.confirm=-1;r.go&&r.go()}}
/* carte des réglages (sys.js) */
function setRow(I){var f=function(k){return function(){open(k)}};return {kind:'tile',t:'Mon foyer',n:S.P&&S.P.foyer?S.P.foyer:'comptes et goûts de la maison',items:[I('Twitch','tv',f('tw')),I('YouTube','youtube',f('yt')),I('Musique','music',f('mus')),I('Le foyer','users',f('foy'))]}}
load();
return {open:open,close:close,key:key,ready:ready,twLogins:twLogins,langue:langue,twAdd:twAdd,musFav:musFav,setRow:setRow,load:load,get on(){return S.on},S:S}})();
