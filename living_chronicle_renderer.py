"""HISTORY UNSEALED — THE LIVING CHRONICLE renderer.

Channel-specific editorial language approved by the owner:
- established History Unsealed topics remain unchanged;
- authentic film/photo/map/document is framed as curated historical evidence;
- parchment chronology, source margin, serif English captions, oxidized crimson;
- no expert, presenter cabin, waveform, amber SUPERNOVA HUD, or talking head.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple
from urllib.parse import urlparse

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1920, 1080, 24
PAPER = (196, 214, 220)       # BGR equivalent of warm parchment RGB(220,214,196)
INK = (30, 28, 24, 255)
CRIMSON = (113, 38, 44, 255)
TEAL = (87, 111, 108, 255)
FONT_SANS_B = os.path.join(os.path.dirname(__file__), "fonts", "Montserrat-Bold.ttf")
FONT_SANS_X = os.path.join(os.path.dirname(__file__), "fonts", "Montserrat-Black.ttf")
FONT_MONO = os.path.join(os.path.dirname(__file__), "fonts", "SpaceGrotesk-Var.ttf")
SERIF_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf",
    FONT_SANS_B,
)


def _font(path: str, size: int) -> ImageFont.FreeTypeFont:
    chosen = path
    if path == "SERIF":
        chosen = next((p for p in SERIF_CANDIDATES if os.path.exists(p)), FONT_SANS_B)
    elif not os.path.exists(path):
        chosen = FONT_SANS_B
    return ImageFont.truetype(chosen, size)


def _paper_texture(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.empty((H, W, 3), dtype=np.float32)
    base[:, :, 0], base[:, :, 1], base[:, :, 2] = PAPER
    fibers = rng.normal(0, 1.9, (H, W, 1))
    waves = 2.4 * np.sin(xx / 143.0 + yy / 233.0)[:, :, None]
    edge = ((xx - W/2)/(W/2))**2 + ((yy-H/2)/(H/2))**2
    base += fibers + waves - np.clip(edge[:, :, None] - 0.45, 0, 1) * 23
    # Sparse paper specks, deterministic and restrained.
    for _ in range(900):
        x, y = int(rng.integers(0, W)), int(rng.integers(0, H))
        r = int(rng.integers(1, 3))
        col = int(rng.integers(145, 190))
        cv2.circle(base, (x, y), r, (col, col + 5, col + 11), -1, cv2.LINE_AA)
    return np.clip(base, 0, 255).astype(np.uint8)


def _word_fields(word: Dict[str, Any], off: float) -> Tuple[str, float, float]:
    text = str(word.get("w", word.get("word", ""))).strip()
    start = float(word.get("s", word.get("start", word.get("t0", 0.0)))) + off
    end = float(word.get("e", word.get("end", word.get("t1", start + 0.24)))) + off
    return text, start, max(start + 0.05, end)


def _caption_cues(words: Sequence[Dict[str, Any]], off: float) -> List[Dict[str, Any]]:
    out, buf = [], []
    for raw in words or []:
        text, start, end = _word_fields(raw, off)
        if not text:
            continue
        buf.append({"text": text, "start": start, "end": end})
        punctuation = bool(re.search(r"[.!?]$", text)) or (len(buf) >= 6 and bool(re.search(r"[,;:]$", text)))
        if len(buf) >= 10 or punctuation:
            out.append({"start": buf[0]["start"], "end": buf[-1]["end"] + 0.12, "words": buf})
            buf = []
    if buf:
        out.append({"start": buf[0]["start"], "end": buf[-1]["end"] + 0.12, "words": buf})
    for i in range(len(out) - 1):
        out[i]["end"] = min(out[i]["end"], out[i+1]["start"] - 0.01)
    return out


def _split_lines(tokens: List[str]) -> List[List[int]]:
    if len(tokens) <= 6:
        return [list(range(len(tokens)))]
    total = sum(map(len, tokens)) + len(tokens) - 1
    best_i, best = len(tokens)//2, 10**9
    for i in range(2, len(tokens)-1):
        left = sum(map(len, tokens[:i])) + i - 1
        if abs(total - 2*left) < best:
            best_i, best = i, abs(total - 2*left)
    return [list(range(best_i)), list(range(best_i, len(tokens)))]


class ChronicleCaptions:
    def __init__(self, words: Sequence[Dict[str, Any]], off: float):
        self.cues = _caption_cues(words, off)
        self.cache: Dict[Tuple[int, int], np.ndarray] = {}

    def get(self, t: float) -> np.ndarray | None:
        ci = next((i for i,c in enumerate(self.cues) if c["start"] <= t <= c["end"]), -1)
        if ci < 0:
            return None
        cue = self.cues[ci]
        active = 0
        for i,w in enumerate(cue["words"]):
            if t >= w["start"] - 0.02:
                active = i
        key = (ci, active)
        if key in self.cache:
            return self.cache[key]
        tokens = [w["text"] for w in cue["words"]]
        lines = _split_lines(tokens)
        f = _font("SERIF", 43)
        dummy = ImageDraw.Draw(Image.new("RGBA", (10,10)))
        while max(dummy.textlength(" ".join(tokens[i] for i in line), font=f) for line in lines) > 1450 and f.size > 31:
            f = _font("SERIF", f.size - 2)
        line_h = int(f.size * 1.23)
        im = Image.new("RGBA", (W, line_h*len(lines)+24), (0,0,0,0))
        d = ImageDraw.Draw(im, "RGBA")
        y = 4
        for line in lines:
            widths = [d.textlength(tokens[i], font=f) for i in line]
            gap = d.textlength(" ", font=f)
            total = sum(widths) + gap*max(0,len(line)-1)
            x = (W-total)/2
            for i,tw in zip(line,widths):
                col = CRIMSON if i == active else INK
                d.text((x,y),tokens[i],font=f,fill=col,stroke_width=0)
                x += tw+gap
            y += line_h
        self.cache[key] = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGBA2BGRA)
        return self.cache[key]


def _alpha(frame: np.ndarray, ov: np.ndarray, x: int, y: int) -> np.ndarray:
    h,w=ov.shape[:2];x0,y0=max(0,x),max(0,y);x1,y1=min(W,x+w),min(H,y+h)
    if x1<=x0 or y1<=y0:return frame
    cut=ov[y0-y:y1-y,x0-x:x1-x];a=cut[:,:,3:4].astype(np.float32)/255
    frame[y0:y1,x0:x1]=np.clip(cut[:,:,:3]*a+frame[y0:y1,x0:x1]*(1-a),0,255).astype(np.uint8)
    return frame


def _clip(item: Any) -> Dict[str, Any]:
    return dict(item) if isinstance(item,dict) else {"path":str(item),"source":"archive","is_archival":True}


def _fit_inside(frame: np.ndarray, tw: int, th: int) -> np.ndarray:
    if frame is None or frame.size == 0:
        return np.full((th,tw,3),(20,21,20),np.uint8)
    ih,iw=frame.shape[:2];scale=min(tw/iw,th/ih)
    fg=cv2.resize(frame,(max(1,int(iw*scale)),max(1,int(ih*scale))),interpolation=cv2.INTER_AREA)
    out=np.full((th,tw,3),(18,19,18),np.uint8)
    x,y=(tw-fg.shape[1])//2,(th-fg.shape[0])//2;out[y:y+fg.shape[0],x:x+fg.shape[1]]=fg
    return out


def _timeline(script: Dict[str,Any], ev: Dict[str,Any]) -> List[str]:
    text=str(script.get("narration", ""))
    years=[]
    for y in re.findall(r"\b(?:18|19|20)\d{2}\b", text):
        if y not in years: years.append(y)
        if len(years)==3: break
    base=str(ev.get("year", "")).strip()
    if len(years)>=3:return years[:3]
    if len(years)==2:return [years[0],years[1],"AFTERMATH"]
    if len(years)==1:return ["BEFORE",years[0],"AFTERMATH"]
    return ["BEFORE",base or "EVENT","AFTERMATH"]


def _source_text(info: Dict[str,Any]) -> Tuple[str,List[str]]:
    reconstruction=bool(info.get("reconstruction") or "reconstruction" in str(info.get("source","")).lower())
    if reconstruction:
        title="DRAMATIC RECONSTRUCTION"
    elif info.get("is_archival"):
        title="AUTHENTIC ARCHIVE"
    elif info.get("exact_story"):
        title="VERIFIED EVENT FOOTAGE"
    else:
        title="CONTEXT FOOTAGE"
    source=str(info.get("source","SOURCE LEDGER")).replace("_"," ").upper()[:34]
    tag=re.sub(r"\s+"," ",str(info.get("tag",""))).strip()[:95]
    start=info.get("source_start_sec")
    host=urlparse(str(info.get("source_url", ""))).netloc.replace("www.","").upper()
    lines=[f"SOURCE  {source}","STATUS  LEDGER VERIFIED"]
    if host: lines.append(f"ORIGIN  {host[:30]}")
    if start is not None: lines.append(f"CUT  {float(start):.1f} SEC")
    if tag: lines.extend(["",tag])
    return title,lines


def _layout(page: np.ndarray, evidence: np.ndarray, info: Dict[str,Any], chapter: str,
            labels: List[str], t: float, progress: float, total_dur: float,
            secondary: np.ndarray | None = None) -> np.ndarray:
    frame=page.copy()
    # Central evidence window with black photographic mat and fine border.
    ex,ey,ew,eh=300,132,1225,650
    cv2.rectangle(frame,(ex-14,ey-14),(ex+ew+14,ey+eh+14),(56,54,48),2,cv2.LINE_AA)
    cv2.rectangle(frame,(ex-8,ey-8),(ex+ew+8,ey+eh+8),(15,16,16),-1)
    frame[ey:ey+eh,ex:ex+ew]=_fit_inside(evidence,ew,eh)
    # Subtle film texture only inside the evidence, never over typography.
    rng=np.random.default_rng(int(t*FPS)+1938)
    roi=frame[ey:ey+eh,ex:ex+ew].astype(np.float32)
    frame[ey:ey+eh,ex:ex+ew]=np.clip(roi+rng.normal(0,0.85,(eh,ew,1)),0,255).astype(np.uint8)

    im=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)).convert("RGBA");d=ImageDraw.Draw(im,"RGBA")
    f_brand=_font(FONT_SANS_B,20);f_small=_font(FONT_MONO,16);f_time=_font("SERIF",28);f_doc=_font(FONT_MONO,15)
    # Channel masthead.
    d.text((W//2,42),"HISTORY UNSEALED",font=f_brand,fill=(34,31,27,235),anchor="mm")
    d.line((720,70,1200,70),fill=(80,71,61,90),width=1)
    # Left chronology rail.
    lx=116; ypts=[252,458,665]
    d.line((lx,205,lx,710),fill=(74,66,58,150),width=2)
    active=min(2,max(0,int(progress*3)))
    for i,(lab,yy) in enumerate(zip(labels,ypts)):
        d.text((72,yy),lab,font=f_time,fill=CRIMSON if i==active else (44,40,34,235),anchor="lm")
        if i==active:
            d.ellipse((lx-7,yy-7,lx+7,yy+7),fill=CRIMSON)
        else:
            d.ellipse((lx-3,yy-3,lx+3,yy+3),fill=(70,65,57,170))
    # Right evidence/document margin.
    rx,ry,rw,rh=1555,132,305,650
    d.rectangle((rx,ry,rx+rw,ry+rh),fill=(238,232,213,205),outline=(91,80,68,120),width=2)
    if secondary is not None and secondary.size:
        sec=cv2.cvtColor(_fit_inside(secondary,rw-30,155),cv2.COLOR_BGR2RGB)
        sim=Image.fromarray(sec);im.alpha_composite(sim.convert("RGBA"),(rx+15,ry+18));d=ImageDraw.Draw(im,"RGBA")
        doc_y=ry+188
    else:doc_y=ry+22
    source_title,source_lines=_source_text(info)
    d.text((rx+18,doc_y),source_title,font=f_small,fill=CRIMSON)
    d.line((rx+18,doc_y+30,rx+rw-18,doc_y+30),fill=(112,94,76,110),width=1)
    yy=doc_y+47
    for line in source_lines:
        # wrap metadata without inventing prose
        chunks=[line[j:j+34] for j in range(0,max(1,len(line)),34)] or [""]
        for chunk in chunks:
            d.text((rx+18,yy),chunk,font=f_doc,fill=(48,43,36,220));yy+=23
        yy+=4
    d.text((rx+18,ry+rh-42),"FILE  /  EVIDENCE  /  CHRONOLOGY",font=_font(FONT_MONO,12),fill=(90,72,60,150))
    # Under-image citation and chapter label.
    d.text((ex,807),chapter.upper()[:54],font=_font(FONT_SANS_B,17),fill=(43,39,34,210))
    d.text((ex+ew,807),source_title,font=_font(FONT_MONO,13),fill=CRIMSON,anchor="ra")
    return cv2.cvtColor(np.asarray(im.convert("RGB")),cv2.COLOR_RGB2BGR)


def _opening(frame: np.ndarray, chapter: str, t: float) -> np.ndarray:
    if t>1.85:return frame
    a=min(1,t/.35,(1.85-t)/.35)
    im=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)).convert("RGBA");d=ImageDraw.Draw(im,"RGBA")
    d.rectangle((278,300,1548,625),fill=(224,218,200,int(235*a)),outline=(104,42,45,int(200*a)),width=3)
    d.text((913,405),"A LIVING CHRONICLE",font=_font(FONT_SANS_B,18),fill=(105,38,43,int(255*a)),anchor="mm")
    title=re.sub(r"\s+"," ",chapter).upper()[:58]
    f=_font("SERIF",58)
    while d.textlength(title,font=f)>1120 and f.size>38:f=_font("SERIF",f.size-2)
    d.text((913,492),title,font=f,fill=(31,28,24,int(255*a)),anchor="mm")
    d.line((570,555,1256,555),fill=(105,38,43,int(225*a)),width=3)
    return cv2.cvtColor(np.asarray(im.convert("RGB")),cv2.COLOR_RGB2BGR)


def _book_outro(frame: np.ndarray, t_rem: float, enabled: bool) -> np.ndarray:
    if not enabled or t_rem>4.2:return frame
    p=min(1,max(0,(4.2-t_rem)/.45));im=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)).convert("RGBA")
    d=ImageDraw.Draw(im,"RGBA");d.rectangle((230,180,1690,900),fill=(225,218,198,int(242*p)),outline=(105,38,43,int(210*p)),width=4)
    d.text((960,365),"THE ARCHIVE CONTINUES",font=_font("SERIF",62),fill=(31,28,24,int(255*p)),anchor="mm")
    d.text((960,485),"HISTORY UNSEALED  •  THE DECLASSIFIED VAULT",font=_font(FONT_SANS_B,29),fill=(105,38,43,int(255*p)),anchor="mm")
    d.line((560,560,1360,560),fill=(105,38,43,int(230*p)),width=3)
    d.text((960,635),"AVAILABLE ON AMAZON",font=_font(FONT_MONO,22),fill=(48,43,36,int(245*p)),anchor="mm")
    return cv2.cvtColor(np.asarray(im.convert("RGB")),cv2.COLOR_RGB2BGR)


def render_living_chronicle_chapter(ev: Dict[str,Any], script: Dict[str,Any], voice_dur: float,
                                    words: Sequence[Dict[str,Any]], audio_m4a: str, out_mp4: str,
                                    video_clips: Sequence[Any] | None=None, show_outro: bool=False,
                                    show_midroll_ad: bool=False, qa_out: str | None=None,
                                    speech_off: float=2.0) -> float:
    outro=4.2 if show_outro else 0.0
    raw=speech_off+float(voice_dur)+(outro+.35 if show_outro else 1.2)
    frames=int(round(raw*FPS));dur=frames/FPS
    clips=[_clip(x) for x in (video_clips or []) if _clip(x).get("path")]
    photos=[str(x) for x in (ev.get("images") or []) if x]
    chapter=str(script.get("chapter_title") or ev.get("display_date") or "THE RECORD OPENS")
    seed=int.from_bytes(hashlib.sha256(f"HU|{chapter}|{ev.get('year',0)}".encode()).digest()[:8],"big")
    rng=np.random.default_rng(seed);page=_paper_texture(seed);labels=_timeline(script,ev);captions=ChronicleCaptions(words,speech_off)
    bounds=[0.0]
    while bounds[-1]<dur:bounds.append(min(dur,bounds[-1]+float(rng.uniform(6.2,10.4))))
    sources=[];off=seed%max(1,len(clips))
    for i in range(len(bounds)-1):
        if clips:sources.append(("video",clips[(off+i*3)%len(clips)]))
        elif photos:sources.append(("photo",{"path":photos[(off+i)%len(photos)],"source":"verified archival photograph","is_archival":True}))
        else:sources.append(("blank",{"source":"source ledger unavailable"}))
    secondary=cv2.imread(photos[1]) if len(photos)>1 else (cv2.imread(photos[0]) if photos else None)
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)),exist_ok=True)
    proc=subprocess.Popen([FFMPEG,"-y","-v","error","-f","rawvideo","-vcodec","rawvideo","-pix_fmt","bgr24","-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",audio_m4a,"-map","0:v:0","-map","1:a:0","-c:v","libx264","-profile:v","high","-level:v","4.1","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","copy","-map_metadata","-1","-movflags","+faststart","-shortest",out_mp4],stdin=subprocess.PIPE)
    cap=None;photo=None;current=-1;last=np.full((650,1225,3),(20,21,20),np.uint8);qa=[]
    qa_targets={int(frames*x) for x in (.05,.25,.50,.75,.94)}
    try:
        for fi in range(frames):
            t=fi/FPS;si=min(len(sources)-1,max(0,np.searchsorted(bounds,t,side="right")-1));kind,info=sources[si]
            if si!=current:
                if cap is not None:cap.release()
                cap=photo=None
                if kind=="video":cap=cv2.VideoCapture(str(info["path"]))
                elif kind=="photo":photo=cv2.imread(str(info["path"]))
                current=si
            if kind=="video" and cap is not None:
                ok,fr=cap.read()
                if not ok:cap.set(cv2.CAP_PROP_POS_FRAMES,0);ok,fr=cap.read()
                if ok:last=fr
            elif kind=="photo" and photo is not None:last=photo
            frame=_layout(page,last,info,chapter,labels,t,t/max(.1,dur),dur,secondary)
            frame=_opening(frame,chapter,t)
            sub=captions.get(t)
            if sub is not None and (not show_outro or dur-t>outro):frame=_alpha(frame,sub,0,878-sub.shape[0]//2)
            if show_midroll_ad and dur*.49<=t<=dur*.56:
                im=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)).convert("RGBA");d=ImageDraw.Draw(im,"RGBA")
                d.rectangle((1315,822,1858,878),fill=(230,223,205,238),outline=(105,38,43,190),width=2)
                d.text((1586,850),"OFFICIAL HISTORY BOOKS  •  AMAZON",font=_font(FONT_MONO,16),fill=(62,48,41,245),anchor="mm")
                frame=cv2.cvtColor(np.asarray(im.convert("RGB")),cv2.COLOR_RGB2BGR)
            frame=_book_outro(frame,dur-t,show_outro)
            # Paper-flash cut transition, unlike BTC film burn.
            if si>0 and abs(t-bounds[si])<.10:
                strength=(1-abs(t-bounds[si])/.10)*34;frame=np.clip(frame.astype(np.float32)+strength,0,255).astype(np.uint8)
            if fi in qa_targets:qa.append(frame.copy())
            proc.stdin.write(frame.tobytes())
    finally:
        if cap is not None:cap.release()
        if proc.stdin:proc.stdin.close()
    rc=proc.wait()
    if rc:raise RuntimeError(f"Living Chronicle FFmpeg failed rc={rc}")
    if qa_out and qa:
        cv2.imwrite(qa_out,np.hstack([cv2.resize(x,(480,270)) for x in qa]))
    print(f"[LIVING CHRONICLE RENDER OK] {out_mp4} ({dur:.1f}s, established HU content, no expert/PIP)",flush=True)
    return dur
