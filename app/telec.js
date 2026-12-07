/* Sav TV — télécommande sur téléphone (savtv_telecommande), côté télé.
   Le téléphone (http://<PC>:8899/remote) envoie ses ordres au relais (tv-relais/remote.py) ; la télé les récupère :
   interrogation toutes les 5 s, long-poll 20 s tant qu'un téléphone sert (pas de WebSocket : Tizen 3).
   Les touches sont rejouées dans le gestionnaire existant : SAVKEYS.act (keys.js) pour couleurs et lecture,
   sinon un keydown synthétique (flèches, OK, RETOUR, chiffres) que reçoivent les écrans comme une vraie touche.
   Réglages : rangée « Télécommande sur téléphone » (QR code + code à 4 chiffres). ES5 strict (Chrome 47). */
var TELEC=(function(){
'use strict';
var RL=UI.RL,esc=UI.esc;
var S={on:false,ok:0,s:0,fail:0,lp:0,busy:false,et:null,f:0,code:null,codeT:0,tmr:0,refT:0};
var RID=(function(){var r='';try{r=localStorage.getItem('savtv_rid')||''}catch(e){}if(!/^[A-Za-z0-9]{6,32}$/.test(r)){r='tv';for(var i=0;i<12;i++)r+='abcdefghijkmnpqrstuvwxyz23456789'.charAt(Math.floor(Math.random()*32));try{localStorage.setItem('savtv_rid',r)}catch(e){}}return r})();
var root,bub;
if(window.ICON){if(!ICON['smartphone'])ICON['smartphone']='<rect width="14" height="20" x="5" y="2" rx="2" ry="2" /> <path d="M12 18h.01" />';
 if(!ICON['trash-2'])ICON['trash-2']='<path d="M3 6h18" /> <path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6" /> <path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" /> <line x1="10" x2="10" y1="11" y2="17" /> <line x1="14" x2="14" y1="11" y2="17" />'}
function css(){var s=document.createElement('style');s.textContent=
"#telb{position:absolute;right:60px;top:60px;width:560px;padding:30px 34px;border-radius:24px;background:#1e1e28;color:#fff;z-index:9990;font-family:Inter,Helvetica,Arial,sans-serif;box-shadow:0 20px 60px rgba(0,0,0,.6);display:none}"+
"#telb .t{font-size:28px;font-weight:700;opacity:.85}#telb .c{font-size:110px;font-weight:800;letter-spacing:26px;margin:10px 0 4px;color:#FF4F6E}#telb .h{font-size:24px;opacity:.65;line-height:1.35}"+
"#telp{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#0b0b10;color:#fff;z-index:9000;display:none;font-family:Inter,Helvetica,Arial,sans-serif}"+
"#telp .qr{position:absolute;left:160px;top:200px;width:560px;height:560px;border-radius:28px;background:#fff;padding:20px}#telp .qr img{width:520px;height:520px}"+
"#telp h1{position:absolute;left:820px;top:170px;margin:0;font-size:64px;font-weight:800}"+
"#telp .st{position:absolute;left:820px;top:280px;width:960px;font-size:34px;line-height:1.5;color:rgba(255,255,255,.85)}#telp .st b{color:#fff}"+
"#telp .cd{display:inline-block;font-size:72px;font-weight:800;letter-spacing:18px;color:#FF4F6E;vertical-align:-10px;margin-left:12px}"+
"#telp .u{font-size:28px;color:rgba(255,255,255,.55);margin-top:6px}#telp .ph{position:absolute;left:820px;top:720px;width:960px;font-size:28px;color:rgba(255,255,255,.7)}"+
"#telp .bt{position:absolute;top:880px;height:84px;line-height:84px;padding:0 44px;border-radius:42px;font-size:32px;font-weight:700;background:rgba(255,255,255,.1)}"+
"#telp .bt.f{background:#fff;color:#111}#telp .hint{position:absolute;left:160px;top:990px;font-size:24px;color:rgba(255,255,255,.45)}";
document.head.appendChild(s)}
function J(p,cb,ms){var x=new XMLHttpRequest();x.open('GET',RL+'remote/'+p);x.timeout=ms||15000;
 x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb(x.status,r)};x.onerror=x.ontimeout=function(){cb(0,null)};x.send()}
/* ---------- écoute des ordres ---------- */
function loop(){var w=S.lp?1:0,x=new XMLHttpRequest();x.open('GET',RL+'remote/tv/poll?id='+RID+'&s='+S.s+'&w='+w);x.timeout=w?30000:10000;
 x.onload=function(){if(x.status==200){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}S.fail=0;
   if(r){var first=!S.ok;S.ok=1;S.s=r.s||0;S.lp=r.lp?1:0;if(!first)for(var i=0;i<(r.c||[]).length;i++){try{run(r.c[i])}catch(e){log('ordre '+e)}}}
   setTimeout(loop,S.lp?30:5000)}
  else if(x.status==404)setTimeout(loop,300000);   /* relais sans remote.py : on réessaie dans 5 min */
  else again()};
 x.onerror=x.ontimeout=again;x.send()}
function again(){S.fail++;S.lp=0;setTimeout(loop,Math.min(30000,3000*S.fail))}
function log(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent('telec '+t));x.send()}catch(e){}}
/* ---------- rejouer les ordres ---------- */
var KC={up:38,down:40,left:37,right:39,ok:13,back:10009,del:8},COL={red:['ColorF0Red',403],green:['ColorF1Green',404],yellow:['ColorF2Yellow',405],blue:['ColorF3Blue',406],play:['MediaPlayPause',10252]};
function fire(code){var a=document.activeElement,t=a&&a!==document.body&&a.dispatchEvent?a:(document.body||document),e;
 try{e=document.createEvent('Event');e.initEvent('keydown',true,true)}catch(x){return}
 e.keyCode=code;e.which=code;e.savRemote=1;t.dispatchEvent(e);
 try{var u=document.createEvent('Event');u.initEvent('keyup',true,true);u.keyCode=code;u.which=code;u.savRemote=1;t.dispatchEvent(u)}catch(x){}}
function closeAll(){if(window.SAVKEYS&&SAVKEYS.closeAll){SAVKEYS.closeAll();return}
 var L=['AIDE','SRCH','FOYER','MUS','JF','CHN','FLM','TWA','SYS','ATV'];for(var i=0;i<L.length;i++){try{var o=window[L[i]];if(o&&o.on&&o.close)o.close()}catch(e){}}}
function key(k){
 if(COL[k]){var c=COL[k];if(window.SAVKEYS&&SAVKEYS.act){if(SAVKEYS.act(c[0]))return}fire(c[1]);return}
 if(KC[k]){fire(KC[k]);return}
 if(/^[0-9]$/.test(k))fire(48+(+k))}
function inputEv(a){try{var e=document.createEvent('Event');e.initEvent('input',true,true);a.dispatchEvent(e)}catch(x){}}
function txt(v,m){var a=document.activeElement;
 if(a&&(a.tagName=='INPUT'||a.tagName=='TEXTAREA')&&!a.readOnly){a.value=m=='add'?a.value+v:v;inputEv(a);return}
 if(window.SRCH&&SRCH.on){SRCH.type(m=='add'?(SRCH.S.q||'')+v:v);return}
 if(v)search(v)}
function search(q){closeAll();if(window.SRCH){SRCH.open();SRCH.type(q);return}
 try{FLM.open();FLM.fromAtv();FLM.search();var i=document.querySelector('#fsr input');if(i){i.value=q;inputEv(i)}}catch(e){}}
function chan(n){closeAll();CHN.open(n)}
function film(x,p){closeAll();if(!window.JF)return;if(p&&x.ty!='Series'){JF.play(x,x.pos||0);return}JF.openDet(x)}
function run(c){if(!c||!c.t)return;
 if(c.t=='code'){showCode(c.v,c.ttl||180);return}
 if(S.on&&c.t!='paired'&&!(c.t=='k'&&KC[c.k]))close();   /* l'écran Télécommande se pilote aux flèches ; le reste le ferme */
 if(c.t=='paired'){hideCode();UI.toast('T\u00e9l\u00e9phone appair\u00e9 : '+esc(c.nom||''),4000);if(S.on)refresh();return}
 if(c.t=='k'){key(c.k);return}
 if(c.t=='txt'){txt(String(c.v||''),c.m);return}
 if(c.t=='search'){search(String(c.q||''));return}
 if(c.t=='ch'){chan(+c.n);return}
 if(c.t=='jf'&&c.x){film(c.x,c.p);return}}
/* ---------- bulle du code (apparaît quand un téléphone demande à s'appairer) ---------- */
function showCode(v,ttl){if(!bub){bub=UI.el('div','');bub.id='telb';document.body.appendChild(bub)}
 bub.innerHTML='<div class="t">T\u00e9l\u00e9commande sur t\u00e9l\u00e9phone</div><div class="c">'+esc(v)+'</div><div class="h">Tape ce code sur le t\u00e9l\u00e9phone pour l\'appairer.</div>';
 bub.style.display='block';clearTimeout(S.codeT);S.codeT=setTimeout(hideCode,Math.min(600,ttl)*1000);if(S.on)refresh()}
function hideCode(){clearTimeout(S.codeT);if(bub)bub.style.display='none'}
/* ---------- écran Réglages > Télécommande sur téléphone ---------- */
function mk(){root=UI.el('div','');root.id='telp';root.innerHTML='<div class="qr"><img alt=""></div><h1>T\u00e9l\u00e9commande sur t\u00e9l\u00e9phone</h1><div class="st"></div><div class="ph"></div>'+
 '<div class="bt" style="left:820px">Fermer</div><div class="bt" style="left:1100px">Oublier les t\u00e9l\u00e9phones</div><div class="hint">\u25C4 \u25BA choisir \u00B7 OK valider \u00B7 RETOUR fermer</div>';document.body.appendChild(root)}
function draw(){var e=S.et,B=root.querySelectorAll('.bt');root.querySelector('.qr img').src=RL+'remote/qr.svg';
 root.querySelector('.st').innerHTML='1. Scanne ce QR code avec le t\u00e9l\u00e9phone <b>(m\u00eame Wi-Fi que la t\u00e9l\u00e9)</b><br>2. Tape le code <span class="cd">'+(e?esc(e.code):'\u2026')+'</span><br>3. Les fl\u00e8ches, OK, RETOUR, le texte et la recherche passent par le t\u00e9l\u00e9phone.'+
  '<div class="u">'+(e?esc(e.url):'Connexion au PC Sav TV\u2026')+'</div>';
 var T=e&&e.tel||[];root.querySelector('.ph').textContent=T.length?'T\u00e9l\u00e9phones appair\u00e9s : '+T.map(function(t){return t.nom}).join(', '):(e?'Aucun t\u00e9l\u00e9phone appair\u00e9 pour l\'instant.':'');
 for(var i=0;i<B.length;i++)B[i].className='bt'+(i==S.f?' f':'');B[1].style.display=T.length?'block':'none';if(!T.length)S.f=0}
function refresh(){J('tv/etat?id='+RID,function(st,r){if(st==200&&r){S.et=r}if(S.on)draw()})}
function open(){if(!root)mk();S.on=true;S.f=0;S.et=null;root.style.display='block';hideCode();draw();refresh();clearInterval(S.refT);S.refT=setInterval(refresh,30000)}
function close(){S.on=false;clearInterval(S.refT);if(root)root.style.display='none'}
function forget(){J('tv/oublier?id='+RID,function(st,r){UI.toast(st==200?'T\u00e9l\u00e9phones oubli\u00e9s ('+(r&&r.n||0)+')':'Le PC Sav TV ne r\u00e9pond pas',3000);refresh()})}
function onKey(e){if(!S.on)return;var k=e.keyCode;e.stopImmediatePropagation&&e.stopImmediatePropagation();e.preventDefault&&e.preventDefault();
 if(k==10009||k==27||k==8||k==461){close();return}
 if(k==37&&S.f>0){S.f--;draw()}else if(k==39&&S.f<1&&S.et&&S.et.tel&&S.et.tel.length){S.f++;draw()}
 else if(k==13){if(S.f==0)close();else forget()}}
window.addEventListener('keydown',onKey,true);   /* window, phase de capture : avant keys.js et le répartiteur, quel que soit l'ordre des scripts */
function row(I){return {kind:'tile',t:'T\u00e9l\u00e9commande sur t\u00e9l\u00e9phone',n:'si la t\u00e9l\u00e9commande est perdue, ou pour taper une recherche',items:[I('Appairer','smartphone',function(){open()}),I('Oublier tout','trash-2',forget)]}}
css();setTimeout(loop,1500);
return {open:open,close:close,row:row,run:run,id:RID,get on(){return S.on},S:S}})();
