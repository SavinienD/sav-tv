/* Sav TV : espace Films (Pluto TV gratuit, Arte direct, « où regarder », liste À voir, Mes vidéos). ES5. */
var FLM=(function(){
var RL=UI.RL,esc=UI.esc,S={on:false,mode:'home',pluto:[],avoir:[],jf:0,cur:null,res:[],bi:0,tok:0,t0:0};var root,shelf,det,sr,osd,saveT;
var APPS={nfx:'RN1MCdNq8t.Netflix',nfa:'RN1MCdNq8t.Netflix',atp:'Y6A54cEa22.AppleTV',itu:'Y6A54cEa22.AppleTV',prv:'org.tizen.ignition',amp:'org.tizen.ignition',
 dnp:'MCmYXNxgcu.DisneyPlus',yot:'9Ur5IzDKqV.TizenYouTube',ytr:'9Ur5IzDKqV.TizenYouTube',art:'aLlph042JZ.arte',arte:'aLlph042JZ.arte',ptv:'pluto'};
var TYP={FLATRATE:'abonnement',FREE:'gratuit',ADS:'gratuit (pub)',RENT:'location',BUY:'achat'};
function get(p,cb){var x=new XMLHttpRequest();x.open('GET',RL+p);x.timeout=30000;x.onload=function(){var r=null;try{r=JSON.parse(x.responseText)}catch(e){}cb(x.status==200,r)};x.onerror=x.ontimeout=function(){cb(false,null)};x.send()}
function css(){var s=document.createElement('style');s.textContent=
'#fdet,#fsr{position:absolute;left:0;top:0;width:1920px;height:1080px;background:#0b0b10;display:none;z-index:85;font-family:Inter,Helvetica,Arial,sans-serif;color:#f2f2f5}'+
'#fdet .bdi{position:absolute;left:0;top:0;width:1920px;height:1080px}#fdet .bdg{position:absolute;left:0;top:0;width:1920px;height:1080px}'+
'#fdet .po{position:absolute;right:120px;top:300px;width:300px;height:436px;border-radius:14px;overflow:hidden;background:#1b1b24}#fdet .po img{width:300px;height:436px;display:block}'+
'#fdet .tx{position:absolute;left:96px;top:300px;width:1300px}#fdet .k{font-size:22px;font-weight:800;letter-spacing:2px;text-transform:uppercase;color:rgba(255,255,255,.8);margin-bottom:12px}#fdet .t{font-size:80px;font-weight:800;letter-spacing:-2px;line-height:88px}#fdet .m{margin-top:16px;font-size:26px;font-weight:600;color:#c9c9d3}'+
'#fdet .d{margin-top:22px;width:1000px;font-size:25px;line-height:38px;color:rgba(255,255,255,.75);max-height:114px;overflow:hidden}#fdet .bt{margin-top:30px;white-space:nowrap}'+
'.fb{display:inline-block;height:68px;line-height:68px;padding:0 34px;margin:0 16px 16px 0;border-radius:34px;background:rgba(255,255,255,.1);font-size:26px;font-weight:800;-webkit-transition:-webkit-transform .15s;transition:transform .15s}'+
'.fb svg{vertical-align:-6px;margin-right:12px}.fb{background:rgba(255,255,255,.16)}.fb.f{background:#fff;color:#0b0b10;-webkit-transform:scale(1.06);transform:scale(1.06)}.fb small{font-weight:600;font-size:20px;opacity:.7;margin-left:10px}'+
'#fdet .of{margin-top:6px;white-space:normal;width:1220px}#fdet .d.s{height:76px}'+
'#fsr .q{position:absolute;left:96px;top:180px;width:1100px;height:80px;border-radius:20px;background:#1e1e28;padding:0 30px;font-size:34px;font-weight:600;line-height:80px}#fsr input{width:1040px;height:76px;background:transparent;border:0;color:#fff;font:600 34px Inter,Helvetica,Arial,sans-serif;outline:none}'+
'#fsr .q.f{box-shadow:inset 0 0 0 4px #FF4F6E}#fsr .hint{position:absolute;left:96px;top:280px;font-size:22px;color:#8e8e9b}#fsr .res{position:absolute;left:0;top:300px;width:1920px;height:780px}'+
'#fosd{position:absolute;left:0;top:0;width:1920px;height:1080px;background:url(assets/atv_grad.png);background-size:100% 100%;display:none;z-index:40;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff;-webkit-transition:opacity .4s;transition:opacity .4s}'+
'#fosd .a{position:absolute;left:96px;top:72px;width:1400px;font-size:50px;font-weight:800;letter-spacing:-1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#fosd .b{position:absolute;left:96px;bottom:96px;font-size:22px;font-weight:600;color:rgba(255,255,255,.8)}#fosd .bar{position:absolute;left:96px;right:96px;bottom:74px;height:6px;border-radius:3px;background:rgba(255,255,255,.28);overflow:hidden}#fosd .bar i{display:block;height:6px;background:#fff}';
document.head.appendChild(s)}
function mk(){css();root=UI.el('div','scr');root.id='flm';document.body.appendChild(root);shelf=new UI.Shelf(root,{top:190});
 det=UI.el('div','');det.id='fdet';document.body.appendChild(det);sr=UI.el('div','');sr.id='fsr';sr.innerHTML='<div class="q"><input placeholder="Titre d\'un film ou d\'une série"></div><div class="hint">OK pour chercher · où le regarder en France (abonnement, gratuit, location)</div><div class="res"></div>';document.body.appendChild(sr);
 S.rshelf=new UI.Shelf(sr.querySelector('.res'),{top:0});osd=UI.el('div','');osd.id='fosd';document.body.appendChild(osd)}
function pos(id){var v=+localStorage.getItem('pos_'+id)||0;if(!v&&S.jf&&S.jf.rows)S.jf.rows.forEach(function(r){r.items.forEach(function(x){if(x.id==id&&x.pos)v=x.pos})});return v}
function I(t,icon,fn){return {t:t,icon:icon,fn:fn}}
function rows(){var R=[],top=[I('Où regarder ?','search',openSearch),I('Arte en direct','tv',function(){play({id:'arte',t:'Arte en direct',live:true})})];
 
 R.push({kind:'tile',t:'Films',n:'gratuits et légaux',items:top});
 var rep=[];S.pluto.forEach(function(r){r.items.forEach(function(x){var p=pos(x.id);if(p>60&&x.min&&p<x.min*60-120&&rep.indexOf(x)<0)rep.push(x)})});
 function card(x){var p=pos(x.id);return {t:x.t,s:(x.y?x.y+' · ':'')+(x.g||'')+(x.min?' · '+x.min+' min':''),img:x.img,prog:p&&x.min?Math.min(100,Math.round(p*100/(x.min*60))):0,fn:function(){openDet(x)}}}
 if(rep.length)R.push({kind:'poster',t:'Reprendre',items:rep.map(card)});
 if(S.jf&&S.jf.rows)S.jf.rows.forEach(function(r){if(r.items.length)R.push({kind:'poster',t:'Mes vidéos · '+r.t,items:r.items.map(function(x){x.jf=1;var c=card(x);if(x.pos&&x.min)c.prog=Math.min(100,Math.round(x.pos*100/(x.min*60)));return c})})});
 if(S.avoir.length)R.push({kind:'poster',t:'À voir',n:S.avoir.length+' titres',items:S.avoir.map(function(x){var c=card(x);c.fn=function(){x.src=='pluto'?openDet(x):showWhere(x)};return c})});
 S.pluto.forEach(function(r){R.push({kind:'poster',t:r.t,n:'Pluto TV · gratuit',items:r.items.map(card)})});
 if(!S.pluto.length)R.push({kind:'tile',t:'Pluto TV',items:[I('Chargement…','clock',function(){})]});
 return R}
function render(keep){shelf.set(rows(),keep)}
function open(){if(!root)mk();S.on=true;S.mode='home';root.style.display='block';UI.showTop(true);try{var v=document.getElementById('v');v.pause();v.removeAttribute('src');v.load()}catch(e){}render();
 get('films/avoir.json',function(ok,r){if(ok&&r){S.avoir=r;if(S.mode=='home')render(true)}});
 get('films/jellyfin.json',function(ok,r){if(ok&&r&&r.items>0){S.jf=r;if(S.mode=='home')render(true)}});
 if(!S.pluto.length)get('films/pluto.json',function(ok,r){if(ok&&r){S.pluto=r;if(S.mode=='home'&&S.on)render(true)}else UI.toast('Pluto TV injoignable (relais du PC ?)',4000)})}
function close(){S.on=false;S.tok++;if(!root)return;root.style.display='none';det.style.display='none';sr.style.display='none';osd.style.display='none';UI.showTop(false);stopV()}
function stopV(){var v=document.getElementById('v');try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}clearInterval(saveT)}
function inAvoir(k){for(var i=0;i<S.avoir.length;i++)if(S.avoir[i].k==k)return true;return false}
function toggleAvoir(x){var k=x.k||('p_'+x.id);if(inAvoir(k))get('films/avoir.json?del='+encodeURIComponent(k),function(ok,r){if(ok){S.avoir=r;UI.toast('Retiré de « À voir »',1500);drawDet()}});
 else{var it={k:k,src:x.src||'pluto',id:x.id,t:x.t,y:x.y,g:x.g,min:x.min,img:x.img,d:x.d,offers:x.offers};get('films/avoir.json?add='+encodeURIComponent(JSON.stringify(it)),function(ok,r){if(ok){S.avoir=r;UI.toast('Ajouté à « À voir »',1500);drawDet()}})}}
/* fiche */
function openDet(x){S.cur=x;S.mode='det';S.bi=0;det.style.display='block';drawDet()}
function btns(){var x=S.cur,B=[];if(x.offers){x.offers.filter(function(o){return !/with Ads|Amazon Channel/.test(o.name)}).slice(0,11).forEach(function(o){B.push({h:(APPS[o.code]?'':'')+esc(o.name)+'<small>'+o.types.map(function(t){return TYP[t]||t}).join(', ')+'</small>',fn:function(){openApp(o)}})});if(!B.length)B.push({h:'Indisponible en France pour l\'instant',fn:function(){}})}
 else{var p=pos(x.id);if(p>60)B.push({h:ic('play',28)+'Reprendre à '+Math.floor(p/60)+' min',fn:function(){play(x,p)}});B.push({h:ic(p>60?'rotate-ccw':'play',28)+(p>60?'Depuis le début':'Regarder gratuitement'),fn:function(){play(x,0)}})}
 var k=x.k||('p_'+x.id);B.push({h:ic(inAvoir(k)?'bookmark-check':'bookmark-plus',28)+(inAvoir(k)?'Dans « À voir »':'Ajouter à « À voir »'),fn:function(){toggleAvoir(x)}});return B}
function drawDet(){if(S.mode!='det')return;var x=S.cur,B=btns();S.B=B;if(S.bi>=B.length)S.bi=B.length-1;var bg=x.bg||x.img;
 det.innerHTML=(bg?'<img class="bdi" src="'+esc(UI.rimg(bg,1280,720))+'">':'')+'<img class="bdg" src="assets/atv_grad.png">'+(x.bg&&x.img?'<div class="po"><img src="'+esc(UI.rimg(x.img,300,436))+'"></div>':'')+'<div class="tx"><div class="k">'+esc(x.offers?'Où regarder':(x.jf?'Mes vidéos':'Film gratuit · Pluto TV'))+'</div><div class="t">'+esc(x.t)+'</div><div class="m">'+esc([x.y,x.g,x.min?x.min+' min':''].filter(function(a){return a}).join('  ·  '))+'</div><div class="d'+(x.offers?' s':'')+'">'+esc(x.d||'')+'</div><div class="bt'+(x.offers?' of':'')+'">'+
  B.map(function(b,i){return '<div class="fb'+(i==S.bi?' f':'')+'">'+b.h+'</div>'}).join('')+'</div></div>'}
function openApp(o){var id=APPS[o.code];if(id=='pluto'){UI.toast('Cherche ce titre dans les rangées Pluto TV',3000);return}
 if(!id){UI.toast(esc(o.name)+' : pas d\'appli connue sur cette télé',3000);return}
 UI.toast('Ouverture de '+esc(o.name)+'…',3000);try{tizen.application.launch(id,function(){},function(){get('launch/'+id,function(ok){if(!ok)UI.toast(esc(o.name)+' n\'est pas installée sur la télé',4000)})})}catch(e){get('launch/'+id,function(){})}}
/* recherche « où regarder » */
function openSearch(){S.mode='search';sr.style.display='block';S.sf=0;var q=sr.querySelector('.q');q.className='q f';var i=sr.querySelector('input');i.focus()}
function doSearch(){var i=sr.querySelector('input'),q=i.value.replace(/^\s+|\s+$/g,'');i.blur();if(!q)return;UI.toast('Recherche…',8000);
 get('films/where.json?q='+encodeURIComponent(q),function(ok,r){UI.toast('',0);if(!ok||!r){UI.toast('Recherche impossible (relais du PC ?)',3000);return}if(!r.length){UI.toast('Aucun résultat pour « '+esc(q)+' »',3000);return}
  S.res=r;S.sf=1;sr.querySelector('.q').className='q';S.rshelf.set([{kind:'poster',t:r.length+' résultats',items:r.map(function(x){return {t:x.t,s:(x.y||'')+' · '+(x.kind=='SHOW'?'série':'film'),img:x.img,fn:function(){showWhere(x)}}})}])})}
function showWhere(x){var y={k:'jw_'+x.t+'_'+x.y,src:'jw',t:x.t,y:x.y,g:x.kind=='SHOW'?'Série':'Film',img:x.img,d:x.d,offers:x.offers};
 /* s'il est gratuit sur Pluto (catalogue chargé), on propose la lecture directe */
 S.pluto.forEach(function(r){r.items.forEach(function(p){if(p.t.toLowerCase()==String(x.t).toLowerCase())y=p})});openDet(y)}
/* lecture */
function play(x,t){try{if(window.CHN&&CHN.on)CHN.close()}catch(e){}var v=document.getElementById('v'),tok=++S.tok,key=x.key||(x.id=='arte'?'arte':'p_'+x.id);t=t||0;S.mode='play';S.cur=x;var t0p=Date.now();v.addEventListener('playing',function pl(){v.removeEventListener('playing',pl);try{if(!x.min){var bb=osd.querySelector('.b');if(bb)bb.textContent=x.live?'En direct':(x.yt?'YouTube':'')}}catch(e){}try{var q=new XMLHttpRequest();q.open('GET',RL+'log/'+encodeURIComponent('play_start '+key+' '+(Date.now()-t0p)+'ms'));q.send()}catch(e){}});S.t0=t;det.style.display='none';root.style.display='none';UI.showTop(false);
 osd.innerHTML='<div class="a">'+esc(x.t)+'</div><div class="b">'+(x.live?'En direct':'Chargement…')+'</div>'+(x.min?'<div class="bar"><i style="width:0"></i></div>':'');osd.style.display='block';osd.style.opacity=1;
 if(x.jf){var J=S.jf;v.src=J.base+'/Videos/'+x.id+'/master.m3u8?ApiKey='+J.tok+'&MediaSourceId='+x.id+'&VideoCodec=h264&AudioCodec=aac&MaxStreamingBitrate=20000000&SegmentContainer=ts&StartTimeTicks='+(t*1e7);try{v.play()}catch(e){}}
 else get('tw/'+key+'/start?t='+t,function(ok){if(tok!=S.tok)return;if(!ok){UI.toast('Lecture impossible (relais du PC ?)',4000);back();return}v.src=RL+'tw/'+key+'/index.m3u8';try{v.play()}catch(e){}})
 clearInterval(saveT);saveT=setInterval(function(){if(S.mode!='play'||x.live||!v.currentTime)return;var p=S.t0+v.currentTime;localStorage.setItem('pos_'+x.id,Math.floor(p));
  if(!x.min)return;var b=osd.querySelector('.b');if(b)b.textContent=Math.floor(p/60)+' min / '+x.min+' min · ◀ ▶ : −/+ 5 min · RETOUR : fiche';var i=osd.querySelector('.bar i');if(i)i.style.width=Math.min(100,p*100/(x.min*60))+'%'},2000);
 setTimeout(function(){if(S.mode=='play')osd.style.opacity=0},6000)}
function showO(t){var b=osd.querySelector('.b');if(t&&b)b.textContent=t;osd.style.opacity=1;clearTimeout(S.oT);S.oT=setTimeout(function(){if(S.mode=='play'&&!document.getElementById('v').paused)osd.style.opacity=0},4000)}
function back(){stopV();osd.style.display='none';if(S.cur&&S.cur.yt){close();ATV.open();return}if(S.cur&&S.cur.live){S.mode='home';root.style.display='block';UI.showTop(true);render(true)}else{S.mode='det';det.style.display='block';drawDet()}}
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);
 if(S.mode=='play'){var v=document.getElementById('v');if(BK){if(!S.cur.live)localStorage.setItem('pos_'+S.cur.id,Math.floor(S.t0+(v.currentTime||0)));back();e.preventDefault&&e.preventDefault();return}
  if(k==13||k==415||k==19||k==10252){if(v.paused){try{v.play()}catch(x){}}else v.pause();showO(v.paused?'Pause':'');return}
  if((k==37||k==39||k==412||k==417)&&!S.cur.live){var step=(k==39||k==417)?300:-300;S.seek=Math.max(0,Math.min((S.seek!=null?S.seek:Math.floor(S.t0+(v.currentTime||0)))+step,S.cur.min?S.cur.min*60-60:1e9));
   showO('→ '+Math.floor(S.seek/60)+' min');clearTimeout(S.seekT);S.seekT=setTimeout(function(){var p=S.seek;S.seek=null;play(S.cur,p)},900);return}
  showO('');return}
 if(S.mode=='det'){if(BK&&S.fromAtv&&S.from!='search'){S.fromAtv=false;det.style.display='none';close();ATV.open();e.preventDefault&&e.preventDefault();return}if(BK){det.style.display='none';root.style.display='block';if(S.from=='search'){S.mode='search';S.from=null;sr.style.display='block'}else{S.mode='home';render(true)}e.preventDefault&&e.preventDefault();return}
  if(k==37||k==38){if(S.bi>0)S.bi--;drawDet()}else if(k==39||k==40){if(S.bi<S.B.length-1)S.bi++;drawDet()}else if(k==13){S.B[S.bi].fn()}return}
 if(S.mode=='search'&&S.sf==0&&k==8)return;
 if(S.mode=='search'){if(BK&&S.fromAtv){S.fromAtv=false;sr.style.display='none';sr.querySelector('input').blur();close();ATV.open();e.preventDefault&&e.preventDefault();return}if(BK){sr.style.display='none';S.mode='home';sr.querySelector('input').blur();e.preventDefault&&e.preventDefault();return}
  if(S.sf==0){if(k==13||k==65376){doSearch();e.preventDefault&&e.preventDefault()}else if(k==40&&S.res.length){sr.querySelector('input').blur();S.sf=1;sr.querySelector('.q').className='q'}return}
  if(k==38){S.sf=0;var fz=sr.querySelectorAll('.f');for(var zi=0;zi<fz.length;zi++)fz[zi].className=fz[zi].className.replace(/(^|\s)f(\s|$)/,' ');sr.querySelector('.q').className='q f';sr.querySelector('input').focus();return}if(k==13){S.from='search';sr.style.display='none';var it=S.rshelf.cur();if(it)it.fn();return}S.rshelf.key(k);return}
 if(BK){close();SYS.open();e.preventDefault&&e.preventDefault();return}shelf.key(k)}
document.addEventListener('DOMContentLoaded',function(){var v=document.getElementById('v');if(v)v.addEventListener('error',function(){if(S.on&&S.mode=='play'){UI.toast('Lecture interrompue',3000);back()}})});
return {play:play,fromAtv:function(){S.fromAtv=true},openDet:openDet,search:openSearch,open:open,close:close,key:key,get on(){return S.on},S:S,get shelf(){return shelf}}})();
