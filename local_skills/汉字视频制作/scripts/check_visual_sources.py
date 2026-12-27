#!/usr/bin/env python3
"""Validate the v1.12 open-license visual-source manifest (files, sha256, license, attribution).

Usage: python check_visual_sources.py <P>/research/visual-sources/visual-sources.json --root <P> --json <P>/logs/visual_sources_check.json
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
try:
    from PIL import Image
except Exception:
    Image = None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument("manifest"); ap.add_argument("--root",default=None); ap.add_argument("--json",default=None); a=ap.parse_args()
    mp=Path(a.manifest).resolve(); data=json.loads(mp.read_text(encoding="utf-8")); root=Path(a.root).resolve() if a.root else mp.parents[2]
    errs=[]; rows=[]
    for i,it in enumerate(data.get("assets",[])):
        name=it.get("file") or f"assets[{i}]"
        for k in ("title","author","source_page","license","description"):
            if not str(it.get(k,"")).strip(): errs.append(f"{name}: missing {k}")
        if not re.match(r"^https?://",str(it.get("source_page",""))): errs.append(f"{name}: source_page not http(s)")
        lic=str(it.get("license","")).lower()
        if not any(x in lic for x in ("cc0","public domain","cc by","cc-by","pd")): errs.append(f"{name}: license not open/public-domain: {it.get('license')}")
        rel=it.get("local") or it.get("file"); p=(root/rel).resolve()
        if not p.is_file(): errs.append(f"{name}: local file missing: {p}"); continue
        b=p.read_bytes(); sha=hashlib.sha256(b).hexdigest()
        if it.get("sha256") != sha: errs.append(f"{name}: sha256 mismatch (manifest {it.get('sha256')} actual {sha})")
        if it.get("bytes") not in (None,len(b)): errs.append(f"{name}: bytes mismatch")
        wh=None
        if Image and p.suffix.lower() in (".jpg",".jpeg",".png",".webp"):
            try:
                with Image.open(p) as im: wh=list(im.size)
            except Exception as e: errs.append(f"{name}: image unreadable {e}")
        rows.append({"file":name,"bytes":len(b),"sha256":sha,"size":wh,"license":it.get("license"),"used_in":it.get("used_in")})
    if len(rows)<6: errs.append(f"only {len(rows)} usable assets, v1.12 expects >=6-10 (sample minimum; real/activity photos >=3)")
    out={"ok":not errs,"errors":errs,"manifest":str(mp),"root":str(root),"assets":len(rows),"items":rows}
    if a.json:
        Path(a.json).parent.mkdir(parents=True,exist_ok=True); Path(a.json).write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("visual-sources check:", "PASS" if out["ok"] else "FAIL", f"assets={len(rows)}", f"errors={len(errs)}")
    for e in errs: print("  ✗",e)
    return 0 if out["ok"] else 1
if __name__=="__main__": sys.exit(main())
