import sys,subprocess; sys.dont_write_bytecode=True; sys.path.insert(0,"scripts/video"); import coupe_short as C,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
S=sys.argv[1]; x=C.SHOTS[15]; n=139; w,h=540,960
def disc(r): k=np.zeros((2*r+1,)*2,np.float32); cv2.circle(k,(r,r),r,1,-1,cv2.LINE_AA); return k/k.sum()
yy,xx=np.mgrid[0:h,0:w].astype(np.float32)
# sharp zone: badge plus the painting hand to its right; blur grows smoothly outside it
cx,cy=.60*w,.44*h; d=np.sqrt(((xx-cx)/(.36*w))**2+((yy-cy)/(.15*h))**2); m=np.clip((d-1)/1.5,0,1); m=m*m*(3-2*m)
def lens(a,R):
    lv=[a]+[cv2.filter2D(a,-1,disc(r),borderType=cv2.BORDER_REFLECT) for r in R]; t=m*len(R); o=np.zeros_like(a)
    for i,l in enumerate(lv): o+=l*np.clip(1-np.abs(t-i),0,1)[...,None]
    return o
font=ImageFont.truetype(C.B.FONT,30); lab=[]
for s in ("Now","Light blur","Strong blur"):
    im=Image.new("RGB",(w,60),"#222"); ImageDraw.Draw(im).text((w/2,30),s,fill="white",font=font,anchor="mm"); lab.append(np.array(im))
W3=w*3+20; H3=h+60; out=S+"/focus-blur-test.mp4"
p=subprocess.Popen([C.B.FFMPEG,"-nostdin","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W3}x{H3}","-r","30","-i","pipe:0","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p","-c:v","libx264","-crf","17","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-movflags","+faststart",out],stdin=subprocess.PIPE)
for i,o in enumerate(C.frames(x,n)):
    o=cv2.resize(o,(w,h),interpolation=cv2.INTER_AREA); a=((o/255.)**2.2).astype(np.float32)   # blur in linear light, like a lens
    P=[o]+[(255*np.clip(lens(a,R),0,1)**(1/2.2)).round().astype(np.uint8) for R in ((2,4,6),(4,9,15))]
    f=np.full((H3,W3,3),255,np.uint8)
    for j in range(3): f[:60,j*(w+10):j*(w+10)+w]=lab[j]; f[60:,j*(w+10):j*(w+10)+w]=P[j]
    p.stdin.write(f.tobytes())
    if i==70: Image.fromarray(f).save(S+"/blur.png")
p.stdin.close(); assert p.wait()==0; print(out)
