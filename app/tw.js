/* Sav TV : interface Twitch (lives FR). ES5 pour Tizen 3. */
var TWA=(function(){
var CID='kimne78kx3ncx6brgo4mv6wki5h1ko',RELAY=UI.RL+'tw/';
var GAMES=['Just Chatting','Grand Theft Auto V','League of Legends','Fortnite','VALORANT','Counter-Strike','Minecraft','EA Sports FC 26','Rocket League'];
var DEF=[];  /* foyer neuf : aucun streamer imposé (« Tes streamers » vient du profil du foyer, voir foyer.js) */
function TWL(){return (window.FOYER&&FOYER.langue())||'fr'}
var TQ='query PlaybackAccessToken_Template($login: String!, $isLive: Boolean!, $vodID: ID!, $isVod: Boolean!, $playerType: String!) {  streamPlaybackAccessToken(channelName: $login, params: {platform: "web", playerBackend: "mediaplayer", playerType: $playerType}) @include(if: $isLive) {    value    signature   __typename  }  videoPlaybackAccessToken(id: $vodID, params: {platform: "web", playerBackend: "mediaplayer", playerType: $playerType}) @include(if: $isVod) {    value    signature   __typename  }}';
var S={on:false,mode:'grid',rows:[],r:0,c:{},cur:null,tok:0,timer:null,osdT:null};
function fav(){try{var a=JSON.parse(localStorage.getItem('twfav')||'null');if(a&&a.length)return a}catch(e){}return DEF.slice()}
function setFav(a){localStorage.setItem('twfav',JSON.stringify(a))}
function el(t,c,h){var e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e}
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function kfmt(n){return n>=1000?(Math.round(n/100)/10+'k').replace('.',','):String(n)}
function gq(body,cb){var x=new XMLHttpRequest();x.open('POST','https://gql.twitch.tv/gql');x.setRequestHeader('Client-ID',CID);x.setRequestHeader('Content-Type','application/json');x.timeout=15000;
 x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb(r)};x.onerror=x.ontimeout=function(){cb(null)};x.send(JSON.stringify(body))}
function get(u,cb){var x=new XMLHttpRequest();x.open('GET',u);x.timeout=12000;x.onload=function(){cb(x.status,x.responseText)};x.onerror=x.ontimeout=function(){cb(0,'')};x.send()}
/* Pré-chauffage du relais (twfast) : carte de live gardée 0,8 s -> /warm (segments prêts, OK instantané) ; 3 premiers suivis et voisins de zapping -> /warm?l=1 (jeton + playlist). */
function warm(login,light){if(login)get(RELAY+login+'/warm'+(light?'?l=1':''),function(){})}
function focusedLive(){try{if(S.on&&S.mode=='grid'&&shelf){var x=shelf.cur(),it=x&&x.ref;return it&&it.live&&!it.search?it.login:null}
 if(window.ATV&&ATV.on&&ATV.S.zone=='rows'){var A=ATV.S,R=A.rows[A.r],st=A.R[A.r],a=R&&st&&R.items[st.c];return a&&a.kind=='tw'&&a.login&&a.live!==false?a.login:null}}catch(e){}return null}
document.addEventListener('keydown',function(e){if(e.keyCode==13)S.kOK=Date.now();clearTimeout(S.wt);S.wt=setTimeout(function(){var l=focusedLive();if(l)warm(l)},800)},true);
function nbr(d){var R=null,idx=-1,lg=S.cur&&S.cur.login;for(var r=0;r<S.rows.length&&idx<0;r++){var it=S.rows[r].items;for(var j=0;j<it.length;j++)if(it[j]===S.cur||(lg&&it[j].login==lg&&it[j].live)){R=it;idx=j;break}}
 if(!R&&S.alt){R=S.alt;for(var q=0;q<R.length;q++)if(R[q].login==lg)idx=q}
 if(!R||idx<0)return null;for(var n=1;n<R.length;n++){var c=R[(idx+d*n+R.length*n)%R.length];if(c&&c.live&&!c.search)return c.login}return null}
var css='#twp{position:absolute;left:0;bottom:0;width:1920px;height:300px;background:url(assets/osdfade.png) repeat-x;display:none;z-index:40;padding:110px 96px 0;box-sizing:border-box;-webkit-transition:opacity .4s;transition:opacity .4s;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff}'+
'#twp .a{font-size:52px;font-weight:800;letter-spacing:-1px}#twp .a span{font-size:28px;color:#c9c9d3;font-weight:600;letter-spacing:0;margin-left:16px}#twp .b{font-size:26px;color:#b4b4c0;margin-top:10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#twp .lv{display:inline-block;vertical-align:10px;background:#FF4F6E;font-size:20px;font-weight:800;padding:4px 12px;border-radius:6px;margin-right:18px;letter-spacing:.5px}'+
'#twm{position:absolute;left:560px;top:470px;width:800px;padding:28px;text-align:center;font:600 28px Inter,Helvetica,Arial,sans-serif;color:#fff;background:#1e1e28;border-radius:20px;display:none;z-index:96}'+
'#tws{position:absolute;left:510px;top:360px;width:900px;padding:36px;background:#1e1e28;border-radius:24px;display:none;z-index:97;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff}#tws input{width:100%;font:600 40px Inter,Helvetica,Arial,sans-serif;padding:16px 20px;border:3px solid #FF4F6E;border-radius:14px;box-sizing:border-box;background:#0b0b10;color:#fff}';
var root,rowsEl,msgEl,osd,srch;
var shelf;
function build(){var st=el('style');st.textContent=css;document.head.appendChild(st);
 root=el('div','scr');root.id='twa';document.body.appendChild(root);shelf=new UI.Shelf(root,{top:190});
 osd=el('div');osd.id='twp';document.body.appendChild(osd);msgEl=el('div');msgEl.id='twm';document.body.appendChild(msgEl);
 srch=el('div');srch.id='tws';srch.innerHTML='<div style="font-size:30px;font-weight:600;margin-bottom:20px">Rechercher une chaîne Twitch</div><input>';document.body.appendChild(srch)}
var SF='broadcaster{login displayName profileImageURL(width:70)} title viewersCount game{name} previewImageURL(width:400,height:225)';
function load(cb){var f=fav();var q='query{fav:users(logins:'+JSON.stringify(f)+'){login displayName profileImageURL(width:150) stream{title viewersCount game{name} previewImageURL(width:400,height:225)}} top:streams(first:30,options:{broadcasterLanguages:['+TWL().toUpperCase()+']}){edges{node{'+SF+'}}}';
 for(var i=0;i<GAMES.length;i++)q+=' g'+i+':game(name:'+JSON.stringify(GAMES[i])+'){displayName streams(first:20,options:{languages:["'+TWL()+'"]}){edges{node{'+SF+'}}}}';
 gq({query:q+'}'},function(r){if(!r||!r.data){if(!S.rows.length)S.rows=[{t:'Tes streamers',items:[{search:1}]}];cb(false);return}var d=r.data,rows=[],bust='?t='+Math.floor(Date.now()/60000);
  var fv=[{search:1}];(d.fav||[]).forEach(function(u){if(!u)return;var s=u.stream;fv.push({login:u.login,name:u.displayName,live:!!s,title:s?s.title:'Hors ligne',game:s&&s.game?s.game.name:'',viewers:s?s.viewersCount:0,img:s?s.previewImageURL+bust:u.profileImageURL})});
  fv.sort(function(a,b){if(a.search)return -1;if(b.search)return 1;return (b.live-a.live)||(b.viewers-a.viewers)});rows.push({t:'Tes streamers',items:fv});
  function conv(e){var n=e.node;return {login:n.broadcaster.login,name:n.broadcaster.displayName,live:true,title:n.title,game:n.game?n.game.name:'',viewers:n.viewersCount,img:n.previewImageURL+bust}}
  if(d.top)rows.push({t:'Top lives '+TWL().toUpperCase(),items:d.top.edges.map(conv).sort(function(a,b){return b.viewers-a.viewers})});
  for(var i=0;i<GAMES.length;i++){var g=d['g'+i];if(g&&g.streams&&g.streams.edges.length>1)rows.push({t:g.displayName,items:g.streams.edges.map(conv).sort(function(a,b){return b.viewers-a.viewers})})}
  S.rows=rows;cb(true)})}
function card(it,f){if(it.search)return '<div class="card'+(f?' f':'')+'"><div class="th av">&#128269;</div><div class="nm">Rechercher</div><div class="ti">Ajouter une chaîne à tes streamers</div></div>';
 return '<div class="card'+(f?' f':'')+'"><div class="th"><img src="'+esc(it.img)+'">'+(it.live?'<div class="lv">LIVE</div><div class="vw">'+kfmt(it.viewers)+' spectateurs</div>':'<div class="off" style="background:rgba(0,0,0,.6)">Hors ligne</div>')+'</div><div class="nm">'+esc(it.name)+'</div><div class="ti">'+esc(it.title)+'</div><div class="gm">'+esc(it.game||' ')+'</div></div>'}
function draw(){if(!shelf)return;shelf.set(S.rows.map(function(R,r){return {kind:'live',t:R.t,n:r>0?R.items.length+' lives':'',items:R.items.map(function(it){
 return it.search?{t:'Rechercher',s:'Ajouter une chaîne à tes streamers',icon:'search',ref:it}:{t:it.name,s:(it.game?it.game+' · ':'')+it.title,img:it.img,av:!it.live,live:it.live,viewers:it.viewers,ref:it}})}}),true)}
function refresh(){load(function(ok){if(S.on&&S.mode=='grid'){draw();if(!ok){msg('Twitch injoignable — réessai…');clearTimeout(S.rt);S.rt=setTimeout(function(){if(S.on&&S.mode=='grid')refresh()},10000)}else{msg('');var n=0;(S.rows[0]?S.rows[0].items:[]).forEach(function(it){if(it.live&&n<3){n++;warm(it.login,true)}})}}})}
function msg(t,ms){msgEl.innerHTML=t;msgEl.style.display=t?'block':'none';clearTimeout(S.mt);if(t&&ms)S.mt=setTimeout(function(){msgEl.style.display='none'},ms)}
function showOsd(it){osd.innerHTML='<div class="a"><span class="lv">LIVE</span>'+esc(it.name)+'<span>'+kfmt(it.viewers)+' spectateurs · '+esc(it.game)+'</span></div><div class="b">'+esc(it.title)+'</div>';
 osd.style.display='block';osd.style.opacity=1;clearTimeout(S.osdT);S.osdT=setTimeout(function(){osd.style.opacity=0},5000)}
function hideMain(){var e=document.getElementById('err');if(e)e.style.display='none'}
/* Lecture : jeton popout (sans pub insérée) ; flux TS -> lecture directe ; flux fMP4 (#EXT-X-MAP) -> relais PC (remux TS). */
function resolve(login,cb){relay(login,cb);return;gq({operationName:'PlaybackAccessToken_Template',query:TQ,variables:{isLive:true,login:login,isVod:false,vodID:'',playerType:'popout'}},function(r){
 var t=r&&r.data&&r.data.streamPlaybackAccessToken;if(!t){cb(null,'jeton');return}
 var m='https://usher.ttvnw.net/api/channel/hls/'+login+'.m3u8?allow_source=true&fast_bread=true&p='+Math.floor(Math.random()*1e6)+'&sig='+encodeURIComponent(t.signature)+'&token='+encodeURIComponent(t.value);
 get(m,function(st,txt){if(st!=200){cb(null,st==404?'hors ligne':'usher '+st);return}var L=txt.split('\n'),best=null,bh=0;
  for(var i=0;i<L.length;i++){var g=/RESOLUTION=\d+x(\d+)/.exec(L[i]);if(g&&L[i+1]&&L[i+1].indexOf('http')==0){var h=+g[1];if(h<=1080&&h>bh){bh=h;best=L[i+1]}}}
  if(!best){cb(null,'aucune qualité');return}
  get(best,function(s2,t2){if(s2==200&&t2.indexOf('#EXT-X-MAP')<0)cb(best,'direct');else relay(login,cb)})})})}
function relay(login,cb){get(RELAY+login+'/start',function(st){cb(st==200?RELAY+login+'/index.m3u8':null,'relais')})}
function playIt(it){if(!it||it.search)return;var v=document.getElementById('v'),tok=++S.tok;S.cur=it;S.mode='play';S.t0=(Date.now()-(S.kOK||0)<3000)?S.kOK:Date.now();S.t1=S.t2=0;root.style.display='none';UI.showTop(false);hideMain();
 msg('Chargement de <b>'+esc(it.name)+'</b>…');showOsd(it);v.removeAttribute('src');try{v.load()}catch(e){}
 resolve(it.login,function(u,how){if(tok!=S.tok)return;if(!u){msg(esc(it.name)+' : '+(how=='relais'?'relais du PC injoignable (PC éteint ?)':'live indisponible ('+how+')'),5000);return}S.how=how;S.tries=0;go(u)})
 function go(u){S.t1=Date.now();v.src=u;S.src=u;try{v.play()}catch(e){}}}
function onErr(){if(!S.on||S.mode!='play'||!S.cur)return;hideMain();var it=S.cur,tok=S.tok;
 if(S.how=='direct'){S.how='relais';msg('Passage par le relais du PC…');relay(it.login,function(u){if(tok!=S.tok)return;if(!u){msg('Relais du PC injoignable',5000);return}var v=document.getElementById('v');v.src=u;try{v.play()}catch(e){}});return}
 if((S.tries=(S.tries||0)+1)<=2){msg('Nouvel essai…');setTimeout(function(){if(tok==S.tok)playIt(it)},2500);return}
 msg(esc(it.name)+' : lecture impossible (PC éteint ?)',5000)}
function onPlaying(){if(S.on&&S.mode=='play'){msg('');hideMain();
 if(S.t0&&S.cur){var t=Date.now();get(UI.RL+'log/'+encodeURIComponent('twt '+S.cur.login+' ok>relais='+(S.t1?S.t1-S.t0:-1)+' ok>meta='+(S.t2?S.t2-S.t0:-1)+' ok>image='+(t-S.t0)),function(){});S.t0=0;warm(nbr(1),true);warm(nbr(-1),true)}}}
function rowItems(){return S.rows[S.r]?S.rows[S.r].items:[]}
function next(d){var R=null,idx=-1,lg=S.cur&&S.cur.login;for(var r=0;r<S.rows.length&&idx<0;r++){var it=S.rows[r].items;for(var j=0;j<it.length;j++)if(it[j]===S.cur||(lg&&it[j].login==lg&&it[j].live)){R=it;idx=j;S.r=r;break}}
 if(!R&&S.alt){R=S.alt;for(var q=0;q<R.length;q++)if(R[q].login==lg)idx=q}
 if(!R||idx<0)return;for(var n=1;n<=R.length;n++){var c=R[(idx+d*n+R.length*n)%R.length];if(c&&c.live&&!c.search){if(R!==S.alt)S.c[S.r]=R.indexOf(c);playIt(c);return}}}
function openSearch(){S.mode='search';try{var fc=document.querySelectorAll('#twa .f');for(var i=0;i<fc.length;i++)fc[i].className=fc[i].className.replace(' f','')}catch(e){}srch.style.display='block';var i=srch.querySelector('input');i.value='';i.focus()}
function closeSearch(go){S.mode='grid';srch.style.display='none';try{shelf.layout()}catch(e){}var i=srch.querySelector('input');i.blur();var q=go&&i.value.replace(/^\s+|\s+$/g,'');if(!q){draw();return}
 msg('Recherche…');gq({query:'query{searchFor(userQuery:'+JSON.stringify(q)+',platform:"web",target:{index:CHANNEL}){channels{items{login}}}}'},function(r){if(!S.on||S.mode!='grid')return;
  var it=r&&r.data&&r.data.searchFor&&r.data.searchFor.channels.items;if(!it||!it.length){msg('Aucune chaîne « '+esc(q)+' »',3000);return}
  var lg=it[0].login,f=fav();if(f.indexOf(lg)<0){f.unshift(lg);setFav(f)}if(window.FOYER)FOYER.twAdd(lg);msg('',0);load(function(){if(!S.on||S.mode!='grid')return;draw();var R=S.rows[0].items;for(var j=0;j<R.length;j++)if(R[j].login==lg){shelf.r=0;shelf.R[0].c=j;shelf.layout();if(R[j].live)playIt(R[j]);else msg(esc(R[j].name)+' est hors ligne',3000)}})})}
function open(){if(!root)build();S.on=true;S.mode='grid';S.fromAtv=false;root.style.display='block';UI.showTop(true);var v=document.getElementById('v');try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}
 var u=document.getElementById('ui');if(u)u.className='h';if(!S.rows.length){S.rows=[{t:'Tes streamers',items:[{search:1}]}];msg('Chargement des lives…')}draw();refresh();clearInterval(S.timer);S.timer=setInterval(refresh,60000)}
function close(){S.on=false;S.tok++;if(!root)return;root.style.display='none';UI.showTop(false);osd.style.display='none';msg('');clearInterval(S.timer);var v=document.getElementById('v');v.removeAttribute('src');try{v.load()}catch(e){}}
function key(e){var k=e.keyCode;
 if(S.mode=='search'){if(k==13||k==65376){closeSearch(true);e.preventDefault()}else if(k==10009||k==461||k==65385)closeSearch(false);return true}
 if(S.mode=='play'){if((k==10009||k==461||k==8)&&S.fromAtv){S.fromAtv=false;S.tok++;e.preventDefault&&e.preventDefault();close();ATV.open();return true}if(k==10009||k==461||k==8){S.tok++;S.mode='grid';var v=document.getElementById('v');v.removeAttribute('src');try{v.load()}catch(x){}osd.style.display='none';msg('');root.style.display='block';UI.showTop(true);draw();refresh();e.preventDefault()}
  else if(k==38||k==427||k==33)next(-1);else if(k==40||k==428||k==34)next(1);else if(k==13||k==37||k==39)showOsd(S.cur);return true}
 if(k==13){var x=shelf.cur(),it=x&&x.ref;if(it&&it.search)openSearch();else if(it&&it.live)playIt(it);else if(it)msg(esc(it.name)+' est hors ligne',2500);return true}
 if(k==10009||k==461||k==8){close();SYS.open();e.preventDefault();return true}
 shelf.key(k);return true}
document.addEventListener('DOMContentLoaded',function(){var v=document.getElementById('v');if(v){v.addEventListener('error',onErr);v.addEventListener('playing',onPlaying);v.addEventListener('loadedmetadata',function(){if(S.t0&&!S.t2)S.t2=Date.now()})}});
return {fromAtv:function(){S.fromAtv=true},get shelf(){return shelf},open:open,close:close,key:key,get on(){return S.on},S:S,load:load,draw:draw,playIt:playIt,warm:warm}})();
