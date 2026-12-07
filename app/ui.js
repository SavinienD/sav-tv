/* Sav TV : composants d'interface (rangées virtualisées, barre du haut, toast, mesure fps). ES5. */
var UI=(function(){
var RL=(function(){try{var s=localStorage.getItem('savtv_server');if(s)return s}catch(e){}if(/^https?:/.test(location.protocol))return location.protocol+'//'+location.host+'/';return 'http://__SAVTV_SERVER__/'})();
var K={poster:{w:220,h:320,p:248,rh:500},big:{w:360,h:200,p:392,rh:300},live:{w:400,h:225,p:432,rh:388},app:{w:300,h:168,p:332,rh:316},tile:{w:260,h:150,p:290,rh:262},hero:{rh:700}};
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function kfmt(n){return n>=1000?(Math.round(n/100)/10+' k').replace('.',','):String(n)}
function el(t,c,h){var e=document.createElement(t);if(c)e.className=c;if(h!=null)e.innerHTML=h;return e}
function tr(e,x,y){var v='translate3d('+x+'px,'+y+'px,0)';e.style.webkitTransform=v;e.style.transform=v}
/* ---------- contenu des cartes ---------- */
function rimg(u,w,h){return RL+'img?m=cover&w='+w+'&h='+h+'&u='+encodeURIComponent(u)}
function bw(k,inner){return '<div class="bw" style="position:relative;width:'+k.w+'px;height:'+k.h+'px"><div class="sh"></div>'+inner+'<div class="ring"></div></div>'}
function cardHTML(kind,it){var k=K[kind],h='';
 if(kind=='big')return bw(k,'<div class="box" style="width:'+k.w+'px;height:'+k.h+'px;background-image:url(assets/'+(it.bg||'g_set.jpg')+')"><div class="ic">'+ic(it.icon||'tv',52)+'</div>'+(it.s?'<div class="st">'+esc(it.s)+'</div>':'')+'<div class="tl">'+esc(it.t)+'</div></div>');
 if(kind=='poster'){h='<div class="box" style="width:'+k.w+'px;height:'+k.h+'px">'+(it.img?'<i class="lz" data-src="'+esc(rimg(it.img,k.w,k.h))+'" data-st="display:block;width:100%;height:100%"></i>':'<div class="ctr" style="color:#8e8e9b">'+ic(it.icon||'film',56)+'</div>')+(it.badge?'<div class="badge">'+esc(it.badge)+'</div>':'')+(it.prog?'<div style="position:absolute;left:0;bottom:0;height:6px;width:'+it.prog+'%;background:#FF4F6E"></div>':'')+'</div>';return bw(k,h)+'<div class="lab" style="width:'+k.w+'px">'+esc(it.t)+'</div><div class="sub" style="width:'+k.w+'px">'+esc(it.s||' ')+'</div>'}
 if(kind=='live'){h='<div class="box" style="width:'+k.w+'px;height:'+k.h+'px">';
  if(it.img&&!it.live&&it.av)h+='<div class="ctr" style="background:#1b1b24"><i class="lz" data-src="'+esc(rimg(it.img,120,120))+'" data-st="width:120px;height:120px;border-radius:60px;opacity:.6"></i></div>';else if(it.img)h+='<i class="lz" data-src="'+esc(rimg(it.img,k.w,k.h))+'" data-st="display:block;width:100%;height:100%"></i>';else h+='<div class="ctr" style="background:#22202e;color:#a98bff">'+ic(it.icon||'search',72)+'</div>';
  if(it.live)h+='<div class="badge">LIVE</div><div class="vw">'+kfmt(it.viewers)+' spectateurs</div>';else if(it.img)h+='<div class="vw">Hors ligne</div>';
  return bw(k,h+'</div>')+'<div class="lab">'+esc(it.t)+'</div><div class="sub">'+esc(it.s||' ')+'</div>'}
 if(kind=='app'){var b=it.brand&&BRAND[it.brand],w=it.wm&&WORDMARK[it.wm],bg=b?b.bg:w?w.bg:'#1f1f29',inner;
  if(b)inner=brandSvg(it.brand,it.brand=='netflix'||it.brand=='appletv'?96:84);
  else if(w)inner='<span style="font-size:'+w.s+'px;font-weight:800;color:'+w.fg+';letter-spacing:-1px">'+w.t+'</span>';
  else if(it.icon)inner='<img src="'+esc(it.icon)+'" style="max-width:140px;max-height:110px" onerror="this.parentNode.innerHTML=\''+ic('monitor',64,'#cfcfd8').replace(/"/g,'&quot;')+'\'">';
  else inner=ic('monitor',64,'#cfcfd8');
  return bw(k,'<div class="box" style="width:'+k.w+'px;height:'+k.h+'px;background:'+bg+'"><div class="ctr">'+inner+'</div></div>')+'<div class="lab">'+esc(it.t)+'</div>'}
 /* tile */
 return bw(k,'<div class="box" style="width:'+k.w+'px;height:'+k.h+'px"><div class="ic">'+ic(it.icon||'settings',44)+'</div>'+(it.on?'<div class="chk">'+ic('check',22,'#fff')+'</div>':'')+'<div class="tl">'+esc(it.t)+'</div></div>')}
ICON.check=ICON.check||'<path d="M20 6 9 17l-5-5"/>';
/* ---------- rangées ---------- */
function Shelf(root,opt){this.root=root;this.opt=opt||{};this.page=el('div','page');root.appendChild(this.page);this.rows=[];this.R=[];this.r=0;this.off=0;this.top=this.opt.top||190}
Shelf.prototype.set=function(rows,keep){var r0=this.r,c0=this.R.map(function(x){return x.c});this.page.innerHTML='';this.rows=rows;this.R=[];var y=this.top,self=this;
 rows.forEach(function(row,i){var k=K[row.kind],t;if(row.kind=='hero'){t=0;y=k.rh}else{t=y;y+=k.rh}
  self.R.push({top:t,h:k.rh,el:null,cards:{},s:0,c:(keep&&c0[i]!=null)?Math.max(0,Math.min(c0[i],row.items.length-1)):(row.c||0)})});
 this.r=keep?Math.max(0,Math.min(r0,rows.length-1)):0;this.layout()};
Shelf.prototype.cur=function(){var row=this.rows[this.r];return row?row.items[this.R[this.r].c]:null};
Shelf.prototype.rowEl=function(i){var st=this.R[i],row=this.rows[i];if(st.el)return st;
 var e=el('div','row');e.style.top=st.top+'px';if(row.kind=='hero'){st.el=e;this.page.appendChild(e);this.heroBuild(i);return st}
 e.innerHTML='<div class="rt">'+esc(row.t)+(row.n?'<span>'+esc(row.n)+'</span>':'')+'</div>';st.strip=el('div','strip');e.appendChild(st.strip);st.el=e;st.cards={};this.page.appendChild(e);return st};
Shelf.prototype.syncRow=function(i){var st=this.rowEl(i),row=this.rows[i];if(row.kind=='hero')return;var k=K[row.kind],n=row.items.length,vis=Math.max(1,Math.floor(1824/k.p));
 var s=st.c<=1?0:st.c-1;s=Math.max(0,Math.min(s,n-vis));st.s=s;tr(st.strip,-s*k.p,0);
 var a=Math.max(0,s-1),b=Math.min(n-1,s+vis);for(var j in st.cards){if(j<a||j>b){st.strip.removeChild(st.cards[j]);delete st.cards[j]}}
 for(var j2=a;j2<=b;j2++){if(!st.cards[j2]){var it=row.items[j2],c=el('div','card '+row.kind+(it.on?' on':''),'');c.innerHTML='<div class="in">'+cardHTML(row.kind,it)+'</div>';c.style.left=(j2*k.p)+'px';c.style.width=k.w+'px';st.strip.appendChild(c);st.cards[j2]=c}}
 for(var j3 in st.cards)st.cards[j3].className='card '+row.kind+(row.items[j3].on?' on':'')+(i==this.r&&+j3==st.c?' f':'')};
Shelf.prototype.lazy=function(){var self=this;clearTimeout(this.lzT);this.lzT=setTimeout(function(){var L=self.page.querySelectorAll('i.lz');
 for(var i=0;i<L.length;i++){var ph=L[i],im=new Image();im.style.cssText=ph.getAttribute('data-st');im.src=ph.getAttribute('data-src');ph.parentNode.replaceChild(im,ph)}},150)};
Shelf.prototype.layout=function(full){var st=this.R[this.r];if(!st)return;var off=0;if(st.top+st.h>1050){var L=this.R[this.R.length-1];off=Math.min(st.top-200,L.top+L.h+40-1080)}this.off=off;tr(this.page,0,-off);if(top){var so=top.firstChild;so.style.opacity=off>0?1:0}
 for(var i=0;i<this.R.length;i++){var R=this.R[i],inView=R.top+R.h>off-100&&R.top<off+1180;
  if(inView){this.syncRow(i);if(this.rows[i].kind=='hero')this.heroFocus()}else if(R.el){this.page.removeChild(R.el);R.el=null;R.cards={}}}this.lazy()};
Shelf.prototype.key=function(k){var st=this.R[this.r],row=this.rows[this.r];if(!st)return false;
 if(k==37||k==39){var d=k==37?-1:1,n=row.items.length;if(st.c+d<0||st.c+d>=n)return true;st.c+=d;if(row.kind=='hero')this.heroShow();else{this.syncRow(this.r);this.lazy()}return true}
 if(k==38||k==40){var r2=this.r+(k==38?-1:1);if(r2<0||r2>=this.rows.length)return true;var old=this.r;this.r=r2;if(this.R[old].el&&this.rows[old].kind!='hero')this.syncRow(old);this.layout();return true}
 if(k==13){var it=this.cur();if(it&&it.fn)it.fn(it);return true}return false};
/* bandeau à la une */
Shelf.prototype.heroBuild=function(i){var st=this.R[i],e=st.el;e.innerHTML='<div class="hero"><img class="bg"><img class="bg"><div class="thsh"></div><div class="th"><img style="width:768px;height:432px;display:block"></div><div class="tx"><div class="kick"></div><div class="ttl"></div><div class="meta"></div><div class="desc"></div><div class="btn">'+ic('play',28)+'Regarder</div></div><div class="dots"></div></div>';
 st.hero=e.firstChild;st.bgs=st.hero.querySelectorAll('img.bg');st.bi=0;this.heroShow(true)};
Shelf.prototype.heroShow=function(first){var i=0;for(;i<this.rows.length;i++)if(this.rows[i].kind=='hero')break;var st=this.R[i],row=this.rows[i];if(!st||!st.el||!row.items.length)return;var it=row.items[st.c],h=st.hero;
 var nb=st.bgs[first?0:1-st.bi];nb.src=it.bg;if(!first){var ob=st.bgs[st.bi];st.bi=1-st.bi;nb.onload=function(){nb.className='bg v';ob.className='bg'}}else nb.className='bg v';
 h.querySelector('.th img').src=it.thumb;h.querySelector('.kick').textContent=it.kick||'';h.querySelector('.ttl').textContent=it.t;h.querySelector('.meta').textContent=it.s||'';h.querySelector('.desc').textContent=it.d||'';
 var d='';for(var j=0;j<row.items.length;j++)d+='<i'+(j==st.c?' class="v"':'')+'></i>';h.querySelector('.dots').innerHTML=d;this.heroFocus()};
Shelf.prototype.heroFocus=function(){for(var i=0;i<this.rows.length;i++)if(this.rows[i].kind=='hero'&&this.R[i].hero)this.R[i].hero.className='hero'+(this.r==i?' f':'')};
Shelf.prototype.heroNext=function(){for(var i=0;i<this.rows.length;i++)if(this.rows[i].kind=='hero'){var st=this.R[i];if(!st.el||this.r!=i)return;st.c=(st.c+1)%this.rows[i].items.length;this.heroShow()}};
/* ---------- barre du haut ---------- */
var top=null,TD={};
function wic(c){if(c==null)return 'cloud';if(c==0)return 'sun';if(c<=3)return 'cloud-sun';if((c>=51&&c<=67)||(c>=80&&c<=82))return 'cloud-rain';return 'cloud'}
function topDraw(){if(!top)return;var d=new Date(),hm=('0'+d.getHours()).slice(-2)+':'+('0'+d.getMinutes()).slice(-2),h='';
 if(TD.temp!=null)h+='<span class="chip">'+ic(wic(TD.wcode),30)+TD.temp+'°</span>';
 top.querySelector('.right').innerHTML=h+'<span class="clk">'+hm+'</span>'}
function topLoad(){var x=new XMLHttpRequest();x.open('GET',RL+'top.json');x.timeout=8000;x.onload=function(){try{TD=JSON.parse(x.responseText)}catch(e){}topDraw()};x.send()}
function showTop(b){b=false;if(!top){top=el('div','');top.id='topbar';top.innerHTML='<div class="solid"></div><div class="logo">sav<b>.</b>tv</div><div class="right"></div>';document.body.appendChild(top);topDraw();topLoad();setInterval(topDraw,20000);setInterval(topLoad,600000)}top.style.display=b?'block':'none'}
/* ---------- toast ---------- */
var tst,tT;function toast(t,ms){if(!tst){tst=el('div','');tst.id='toast';document.body.appendChild(tst)}tst.innerHTML=t;tst.style.display=t?'block':'none';clearTimeout(tT);if(t)tT=setTimeout(function(){tst.style.display='none'},ms||2500)}
/* ---------- mesure fps réelle (pendant la navigation) ---------- */
var F={on:false,last:0,t0:0,n:0,worst:0,prev:0,scr:''};
function fpsLoop(ts){if(!F.on)return;if(F.prev){var g=ts-F.prev;if(g>F.worst)F.worst=g}F.prev=ts;F.n++;
 if(ts-F.last>1200){F.on=false;var dur=ts-F.t0;if(dur>600&&dur<15000&&F.n>5){var fps=Math.round((F.n-1)*1000/dur);var x=new XMLHttpRequest();x.open('GET',RL+'fps/'+encodeURIComponent((/Tizen/.test(navigator.userAgent)?'TV ':/Android/.test(navigator.userAgent)?'ATV ':'PC ')+F.scr+' fps='+fps+' pire='+Math.round(F.worst)+'ms n='+F.n+(window.PERF&&PERF.v?' v='+PERF.v:'')));x.send()}return}
 requestAnimationFrame(fpsLoop)}
document.addEventListener('keydown',function(){var now=performance.now();F.last=now;if(!F.on){F.on=true;F.t0=now;F.n=0;F.worst=0;F.prev=0;F.scr=(window.ATV&&ATV.on?'accueil':'')+(window.CHN&&CHN.on?'chaines':'')+(window.FLM&&FLM.on?'films':'')+(window.SYS&&SYS.on?'home':'')+(window.TWA&&TWA.on?'twitch':'')||'iptv';requestAnimationFrame(fpsLoop)}},true);
return {rimg:rimg,K:K,Shelf:Shelf,showTop:showTop,toast:toast,esc:esc,kfmt:kfmt,el:el,RL:RL}})();
