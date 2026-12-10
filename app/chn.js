/* Sav TV : Chaînes TV — une liste unique numérotée (catalogue du serveur), lecteur plein écran. ES5, sans API propriétaire. */
var CHN=(function(){
var S={on:false,list:[],cur:-1,f:0,top:0,panel:false,nb:'',nt:0,tok:0,epg:{}},N=8,RH=106;var root,pan,rows=[],hl,osd,ld,num,errT,osdT;
function esc(s){return UI.esc(s)}
function logo(c,w,h){return c.l?UI.RL+'img?w='+(w||112)+'&h='+(h||64)+'&m=contain&u='+encodeURIComponent(c.l):''}
function pct(s,e){var n=Date.now()/1000;return Math.max(0,Math.min(100,Math.round((n-s)*100/Math.max(1,e-s))))}
function css(){var s=document.createElement('style');s.textContent=
'#chn{position:absolute;left:0;top:0;width:1920px;height:1080px;display:none;z-index:70;font-family:Inter,Helvetica,Arial,sans-serif;color:#fff}'+
'#chn .pan{position:absolute;left:0;top:0;width:1920px;height:1080px;-webkit-transition:opacity .25s;transition:opacity .25s}'+
'#chn .pan .shade{position:absolute;left:0;top:0;width:1920px;height:1080px}'+
'#chn .pan.h{opacity:0}#chn .ttl{position:absolute;left:96px;top:64px;font-size:56px;font-weight:800;letter-spacing:-1.5px}'+
'#chn .cnt{position:absolute;left:98px;top:134px;font-size:24px;font-weight:600;color:rgba(255,255,255,.55)}'+
'#chn .lst{position:absolute;left:80px;top:190px;width:860px;height:'+(N*RH)+'px;overflow:hidden}'+
'#chn .r{position:absolute;left:0;width:860px;height:'+(RH-10)+'px;color:#fff}'+
'#chn .r .no{position:absolute;left:18px;top:0;line-height:'+(RH-10)+'px;width:70px;font-size:26px;font-weight:600;color:rgba(255,255,255,.5)}'+
'#chn .r .lg{position:absolute;left:92px;top:10px;width:136px;height:76px;border-radius:12px;overflow:hidden}#chn .r .lg img{display:block;width:136px;height:76px}'+
'#chn .r .nm{position:absolute;left:252px;right:24px;top:12px;font-size:30px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#chn .r .pg{position:absolute;left:252px;right:24px;top:52px;font-size:22px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:rgba(255,255,255,.6)}'+
'#chn .r .pb{position:absolute;left:252px;width:220px;top:84px;height:4px;border-radius:2px;background:rgba(255,255,255,.2);overflow:hidden}#chn .r .pb i{display:block;height:4px;background:rgba(255,255,255,.85)}'+
'#chn .r.p .no{color:#fff}#chn .r.f .nm,#chn .r.f .no{color:#111}#chn .r.f .pg{color:rgba(0,0,0,.6)}#chn .r.f .pb{background:rgba(0,0,0,.15)}#chn .r.f .pb i{background:#111}'+
'#chn .hl{position:absolute;left:0;width:860px;height:'+(RH-10)+'px;-webkit-transition:-webkit-transform .2s cubic-bezier(.2,.85,.25,1);transition:transform .2s cubic-bezier(.2,.85,.25,1)}'+
'#chn .hl .sh{position:absolute;left:-60px;top:-50px;width:980px;height:'+(RH+80)+'px;background:url(assets/atv_shadow.png);background-size:100% 100%}'+
'#chn .hl .bg{position:absolute;left:0;top:0;width:860px;height:'+(RH-10)+'px;border-radius:16px;background:#fff}'+
'#chn .osd{position:absolute;left:72px;bottom:80px;width:820px;height:262px;border-radius:28px;background:rgba(18,18,24,.84);-webkit-transition:opacity .4s,-webkit-transform .4s;transition:opacity .4s,transform .4s;-webkit-transform:translate3d(0,0,0);transform:translate3d(0,0,0)}'+
'#chn .osd.h{opacity:0;-webkit-transform:translate3d(-48px,0,0);transform:translate3d(-48px,0,0)}'+
'#chn .osd .chip{position:absolute;left:28px;top:28px;width:150px;height:84px;border-radius:14px;overflow:hidden}#chn .osd .chip img{display:block;width:150px;height:84px}'+
'#chn .osd .k{position:absolute;left:204px;top:30px;width:590px;font-size:24px;font-weight:700;color:rgba(255,255,255,.7);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#chn .osd .a{position:absolute;left:204px;top:64px;width:590px;font-size:36px;font-weight:800;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#chn .osd .t1{position:absolute;left:28px;top:138px;font-size:22px;font-weight:600;color:rgba(255,255,255,.75)}#chn .osd .t2{position:absolute;right:28px;top:138px;font-size:22px;font-weight:600;color:rgba(255,255,255,.75)}'+
'#chn .osd .bar{position:absolute;left:28px;right:28px;top:176px;height:6px;border-radius:3px;background:rgba(255,255,255,.28);overflow:hidden}#chn .osd .bar i{display:block;height:6px;background:#fff}'+
'#chn .osd .n{position:absolute;left:28px;top:204px;width:764px;font-size:24px;color:rgba(255,255,255,.65);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'+
'#chn .num{position:absolute;right:96px;top:60px;font-size:96px;font-weight:800;display:none}'+
'#chn .err{position:absolute;left:50%;top:470px;width:900px;margin-left:-450px;padding:30px 36px;border-radius:24px;background:rgba(30,30,36,.94);text-align:center;font-size:28px;font-weight:600;display:none}#chn .err b{display:block;font-size:36px;margin-bottom:10px}#chn .err span{display:inline-block;margin-top:20px;height:56px;line-height:56px;padding:0 30px;border-radius:28px;background:#fff;color:#111;font-weight:800}'+
'@-webkit-keyframes r{to{-webkit-transform:rotate(360deg)}}@keyframes r{to{transform:rotate(360deg)}}'+
'#chn .ld{position:absolute;left:910px;top:490px;width:100px;height:100px;border:8px solid rgba(255,255,255,.15);border-top-color:#fff;border-radius:50%;-webkit-animation:r 1s linear infinite;animation:r 1s linear infinite;display:none}';
document.head.appendChild(s)}
function mk(){css();root=UI.el('div','');root.id='chn';root.innerHTML='<div class="ld"></div><div class="num"></div><div class="osd h"><div class="chip"><img></div><div class="k"></div><div class="a"></div><div class="t1"></div><div class="t2"></div><div class="bar"><i></i></div><div class="n"></div></div><div class="pan"><img class="shade" src="assets/atv_grad.png"><div class="ttl">Chaînes</div><div class="cnt"></div><div class="lst"><div class="hl"><div class="bg"></div></div></div></div><div class="err"></div>';
 document.body.appendChild(root);pan=root.querySelector('.pan');ld=root.querySelector('.ld');osd=root.querySelector('.osd');num=root.querySelector('.num');hl=root.querySelector('.hl');var L=root.querySelector('.lst');
 for(var i=0;i<N;i++){var r=UI.el('div','r','<div class="no"></div><div class="lg"><img></div><div class="nm"></div><div class="pg"></div><div class="pb"><i></i></div>');r.style.top=(i*RH)+'px';L.appendChild(r);rows.push({e:r,no:r.firstChild,lg:r.childNodes[1],im:r.childNodes[1].firstChild,nm:r.childNodes[2],pg:r.childNodes[3],pb:r.childNodes[4],idx:-1})}
 var v=document.getElementById('v');v.addEventListener('playing',function(){if(S.on)ld.style.display='none'});
 v.addEventListener('error',function(){if(!S.on||S.cur<0)return;ld.style.display='none';var c=S.list[S.cur],nx=S.list[(S.cur+1)%S.list.length];S.err=true;var E=root.querySelector('.err');E.innerHTML='<b>'+UI.esc(c.n)+' ne répond pas</b>La chaîne est indisponible pour le moment.<br><span>OK : passer à '+nx.num+' '+UI.esc(nx.n)+'</span>';E.style.display='block';tele('chn erreur '+c.num)})}
function hm(t){var d=new Date(t*1000);return ('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2)}
function cur(c){var L=S.epg[c.num];if(!L)return null;var now=Date.now()/1000;for(var i=0;i<L.length;i++)if(L[i][1]>now&&L[i][0]<=now+60)return {now:L[i],next:L[i+1]};return null}
function fill(force){var shown=0;for(var i=0;i<N;i++){var R=rows[i],k=S.top+i,c=S.list[k];
 if(!c){R.idx=-1;R.e.style.visibility='hidden';continue}shown++;
 if(R.idx!==k||force){R.idx=k;R.e.style.visibility='visible';R.no.textContent=c.num;R.nm.textContent=c.n;var u=logo(c);R.im.style.visibility=u?'visible':'hidden';if(u)R.im.src=u;
  R.lg.style.background=c.col||'#2a2a33';var p=cur(c);R.pg.textContent=p?p.now[2]:(c.s||'');R.pb.style.display=p?'block':'none';if(p)R.pb.firstChild.style.width=pct(p.now[0],p.now[1])+'%'}}
 for(var j=0;j<N;j++)rows[j].e.className='r'+(S.top+j==S.cur?' p':'')+(S.panel&&S.top+j==S.f?' f':'');return shown}
function draw(){if(S.f<S.top)S.top=S.f;if(S.f>S.top+N-1)S.top=S.f-N+1;S.top=Math.max(0,Math.min(S.top,Math.max(0,S.list.length-N)));fill();
 var y=(S.f-S.top)*RH,t='translate3d(0,'+y+'px,0)';hl.style.webkitTransform=t;hl.style.transform=t}
function panel(b){S.panel=b;pan.className='pan'+(b?'':' h');if(b){osd.className='osd h';root.querySelector('.err').style.display='none';S.f=S.cur>=0?S.cur:S.f;draw()}}
function showOsd(i){var c=S.list[i==null?S.cur:i];if(!c)return;var p=cur(c);osd.querySelector('.k').textContent=c.num+'  ·  '+c.n;osd.querySelector('.a').textContent=p?p.now[2]:c.n;
 var ch=osd.querySelector('.chip');ch.style.background=c.col||'#2a2a33';var im=ch.firstChild,u=logo(c,150,84);im.style.visibility=u?'visible':'hidden';if(u)im.src=u;
 osd.querySelector('.t1').textContent=p?hm(p.now[0]):'';osd.querySelector('.t2').textContent=p?hm(p.now[1]):'';var b=osd.querySelector('.bar');b.style.display=p?'block':'none';if(p)b.firstChild.style.width=pct(p.now[0],p.now[1])+'%';
 osd.querySelector('.n').textContent=p&&p.next?'Ensuite  '+hm(p.next[0])+'  '+p.next[2]:'';osd.className='osd';clearTimeout(osdT);osdT=setTimeout(function(){osd.className='osd h'},2600)}
function zap(d){var n=S.list.length;if(!n)return;var b=(S.pend==null||S.pend<0)?S.cur:S.pend;var i=((b+d)%n+n)%n;S.pend=i;showOsd(i);clearTimeout(S.zt);S.zt=setTimeout(function(){var j=S.pend;S.pend=-1;if(j>=0&&j!=S.cur)play(j);else showOsd()},400)}
function play(i){if(!S.list.length)return;S.err=false;if(root)root.querySelector('.err').style.display='none';i=(i+S.list.length)%S.list.length;var c=S.list[i],v=document.getElementById('v');S.cur=i;S.f=i;localStorage.setItem('chnum',c.num);
 ld.style.display='block';v.src=UI.RL+'ch/'+c.num+'.m3u8';try{var pp=v.play();if(pp&&pp.catch)pp.catch(function(){})}catch(e){}showOsd();if(S.panel)draw();else fill()}
function byNum(n){for(var i=0;i<S.list.length;i++)if(S.list[i].num==n)return i;return -1}
function digit(d){S.nb=(S.nb+d).slice(-3);num.textContent=S.nb;num.style.display='block';clearTimeout(S.nt);S.nt=setTimeout(function(){var i=byNum(+S.nb);num.style.display='none';
 if(i<0)UI.toast('Pas de chaîne '+S.nb,2000);else{play(i);panel(false)}S.nb=''},1300)}
function epgLoad(){var x=new XMLHttpRequest();x.open('GET',UI.RL+'epg.json');x.timeout=20000;x.onload=function(){try{S.epg=JSON.parse(x.responseText)}catch(e){}if(S.on)fill(true)};x.send()}
function tele(t){try{var x=new XMLHttpRequest();x.open('GET',UI.RL+'log/'+encodeURIComponent(t));x.send()}catch(e){}}
function load(cb){var x=new XMLHttpRequest();x.open('GET',UI.RL+'chaines.json');x.timeout=15000;x.onload=function(){var r=null;if(x.status==200)try{r=JSON.parse(x.responseText)}catch(e){}S.list=(r&&r.list)||S.list||[];cb()};x.onerror=x.ontimeout=function(){cb()};x.send()}
function open(want,full){var dr=!!(want||full);if(!root)mk();S.on=true;S.pend=-1;root.style.display='block';UI.showTop(false);panel(!dr);
 load(function(){if(!S.on)return;root.querySelector('.cnt').textContent=S.list.length+' chaînes · tape un numéro';if(!S.list.length){S.nolist=true;panel(false);var E=root.querySelector('.err');E.innerHTML='<b>Liste des chaînes injoignable</b>Le serveur Sav TV ne répond pas.<br><span class="f">Réessayer</span>';E.style.display='block';return}S.nolist=false;
  var i=byNum(want||+localStorage.getItem('chnum')||1);if(i<0)i=byNum(+localStorage.getItem('chnum')||1);play(i<0?0:i);panel(!dr);epgLoad();clearInterval(S.et);S.et=setInterval(epgLoad,300000);
  setTimeout(function(){var n=0;for(var q=0;q<rows.length;q++)if(rows[q].e.style.visibility=='visible'&&rows[q].nm.textContent)n++;tele('chn lignes_affichees='+n+' liste='+S.list.length+' epg='+Object.keys(S.epg).length)},3000)})}
function close(){S.on=false;clearTimeout(S.zt);clearTimeout(S.nt);S.nb='';clearInterval(S.et);if(num)num.style.display='none';S.pend=-1;S.tok++;if(!root)return;root.style.display='none';var v=document.getElementById('v');try{v.pause()}catch(e){}v.removeAttribute('src');try{v.load()}catch(e){}}
function key(e){var k=e.keyCode,BK=(k==10009||k==461||k==8||k==27);
 if(S.nolist&&!S.list.length){if(k==13){root.querySelector('.err').style.display='none';open()}else if(BK){e.preventDefault&&e.preventDefault();close();ATV.open()}return}
 if(S.err&&k==13&&!S.panel){play(S.cur+1);return}
 if(k>=48&&k<=57){digit(k-48);return}if(k>=96&&k<=105){digit(k-96);return}
 if(k==427||k==33){if(S.panel)panel(false);zap(1);return}if(k==428||k==34){if(S.panel)panel(false);zap(-1);return}
 if(S.panel){if(k==38){S.f=(S.f-1+S.list.length)%S.list.length;draw()}else if(k==40){S.f=(S.f+1)%S.list.length;draw()}
  else if(k==13){if(S.f!=S.cur)play(S.f);else showOsd();panel(false)}else if(BK){e.preventDefault&&e.preventDefault();if(S.cur>=0)panel(false);else{close();ATV.open()}}return}
 if(k==38)zap(-1);else if(k==40)zap(1);else if(k==13){clearTimeout(S.zt);if(S.pend>=0){play(S.pend);S.pend=-1}panel(true)}else if(BK){e.preventDefault&&e.preventDefault();clearTimeout(S.zt);S.pend=-1;close();ATV.open()}else showOsd()}
return {open:open,close:close,key:key,get on(){return S.on},S:S}})();
