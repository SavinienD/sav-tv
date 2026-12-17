/* Sav TV — apparence des sous-titres (comme le menu Netflix) : un seul style pour tous les sous-titres dessinés par la page,
   #jsub (Jellyfin, jf.js + lecteur.js) et #ytp .sub (YouTube, ytv.js). Réglage : Réglages › Sous-titres (écran avec aperçu)
   et panneau « Audio et sous-titres » du lecteur. Choix : localStorage + profil du foyer (/foyer/reglages?soustitres=).
   Code de 4 lettres : taille [smlx], couleur [wycgp], fond [nob], police [01]. Défaut mwo0 = aucune règle ajoutée. ES5 (Tizen 3). */
var SUBST=(function(){
var DEF='mwo0',KEY='savtv_subst',RE=/^[smlx][wycgp][nob][01]$/;
var T=[['s','Petite',.78],['m','Moyenne',1],['l','Grande',1.3],['x','Très grande',1.65]],
 C=[['w','Blanc','#fff'],['y','Jaune','#ffe500'],['c','Cyan','#3de6ff'],['g','Vert','#49f26b'],['p','Rose','#ff74d4']],
 F=[['n','Aucun'],['o','Ombré'],['b','Noir opaque']],G=[['0','Standard'],['1','Grasse']],
 P=[['mwo0','Par défaut'],['myb0','Jaune sur noir'],['lwb1','Grand contraste'],['swn0','Petit et discret']];
/* surfaces : valeurs de base = CSS actuel de jf.js (#jsub) et ytv.js (#ytp .sub span) ; f = sélecteur du texte, b = de la bande */
var SURF=[{f:'body #jsub',b:'body #jsub span',fs:46,lh:64,bg:.62,sh:'0 0 6px #000,0 2px 3px #000'},
 {f:'body #ytp .sub span',b:'body #ytp .sub span',fs:42,lh:54,bg:.72,sh:'none'}];
var cur=DEF,st=null,root,saveT=0,S={on:false,r:0,c:0,ctx:null};
function ls(k){try{return localStorage.getItem(k)}catch(e){return null}}
function lss(k,v){try{localStorage.setItem(k,v)}catch(e){}}
function find(L,k){for(var i=0;i<L.length;i++)if(L[i][0]==k)return i;return 0}
function esc(s){return UI.esc(s)}
function req(p,cb){try{var x=new XMLHttpRequest();x.open('GET',UI.RL+p);x.timeout=15000;x.onload=function(){var r=null;if(x.status==200)try{r=JSON.parse(x.responseText)}catch(e){}cb&&cb(r)};x.onerror=x.ontimeout=function(){cb&&cb(null)};x.send()}catch(e){cb&&cb(null)}}
/* ---------- règles CSS ---------- */
function outline(d){var o=[],D=[[-d,-d],[d,-d],[-d,d],[d,d],[0,d],[0,-d],[d,0],[-d,0]];for(var i=0;i<D.length;i++)o.push(D[i][0]+'px '+D[i][1]+'px 0 #000');return o.join(',')+',0 0 8px #000'}
function rules(fsel,bsel,b,c,force){if(!force&&c==DEF)return '';
 var f=Math.round(b.fs*T[find(T,c.charAt(0))][2]),lh=Math.round(f*b.lh/b.fs),bg='rgba(0,0,0,'+b.bg+')',sh=b.sh;
 if(c.charAt(2)=='n'){bg='transparent';sh=outline(Math.max(2,Math.round(f/23)))}else if(c.charAt(2)=='b')bg='#000';
 return fsel+'{font-size:'+f+'px;line-height:'+lh+'px;font-weight:'+(c.charAt(3)=='1'?800:600)+';color:'+C[find(C,c.charAt(1))][2]+';text-shadow:'+sh+'}'+bsel+'{background:'+bg+'}'}
function apply(){if(!st){st=document.createElement('style');st.id='subst';document.head.appendChild(st)}
 var s='';for(var i=0;i<SURF.length;i++)s+=rules(SURF[i].f,SURF[i].b,SURF[i],cur,false);
 s+=rules('body #sst .pv','body #sst .pv span',SURF[0],cur,true);if(st.textContent!=s)st.textContent=s}
function set(c,prof){if(!RE.test(c||''))return;cur=c;lss(KEY,c);apply();if(prof){clearTimeout(saveT);saveT=setTimeout(save,1200)}}
function save(){clearTimeout(saveT);saveT=0;req('foyer/reglages?soustitres='+cur)}
function preset(){for(var i=0;i<P.length;i++)if(P[i][0]==cur)return i;return -1}
function label(c){c=c||cur;for(var i=0;i<P.length;i++)if(P[i][0]==c)return P[i][1];
 return [T[find(T,c.charAt(0))][1],C[find(C,c.charAt(1))][1],'fond '+F[find(F,c.charAt(2))][1].toLowerCase()].join(' · ')+(c.charAt(3)=='1'?' · grasse':'')}
/* ---------- démarrage : choix local, sinon anciens réglages du lecteur, sinon profil du foyer (réinstallation) ---------- */
function init(){var c=ls(KEY);
 if(RE.test(c||'')){cur=c;apply();return}
 var z=ls('lect_ssz'),b=ls('lect_sbg');if((z=='s'||z=='l')||b=='0'){set((z=='s'||z=='l'?z:'m')+'w'+(b=='0'?'n':'o')+'0',true);return}
 apply();req('foyer/profil.json',function(d){if(ls(KEY))return;var p=d&&d.soustitres;if(RE.test(p||''))set(p,false);else lss(KEY,cur)})}
/* ---------- écran Réglages › Sous-titres ---------- */
var ROWS=[{t:'Préréglages',k:-1,o:P},{t:'Taille',k:0,o:T},{t:'Couleur du texte',k:1,o:C},{t:'Fond',k:2,o:F},{t:'Police',k:3,o:G}];
function css(){var s=document.createElement('style');s.textContent=
'#sst{position:absolute;left:0;top:0;width:1920px;height:1080px;z-index:95;display:none;overflow:hidden;background:#20242c;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff}'+
'#sst .bg{position:absolute;left:0;top:0;width:1920px;height:1080px;background-size:cover;background-position:center}'+
'#sst .bg.no{background:-webkit-linear-gradient(top,#8fb6d9 0%,#d7e5ef 46%,#eedcb3 60%,#d1ad74 82%,#b98d55 100%);background:linear-gradient(to bottom,#8fb6d9 0%,#d7e5ef 46%,#eedcb3 60%,#d1ad74 82%,#b98d55 100%)}'+
'#sst .sh{position:absolute;left:0;top:0;width:1920px;height:820px;background:-webkit-linear-gradient(top,rgba(9,9,13,.94) 0%,rgba(9,9,13,.88) 76%,rgba(9,9,13,0) 100%);background:linear-gradient(to bottom,rgba(9,9,13,.94) 0%,rgba(9,9,13,.88) 76%,rgba(9,9,13,0) 100%)}'+
'#sst .ttl{position:absolute;left:96px;top:64px;font-size:60px;font-weight:800;letter-spacing:-1.5px}#sst .ttl small{display:block;margin-top:4px;font-size:26px;font-weight:600;letter-spacing:0;color:rgba(255,255,255,.55)}'+
'#sst .hi{position:absolute;right:96px;top:84px;font-size:24px;font-weight:600;color:rgba(255,255,255,.5);text-align:right;line-height:36px}'+
'#sst .rw{position:absolute;left:96px;height:72px;white-space:nowrap}#sst .rw .lt{display:inline-block;width:330px;font-size:30px;font-weight:700;color:rgba(255,255,255,.5);vertical-align:middle}#sst .rw.f .lt{color:#fff}'+
'#sst .ch{display:inline-block;height:64px;line-height:58px;padding:0 28px;margin-right:14px;border-radius:32px;border:3px solid rgba(255,255,255,.2);font-size:28px;font-weight:700;color:rgba(255,255,255,.72);vertical-align:middle}'+
'#sst .ch.s{background:rgba(255,255,255,.2);color:#fff;border-color:rgba(255,255,255,.45)}#sst .ch.f{background:#fff;color:#111;border-color:#fff}#sst .ch i{display:inline-block;width:24px;height:24px;border-radius:12px;margin-right:12px;vertical-align:-3px;border:2px solid rgba(0,0,0,.35)}'+
'#sst .pv{position:absolute;left:160px;right:160px;bottom:84px;text-align:center;font-family:Inter,Helvetica,Arial,sans-serif;font-size:46px;font-weight:600;line-height:64px;color:#fff;text-shadow:0 0 6px #000,0 2px 3px #000}'+
'#sst .pv span{background:rgba(0,0,0,.62);padding:2px 16px;border-radius:6px;-webkit-box-decoration-break:clone;box-decoration-break:clone}'+
'#sst .ap{position:absolute;right:96px;top:760px;height:40px;line-height:40px;padding:0 16px;border-radius:8px;background:rgba(0,0,0,.55);font-size:22px;font-weight:700;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.8)}';
document.head.appendChild(s)}
function mk(){css();root=UI.el('div','');root.id='sst';
 root.innerHTML='<div class="bg"></div><div class="sh"></div><div class="ttl">Sous-titres<small>Apparence des sous-titres (films, séries et YouTube)</small></div>'+
  '<div class="hi">◀ ▶ : choisir  ·  ▲ ▼ : ligne<br>RETOUR : terminé (enregistré)</div><div class="rws"></div><div class="ap">Aperçu</div>'+
  '<div class="pv"><span>Je ne pensais pas te revoir ici.<br>Pas après tout ce qui s\'est passé.</span></div>';
 document.body.appendChild(root)}
function val(r){var R=ROWS[r];return R.k<0?preset():find(R.o,cur.charAt(R.k))}
function draw(){var h='';for(var r=0;r<ROWS.length;r++){var R=ROWS[r],v=val(r);
  h+='<div class="rw'+(r==S.r?' f':'')+'" style="top:'+(214+r*96)+'px"><span class="lt">'+esc(R.t)+'</span>';
  for(var i=0;i<R.o.length;i++){var o=R.o[i],sw=R.k==1?'<i style="background:'+o[2]+'"></i>':'';
   h+='<span class="ch'+(i==v?' s':'')+(r==S.r&&i==S.c?' f':'')+'"'+(R.k==3&&o[0]=='1'?' style="font-weight:800"':'')+'>'+sw+esc(o[1])+'</span>'}
  h+='</div>'}
 root.querySelector('.rws').innerHTML=h}
function pick(r,i){var R=ROWS[r],o=R.o[i];if(!o)return;if(R.k<0)set(o[0],true);else set(cur.substr(0,R.k)+o[0]+cur.substr(R.k+1),true)}
function bdOf(ctx){if(ctx&&ctx.bd)return ctx.bd;try{var D=JF.S.D,L=D?[].concat(D.latest||[],D.movies||[],D.resume||[]):[];
 for(var i=0;i<L.length;i++)if(L[i].bd)return JF.api.img(L[i].bd,1920,1080)}catch(e){}return ''}
function open(ctx){if(!root)mk();S.ctx=ctx||{};S.back=null;if(!ctx||!ctx.back){try{if(window.SYS&&SYS.on){S.back='sys';SYS.close()}}catch(e){}}
 var bg=root.querySelector('.bg'),u=bdOf(ctx);bg.className='bg'+(u?'':' no');bg.style.backgroundImage=u?'url("'+u+'")':'';
 S.on=true;S.r=0;S.c=Math.max(0,val(0));root.style.display='block';apply();draw()}
function close(quiet){if(!S.on)return;S.on=false;root.style.display='none';if(saveT)save();var c=S.ctx;S.ctx=null;
 if(c&&c.back){try{c.back()}catch(e){}return}if(quiet)return;
 try{if(S.back=='sys'||!(window.ATV&&ATV.on))SYS.openSet('Sous-titres')}catch(e){}}
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);
 if(!BK&&(k<37||k>40)&&k!=13){close();return}   /* autre touche (couleurs, chaînes…) : écran d'avant, puis la touche suit son cours */
 e.stopImmediatePropagation&&e.stopImmediatePropagation();e.preventDefault&&e.preventDefault();
 if(BK){close();return}
 var n=ROWS[S.r].o.length;
 if(k==38&&S.r>0){S.r--;S.c=Math.max(0,val(S.r))}else if(k==40&&S.r<ROWS.length-1){S.r++;S.c=Math.max(0,val(S.r))}
 else if(k==37&&S.c>0){S.c--;pick(S.r,S.c)}else if(k==39&&S.c<n-1){S.c++;pick(S.r,S.c)}else if(k==13)pick(S.r,S.c);
 draw()}
window.addEventListener('keydown',function(e){if(S.on)key(e)},true);   /* phase de capture : avant keys.js et le répartiteur */
/* rangée « Sous-titres » de Réglages (sys.js) */
function row(I){var it=[I('Apparence','sliders-horizontal',function(){open()})];
 for(var i=0;i<P.length;i++)it.push((function(p){return I(p[1],'captions',function(){set(p[0],true);UI.toast('Sous-titres : '+esc(p[1]),1600);try{SYS.render&&SYS.render(true)}catch(e){}},{on:cur==p[0]})})(P[i]));
 return {kind:'tile',t:'Sous-titres',n:'actuel : '+label(),items:it}}
if(window.ICON&&!ICON.captions)ICON.captions='<rect width="18" height="14" x="3" y="5" rx="2" ry="2"/><path d="M7 15h4M15 15h2M7 11h2M13 11h4"/>';
init();
return {get:function(){return cur},set:set,save:save,label:label,presets:P,open:open,close:close,key:function(e){if(S.on)key(e)},row:row,rules:rules,get on(){return S.on},S:S}})();
