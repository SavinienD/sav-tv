/* Sav TV — lecteur musique (YouTube Music / Spotify / Deezer -> clips lus via le relais). File d'attente, ◄► précédent/suivant, OK pause. ES5. */
var MUS=(function(){
var RL=UI.RL,esc=UI.esc,S={on:false,list:[],i:0,src:'',tok:0,last:0,lt:0,stall:0,paused:false},root,card,tick;
function css(){var s=document.createElement('style');s.textContent=
'#mus{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none}'+
'#mus .sh{position:absolute;left:0;bottom:0;width:1920px;height:420px;background:-webkit-linear-gradient(top,rgba(0,0,0,0),rgba(0,0,0,.85));background:linear-gradient(rgba(0,0,0,0),rgba(0,0,0,.85))}'+
'#mus .cd{position:absolute;left:96px;bottom:84px;width:1300px;height:220px}'+
'#mus .cv{position:absolute;left:0;top:0;width:220px;height:220px;border-radius:18px;background:#222 center/cover no-repeat;box-shadow:0 12px 40px rgba(0,0,0,.6)}'+
'#mus .k{position:absolute;left:256px;top:14px;font-size:24px;font-weight:700;color:rgba(255,255,255,.7);text-transform:uppercase;letter-spacing:2px}'+
'#mus .t{position:absolute;left:256px;top:52px;width:1040px;font-size:56px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#mus .a{position:absolute;left:256px;top:124px;width:1040px;font-size:32px;font-weight:600;color:rgba(255,255,255,.8);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#mus .bar{position:absolute;left:256px;top:192px;width:1040px;height:6px;border-radius:3px;background:rgba(255,255,255,.25);overflow:hidden}#mus .bar i{display:block;height:6px;width:0;background:#fff}'+
'#mus .hl{position:absolute;right:96px;bottom:36px;font-size:24px;color:rgba(255,255,255,.7)}'+
'#mus .ui{-webkit-transition:opacity .6s;transition:opacity .6s}#mus .ui.h{opacity:0}'+
'#mus .st{position:absolute;left:910px;top:440px;width:100px;height:100px;border-radius:50px;background:rgba(0,0,0,.6);text-align:center;line-height:100px;font-size:44px;display:none}';
document.head.appendChild(s)}
function mk(){css();root=UI.el('div','');root.id='mus';root.innerHTML='<div class="ui"><div class="sh"></div><div class="cd"><div class="cv"></div><div class="k"></div><div class="t"></div><div class="a"></div><div class="bar"><i></i></div></div><div class="hl">◄ ► titre précédent / suivant  ·  OK pause  ·  ▲ favori  ·  RETOUR</div></div><div class="st">❚❚</div>';
 document.body.appendChild(root);card=root.querySelector('.cd');var v=document.getElementById('v');v.addEventListener('ended',function(){if(S.on)go(1)})}
function wake(){var u=root.querySelector('.ui');u.className='ui';clearTimeout(S.ht);S.ht=setTimeout(function(){if(!S.paused)u.className='ui h'},4000)}
function v(){return document.getElementById('v')}
function tele(t){try{var x=new XMLHttpRequest();x.open('GET',RL+'log/'+encodeURIComponent(t));x.send()}catch(e){}}
function show(){var it=S.list[S.i];if(!it)return;root.querySelector('.cv').style.backgroundImage=it.img?'url("'+(/^https?:/.test(it.img)?RL+'img?m=cover&w=440&h=440&u='+encodeURIComponent(it.img):it.img)+'")':'none';
 root.querySelector('.k').textContent=(S.src||'Musique')+'  ·  '+(S.i+1)+' / '+S.list.length;root.querySelector('.t').textContent=it.t||'';root.querySelector('.a').textContent=it.a||'';root.querySelector('.bar i').style.width='0'}
function play(){var it=S.list[S.i];if(!it)return;var tok=++S.tok,V=v(),t0=Date.now();S.paused=false;root.querySelector('.st').style.display='none';show();wake();
 try{V.pause()}catch(e){}V.removeAttribute('src');try{V.load()}catch(e){}
 V.addEventListener('playing',function pl(){V.removeEventListener('playing',pl);if(tok==S.tok)tele('play_start mus '+it.k+' '+(Date.now()-t0)+'ms')});
 var x=new XMLHttpRequest();x.open('GET',RL+'tw/'+it.k+'/start');x.timeout=60000;x.onload=function(){if(tok!=S.tok||!S.on)return;if(x.status!=200){UI.toast('Titre indisponible, suivant…',2000);setTimeout(function(){if(tok==S.tok)go(1)},1500);return}
  V.src=RL+'tw/'+it.k+'/index.m3u8';try{var pp=V.play();if(pp&&pp.catch)pp.catch(function(){})}catch(e){}};x.onerror=x.ontimeout=function(){if(tok==S.tok)UI.toast('Relais du PC injoignable',3000)};x.send()}
function go(d){if(!S.list.length)return;S.i=(S.i+d+S.list.length)%S.list.length;play()}
function loop(){if(!S.on)return;var V=v(),c=V.currentTime||0,du=V.duration;if(du&&isFinite(du)&&du>0)root.querySelector('.bar i').style.width=Math.min(100,c*100/du)+'%';
 if(!S.paused&&V.src&&c>5){if(Math.abs(c-S.lt)<0.05){S.stall++;if(S.stall>=8){S.stall=0;go(1)}}else S.stall=0}S.lt=c}
function open(list,i,src){if(!root)mk();S.list=list||[];S.i=i||0;S.src=src||'';S.on=true;root.style.display='block';UI.showTop(false);clearInterval(tick);tick=setInterval(loop,1000);play()}
function close(){S.on=false;S.tok++;clearInterval(tick);if(root)root.style.display='none';var V=v();try{V.pause()}catch(e){}V.removeAttribute('src');try{V.load()}catch(e){}}
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);wake();if(BK){e.preventDefault&&e.preventDefault();close();ATV.open();return}
 if(k==38&&window.FOYER){FOYER.musFav(S.list[S.i]);return}
 if(k==37||k==412||k==10232)go(-1);else if(k==39||k==417||k==10233)go(1);
 else if(k==13||k==415||k==19||k==10252){var V=v();if(V.paused){try{V.play()}catch(x){}S.paused=false}else{V.pause();S.paused=true}root.querySelector('.st').style.display=S.paused?'block':'none'}}
return {open:open,close:close,key:key,get on(){return S.on},S:S}})();
