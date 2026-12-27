/* 国风皮影 · 藏箭之匣+离弦之箭 → 医
   Rigorous 7-stroke transformation using Makemeahanzi stroke outlines/medians (U+533B):
   - Quiver leather body (2 pieces) unfolds/rotates into 匚: stroke 1 (top 横) + stroke 7 (竖折: left vertical + bottom horizontal)
   - 5 arrows become the 5 strokes of 矢 in standard stroke order: 2 撇, 3 横, 4 横, 5 撇, 6 捺
   Output: 1920x1080 @30fps, local duration 6.00s (180 frames). */
(function(){
'use strict';
const W=1920,H=1080,FPS=30,DUR=6.70;
const T_OPEN0=.55, T_OPEN1=1.55,T_SNAP=5.60,T_FADE0=6.26,T_FADE1=6.62;
const GX=978,GY=608,GS=.92;
const DEEP=[6,21,23];
const SCREEN={x:391,y:273,w:1174,h:783};
const HERO_X=988,HERO_Y=700, FOLD_ANG=-86*Math.PI/180, FOLD_SY=.56, FOLD_S=.88;
const FLY=.46, WRITE_DUR=[.84,.82,.85,.90,.93];
const ARROW_FLY0=[1.25,1.62,1.99,2.36,2.73];
const ARROW_WRITE0=ARROW_FLY0.map(x=>x+FLY);
const MAP=[1,2,3,4,5]; // arrows 0..4 -> strokes index 1..5 (2..6, 1-based)
const TWO_PI=Math.PI*2;
const cvs=document.getElementById('c'), ctx=cvs.getContext('2d',{alpha:false});
let readyResolve; window.vfxReady=new Promise(r=>readyResolve=r);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const seg=(t,a,b)=>clamp((t-a)/Math.max(1e-9,b-a),0,1);
const eo=x=>1-Math.pow(1-clamp(x,0,1),3);
const eio=x=>{x=clamp(x,0,1);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
const eoBack=x=>{x=clamp(x,0,1);const c1=1.65,c3=c1+1;return 1+c3*Math.pow(x-1,3)+c1*Math.pow(x-1,2)};
const lerp=(a,b,x)=>a+(b-a)*x;
function hex(h){h=h.replace('#','');return [parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16)];}
function rgba(c,a){return `rgba(${c[0]|0},${c[1]|0},${c[2]|0},${a.toFixed(4)})`;}
function rng(seed){let s=seed>>>0;return()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};}
function mk(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return c;}
function tx(x){return GX+(x-512)*GS;} function ty(y){return GY-(y-450)*GS;}
function makeDot(hexcol){const c=mk(40,40),g=c.getContext('2d');const col=hex(hexcol);const gr=g.createRadialGradient(20,20,0,20,20,20);gr.addColorStop(0,'rgba(255,255,255,1)');gr.addColorStop(.16,rgba(col,.98));gr.addColorStop(.45,rgba(col,.62));gr.addColorStop(.75,rgba(col,.15));gr.addColorStop(1,rgba(col,0));g.fillStyle=gr;g.fillRect(0,0,40,40);return c;}
const DOTS=[makeDot('#FFF0BD'),makeDot('#FFD378'),makeDot('#E8A64A'),makeDot('#EBD4A2')];

let bgImg=new Image(), data=window.YI_DATA;
let strokes=[]; // {d, path, pts:[{x,y,f}], len, alpha,gold,dark}
let unionA,bbox,uCx,uCy;
let hero3D=null;
let rnd; let stars=[],dust=[],motes=[];
let arrowsHero=[]; let mouth={x:990,y:350};

function smoothed(polyRaw,samples=18){
  const pts=polyRaw.map(p=>({x:tx(p[0]),y:ty(p[1])}));
  const out=[];
  for(let i=0;i<pts.length-1;i++){
    const p0=pts[Math.max(0,i-1)],p1=pts[i],p2=pts[i+1],p3=pts[Math.min(pts.length-1,i+2)];
    for(let j=0;j<samples;j++){
      const t=j/samples,t2=t*t,t3=t2*t;
      out.push({x:.5*((2*p1.x)+(-p0.x+p2.x)*t+(2*p0.x-5*p1.x+4*p2.x-p3.x)*t2+(-p0.x+3*p1.x-3*p2.x+p3.x)*t3),
                y:.5*((2*p1.y)+(-p0.y+p2.y)*t+(2*p0.y-5*p1.y+4*p2.y-p3.y)*t2+(-p0.y+3*p1.y-3*p2.y+p3.y)*t3)});
    }
  }
  out.push({x:pts[pts.length-1].x,y:pts[pts.length-1].y});
  let L=0; out.forEach((q,i)=>{if(i>0)L+=Math.hypot(q.x-out[i-1].x,q.y-out[i-1].y); q.s=L;});
  out.forEach(q=>q.f=q.s/L); return {pts:out,len:L};
}
function drawGlyphPath(c,d,fill,stroke){c.save();c.setTransform(GS,0,0,-GS,GX-GS*512,GY+GS*450);const path=new Path2D(d);c.fillStyle=fill;c.fill(path);if(stroke){c.strokeStyle=stroke;c.lineWidth=2/GS;c.stroke(path);}c.restore();}

function buildGlyph(){
  // -- stroke medians & outlines --
  strokes=data.strokes.map((d,i)=>{
    const med=smoothed(data.medians[i],22);
    const a=mk(W,H), c=a.getContext('2d'); drawGlyphPath(c,d,'#fff');
    return {d,idx:i,path:new Path2D(d),pts:med.pts,len:med.len,alpha:a};
  });
  // union alpha + bounding box
  unionA=mk(W,H); const uc=unionA.getContext('2d'); strokes.forEach(s=>uc.drawImage(s.alpha,0,0));
  const id=uc.getImageData(0,0,W,H).data; let x0=W,x1=0,y0=H,y1=0;
  for(let y=0;y<H;y+=2)for(let x=0;x<W;x+=2){if(id[(y*W+x)*4+3]>40){if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y;}}
  bbox={x0,y0,x1,y1}; uCx=(x0+x1)/2; uCy=(y0+y1)/2;
  console.log('glyph bbox',bbox,'center',uCx,uCy);
  // tinted strokes (gold + dark)
  strokes.forEach(s=>{
    const ga=mk(W,H), gc=ga.getContext('2d'); gc.drawImage(s.alpha,0,0); gc.globalCompositeOperation='source-in';
    let g=gc.createLinearGradient(0,bbox.y0,0,bbox.y1); g.addColorStop(0,'#FFF7D6'); g.addColorStop(.22,'#FFE28F'); g.addColorStop(.5,'#F5B953'); g.addColorStop(.78,'#D99033'); g.addColorStop(1,'#FFE3A0'); gc.fillStyle=g; gc.fillRect(0,0,W,H); s.gold=ga;
    const da=mk(W,H), dc=da.getContext('2d'); dc.drawImage(s.alpha,0,0); dc.globalCompositeOperation='source-in'; dc.fillStyle='#38150D'; dc.fillRect(0,0,W,H); s.dark=da;
    // cropped gold for speed
    const pad=4, cw=Math.ceil(x1-x0)+pad*2, ch=Math.ceil(y1-y0)+pad*2;
    const cg=mk(cw,ch), cgc=cg.getContext('2d'); cgc.drawImage(s.gold, -(x0-pad), -(y0-pad)); s.goldCrop={c:cg,x:x0-pad,y:y0-pad,w:cw,h:ch};
  });
  // -- 3D hero glyph canvas --
  const pad=70, cw=Math.ceil(x1-x0)+pad*2, ch=Math.ceil(y1-y0)+pad*2;
  const mask=mk(cw,ch), mc=mask.getContext('2d'); mc.drawImage(unionA, -(x0-pad), -(y0-pad));
  const front=mk(cw,ch), fc=front.getContext('2d'); fc.drawImage(mask,0,0); fc.globalCompositeOperation='source-in';
  let fg=fc.createLinearGradient(0,ch*.12,0,ch*.92); fg.addColorStop(0,'#FFFDEC'); fg.addColorStop(.18,'#FFEDAF'); fg.addColorStop(.42,'#FBD372'); fg.addColorStop(.64,'#F5B954'); fg.addColorStop(.83,'#DE9637'); fg.addColorStop(.94,'#F1B755'); fg.addColorStop(1,'#FFE5A1'); fc.fillStyle=fg; fc.fillRect(0,0,cw,ch);
  // subtle internal highlight lines along masks (top-left)
  fc.globalCompositeOperation='source-atop'; let hg=fc.createLinearGradient(0,ch*.18,0,ch*.36); hg.addColorStop(0,'rgba(255,255,255,0)'); hg.addColorStop(.55,'rgba(255,250,225,.15)'); hg.addColorStop(1,'rgba(255,255,255,0)'); fc.fillStyle=hg; fc.fillRect(0,0,cw,ch);
  const ext=mk(cw,ch), ec=ext.getContext('2d'); ec.drawImage(mask,0,0); ec.globalCompositeOperation='source-in'; let eg=ec.createLinearGradient(0,ch*.1,0,ch*.95); eg.addColorStop(0,'#8F5C24'); eg.addColorStop(.4,'#5D3513'); eg.addColorStop(1,'#2B1608'); ec.fillStyle=eg; ec.fillRect(0,0,cw,ch);
  const hero=mk(cw,ch), hc=hero.getContext('2d'); for(let k=30;k>=1;k--){ hc.globalAlpha=.94; hc.drawImage(ext,k*.95,k*1.08); } hc.globalAlpha=1; hc.drawImage(front,0,0);
  // soft rim line
  hc.globalCompositeOperation='source-atop'; hc.drawImage(front,0,0); hc.globalCompositeOperation='source-over';
  // sheen band masked
  const sheen=mk(cw,ch), sc=sheen.getContext('2d'); sc.save(); sc.translate(cw/2,ch/2); sc.rotate(-.45); sc.translate(-cw/2,-ch/2); const sg=sc.createLinearGradient(cw*.30,0,cw*.65,0); sg.addColorStop(0,'rgba(255,255,255,0)'); sg.addColorStop(.42,'rgba(255,250,225,.08)'); sg.addColorStop(.5,'rgba(255,255,247,.8)'); sg.addColorStop(.58,'rgba(255,250,225,.08)'); sg.addColorStop(1,'rgba(255,255,255,0)'); sc.fillStyle=sg; sc.fillRect(-cw*.3,-ch,cw*2,ch*3); sc.restore(); sc.globalCompositeOperation='source-in'; sc.drawImage(mask,0,0);
  hero3D={c:hero,sheen:sheen,w:cw,h:ch,x:x0-pad,y:y0-pad,cx:x0-pad+cw/2,cy:y0-pad+ch/2,mask:front,front:front,ext:ext};
}

function foldPose(t){
  const e=eio(seg(t,T_OPEN0,T_OPEN1));
  const sway=(1-e)*Math.sin(t*2.0)*.018;
  return {e, ang:lerp(FOLD_ANG+sway,0,e), sy:lerp(FOLD_SY,1,e), s:lerp(FOLD_S,1,e), tx:lerp(HERO_X,uCx,e), ty:lerp(HERO_Y,uCy,e)};
}
function applyFold(c,p){c.translate(p.tx,p.ty);c.rotate(p.ang);c.scale(p.s,p.s);c.scale(1,p.sy);c.translate(-uCx,-uCy);}
function foldPoint(px,py,p){let x=(px-uCx)*p.s,y=(py-uCy)*p.s*p.sy;const co=Math.cos(p.ang),si=Math.sin(p.ang);return {x:p.tx+x*co-y*si,y:p.ty+x*si+y*co};}

function buildEnv(){
  rnd=rng(83017);
  for(let i=0;i<95;i++) stars.push({x:SCREEN.x+10+rnd()*(SCREEN.w-20),y:SCREEN.y+10+rnd()*(SCREEN.h-20),s:1.2+rnd()*2.6,ph:rnd()*9,pi:(rnd()*3)|0,a:.15+rnd()*.6});
  for(let i=0;i<70;i++) dust.push({x:SCREEN.x+rnd()*SCREEN.w,y:SCREEN.y+rnd()*SCREEN.h,ph:rnd()*9,s:2+rnd()*5,vy:-4-rnd()*14,vx:(rnd()-.5)*8,a:.10+rnd()*.35,pi:(rnd()*3)|0});
  for(let i=0;i<18;i++) motes.push({ph:rnd()*9,rad:200+rnd()*300,ell:.34+rnd()*.25,ang:rnd()*6.28,sp:.3+rnd()*.8,size:2+rnd()*4,pi:(rnd()*3)|0});
  // hero arrows fixed around the folded quiver mouth (midpoint of the open right side of the future 匚)
  const p0=foldPose(0); const topEnd=strokes[0].pts[strokes[0].pts.length-1], botEnd=strokes[6].pts[strokes[6].pts.length-1];
  mouth=foldPoint((topEnd.x+botEnd.x)/2,(topEnd.y+botEnd.y)/2,p0);
  for(let i=0;i<5;i++){
    const spread=i-2; const tx0=mouth.x+spread*20+9, ty0=mouth.y+86+(i%2)*9;
    const tipx=mouth.x+spread*24-36, tipy=mouth.y-204+Math.abs(spread)*11;
    arrowsHero.push({tail:[tx0,ty0],tip:[tipx,tipy],sway:rnd()*6.28});
  }
  console.log('mouth',mouth,'arrowsHero',arrowsHero);
}

// ---------- background ----------
function drawBackground(t){
  const zoom=1.025+.022*eio(seg(t,0,DUR)); ctx.save();ctx.translate(960,540);ctx.scale(zoom,zoom);ctx.translate(-960,-540);ctx.drawImage(bgImg,0,0,W,H);ctx.restore();
  // gentle warm screen pulse
  ctx.save();ctx.globalCompositeOperation='lighter'; const pl=.06+.035*Math.sin(t*2.1)+.035*eio(seg(t,T_OPEN0,T_OPEN1));
  let g=ctx.createRadialGradient(978,640,80,978,640,560); g.addColorStop(0,'rgba(255,207,128,'+pl.toFixed(3)+')'); g.addColorStop(1,'rgba(255,190,90,0)'); ctx.fillStyle=g; ctx.fillRect(0,0,W,H); ctx.restore();
  // dark vignette around the stage
  let vg=ctx.createRadialGradient(978,620,520,978,620,1200); vg.addColorStop(0,'rgba(3,10,11,0)'); vg.addColorStop(1,'rgba(3,9,10,.62)'); ctx.fillStyle=vg; ctx.fillRect(0,0,W,H);
}
function roundRectPath(c,x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.lineTo(x+w-r,y);c.quadraticCurveTo(x+w,y,x+w,y+r);c.lineTo(x+w,y+h-r);c.quadraticCurveTo(x+w,y+h,x+w-r,y+h);c.lineTo(x+r,y+h);c.quadraticCurveTo(x,y+h,x,y+h-r);c.lineTo(x,y+r);c.quadraticCurveTo(x,y,x+r,y);c.closePath();}
function drawInk(t){
  const ink=eio(seg(t,.40,1.32)); if(ink<=.0001)return; const k=ink;
  ctx.save(); roundRectPath(ctx,SCREEN.x,SCREEN.y,SCREEN.w,SCREEN.h,8); ctx.clip();
  // deep ink night wash
  let g=ctx.createRadialGradient(985,640,30,985,650,640); g.addColorStop(0,'rgba(22,78,80,'+(.95*k).toFixed(3)+')'); g.addColorStop(.42,'rgba(11,48,52,'+(.965*k).toFixed(3)+')'); g.addColorStop(.78,'rgba(7,30,34,'+(.975*k).toFixed(3)+')'); g.addColorStop(1,'rgba(5,21,24,'+(.98*k).toFixed(3)+')'); ctx.fillStyle=g; ctx.fillRect(SCREEN.x,SCREEN.y,SCREEN.w,SCREEN.h);
  // radial ink waves to make the spread feel painted
  ctx.globalCompositeOperation='source-over';
  for(let i=0;i<3;i++){ const rr=lerp(60,740, ink)+i*25; let ig=ctx.createRadialGradient(980,640,rr*.72,980,640,rr); ig.addColorStop(0,'rgba(3,15,17,0)'); ig.addColorStop(.72,'rgba(3,15,17,0)'); ig.addColorStop(.88,'rgba(3,15,17,'+(.27*k*(1-i*.2)).toFixed(3)+')'); ig.addColorStop(1,'rgba(3,15,17,0)'); ctx.fillStyle=ig; ctx.fillRect(SCREEN.x,SCREEN.y,SCREEN.w,SCREEN.h); }
  // tiny stars
  ctx.globalCompositeOperation='lighter';
  for(const s of stars){ const tw=.35+.65*(.5+.5*Math.sin(t*1.4+s.ph)); const a=s.a*tw*Math.min(1,ink*1.3); if(a<.01)continue; const ds=s.s*4; ctx.globalAlpha=a; ctx.drawImage(DOTS[s.pi],s.x-ds/2,s.y-ds/2,ds,ds); }
  for(const d of dust){ const x=d.x+Math.sin(t*.4+d.ph)*12, y=((d.y+d.vy*(t-.4)+SCREEN.h*4)%SCREEN.h+SCREEN.h)%SCREEN.h+SCREEN.y-10; const a=d.a*k*(.5+.5*Math.sin(t*1.3+d.ph)); if(a<.01)continue; const ds=d.s*3; ctx.globalAlpha=a; ctx.drawImage(DOTS[d.pi],x-ds/2,y-ds/2,ds,ds); }
  ctx.restore();
}
function screenGlow(t,strength=1){ ctx.save();ctx.globalCompositeOperation='lighter'; const a=.10*strength*(eio(seg(t,.5,1.7))); let g=ctx.createRadialGradient(985,620,60,985,650,520); g.addColorStop(0,'rgba(255,197,92,'+a.toFixed(4)+')'); g.addColorStop(.55,'rgba(255,170,70,'+(a*.45).toFixed(4)+')'); g.addColorStop(1,'rgba(255,160,60,0)'); ctx.fillStyle=g; ctx.fillRect(SCREEN.x,SCREEN.y,SCREEN.w,SCREEN.h); ctx.restore(); }

// ---------- rigged quiver: leather ribbons in unfolded coords, folded via transform ----------
function pathFromPts(c,pts,close=false){c.beginPath();c.moveTo(pts[0].x,pts[0].y);for(let i=1;i<pts.length;i++)c.lineTo(pts[i].x,pts[i].y);if(close)c.closePath();}
function subPts(s,p0,p1){ const pts=s.pts; const out=[]; for(const q of pts){if(q.f>=p0&&q.f<=p1)out.push(q);} return out; }
function drawRibbon(pts,width,opts={}){
  const a=opts.alpha??1; if(a<=.002)return; const lw=width;
  ctx.save(); ctx.lineCap='round'; ctx.lineJoin='round'; ctx.globalAlpha=a;
  pathFromPts(ctx,pts); ctx.strokeStyle='#2B0D07'; ctx.lineWidth=lw+11; ctx.stroke();
  pathFromPts(ctx,pts); ctx.strokeStyle='#E7B55D'; ctx.lineWidth=lw+4; ctx.stroke();
  pathFromPts(ctx,pts); ctx.strokeStyle=opts.fill||'#8D3A21'; ctx.lineWidth=lw; ctx.stroke();
  // leather sheen: thinner lighter line offset slightly upward
  ctx.save(); ctx.translate(0,-lw*.20); pathFromPts(ctx,pts); ctx.strokeStyle='rgba(243,168,92,.40)'; ctx.lineWidth=lw*.35; ctx.stroke(); ctx.restore();
  // dark seam
  ctx.save(); ctx.translate(0,lw*.38); pathFromPts(ctx,pts); ctx.strokeStyle='rgba(57,20,11,.55)'; ctx.lineWidth=lw*.12; ctx.stroke(); ctx.restore();
  // center gold stitch
  pathFromPts(ctx,pts); ctx.strokeStyle='rgba(255,211,132,.62)'; ctx.lineWidth=1.8; ctx.setLineDash([5,9]); ctx.stroke(); ctx.setLineDash([]);
  ctx.restore();
}
function drawCloud(x,y,s,rot,al){
  if(al<=.005)return; ctx.save();ctx.translate(x,y);ctx.rotate(rot);ctx.scale(s,s);ctx.globalAlpha=al; ctx.strokeStyle='#F3C36C';ctx.lineWidth=3.2;ctx.lineCap='round';
  for(let k=-1;k<=1;k++){ctx.beginPath();ctx.arc(k*17,-3+Math.abs(k)*3,10,Math.PI*.15,Math.PI*1.85);ctx.stroke();ctx.beginPath();ctx.arc(k*17+6,6,6,.2,Math.PI*1.7);ctx.stroke();}
  ctx.beginPath();ctx.moveTo(-32,10);ctx.quadraticCurveTo(0,22,32,10);ctx.stroke(); ctx.restore();
}
function drawQuiverInterior(t){
  const pose=foldPose(t); const e=pose.e; const fade=1-eo(seg(e,.08,.82)); if(fade<=.002)return;
  ctx.save(); applyFold(ctx,pose);
  // inner cup area (in unfolded coords); once folded it becomes the inside of the quiver
  ctx.beginPath(); ctx.moveTo(tx(322),ty(700)); ctx.lineTo(tx(800),ty(675)); ctx.lineTo(tx(790),ty(70)); ctx.lineTo(tx(300),ty(110)); ctx.closePath();
  let g=ctx.createLinearGradient(0,ty(760),0,ty(60)); g.addColorStop(0,'rgba(80,31,15,.93)'); g.addColorStop(.45,'rgba(137,58,27,.86)'); g.addColorStop(1,'rgba(202,120,57,.80)');
  ctx.globalAlpha=fade; ctx.shadowColor='rgba(22,7,3,.5)';ctx.shadowBlur=24;ctx.shadowOffsetY=13; ctx.fillStyle=g; ctx.fill(); ctx.shadowColor='transparent';
  // inner shadow at bottom
  let sg=ctx.createLinearGradient(tx(240),0,tx(840),0); sg.addColorStop(0,'rgba(30,8,4,.55)'); sg.addColorStop(.3,'rgba(30,8,4,0)'); ctx.fillStyle=sg; ctx.fill();
  // leather decoration on the back wall (gold cloud appliqués, stitched seams)
  ctx.save(); ctx.clip();
  ctx.globalAlpha=fade;
  ctx.strokeStyle='rgba(255,205,120,.25)';ctx.lineWidth=2;
  for(const xx of [tx(455),tx(650)]){ctx.beginPath();ctx.moveTo(xx,ty(650));ctx.quadraticCurveTo(xx+16,ty(400),xx-4,ty(130));ctx.stroke();}
  ctx.setLineDash([6,8]);ctx.strokeStyle='rgba(255,209,125,.42)';ctx.lineWidth=2;ctx.strokeRect(tx(346),ty(668),tx(750)-tx(346),ty(110)-ty(668));ctx.setLineDash([]);
  drawCloud(tx(525),ty(343),1.20,.05,fade*.95);
  drawCloud(tx(425),ty(536),1.05,-.38,fade*.85);
  drawCloud(tx(622),ty(186),1.0,.42,fade*.86);
  ctx.restore();
  ctx.restore();
}
function drawQuiverFrame(t){
  const pose=foldPose(t); const e=pose.e; const fade=1-eo(seg(t,T_OPEN1-.24,T_OPEN1)); if(fade<=.002)return;
  const metaFade=1-eo(seg(e,.10,.86));
  ctx.save(); applyFold(ctx,pose);
  const s1=strokes[0], s7=strokes[6];
  const p1=smoothed(data.medians[0],26).pts, p7=smoothed(data.medians[6],22).pts;
  drawRibbon(p1,44,{alpha:fade,fill:'#8E3A22'});
  drawRibbon(p7,50,{alpha:fade,fill:'#9A4024'});
  // gold cloud appliqués on leather
  drawCloud(ptsAtScreen(p1,.28).x,ptsAtScreen(p1,.28).y,1.0,.04,metaFade*fade);
  drawCloud(ptsAtScreen(p1,.72).x,ptsAtScreen(p1,.72).y,1.04,-.03,metaFade*fade);
  drawCloud(ptsAtScreen(p7,.36).x,ptsAtScreen(p7,.36).y,1.06,-.32,metaFade*fade);
  drawCloud(ptsAtScreen(p7,.73).x,ptsAtScreen(p7,.73).y,1.0,-.03,metaFade*fade);
  // leather bands on the lower wall
  ctx.save(); ctx.globalAlpha=fade*.9; ctx.strokeStyle='#F0BE6B'; ctx.lineWidth=3;
  for(const q of [.17,.23,.80,.87]){ const pp=ptsAtScreen(p7,q); ctx.beginPath(); ctx.arc(pp.x,pp.y,31,0,Math.PI*2); ctx.stroke(); ctx.beginPath(); ctx.arc(pp.x,pp.y,37,0,Math.PI*2); ctx.stroke(); }
  ctx.restore();
  // folded opening rim (in unfolded coords this is the open right side arc)
  const rimA=ptsAtScreen(p1,.985), rimB=ptsAtScreen(p7,.985);
  const midX=(rimA.x+rimB.x)/2+52, midY=(rimA.y+rimB.y)/2;
  ctx.save();ctx.globalAlpha=metaFade*fade;ctx.strokeStyle='#F0C271';ctx.lineWidth=11;ctx.lineCap='round';ctx.beginPath();ctx.moveTo(rimA.x,rimA.y);ctx.quadraticCurveTo(midX,midY-(rimA.y-rimB.y)*.20,rimB.x,rimB.y);ctx.stroke();
  ctx.strokeStyle='rgba(66,22,10,.5)';ctx.lineWidth=2.4;ctx.beginPath();ctx.moveTo(rimA.x,rimA.y-9);ctx.quadraticCurveTo(midX-5,midY-8,rimB.x,rimB.y-11);ctx.stroke();
  // little hanging strap at the rim
  ctx.strokeStyle='#D89E50';ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(midX-6,midY);ctx.quadraticCurveTo(midX+70,midY+40,midX+40,midY+120);ctx.stroke();ctx.beginPath();ctx.arc(midX+42,midY+126,9,0,Math.PI*2);ctx.fillStyle='#F1C675';ctx.fill(); ctx.restore();
  ctx.restore();
  // golden transition flash at T_OPEN1 on strokes 1&7
  const fl=seg(t,T_OPEN1-.25,T_OPEN1+.35);
  if(t>=T_OPEN1-.28&&t<T_OPEN1+.3){ ctx.save(); ctx.globalCompositeOperation='lighter'; ctx.globalAlpha=.18+.4*Math.sin(Math.PI*fl); ctx.drawImage(strokes[0].gold,0,0); ctx.drawImage(strokes[6].gold,0,0); ctx.restore(); }
}
function ptsAtScreen(pts,f){const q=pts[Math.min(pts.length-1,Math.max(0,Math.round(f*(pts.length-1))))];return q;}
function drawArrowShape(x0,y0,x1,y1,opt={}){
  const dx=x1-x0,dy=y1-y0,L=Math.hypot(dx,dy)||1, ux=dx/L, uy=dy/L, nx=-uy,ny=ux; const a=opt.alpha??1, gl=opt.glow??0, fAlpha=opt.featherAlpha??1, headScale=opt.headScale??1;
  if(a<=.001)return; ctx.save(); ctx.globalAlpha=a; ctx.lineCap='round';
  // fletching near tail: three feather pairs
  if(fAlpha>.01){ const fw=Math.min(26,L*.17)*headScale, fl=Math.min(72,L*.30)*headScale; for(let k=0;k<3;k++){ const bx=x0+ux*(k*fl*.32), by=y0+uy*(k*fl*.32); for(const sg of [-1,1]){ const col=k===1?'#C94A31':(sg>0?'#F8E9D2':'#C94A31'); ctx.globalAlpha=a*fAlpha*(.96-k*.06); ctx.fillStyle=col; ctx.strokeStyle='rgba(71,25,12,.65)'; ctx.lineWidth=1.5; ctx.beginPath(); ctx.moveTo(bx,by); ctx.quadraticCurveTo(bx+ux*fl*.45+nx*sg*fw,by+uy*fl*.45+ny*sg*fw,bx+ux*fl+nx*sg*fw*1.08,by+uy*fl+ny*sg*fw*1.08); ctx.quadraticCurveTo(bx+ux*fl*.85+nx*sg*2,by+uy*fl*.85+ny*sg*2,bx+ux*fl*.35,by+uy*fl*.35); ctx.closePath(); ctx.fill(); ctx.stroke(); } } ctx.globalAlpha=a; }
  // shaft
  const shaftEndX=x1-ux*32*headScale, shaftEndY=y1-uy*32*headScale;
  if(gl>0){ ctx.save();ctx.globalCompositeOperation='lighter';ctx.strokeStyle='rgba(255,184,74,'+(.30*gl).toFixed(3)+')';ctx.lineWidth=26;ctx.beginPath();ctx.moveTo(x0,y0);ctx.lineTo(shaftEndX,shaftEndY);ctx.stroke();ctx.restore(); }
  ctx.strokeStyle=opt.shaft||'#D8A55A'; ctx.lineWidth=opt.width??10; ctx.beginPath(); ctx.moveTo(x0,y0); ctx.lineTo(shaftEndX,shaftEndY); ctx.stroke();
  ctx.strokeStyle='rgba(72,32,11,.72)'; ctx.lineWidth=2; ctx.beginPath(); ctx.moveTo(x0-nx*4,y0-ny*4); ctx.lineTo(shaftEndX-nx*4,shaftEndY-ny*4); ctx.stroke();
  // arrowhead leaf
  ctx.fillStyle=opt.head||'#F6D895'; ctx.strokeStyle='#7A4A19'; ctx.lineWidth=2.2; ctx.beginPath(); ctx.moveTo(x1,y1); ctx.lineTo(x1-ux*36*headScale+nx*16*headScale,y1-uy*36*headScale+ny*16*headScale); ctx.quadraticCurveTo(x1-ux*24*headScale,y1-uy*24*headScale,x1-ux*36*headScale-nx*16*headScale,y1-uy*36*headScale-ny*16*headScale); ctx.closePath(); ctx.fill(); ctx.stroke();
  ctx.restore();
}
function drawFeathers(x0,y0,ux,uy,fl,alpha,scale=1){
  if(alpha<=.005)return; const fw=fl*.36, nx=-uy,ny=ux;
  ctx.save(); ctx.lineCap='round';
  for(let k=0;k<3;k++){
    const bx=x0+ux*(k*fl*.32), by=y0+uy*(k*fl*.32);
    for(const sg of [-1,1]){
      const col=k===1?'#C94A31':(sg>0?'#F8E9D2':'#C94A31');
      ctx.globalAlpha=alpha*(.96-k*.06); ctx.fillStyle=col; ctx.strokeStyle='rgba(71,25,12,.65)'; ctx.lineWidth=1.5;
      ctx.beginPath();
      ctx.moveTo(bx,by);
      ctx.quadraticCurveTo(bx+ux*fl*.45+nx*sg*fw*scale,by+uy*fl*.45+ny*sg*fw*scale,bx+ux*fl+nx*sg*fw*1.08*scale,by+uy*fl+ny*sg*fw*1.08*scale);
      ctx.quadraticCurveTo(bx+ux*fl*.85+nx*sg*2,by+uy*fl*.85+ny*sg*2,bx+ux*fl*.35,by+uy*fl*.35);
      ctx.closePath(); ctx.fill(); ctx.stroke();
    }
  }
  ctx.restore();
}
function drawHeroArrows(t){
  for(let i=0;i<5;i++){
    const A=arrowsHero[i]; const fly=ARROW_FLY0[i]; if(t>=fly)continue;
    const lift=eo(seg(t,.35,fly))*(1)*30; const bob=Math.sin(t*2.2+A.sway)*4;
    const x1=A.tip[0], y1=A.tip[1]-lift+bob; const x0=A.tail[0], y0=A.tail[1]-lift*.45+bob*.5;
    const gl=.35+.3*Math.sin(t*3+A.sway);
    drawArrowShape(x0,y0,x1,y1,{alpha:1,glow:gl,headScale:1.25,width:11});
  }
}
function drawArrowsPhase(t){
  ctx.save();
  for(let i=0;i<5;i++){
    const fly=ARROW_FLY0[i], w0=ARROW_WRITE0[i], wd=WRITE_DUR[i], w1=w0+wd; const s=strokes[MAP[i]];
    if(t>=T_SNAP)continue;
    const A=arrowsHero[i];
    if(t<fly)continue;
    if(t<w0){
      // flight along quadratic bezier from hero tip to stroke start
      const f=eo(seg(t,fly,w0)); const x1s=s.pts[0].x,y1s=s.pts[0].y;
      const sx=A.tip[0], sy=A.tip[1]-30; const mx=(sx+x1s)/2+(i===0?-80:i===4?80:0), my=Math.min(sy,y1s)-160-Math.abs(sx-x1s)*.18;
      const qx=(1-f)*(1-f)*sx+2*(1-f)*f*mx+f*f*x1s, qy=(1-f)*(1-f)*sy+2*(1-f)*f*my+f*f*y1s;
      const dx=2*(1-f)*(mx-sx)+2*f*(x1s-mx), dy=2*(1-f)*(my-sy)+2*f*(y1s-my); const dl=Math.hypot(dx,dy)||1, ux=dx/dl,uy=dy/dl;
      const alen=lerp(330,150,f); const tailx=qx-ux*alen, taily=qy-uy*alen;
      // motion trail
      ctx.save(); ctx.globalCompositeOperation='lighter'; for(let k=1;k<=3;k++){const ff=Math.max(0,f-k*.055); const qx2=(1-ff)*(1-ff)*sx+2*(1-ff)*ff*mx+ff*ff*x1s, qy2=(1-ff)*(1-ff)*sy+2*(1-ff)*ff*my+ff*ff*y1s; ctx.globalAlpha=.20*(1-k*.25); const ds=34; ctx.drawImage(DOTS[i%3],qx2-ds/2,qy2-ds/2,ds,ds);} ctx.restore();
      drawArrowShape(tailx,taily,qx,qy,{alpha:1,glow:.75,headScale:lerp(1.25,.95,f),width:lerp(11,13,f)});
    } else if(t<w1){
      const p=(t-w0)/wd; const e=p; // linear progression = rigorous stroke writing
      // reveal exact gold stroke behind the arrow
      drawStrokePartial(s,e,{radius:49});
      // arrow shaft following a shrinking part of the median
      const span=Math.max(.06,.42*(1-.64*e)); const p0=Math.max(0,e-span), p1=e;
      const slice=slicePts(s,p0,p1); const head=pointOnStroke(s,e), prev=pointOnStroke(s,Math.max(0,e-.025)); const ang=Math.atan2(head.y-prev.y,head.x-prev.x); const hx=Math.cos(ang),hy=Math.sin(ang);
      // shaft glowing lower layer
      ctx.save();ctx.lineCap='round';ctx.lineJoin='round';ctx.globalCompositeOperation='lighter';ctx.strokeStyle='rgba(255,190,82,'+(.26*(1-.4*e)).toFixed(3)+')';ctx.lineWidth=lerp(18,28,e);pathFromPts(ctx,slice);ctx.stroke();ctx.restore();
      ctx.save();ctx.lineCap='round';ctx.lineJoin='round';const sg=ctx.createLinearGradient(head.x-120,head.y-120,head.x+120,head.y+120);sg.addColorStop(0,'#FFE4A0');sg.addColorStop(.5,'#F2B958');sg.addColorStop(1,'#F8D17C');ctx.strokeStyle=sg;ctx.lineWidth=lerp(13,21,e);pathFromPts(ctx,slice);ctx.stroke();ctx.restore();
      // feathers shrinking at tail
      const fA=(1-seg(e,.1,.55))*(1-seg(e,.9,1)); if(fA>.01){const tailP=pointOnStroke(s,p0); drawFeathers(tailP.x,tailP.y,Math.cos(ang),Math.sin(ang),lerp(72,38,e),fA,.95);}
      // arrowhead at leading edge
      const hs=lerp(1.05,.95,e); drawArrowHeadOnly(head.x,head.y,ang,hs,1-seg(e,.94,1));
      // sparks shedding from tail/feathers
      ctx.save();ctx.globalCompositeOperation='lighter'; const rr=rng(901+i); for(let k=0;k<12;k++){const off=.03+.4*rr()*(1-e*.5); const fp=pointOnStroke(s,clamp(e-off,0,1)); const px=fp.x+(rr()-.5)*80, py=fp.y+(rr()-.5)*70-(t*40)%40; const al=(1-seg(e,.35,1))*(.25+.55*rr()); const ds=8+rr()*14; ctx.globalAlpha=al; ctx.drawImage(DOTS[k%3],px-ds/2,py-ds/2,ds,ds);} ctx.restore();
    } else {
      // completed: exact stroke is drawn by drawStrokesGold()
    }
  }
  ctx.restore();
}
function drawArrowHeadOnly(x,y,ang,s,alpha){
  ctx.save();ctx.translate(x,y);ctx.rotate(ang);ctx.scale(s,s);ctx.globalAlpha=alpha;
  ctx.fillStyle='#FFE9AE';ctx.strokeStyle='#8B531A';ctx.lineWidth=2.3;ctx.beginPath();ctx.moveTo(4,0);ctx.lineTo(-31,-15);ctx.quadraticCurveTo(-20,0,-31,15);ctx.closePath();ctx.fill();ctx.stroke();
  ctx.fillStyle='rgba(255,255,235,.75)';ctx.beginPath();ctx.moveTo(1,0);ctx.lineTo(-24,-8);ctx.lineTo(-12,0);ctx.closePath();ctx.fill();
  ctx.restore();
}
function slicePts(s,p0,p1){ const pts=[]; const a=pointOnStroke(s,p0); pts.push(a); for(const q of s.pts){ if(q.f>p0&&q.f<p1)pts.push(q); } const b=pointOnStroke(s,p1); pts.push(b); return pts; }
function pointOnStroke(s,f){ f=clamp(f,0,1); const pts=s.pts; for(let i=1;i<pts.length;i++){ if(pts[i].f>=f){ const a=pts[i-1],b=pts[i]; const k=(f-a.f)/Math.max(1e-9,b.f-a.f); return {x:lerp(a.x,b.x,k),y:lerp(a.y,b.y,k)}; } } return {x:pts[pts.length-1].x,y:pts[pts.length-1].y}; }
function drawStrokePartial(s,p,opt={}){
  if(p<=0)return; const R=opt.radius??48;
  ctx.save(); ctx.beginPath();
  let added=0;
  for(const q of s.pts){ if(q.f>p)break; ctx.moveTo(q.x+R,q.y); ctx.arc(q.x,q.y,R,0,TWO_PI); added++; }
  if(added===0){const q=pointOnStroke(s,p);ctx.arc(q.x,q.y,R,0,TWO_PI);}
  ctx.clip(); ctx.globalCompositeOperation='lighter'; ctx.drawImage(s.gold,0,0); ctx.restore();
  // glowing arrow-head/tip
  const tip=pointOnStroke(s,p); ctx.save(); ctx.globalCompositeOperation='lighter'; const ds=70; ctx.globalAlpha=.55*Math.sin(Math.min(1,p*1.2)*Math.PI*.5); ctx.drawImage(DOTS[0],tip.x-ds/2,tip.y-ds/2,ds,ds); ctx.restore();
}
function drawStrokesGold(t){
  if(t>=T_SNAP)return;
  // gentle ghost outlines before strokes appear
  if(t>.7){ ctx.save(); const ga=.10*eo(seg(t,.8,1.5)); ctx.globalAlpha=ga; ctx.globalCompositeOperation='lighter'; for(const s of strokes)ctx.drawImage(s.gold,0,0); ctx.restore(); }
  // 匚 strokes (1 & 7) appear as the leather frame unfolds
  const op=eo(seg(t,T_OPEN1-.26,T_OPEN1+.02)); if(op>0){ ctx.save(); ctx.globalAlpha=op; ctx.shadowColor='rgba(255,180,70,.85)'; ctx.shadowBlur=24; ctx.drawImage(strokes[0].gold,0,0); ctx.drawImage(strokes[6].gold,0,0); ctx.restore(); }
  for(let i=0;i<5;i++){ const w1=ARROW_WRITE0[i]+WRITE_DUR[i]; if(t>=w1){ ctx.save(); ctx.shadowColor='rgba(255,178,68,.85)'; ctx.shadowBlur=24; ctx.drawImage(strokes[MAP[i]].gold,0,0); ctx.restore(); } }
  // after all 7 strokes are complete, let the flat glyph pulse with gathering light before it turns 3D
  if(t>=4.13 && t<T_SNAP){ const q=eio(seg(t,4.13,T_SNAP)); ctx.save(); ctx.globalCompositeOperation='lighter'; ctx.globalAlpha=.12+.28*q*q; for(const s of strokes)ctx.drawImage(s.gold,0,0);
    // a soft radial aura and inward-falling gold motes
    let g=ctx.createRadialGradient(uCx,uCy,60,uCx,uCy,500); g.addColorStop(0,'rgba(255,214,122,'+(.08+.19*q).toFixed(3)+')'); g.addColorStop(.6,'rgba(255,190,82,'+(.04+.10*q).toFixed(3)+')'); g.addColorStop(1,'rgba(255,180,70,0)'); ctx.fillStyle=g; ctx.fillRect(SCREEN.x,SCREEN.y,SCREEN.w,SCREEN.h);
    for(let i=0;i<26;i++){ const ph=i*2.399; const u=((t*.24+ph)%1); const ang=ph*2.1+t*.4; const rad=lerp(380,40,u)* (0.55+.45*Math.sin(ph*1.7)); const x=uCx+Math.cos(ang)*rad, y=uCy+Math.sin(ang)*rad*.72; const a=Math.sin(u*Math.PI)*(.20+.4*q); const ds=10+7*Math.sin(ph*3); ctx.globalAlpha=clamp(a,0,1); ctx.drawImage(DOTS[i%3],x-ds/2,y-ds/2,ds,ds); }
    ctx.restore();
  }
}

// ---------- hero 3D glyph ----------
function drawHero(t){
  const sn=t-T_SNAP; const h=hero3D; if(!h)return;
  const ap=eo(seg(sn,0,.24)), bp=eoBack(seg(sn,0,.52)); const push=eo(seg(sn,.3,1.1));
  const scale=lerp(1.24,1.0,bp)*(1+.040*push)*(1+.007*Math.sin(sn*2.4));
  const yaw=Math.sin(sn*.95)*.10+.018*Math.sin(sn*2.0); const rot=lerp(-.055,0,eo(seg(sn,0,.5)))+.006*Math.sin(sn*.9);
  const cx=h.cx, cy=h.cy-6*eo(seg(sn,.3,1.1));
  // warm aura in screen area
  ctx.save(); ctx.globalCompositeOperation='lighter'; const au=.64+.12*Math.sin(sn*2.2);
  let g=ctx.createRadialGradient(cx,cy,80,cx,cy,690); g.addColorStop(0,'rgba(255,216,126,'+(.26*au).toFixed(3)+')'); g.addColorStop(.44,'rgba(255,185,80,'+(.11*au).toFixed(3)+')'); g.addColorStop(1,'rgba(255,170,60,0)'); ctx.fillStyle=g; ctx.fillRect(0,0,W,H);
  // rays
  for(let i=0;i<18;i++){ const an=i*Math.PI/9+sn*.045; ctx.save();ctx.translate(cx,cy);ctx.rotate(an); let lg=ctx.createLinearGradient(0,0,900,0); lg.addColorStop(0,'rgba(255,223,150,'+(.085*ap).toFixed(3)+')'); lg.addColorStop(1,'rgba(255,190,90,0)'); ctx.fillStyle=lg;ctx.beginPath();ctx.moveTo(150,-10);ctx.lineTo(930,-45);ctx.lineTo(930,45);ctx.lineTo(150,10);ctx.closePath();ctx.fill();ctx.restore(); }
  ctx.restore();
  // orbit rings behind
  function arc(rx,ry,rot0,start,len,lw,al,dash){ctx.save();ctx.translate(cx,cy);ctx.rotate(rot0);ctx.strokeStyle='rgba(255,216,134,'+al.toFixed(3)+')';ctx.lineWidth=lw;ctx.lineCap='round';if(dash)ctx.setLineDash(dash);ctx.beginPath();ctx.ellipse(0,0,rx,ry,0,start,start+len);ctx.stroke();ctx.restore();}
  arc(520,300,-.12,sn*.35,4.6,2.2,.20*ap,[110,52]); arc(455,265,.12,-sn*.42,4.7,1.7,.26*ap,null); arc(600,335,.02,sn*.18+2.1,1.3,2.2,.15*ap,[18,34]);
  // orbiting motes behind
  drawMotes(sn,false,cx,cy);
  // 3D glyph
  ctx.save(); ctx.translate(cx,cy);ctx.rotate(rot);ctx.transform(Math.cos(yaw),Math.sin(yaw)*.085,0,1,0,0);ctx.scale(scale,scale);ctx.globalAlpha=ap;
  ctx.shadowColor='rgba(255,169,55,.82)';ctx.shadowBlur=46;ctx.drawImage(h.c, -h.w/2,-h.h/2);ctx.shadowBlur=0;
  // sheen sweeps
  const s1=eo(seg(sn,.18,.85)), s2=eo(seg(sn,.92,1.55));
  for(const [p,on] of [[s1,sn>=.18&&sn<=.85],[s2,sn>=.92&&sn<=1.55]]) if(on){const a=Math.sin(Math.PI*p);ctx.globalCompositeOperation='lighter';ctx.globalAlpha=a*.80;ctx.drawImage(h.sheen,-h.w/2+lerp(-620,620,p),-h.h/2);ctx.globalCompositeOperation='source-over';ctx.globalAlpha=ap;}
  ctx.restore();
  drawMotes(sn,true,cx,cy);
  // snap flash + shockwave
  if(sn>=0&&sn<.58){ const fa=Math.max(0,1-sn/.26); if(fa>0){ctx.save();ctx.globalCompositeOperation='lighter';let fg=ctx.createRadialGradient(cx,cy,30,cx,cy,850);fg.addColorStop(0,'rgba(255,248,216,'+(fa*.86).toFixed(3)+')');fg.addColorStop(.5,'rgba(255,228,164,'+(fa*.40).toFixed(3)+')');fg.addColorStop(1,'rgba(255,214,136,0)');ctx.fillStyle=fg;ctx.fillRect(0,0,W,H);ctx.restore();}
    const sw=eo(seg(sn,0,.52)), al=(1-seg(sn,.05,.6)); ctx.save();ctx.translate(cx,cy);ctx.globalCompositeOperation='lighter';ctx.strokeStyle='rgba(255,235,176,'+(al*.60).toFixed(3)+')';ctx.lineWidth=lerp(8,1.3,sw);ctx.beginPath();ctx.arc(0,0,lerp(110,880,sw),0,Math.PI*2);ctx.stroke();ctx.strokeStyle='rgba(255,204,108,'+(al*.45).toFixed(3)+')';ctx.lineWidth=2;ctx.beginPath();ctx.arc(0,0,lerp(80,690,eo(seg(sn,.06,.64))),0,Math.PI*2);ctx.stroke();ctx.restore();
  }
}
function drawMotes(sn,front,cx,cy){
  ctx.save();ctx.globalCompositeOperation='lighter';
  for(const o of motes){ const ang=o.ang+sn*o.sp*(o.ang>4?-1:1); const y=Math.sin(ang)*o.rad*o.ell; const isFront=y>0; if(isFront!==front)continue; const x=Math.cos(ang)*o.rad; const v=clamp(sn/.45,0,1); const a=o.a??(.25+.45*Math.sin(o.ph)); const aa=(.28+.32*(.5+.5*Math.sin(sn*2.1+o.ph)))*v; if(aa<.01)continue; ctx.globalAlpha=aa; const ds=o.size*6; ctx.drawImage(DOTS[o.pi],cx+x-ds/2,cy+y-ds/2,ds,ds); }
  ctx.restore();
  if(front&&sn>.25){ for(const [x,y,r,a,ph] of [[cx-180,cy-150,15,.35,.8],[cx+200,cy-130,12,.30,1.2],[cx+230,cy+130,9,.3,1.5],[cx-190,cy+155,12,.25,1.9],[cx+40,cy-240,10,.28,2.4]]){ const tw=.45+.55*Math.sin(sn*2.0+ph); if(tw>.12){ctx.save();ctx.translate(x,y);ctx.globalCompositeOperation='lighter';ctx.fillStyle='rgba(255,244,204,'+(a*tw*tw).toFixed(3)+')';ctx.beginPath();for(let i=0;i<8;i++){const rr=i%2?r*.24:r*tw,aa=i*Math.PI/4;const px=Math.cos(aa)*rr,py=Math.sin(aa)*rr;i?ctx.lineTo(px,py):ctx.moveTo(px,py);}ctx.closePath();ctx.fill();ctx.restore();} } }
}

function renderAt(t){
  t=clamp(t,0,DUR-1e-5);
  drawBackground(t);
  drawInk(t);
  // quiver hero + unfolding
  if(t<T_OPEN1+.05){
    drawQuiverInterior(t);
  }
  drawHeroArrows(t);
  if(t<T_OPEN1+.05) drawQuiverFrame(t);
  drawStrokesGold(t);
  drawArrowsPhase(t);
  if(t>=T_SNAP-.04) drawHero(t);
  // tiny gold glints near quiver mouth during hero
  if(t<1.2){ ctx.save();ctx.globalCompositeOperation='lighter'; for(let i=0;i<14;i++){const ph=i*1.63; const u=(t*.22+ph)%1; const yy=lerp(mouth.y+180,mouth.y-320,u); const xx=mouth.x+Math.sin(ph*4.1+t*.6)*(110+30*Math.sin(ph)); const a=Math.sin(u*Math.PI)*.46; ctx.globalAlpha=a; const ds=10+8*Math.sin(ph); ctx.drawImage(DOTS[i%3],xx-ds/2,yy-ds/2,ds,ds);} ctx.restore(); }
  // startup flash from H3's glowing screen (matching the cut)
  if(t<.24){ctx.fillStyle='rgba(255,226,168,'+((1-eo(seg(t,0,.24)))*.45).toFixed(3)+')';ctx.fillRect(0,0,W,H);}
  // fade into deep teal for the title
  if(t>T_FADE0){ctx.fillStyle=rgba(DEEP,eio(seg(t,T_FADE0,T_FADE1)));ctx.fillRect(0,0,W,H);}
  // screen area vignette/dim around text (keeps the outer frame visible)
  ctx.save(); let vg=ctx.createRadialGradient(978,620,540,978,620,1150); vg.addColorStop(0,'rgba(0,0,0,0)'); vg.addColorStop(1,'rgba(0,8,9,.45)'); ctx.fillStyle=vg; ctx.fillRect(0,0,W,H); ctx.restore();
}
async function init(){
  await document.fonts.ready.catch(()=>{});
  await new Promise((res,rej)=>{bgImg.onload=()=>res();bgImg.onerror=rej;bgImg.src='assets/stage_closeup.jpg';});
  buildGlyph(); buildEnv();
  window.renderAt=renderAt; renderAt(0); readyResolve(true);
}
init().catch(e=>{console.error(e);window.vfxError=String(e&&e.stack||e);readyResolve(false);});
})();
