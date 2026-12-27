// Render the worked-example quiver→医 VFX (201 frames at 30fps; t = f/30, window.renderAt(t)).
// Before first run:
//   python ../../../../scripts/hanzi_strokes.py --char 医 --out-js strokes_data.js --js-var YI_DATA
// Usage: node render_vfx.mjs
import { launchChrome, connectPage } from '../../../../scripts/cdp.mjs';
import { pathToFileURL, fileURLToPath } from 'node:url'; import fs from 'node:fs'; import path from 'node:path';
import { randomUUID } from 'node:crypto';
const root=path.dirname(fileURLToPath(import.meta.url)); const out=path.join(root,'frames'); fs.mkdirSync(out,{recursive:true});
const profileDir=path.join(root,'.runtime','chrome-vfx-'+process.pid+'-'+randomUUID());
const TOTAL=201; const chrome=await launchChrome({profileDir}); let cdp;
try{
 cdp=await connectPage(chrome.port,{width:1920,height:1080}); cdp.events=[];
 const ld=cdp.waitEvent('Page.loadEventFired',30000);
 await cdp.send('Page.navigate',{url:pathToFileURL(path.join(root,'vfx.html')).href}); await ld;
 const ok=await cdp.evaluate('window.vfxReady',true); console.log('vfxReady',ok,'err',await cdp.evaluate('window.vfxError||null',true)); if(!ok) throw new Error('vfx not ready');
 const t0=Date.now();
 for(let f=0;f<TOTAL;f++){
  const t=f/30; await cdp.evaluate(`(window.renderAt(${t}),new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true)))))`,true);
  const r=await cdp.send('Page.captureScreenshot',{format:'jpeg',quality:96,fromSurface:true});
  fs.writeFileSync(path.join(out,`v_${String(f).padStart(4,'0')}.jpg`),Buffer.from(r.data,'base64'));
  if(f%20===0||f===TOTAL-1) console.log('vfx',f+1,'/',TOTAL,'elapsed',((Date.now()-t0)/1000).toFixed(1)+'s');
 }
 console.log('VFX DONE'); await cdp.send('Browser.close').catch(()=>{});
}catch(e){console.error('VFX FAIL',e);process.exitCode=1}finally{try{cdp&&cdp.close()}catch{};await new Promise(r=>setTimeout(r,200));try{chrome.proc.kill()}catch{};await new Promise(r=>setTimeout(r,150));try{fs.rmSync(profileDir,{recursive:true,force:true,maxRetries:4,retryDelay:120})}catch{}}
