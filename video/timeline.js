// Turns the cards into a film. __film.frame(t) draws the exact picture for second t, so every export is identical.
window.__film=(()=>{
// Every length is a multiple of 0.2 s, one step of the music, so each card change lands on the beat.
const SCENES=[['cover',3.2],['guess',5.4],['tokens',3.8],['agents',4.4],['sides',4.6],['breakup',4.8],['night',4.4],['manners',4.2],['memes',4.6],['age',4.6],['people',4.4],['sign',4.2],['slop',4.4],['eras',4.8],['trade',4.2],['outro',3.6]];
const LINK='github.com/somerandomguy-coder/slop-wrapped';
const deck=window.__deck,stage=document.getElementById('stage'),root=document.getElementById('deck');
const scenes=SCENES.filter(([id])=>id==='outro'||deck.ids.includes(id));
let at=0;const starts=scenes.map(([,d])=>(at+=d)-d),total=at;
for(const id of['save','swap','bars'])document.getElementById(id).style.display='none';
const clamp=x=>Math.max(0,Math.min(1,x)),out=x=>1-(1-clamp(x))**3,back=x=>{x=clamp(x);return 1+2.2*(x-1)**3+1.2*(x-1)**2};
// The wipe between cards: a wave of slop that covers the screen exactly when the card changes.
const look=deck.look(),wipe=document.createElement('div');wipe.style.cssText='position:absolute;inset:0;z-index:20;pointer-events:none;overflow:hidden';
wipe.innerHTML='<svg viewBox="0 0 1000 3600" preserveAspectRatio="none" style="position:absolute;left:0;top:0;width:100%;height:202%"><path d="M0 230C120 60 220 260 360 150S620 40 720 190 900 60 1000 170V3400C880 3570 760 3360 620 3470S380 3560 260 3420 80 3540 0 3440z" fill="'+look.slop+'"/><path d="M0 230C120 60 220 260 360 150S620 40 720 190 900 60 1000 170" fill="none" stroke="'+look.lite+'" stroke-width="34"/></svg>';
root.append(wipe);const wave=wipe.firstChild;
let cur=-1,items=[],nums=[],slops=[],eyes=[],bars=[],card;
const enter=i=>{cur=i;const id=scenes[i][0];
 deck.show(deck.ids.indexOf(id==='outro'?'cover':id));card=stage.querySelector('.card');
 if(id==='outro')card.querySelectorAll('h1,p').forEach((e,k)=>{if(k)e.innerHTML='Paste this to your coding agent:<br><br><b style="display:block;background:var(--paper);color:var(--ink);border:.6cqw solid var(--ink);border-radius:3cqw;padding:3cqw 4cqw;font-size:4.5cqw">Clone '+LINK.split('/').map(x=>'<span style="white-space:nowrap">'+x+'</span>').join('/<wbr>')+' and make my wrapped</b>';else e.innerHTML='Want<br>yours?'});
 if(id==='outro')deck.fit();
 const ans=card.querySelector('#ans');if(ans)ans.textContent='';
 items=[];const add=e=>{if(e.matches('.art'))return;
  if(e.matches('.opts,.say,.eras,.key,.flat,.ev'))[...e.children].forEach(add);else if(!e.matches('.hours')){e.dataset.lean=e.style.transform;items.push(e)}};
 [...card.children].forEach(add);
 card.querySelectorAll('.row').forEach(r=>{const x=items.indexOf(r.parentElement);if(x>=0)items.splice(x,1,...r.parentElement.children)});
 bars=[...card.querySelectorAll('.hours i')];slops=[...card.querySelectorAll('.slop')];eyes=[...card.querySelectorAll('.pupil')];
 nums=[...card.querySelectorAll('.big,dd,.vs b')].filter(e=>!e.children.length&&/\d/.test(e.textContent)).map(e=>{const m=e.textContent.match(/^([\d,.]+)(.*)$/);return m&&{e,v:+m[1].replace(/,/g,''),d:(m[1].split('.')[1]||'').length,s:m[2]}}).filter(Boolean)};
const frame=t=>{t=Math.min(t,total-1e-6);let i=starts.findLastIndex(s=>t>=s);if(i!==cur)enter(i);
 const u=t-starts[i]+(i?0:1.4),  // the first frame is the thumbnail in most chat apps, so it starts finished
  d=scenes[i][1],id=scenes[i][0],step=Math.min(.16,1.5/Math.max(1,items.length));
 card.style.transform=`scale(${1+.035*u/d})`;
 items.forEach((e,k)=>{const reveal=e.id==='ans',x=reveal?(u-3.1)/.4:(u-.3-k*step)/.5;e.style.opacity=clamp(x*2);e.style.transform=`translateY(${(1-back(x))*7}cqh) ${e.dataset.lean||''}`});
 bars.forEach((e,k)=>{e.style.transformOrigin='bottom';e.style.transform=`scaleY(${out((u-.7-k*.035)/.6)})`});
 nums.forEach(({e,v,d:dp,s})=>{e.textContent=(v*out((u-.4)/1.5)).toLocaleString('en-US',{minimumFractionDigits:dp,maximumFractionDigits:dp})+s});
 slops.forEach(e=>{e.style.transformOrigin='bottom';e.style.transform=`translateY(${(1-out(u/1.3))*45}%) scaleY(${1+.012*Math.sin(t*2.6)})`});
 eyes.forEach(e=>e.setAttribute('transform',`translate(${9*Math.sin(t*1.7)} ${5*Math.sin(t*2.3)})`));
 if(id==='guess'&&u>=3){const o=card.querySelector('.opts');if(!o.dataset.done){o.dataset.done=1;const a=+o.dataset.a;[...o.children].sort((x,y)=>x.dataset.v-y.dataset.v).find(b=>+b.dataset.v!==a).click()}}
 let y=110;for(let k=1;k<scenes.length;k++){const x=(t-starts[k])/.45;if(x>-1&&x<1)y=-51-x*161}
 wave.style.transform=`translateY(${y/2.02}%)`;wipe.style.visibility=y===110?'hidden':''};
return{total,frame,starts,ids:scenes.map(s=>s[0])}})();
