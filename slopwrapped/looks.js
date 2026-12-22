// Draws a look (names of layers in looks.json) as SVG and CSS. Nothing here knows any look by name.
const Draw=D=>{
const A=D.layers;
const rgb=h=>{h=h.replace('#','');if(h.length===3)h=[...h].map(c=>c+c).join('');return[0,2,4].map(i=>parseInt(h.slice(i,i+2),16))};
const mix=(a,b,t)=>{a=rgb(a);b=rgb(b);return'#'+a.map((v,i)=>Math.round(v+(b[i]-v)*t).toString(16).padStart(2,'0')).join('')};
const lum=h=>{const[r,g,b]=rgb(h).map(v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4});return .2126*r+.7152*g+.0722*b};
const contrast=(a,b)=>{a=lum(a);b=lum(b);return(Math.max(a,b)+.05)/(Math.min(a,b)+.05)};
const textOn=(p,bg)=>contrast(p.ink,bg)>=contrast(p.paper,bg)?p.ink:p.paper;
// The pattern colour: visible on the background, but text on top of it keeps 4.5:1.
const patOn=(p,bg)=>{const t=textOn(p,bg),dark=t===p.ink,away=mix(bg,dark?'#ffffff':'#000000',.24);
 if(contrast(away,bg)>1.13)return away;
 for(let k=.16;k>0;k-=.02){const c=mix(bg,dark?p.dark:'#ffffff',k);if(contrast(c,t)>=4.6)return c}return bg};
const named=(p,t)=>t[0]==='$'?p[t.slice(1)]:t;
const paint=(s,p,bg)=>s.replace(/\$([a-z]\w*)/g,(_,n)=>n==='pat'?patOn(p,bg):n==='bg'?bg:n==='line'?p.line||p.ink:p[n]||'#f0f');
const parts=l=>({...l,p:A.palettes[l.palette],b:A.bodies[l.body],f:A.faces[l.face],a:A.accessories[l.accessory],h:A.held[l.held],fl:A.floats[l.float],bd:A.backdrops[l.backdrop],fo:A.fonts[l.font]});
const eyes=f=>`<ellipse rx="62" ry="70" fill="#fff"/><ellipse cx="136" rx="50" ry="58" fill="#fff"/>${f.pupils.map(([x,y,r])=>`<circle class="pupil" cx="${x}" cy="${y}" r="${r}" fill="$ink" stroke="none"/>`).join('')}${f.svg}`;
const badge=(s,x,y,k,rot=-8)=>`<g transform="translate(${x} ${y}) rotate(${rot}) scale(${k})" stroke-width="9"><circle r="104" fill="$pop2"/><circle r="88" fill="$paper"/>${s.svg}</g>`;
const group=(l,bg,inner)=>{const p=parts(l).p;return`<g stroke="${p.ink}" stroke-linejoin="round" stroke-linecap="round">${paint(inner,p,bg)}</g>`};
// The whole character. s = where the top of its head is, k = size, sign = a badge to pin on.
const figure=(l,{s,k=1,floats=true,bg,sign,floor=1778})=>{const L=parts(l),p=L.b.line?{...L.p,line:named(L.p,L.b.line)}:L.p,at='translate(407 165) scale(1.5)',held=L.h.svg;
 const g=[floats&&`<g stroke-width="13">${L.fl.svg}</g>`,L.a.back&&`<g transform="${at}" stroke-width="9">${L.a.back}</g>`,`<g stroke-width="14">${L.b.svg}</g>`,`<g transform="${at}" stroke-width="10">${eyes(L.f)}</g>`,
  L.a.svg&&`<g transform="${at}" stroke-width="9">${L.a.svg}</g>`,L.b.front&&`<g stroke-width="14">${L.b.front}</g>`,
  held&&`<g transform="translate(905 430)" stroke-width="12">${held}<circle r="44" fill="${L.body==='crt'?'$paper':'$slop'}" stroke-width="13"/><path d="M-14 -20v22M10 -22v24" fill="none" stroke-width="8"/></g>`,
  sign&&badge(sign,k<1?120:185,Math.min(640,(floor-s)/k-165),1.25)].filter(Boolean).join('');
 return`<g transform="translate(${500-(held?40*k:0)} ${s}) scale(${k}) translate(-500 0)" stroke="${p.ink}" stroke-linejoin="round" stroke-linecap="round">${paint(g,p,bg)}</g>`};
// How far hats, held things and floating things reach above the head.
const up=(l,floats=true)=>{const L=parts(l);return Math.max(0,L.a.up||0,L.b.up||0,L.h.up||0,floats?L.fl.up||0:0)};
let uid=0;
const backdrop=(l,bg)=>{const L=parts(l),b=L.bd,id='bd'+ ++uid;if(b.full)return paint(`<g stroke-linecap="round" stroke-linejoin="round">${b.full}</g>`,L.p,bg);
 return b.svg?paint(`<defs><pattern id="${id}" width="${b.w}" height="${b.h}" patternUnits="userSpaceOnUse"><g stroke-linejoin="round">${b.svg}</g></pattern></defs><rect width="1000" height="1778" fill="url(#${id})"/>`,L.p,bg):''};
const svg=(inner,box='0 0 1000 1778',cls='art')=>`<svg class="${cls}" viewBox="${box}" preserveAspectRatio="xMidYMax slice" aria-hidden="true">${inner}</svg>`;
// --z lets a card shrink its text until it fits.
const font=(l,bg,size,extra='')=>{const L=parts(l),f=L.fo,sh=f.shadow&&named(L.p,f.shadow),ok=sh&&contrast(sh,textOn(L.p,bg))>=2.6;
 return`font-family:${f.stack.replace(/"/g,"'")};font-size:calc(${(size*f.scale).toFixed(2)}cqw*var(--z,1));letter-spacing:${f.spacing||'-.02em'};${f.caps?'text-transform:uppercase;':''}${f.lower?'text-transform:lowercase;':''}${f.skew?`transform:skewX(${f.skew}deg);transform-origin:0 100%;`:''}${ok?`text-shadow:.045em .045em 0 ${sh};`:''}${extra}`};
// The first of these palette colours that stands out from the background, or the one that does best.
const pop=(p,bg,least=2.6,from=[p.slop,p.pop2,p.lite,p.pop,p.paper])=>{const c=from.map(x=>[x,contrast(x,bg)]);return(c.find(x=>x[1]>=least)||c.sort((a,b)=>b[1]-a[1])[0])[0]};
return{parts,contrast,lum,textOn,figure,up,backdrop,svg,font,pop,group,badge};
};
