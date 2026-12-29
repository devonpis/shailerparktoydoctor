#!/usr/bin/env python3
"""Cozy Coupe Short: one shot list that draws the storyboard and renders the video.

  python3 scripts/video/coupe_short.py board       # storyboard pages (wireframe + real start/end frames)
  python3 scripts/video/coupe_short.py build [N..] # the video; with shot numbers, re-render only those shots

Camera: every shot follows a target (eyes, badge, brush tip) and keeps it at the same
place on screen, so the viewer's eye never has to search after a cut.
"""
import os, sys, subprocess, math, textwrap
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageOps
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_repair_video as B

F = os.path.expanduser("~/Downloads/toy repair/Little_tikes_cozy_coupe")
W, H = 1080, 1920
PLACE = (0.5, 0.42)      # where the target sits on screen, above the caption
HB = 60/65/2             # the music runs at 65 bpm; every cut falls on a half beat
# src, a = clip start in seconds (None for a photo), n = length in half beats, k = clip speed
# at = target path [(source time or 0..1 for photos, x, y)], z = zoom start -> end (1 = just fills the frame)
# snd = level of the clip's own sound under the music; steady = follow the scene by optical flow; cap_n = caption leaves early, cap2 = then this one; cap_y = lower caption, clear of the smile
def s(act, src, a, n, k, at, z, cap, wf, move, why, rot=0, place=PLACE, trans="cut", snd=None, steady=True, cap_n=None, cap_y=1400, cap2=None, light=None, focus=None):
    return dict(focus=focus, light=light or LIGHT.get(src), act=act, src=src, a=a, n=n, b=None if a is None else a+n*HB*k, k=k, at=at, z=z, cap=cap, wf=wf, move=move, why=why, rot=rot,
                place=place, trans=trans, snd=snd, steady=steady, cap_n=cap_n, cap_y=cap_y, cap2=cap2)
# light = brightness of red, green, blue (linear), to correct a photo taken in dim, yellow light
# focus = sharp oval on screen (centre x, y, half width, half height as fractions of the frame); outside it a light lens blur grows
# LIGHT does the same, gently, for every other room shot: about 65% of the way to neutral, so some warmth stays. Outdoor and desk-lamp shots that already look right are left out.
LIGHT = {"VID_20261214_111603":(1.23,1.32,1.45),"IMG_20261214_111326":(1.16,1.19,1.29),"IMG_20261214_112259":(1.28,1.26,1.24),"IMG_20261214_111639":(1.2,1.22,1.3),"IMG_20261214_111632":(1.2,1.22,1.3),
 "IMG_20261214_112120":(1.22,1.22,1.42),"VID_20261214_112149":(1.14,1.27,1.38),"VID_20261214_120938":(1.27,1.28,1.4),"VID_20261214_121801":(1.24,1.24,1.28),"IMG_20261214_220544":(1.26,1.3,1.29),
 "VID_20261214_220644":(.98,1.24,1.4),"VID_20261214_223818":(1,1.19,1.42),"VID_20261214_225129":(1.03,1.25,1.45),"VID_20261214_231212":(1,1.13,1.42),"VID_20261214_231453":(1,1.22,1.42),
 "VID_20261214_225727":(.98,1.06,1.16),"VID_20261214_233526":(.96,1.04,1.05),"VID_20261214_234911":(1.03,1.27,1.42),"VID_20261215_103607":(1.22,1.36,1.45),"VID_20261215_104703":(1.45,1.58,1.86),
 "IMG_20261215_104034":(1.44,1.48,1.51),"IMG_20261215_104021":(1.45,1.52,1.53),"VID_20261215_103851":(1.13,1.19,1.34)}
SHOTS = [
 s("HOOK","VID_20261214_111603",.0,6,.75,[(.2,.52,.48),(.75,.50,.48),(1.1,.43,.51),(1.5,.44,.53),(1.9,.33,.51),(2.2,.39,.545)],(1.1,1.2),
   "Sun-worn, tired eyes","eyes","Fast push in","Hook: a face in trouble. Faces grab attention first.",steady=False),
 s("HOOK","IMG_20261215_104012",None,8,1,[(0,.46,.545)],(2.5,2.6),"Same car, one day later","eyes","Slow push in",
   "Match cut: new eyes land where the old ones were. Opens the question: how?",trans="wipe",light=(1.5,1.54,1.82)),
 s("1 BEFORE","IMG_20261214_111326",None,10,1,[(0,.42,.45)],(1.06,1.14),"My kid's Cozy Coupe, bought second-hand","car","Slow push in","Establishing shot: meet the character.",cap_y=1510),
 s("1 BEFORE","IMG_20261214_112259",None,9,1,[(0,.29,.62)],(1.0,1.15),"Years of sun wore it out","eyes","Slow push in","Close-up on the damage: cracked and grey."),
 s("1 BEFORE","IMG_20261214_111639",None,5,1,[(0,.45,.39)],(1.7,1.8),"Red badges faded to yellow","badge","Slow push in","Montage: two badges, one after the other, tell the story."),
 s("1 BEFORE","IMG_20261214_111632",None,5,1,[(0,.52,.51)],(1.7,1.8),"Red badges faded to yellow","badge","Slow push in","Match cut: same shape in the same place, red gone."),
 s("1 BEFORE","IMG_20261214_112120",None,10,1,[(0,.53,.53)],(1.12,1.24),"Now my kid is too big for it","wheel","Slow push in","The empty seat shows who is missing. This is the reason to care."),
 s("2 REPAIR","VID_20261214_112149",18.8,8,.9,[(18.8,.44,.47),(19.2,.47,.44),(20.2,.44,.43),(20.5,.43,.43),(21.1,.41,.39),(21.8,.44,.49),(22,.44,.55)],(1.45,1.5),
   "One last makeover","eyes+hand","Follow the eyes","Turning point: the work starts on a movement.",steady=False,snd=-25),
 s("2 REPAIR","VID_20261214_120938",11.0,16,1.0,[(11,.51,.59),(13,.56,.59),(15,.58,.60),(17.6,.53,.57),(18.4,.52,.55)],(1.5,1.7),
   "Stickers, likely from a past owner","eyes+hand","Slow push in","Small surprise, and a satisfying peel.",rot=90,cap_n=8,cap2="They hid the original painted eyes",focus=(0.5, 0.46, 0.44, 0.24)),
 s("2 REPAIR","VID_20261214_121801",23.0,5,1.2,[(23,.62,.50),(26.4,.62,.50)],(1.85,1.9),"Sand it smooth","eyes+hand","Slow push in","Quick working shots: rhythm picks up.",rot=90,steady=False,snd=-26,focus=(0.5, 0.42, 0.42, 0.2)),
 s("2 REPAIR","VID_20261214_181213",8.3,7,.8,[(8.3,.29,.50),(9.6,.33,.53),(10.8,.33,.53)],(1.6,1.7),"A coat of primer, outside","eyes+spray","Follow the eyes","New place, new light: resets attention.",snd=-29),
 s("2 REPAIR","VID_20261214_181305",3.2,6,.8,[(3.3,.45,.46),(4.8,.45,.50),(5.4,.42,.52)],(1.7,1.8),"A coat of primer, outside","eyes+spray","Follow the eyes","New place, new light: resets attention.",snd=-27,place=(.5,.52)),
 s("2 REPAIR","IMG_20261214_220544",None,9,1,[(0,.40,.60),(1,.62,.60)],(1.3,1.3),"Three colours: white, red and blue","paint","Slow pan right","A quiet still life before the fine work.",place=(.5,.52),focus=(0.5, 0.42, 0.34, 0.3)),
 s("2 REPAIR","VID_20261214_220644",5.6,8,1.1,[(5.6,.50,.46),(7.5,.52,.455),(8.6,.54,.455),(10.1,.525,.466)],(2.0,2.12),"Badges: white first","badge+hand","Hold on the badge","Badge story, step 1. The badge stays in one place on screen.",focus=(0.55, 0.4, 0.42, 0.17)),
 s("2 REPAIR","VID_20261214_223818",5.0,12,1.08,[(5,.66,.325),(8.2,.69,.33),(11,.67,.315)],(2.0,2.2),"Then blue, one tiny letter at a time","badge+hand","Hold on the badge","The tricky detail, unhurried. Viewers replay this kind of shot.",focus=(0.55, 0.41, 0.42, 0.17)),
 s("2 REPAIR","VID_20261214_225129",0.6,10,1.05,[(.6,.60,.34),(5.5,.62,.335),(11,.60,.33)],(2.4,2.55),"Three badges, all painted by hand","badge+hand","Hold on the badge","Same calm action, new colours around it.",focus=(0.6, 0.42, 0.42, 0.16)),
 s("2 REPAIR","VID_20261214_231212",24.4,5,1.2,[(24.4,.44,.36),(26,.44,.36)],(1.9,1.9),"Then red around the edge","badge+hand","Hold on the badge","Jump cuts: the red grows around a badge that never moves.",focus=(0.56, 0.43, 0.42, 0.17)),
 s("2 REPAIR","VID_20261214_231212",36.0,5,1.2,[(36,.52,.40),(37.6,.52,.40)],(1.9,1.9),"Then red around the edge","badge+hand","Hold on the badge","Jump cut 2.",focus=(0.52, 0.38, 0.36, 0.2)),
 s("2 REPAIR","VID_20261214_231212",60.9,5,1.2,[(61.4,.44,.34),(63,.44,.34)],(1.9,1.9),"Then red around the edge","badge+hand","Hold on the badge","Jump cut 3: nearly there.",focus=(0.56, 0.42, 0.42, 0.17)),
 s("2 REPAIR","VID_20261214_231453",9.5,10,1.1,[(9.5,.46,.425),(12,.485,.43),(16,.51,.425)],(2.4,2.55),"Then the other side","badge+hand","Hold on the badge","Repeats the action so the viewer can settle into it.",focus=(0.55, 0.44, 0.42, 0.18)),
 s("2 REPAIR","VID_20261214_223429",0.2,10,1.5,[(.2,.53,.47),(3.5,.57,.49),(7,.62,.50)],(1.95,2.05),"Fresh blue for the eyes","eyes+hand","Slow push in","Back to the main character.",rot=90,place=(.63,.42),focus=(0.6, 0.44, 0.42, 0.2)),
 s("2 REPAIR","VID_20261214_225544",6.4,8,.97,[(5.6,.34,.40),(7.4,.32,.39),(8.2,.30,.38),(9.1,.25,.38),(10,.25,.38)],(1.9,2.0),"One eye, then the other","eyes+hand","Slow push in","The face slowly comes back.",focus=(0.45, 0.42, 0.42, 0.2)),
 s("2 REPAIR","VID_20261214_225727",3.6,6,.95,[(3.7,.46,.55),(6.1,.46,.55)],(1.6,1.7),"Speeding up the drying","eyes+spray","Slow push in","A light, funny beat between careful shots.",steady=False,snd=-28),
 s("2 REPAIR","VID_20261214_233526",5.2,10,1.1,[(5.2,.33,.22),(6.8,.33,.21),(9.4,.33,.20)],(1.95,2.05),"Steady hands for the edges","eyes+hand","Slow push in","Closest shot of the film, just before the ending.",focus=(0.48, 0.42, 0.42, 0.2)),
 s("2 REPAIR","VID_20261214_234911",7.5,8,1.3,[(7.5,.375,.54),(10,.43,.54),(12.5,.42,.545)],(2.0,2.1),"Satin varnish to protect the badges","badge+hand","Hold on the badge","A quiet step that shows care.",place=(.30,.42),focus=(0.42, 0.45, 0.42, 0.2)),
 s("2 REPAIR","VID_20261214_235626",0.25,4,.75,[(.3,.40,.42),(1.5,.38,.43)],(1.3,1.3),
   "Almost midnight: clear coat","eyes+spray","Follow the eyes","Darkest moment before the bright ending.",steady=False,snd=-26),
 s("2 REPAIR","VID_20261214_235626",3.4,6,.85,[(3,.28,.33),(3.8,.32,.31),(5,.24,.32),(6,.27,.31)],(1.35,1.35),
   "Almost midnight: clear coat","eyes+spray","Follow the eyes","Jump cut to the best spray, so the arm never hides the eyes.",steady=False,snd=-26),
 s("2 REPAIR","VID_20261215_103607",1.6,8,.9,[(1.6,.55,.47),(3.1,.52,.45),(4.9,.50,.44)],(1.5,1.6),"Next morning, back on the car","car+hand","Slow push in","Night to day: a clean time jump.",focus=(0.48, 0.42, 0.46, 0.24)),
 s("3 REVEAL","VID_20261215_104703",0.3,10,.95,[(.3,.55,.58),(1.1,.48,.555),(2.2,.41,.585),(3.4,.44,.555),(4.5,.405,.56)],(1.1,1.2),"Hello again!","eyes","Push in","Bookend: the same move as the first shot, now with a happy face.",steady=False,cap_n=5,cap_y=1510),
 s("3 REVEAL","VID_20261215_104703",9.9,5,.6,[(9.9,.52,.51),(10.25,.55,.50),(11,.48,.555),(11.3,.42,.53)],(1.3,1.4),"Red again!","badge","Slow push in","Pays off the yellow badge from Act 1.",steady=False),
 s("3 REVEAL","IMG_20261215_104034",None,9,1,[(0,.46,.56)],(1.0,1.05),"","car","Slow push in","No words: let the viewer look."),
 s("3 REVEAL","IMG_20261215_104021",None,12,1,[(0,.47,.55)],(1.3,1.0),"Ready for its next little driver","car","Slow pull out","The only pull out: we step back and say goodbye.",cap_y=1510),
 s("3 REVEAL","VID_20261215_103851",18.0,10,.7,[(18,.52,.435),(19.3,.52,.435)],(1.15,1.2),"Subscribe for more toy rescues","car","Settle to still","Ends on the same view the Short starts with, so it loops.",steady=False,cap_y=1510),
]
def dur(x): return x["n"]*HB

def path(n):
    return next(os.path.join(F,f) for f in sorted(os.listdir(F)) if f.startswith(n))
def relight(a, g):
    if not g: return a
    v = np.linspace(0,1,256)[:,None]**2.2*np.array(g); v = np.where(v>.8,.8+.2*np.tanh((v-.8)/.2),v)   # soft shoulder keeps shape in the whites
    return cv2.LUT(a,(255*np.clip(v,0,1)**(1/2.2)).round().astype(np.uint8)[None])
def load(x, t):
    """Upright source picture at source time t (RGB array)."""
    if x["a"] is None:
        im = ImageOps.exif_transpose(Image.open(path(x["src"]))).convert("RGB")
    else:
        w,h,end = B.probe(path(x["src"])); t = min(t,end-.15)   # a shot may hold its last frame
        raw = subprocess.run([B.FFMPEG,"-nostdin","-v","error","-ss",f"{t:.3f}","-i",path(x["src"]),"-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout
        im = Image.fromarray(np.frombuffer(raw,np.uint8).reshape(h,w,3))
    if x["rot"]: im = im.rotate(-x["rot"],expand=True)
    return relight(np.array(im),x["light"])
def cam(x, f, w, h):
    """Crop box (left, top, width, height) in source pixels at progress f (0..1)."""
    at = x["at"]; t = f if x["a"] is None else x["a"]+f*(x["b"]-x["a"])
    tx,ty = (np.interp(t,[p[0] for p in at],[p[i] for p in at]) for i in (1,2))
    e = f*f*(3-2*f) if x["a"] is None else f
    z = x["z"][0]+(x["z"][1]-x["z"][0])*e
    cw = min(w,h*W/H)/z; ch = cw*H/W
    return (min(max(0,tx*w-cw*x["place"][0]),w-cw), min(max(0,ty*h-ch*x["place"][1]),h-ch), cw, ch)
def crop(a, box, ow=W):
    l,t,cw,ch = box; k = ow/cw
    M = np.float32([[k,0,-l*k],[0,k,-t*k]]); oh=round(ow*H/W)
    return cv2.warpAffine(a,M,(ow,oh),flags=cv2.INTER_LANCZOS4 if k>1 else cv2.INTER_AREA,borderMode=cv2.BORDER_REPLICATE)

# ---------- storyboard ----------
def wire(x, w=190):
    """Simple line drawing of the frame: subject, tool, camera move, caption bar."""
    h=round(w*H/W); im=Image.new("RGB",(w,h),"#fbfaf6"); d=ImageDraw.Draw(im); ink="#333"; cx,cy=w*x["place"][0],h*x["place"][1]; k=x["wf"]
    for g in (1/3,2/3): d.line((w*g,0,w*g,h),fill="#e6e3da"); d.line((0,h*g,w,h*g),fill="#e6e3da")
    def eyes(cx,cy,r):
        d.ellipse((cx-1.25*r,cy-1.7*r,cx+.1*r,cy+.9*r),outline=ink,width=2,fill="white"); d.ellipse((cx-.1*r,cy-1.7*r,cx+1.25*r,cy+.9*r),outline=ink,width=2,fill="white")
        for q in (-.55,.55): d.ellipse((cx+q*r-.32*r,cy-.45*r,cx+q*r+.32*r,cy+.5*r),fill="#2f5fc4"); d.ellipse((cx+q*r-.2*r,cy-.35*r,cx+q*r,cy-.05*r),fill="white")
    if "eyes" in k: eyes(cx,cy,42)
    if "badge" in k:
        d.rounded_rectangle((cx-58,cy-27,cx+58,cy+27),25,outline="#d23c22",width=6,fill="white"); d.text((cx,cy),"little tikes",fill="#23408e",anchor="mm",font=ImageFont.truetype(B.FONT,15))
    if "car" in k:
        d.rounded_rectangle((cx-46,cy-85,cx+46,cy-66),9,outline=ink,width=2,fill="#a9cdf0")
        for q in (-1,1): d.line((cx+q*40,cy-66,cx+q*50,cy),fill=ink,width=4); d.ellipse((cx+q*48-16,cy+62,cx+q*48+16,cy+96),fill="#444")
        d.rounded_rectangle((cx-58,cy,cx+58,cy+72),16,outline=ink,width=2,fill="#f6c3bd"); eyes(cx,cy-2,18); d.arc((cx-28,cy+28,cx+28,cy+58),15,165,fill=ink,width=2)
    if "wheel" in k:
        d.rounded_rectangle((cx-10,cy+30,w-12,cy+110),14,outline=ink,width=2,fill="#f6c3bd"); d.text((cx+36,cy+70),"empty seat",fill=ink,anchor="mm",font=ImageFont.truetype(B.FONT,12)); d.ellipse((cx-60,cy-38,cx+10,cy+32),outline=ink,width=6)
    if "paint" in k:
        for q,c in ((-1,"white"),(0,"#d23c22"),(1,"#2f5fc4")): d.rounded_rectangle((cx+q*52-19,cy-30,cx+q*52+19,cy+45),6,outline=ink,width=2,fill=c); d.rectangle((cx+q*52-9,cy-52,cx+q*52+9,cy-30),outline=ink,width=2,fill="#555")
    if "hand" in k:
        d.line((cx+22,cy-6,cx+72,cy-62),fill="#8a5a2b",width=5); d.ellipse((cx+54,cy-88,cx+92,cy-46),outline=ink,width=2,fill="#f1d3bd")
    if "spray" in k:
        for q in range(-2,3): d.line((cx+42,cy+q*13,cx+66,cy+10+q*4),fill="#9ab")
        d.rounded_rectangle((cx+66,cy-8,cx+88,cy+52),5,outline=ink,width=2,fill="#ddd")
    m=x["move"]; red="#e0552b"
    if "ush" in m or "ull" in m:
        a,b=(8,26) if "ush" in m else (26,8)
        for (px,py,sx,sy) in ((0,0,1,1),(w,0,-1,1),(0,h,1,-1),(w,h,-1,-1)):
            p=(px+sx*a,py+sy*a*1.3); q=(px+sx*b,py+sy*b*1.3); d.line((*p,*q),fill=red,width=3)
            ang=math.atan2(q[1]-p[1],q[0]-p[0])
            for s_ in (2.6,-2.6): d.line((*q,q[0]+9*math.cos(ang+s_),q[1]+9*math.sin(ang+s_)),fill=red,width=3)
    elif "Walk" in m or "Settle" in m or "pan" in m:
        d.arc((14,cy+80,w-14,cy+130),0,180,fill=red,width=3); d.line((w-14,cy+105,w-24,cy+116),fill=red,width=3)
    else:
        for q in (-1,1): 
            d.line((cx+q*82,cy-60,cx+q*82,cy+60),fill=red,width=2); d.line((cx+q*82,cy-60,cx+q*68,cy-60),fill=red,width=2); d.line((cx+q*82,cy+60,cx+q*68,cy+60),fill=red,width=2)
    if x["cap"]:
        f=ImageFont.truetype(B.FONT,11); L=textwrap.wrap(x["cap"],24); y=h*x["cap_y"]/H; hh=9*len(L)+5
        d.rounded_rectangle((8,y-hh,w-8,y+hh),6,fill="#333")
        for i,l in enumerate(L): d.text((w/2,y+(i-(len(L)-1)/2)*15),l,fill="white",anchor="mm",font=f)
    d.rectangle((0,0,w-1,h-1),outline=ink,width=2); return im
def board():
    out=F+"/export/storyboard"; os.makedirs(out,exist_ok=True)
    fb=lambda n:ImageFont.truetype(B.FONT,n); fr=lambda n:ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf",n)
    def frames(x):
        r=[]
        for f in (0.02,.97):
            a=load(x,x["a"]+f*(x["b"]-x["a"]) if x["a"] is not None else 0); r.append(Image.fromarray(crop(a,cam(x,f,a.shape[1],a.shape[0]),190)))
        return r
    with ThreadPoolExecutor(3) as ex: fr_=list(ex.map(frames,SHOTS))
    total=sum(map(dur,SHOTS)); col={"HOOK":"#e0552b","1 BEFORE":"#7a6a4f","2 REPAIR":"#23408e","3 REVEAL":"#2e8b57"}
    PW,PH,N=640,520,9; t=0; pages=[]
    for p in range(0,len(SHOTS),N):
        pg=Image.new("RGB",(3*PW+20,70+3*PH),"white"); d=ImageDraw.Draw(pg)
        d.text((20,18),"Cozy Coupe Short: \"Tired eyes, bright eyes\"",fill="#222",font=fb(28)); d.text((3*PW,26),f"{total:.0f} seconds, {len(SHOTS)} shots   page {p//N+1}",fill="#666",font=fr(18),anchor="ra")
        for i,x in enumerate(SHOTS[p:p+N]):
            X,Y=20+(i%3)*PW,70+(i//3)*PH
            d.rectangle((X,Y,X+610,Y+26),fill=col[x["act"]]); d.text((X+8,Y+4),f"{p+i+1}   {x['act']}   {t:.1f}s to {t+dur(x):.1f}s"+("   (wipe in)" if x["trans"]=="wipe" else ""),fill="white",font=fb(15)); t+=dur(x)
            for j,im in enumerate([wire(x)]+fr_[p+i]):
                pg.paste(im,(X+j*205,Y+48)); d.text((X+j*205,Y+30),("Wireframe","Real frame: start","Real frame: end")[j],fill="#666",font=fr(12))
            y=Y+392; sp="" if x["a"] is None else f"  at {x['a']:.1f}-{x['b']:.1f}s"+(f", {x['k']}x" if x["k"]!=1 else "")
            d.text((X,y),f"{x['src']}{sp}",fill="#666",font=fr(13)); d.text((X,y+18),"Camera: "+x["move"],fill="#c0431c",font=fb(14))
            for q,l in enumerate(textwrap.wrap(x["why"],78)): d.text((X,y+38+q*18),l,fill="#222",font=fr(15))
        f=f"{out}/storyboard-page-{p//N+1}.jpg"; pg.save(f,quality=88); pages.append(f)
    print(total,*pages,sep="\n")

# ---------- video ----------
MUSIC, BEAT0 = B.BGM_DIR+"/Musicas Para O Dia a Dia - Café e Leitura.mp3", 7.79   # first beat of the track
OUT = F+"/export/cozy-coupe-short.mp4"
WIPE = 14   # frames
FADE = 6
enc = lambda out: [B.FFMPEG,"-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","pipe:0","-vf",
    "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p","-c:v","libx264","-preset","medium","-crf","17","-color_range","tv","-colorspace","bt709",
    "-color_primaries","bt709","-color_trc","bt709","-video_track_timescale","15360",out]

def starts():
    """Frame number each shot starts at, rounded from the beat grid so it never drifts."""
    r,t=[0],0
    for x in SHOTS: t+=dur(x); r.append(round(t*30))
    return r
def read(x, n):
    w,h,_=B.probe(path(x["src"])); 
    p=subprocess.Popen([B.FFMPEG,"-nostdin","-v","error","-ss",f"{x['a']:.3f}","-i",path(x["src"]),"-an","-vf",f"setpts=(PTS-STARTPTS)/{x['k']},fps=30","-frames:v",str(n),
        "-f","rawvideo","-pix_fmt","rgb24","-"],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE)
    a=None
    for _ in range(n):
        b=p.stdout.read(w*h*3)
        if len(b)==w*h*3:
            a=np.frombuffer(b,np.uint8).reshape(h,w,3)
            if x["rot"]: a=np.rot90(a,-x["rot"]//90)
            a=np.ascontiguousarray(a)
        yield a
    p.stdout.close(); p.wait()
def track(x, n):
    """How far the scene around the target moves, frame by frame (optical flow), so a
    handheld clip can be steadied. Returns target path in fractions, eased."""
    g0=None; P=[]; r=None
    for a in read(x,n):
        g=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY); h,w=g.shape
        f=len(P)/max(1,n-1); t=x["a"]+f*(x["b"]-x["a"]); want=np.array([np.interp(t,[p[0] for p in x["at"]],[p[i] for p in x["at"]]) for i in (1,2)])
        if g0 is None: pos=want.copy()
        else:
            m=np.zeros_like(g); c=(int(pos[0]*w),int(pos[1]*h)); cv2.circle(m,c,int(.24*min(w,h)),255,-1)
            q=cv2.goodFeaturesToTrack(g0,150,.01,7,mask=m)
            if q is not None and len(q)>8:
                q1,s1,_=cv2.calcOpticalFlowPyrLK(g0,g,q,None,winSize=(25,25),maxLevel=3); q2,s2,_=cv2.calcOpticalFlowPyrLK(g,g0,q1,None,winSize=(25,25),maxLevel=3)
                ok=(s1.ravel()==1)&(s2.ravel()==1)&(np.linalg.norm((q-q2).reshape(-1,2),axis=1)<.8)
                if ok.sum()>8: pos=pos+np.median((q1-q).reshape(-1,2)[ok],axis=0)/(w,h)
            pos=pos+(want-pos)*.03     # slow pull back to the hand-placed path, so errors can't build up
        P.append(pos.copy()); g0=g
    P=np.array(P); k=np.exp(-.5*(np.arange(-9,10)/2.0)**2); k/=k.sum()
    return np.stack([np.convolve(np.pad(P[:,i],9,mode="edge"),k,"valid") for i in (0,1)],1)
def disc(r):
    k=np.zeros((2*r+1,)*2,np.float32); cv2.circle(k,(r,r),r,1,-1,cv2.LINE_AA); return k/k.sum()
def soften(o, focus):
    """Light shallow-focus look: sharp inside the oval, disc blur growing outside it, mixed in linear light like a lens."""
    h,w=o.shape[:2]; s=w/540; cx,cy,rx,ry=focus; yy,xx=np.mgrid[0:h,0:w].astype(np.float32)
    d=np.sqrt(((xx/w-cx)/rx)**2+((yy/h-cy)/ry)**2); m=np.clip((d-1)/1.3,0,1); m=3*m*m*(3-2*m)
    a=LIN[o]; half=cv2.resize(a,(540,round(540*h/w)),interpolation=cv2.INTER_AREA); out=a*np.clip(1-m,0,1)[...,None]
    for i,q in enumerate((2,4,6),1):
        out+=cv2.resize(cv2.filter2D(half,-1,disc(q),borderType=cv2.BORDER_REFLECT),(w,h),interpolation=cv2.INTER_LINEAR)*np.clip(1-np.abs(m-i),0,1)[...,None]
    return (255*np.clip(out,0,1)**(1/2.2)).round().astype(np.uint8)
LIN=(np.linspace(0,1,256)**2.2).astype(np.float32)
def frames(x, n):
    ph=x["a"] is None; path_=None if ph else track(x,n) if x.get("steady",True) else None; still=load(x,0) if ph else None
    for i,a in enumerate((still for _ in range(n)) if ph else read(x,n)):
        f=i/max(1,n-1); y=x if path_ is None else {**x,"at":[(0,*path_[i])],}
        box=cam(y,f,a.shape[1],a.shape[0]); o=crop(a,box)
        if not ph: o=relight(o,x["light"]); b=cv2.GaussianBlur(o,(0,0),2.2); o=cv2.addWeighted(o,1.45,b,-.45,0)   # upscaled 720p: light sharpen
        if x["focus"]: o=soften(o,x["focus"])
        yield o
def wrap(d, text, font, max_w):
    if d.textlength(text,font=font)<=max_w: return [text]
    w=text.split(" "); best=min(([" ".join(w[:k])," ".join(w[k:])] for k in range(1,len(w))),key=lambda l:max(d.textlength(q,font=font) for q in l))
    assert max(d.textlength(l,font=font) for l in best)<=max_w,text
    return best
B.wrap=wrap
def runs():
    """Captions as (text, first frame, last frame); shots in a row with the same words share one."""
    S=starts(); r=[]
    for i,x in enumerate(SHOTS):
        if not x["cap"]: continue
        if r and r[-1][0]==x["cap"] and r[-1][2]==S[i]: r[-1][2]=S[i+1]
        else: r.append([x["cap"],S[i],S[i]+round(x["cap_n"]*HB*30) if x["cap_n"] else S[i+1]])
        if x["cap2"]: r.append([x["cap2"],r[-1][2],S[i+1]])
    return r
def render(i, tmp):
    x=SHOTS[i]; S=starts(); n=S[i+1]-S[i]; out=f"{tmp}/s{i:02d}.mp4"; caps=[]
    for j,(c,a,b) in enumerate(runs()):
        if a<S[i+1] and b>S[i]:
            png=f"{tmp}/c{i}-{j}.png"; B.caption_png(c,png,W,True); caps.append((np.array(Image.open(png)).astype(np.float32),a,b))
    prev=None
    if x["trans"]=="wipe":
        m=S[i]-S[i-1]
        for prev in frames(SHOTS[i-1],m): pass
    p=subprocess.Popen(enc(out),stdin=subprocess.PIPE)
    for f,o in enumerate(frames(x,n)):
        if prev is not None and f<WIPE:
            e=(f+1)/WIPE; e=e*e*(3-2*e); c=round(e*(W+20)); o=o.copy(); o[:,c:]=prev[:,c:]; o[:,max(0,c-10):max(0,min(W,c))]=255
        g=S[i]+f
        for im,a,b in caps:
            al=min(1,(g-a+1)/FADE,(b-g)/FADE)
            if al<=0: continue
            h,w=im.shape[:2]; y=x["cap_y"]-h//2+round(10*(1-min(1,(g-a+1)/FADE))); X=(W-w)//2; o=o.copy(); m=im[...,3:]/255*al
            o[y:y+h,X:X+w]=(o[y:y+h,X:X+w]*(1-m)+im[...,:3]*m).astype(np.uint8)
        p.stdin.write(o.tobytes())
    p.stdin.close(); assert p.wait()==0
    return out
def build(only=None):
    tmp=os.environ.get("COUPE_TMP") or "/tmp/coupe"; os.makedirs(tmp,exist_ok=True); cv2.setNumThreads(2)
    todo=only if only is not None else range(len(SHOTS))
    with ThreadPoolExecutor(3) as ex: list(ex.map(lambda i:render(i,tmp),todo))
    S=starts(); total=S[-1]/30; run=lambda *a:B.run([B.FFMPEG,"-nostdin","-v","error","-y",*a])
    open(tmp+"/l.txt","w").writelines(f"file '{tmp}/s{i:02d}.mp4'\n" for i in range(len(SHOTS)))
    # Music first, with the clip's own sound low underneath where it's clean (sanding, spray, dryer).
    inp,g,mix=["-ss",str(BEAT0),"-t",f"{total:.3f}","-i",MUSIC],"[0:a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo[m]","[m]"; n=1
    for i,x in enumerate(SHOTS):
        if not x.get("snd"): continue
        d=(S[i+1]-S[i])/30; inp+=["-ss",str(x["a"]),"-t",f"{d*x['k']:.3f}","-i",path(x["src"])]
        g+=(f";[{n}:a]highpass=f=180,atempo={x['k']},loudnorm=I={x['snd']}:TP=-9,aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{d:.3f},afade=t=in:d=0.12,afade=t=out:st={d-.2:.3f}:d=0.2,"
            f"adelay={round(S[i]/30*1000)}:all=1[a{n}]"); mix+=f"[a{n}]"; n+=1
    g+=f";{mix}amix=inputs={n}:normalize=0:duration=first,alimiter=limit=0.84:level=0,afade=t=in:d=0.15,afade=t=out:st={total-1.6:.2f}:d=1.6[o]"
    run("-f","concat","-safe","0","-i",tmp+"/l.txt","-c","copy",tmp+"/v.mp4"); run(*inp,"-filter_complex",g,"-map","[o]","-t",f"{total:.3f}",tmp+"/a.wav")
    run("-i",tmp+"/v.mp4","-i",tmp+"/a.wav","-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","192k","-movflags","+faststart",OUT)
    B.write_srt(OUT,[dict(start=a/30,end=b/30,caption=c) for c,a,b in runs()]); print(OUT,round(total,2))
if __name__=="__main__":
    if sys.argv[1:]==["board"]: board()
    elif sys.argv[1:2]==["build"]: build([int(v)-1 for v in sys.argv[2:]] or None)
    else: sys.exit(__doc__)
