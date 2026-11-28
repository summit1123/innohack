"""Build the game's expression atlases from registered, full-size portrait artwork.

Run with uv run --with numpy --with opencv-python-headless --with pillow.
Pass --originals DIRECTORY on the first build to import the transparent source PNGs.
Subsequent builds read the shipped portrait.webp for bit-identical patch boundaries.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

CAST_DIR = Path(__file__).resolve().parents[1] / "public/art/cast"
MOODS = 5
BLINKS = 9
MOUTHS = 4

# Eye landmarks run left to right: x, upper lash, lower waterline.
# Upper/lower curves coincide at both corners so they stay pinned during a blink.
CAST = {
    "yunseo": {
        "source": "exec-22e4", "eyes": [
            [(418,250,250),(427,248,251),(436,243,255),(446,239,257),(458,237,257),(468,238,256),(477,244,254),(485,253,253)],
            [(537,251,251),(543,242,251),(552,236,252),(562,233,252),(573,234,252),(584,238,248),(592,242,242),(602,241,241)]],
        "brows": [(459,212),(565,207)], "lips": [(478,334),(490,337),(505,337),(516,339),(533,337),(544,335),(553,332)],
        "hand_box": (65,437,505,1010), "hand": (344,715), "hand_move": (10,-34), "spread": (102,137), "phase": .35, "side": -1,
    },
    "seorin": {
        "source": "exec-da1e", "eyes": [
            [(422,235,235),(433,233,240),(444,228,243),(454,225,244),(464,224,244),(475,228,243),(483,235,242),(487,242,242)],
            [(541,239,239),(548,228,238),(558,222,238),(568,221,238),(578,221,237),(589,225,233),(597,228,228),(602,227,227)]],
        "brows": [(461,203),(568,196)], "lips": [(480,326),(492,329),(507,330),(521,331),(536,329),(549,327),(560,322)],
        "hand_box": (430,657,959,1280), "hand": (637,973), "hand_move": (-17,-43), "spread": (135,149), "phase": 1.8, "side": 1,
    },
    "haejin": {
        "source": "exec-9e2c", "eyes": [
            [(411,233,233),(420,231,235),(430,224,236),(441,221,236),(452,220,235),(462,223,233),(471,228,231),(475,231,231)],
            [(525,226,226),(531,218,225),(541,212,225),(552,209,225),(563,208,223),(573,211,219),(580,214,214),(590,212,212)]],
        "brows": [(442,196),(554,185)], "lips": [(473,324),(486,325),(501,324),(516,324),(532,321),(543,319),(551,316)],
        "hand_box": (420,672,942,1270), "hand": (628,1058), "hand_move": (-10,-22), "spread": (140,157), "phase": 2.7, "side": 1,
    },
    "daon": {
        "source": "exec-4144577c", "eyes": [
            [(388,317,317),(397,316,324),(405,312,333),(416,309,341),(428,308,345),(441,308,344),(455,311,342),(469,315,338),(480,323,327),(485,325,325)],
            [(544,321,321),(550,311,327),(558,304,333),(570,298,335),(583,294,336),(596,294,336),(608,295,330),(621,298,317),(632,300,302),(636,299,299)]],
        "brows": [(434,270),(579,258)], "lips": [(493,404),(500,407),(510,409),(521,410),(532,407),(543,403),(551,398)],
        "eye_box": (355,222,666,365), "mouth_box": (458,368,583,441), "neck_y": 508,
        # Outside skin, lower lash edge, lower lid, and outer skin of each cel eye.
        "cel_lids": [
            [(373,304,305,305,306),(382,304,312,312,314),(395,295,320,324,330),
             (406,289,314,336,344),(417,290,311,343,353),(431,292,310,347,356),
             (443,295,310,347,355),(456,299,313,344,350),(469,305,318,339,344),
             (479,315,323,333,337),(485,323,325,325,326)],
            [(544,316,322,322,323),(552,305,314,331,334),(563,294,306,334,338),
             (574,286,302,336,341),(586,281,298,337,342),(599,276,296,337,344),
             (608,276,295,333,342),(619,272,297,324,330),(631,281,302,309,315),
             (642,288,297,297,300),(653,286,288,288,289)]],
        "hand_box": (72,475,287,851), "hand": (169,608), "hand_move": (11,-18), "spread": (64,105),
        "phase": 1.05, "side": -1,
    },
}
EYE_BOX = (376,150,626,285)
MOUTH_BOX = (431,282,598,376)


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t*t*(3-2*t)


def grid(box):
    x0,y0,x1,y1 = box
    y,x = np.mgrid[y0:y1,x0:x1].astype(np.float32)
    return x,y


def bell(x,y,cx,cy,sx,sy):
    return np.exp(-.5*(((x-cx)/sx)**2+((y-cy)/sy)**2))


def edge_weight(x,y,box):
    l,t,r,b=box
    return smooth(np.minimum.reduce([x-l,y-t,r-1-x,b-1-y])/10)


def sample(image,x,y):
    return cv2.remap(image,x.astype(np.float32),y.astype(np.float32),cv2.INTER_LINEAR)


def eyelids(image,actor,blink,mood):
    box=actor.get("eye_box", EYE_BOX)
    x,y=grid(box)
    # Evaluate the brow warp on the entire connected patch, including forehead and skin.
    xx,yy=x.copy(),y.copy()
    for i,(cx,cy) in enumerate(actor["brows"]):
        side=1 if i==0 else -1
        inner=bell(x,y,cx+side*14,cy,22,15)
        outer=bell(x,y,cx-side*17,cy,17,14)
        edge=edge_weight(x,y,box)
        # One raised brow when questioning; both inner ends draw down at high suspicion.
        questioning=np.sin(mood*np.pi)
        yy-=(questioning*(-10 if i==0 else 2)*inner + mood**2*(12*inner-5*outer))*edge
        xx-=side*5.5*mood*inner*edge
    source_y=yy.copy()
    if "cel_lids" in actor:
        # Move the upper ink contour as a band. Growing a cel eyelid by scaling
        # its black lashes together with skin produces vertical black streaks.
        for points in actor["cel_lids"]:
            px,skin,lash,lid,cheek=np.array(points).T
            skin,lash,lid,cheek=[np.interp(xx,px,curve) for curve in (skin,lash,lid,cheek)]
            closure=blink+(1-blink)*mood*.17
            gap=lid-lash
            edge=lash+gap*closure*.90
            low=lid-gap*closure*.10
            ink_scale=1-.66*closure
            cap=edge-(lash-skin)*ink_scale
            anchor=skin-3
            upper_skin=anchor+(yy-anchor)*(skin-anchor)/np.maximum(.1,cap-anchor)
            upper_ink=lash+(yy-edge)/ink_scale
            # An open, unoccluded iris keeps its original shape.
            below=lid+(yy-low)*(cheek-lid)/np.maximum(.1,cheek-low)
            remap=np.where(yy<cap,upper_skin,np.where(yy<=edge,upper_ink,np.where(yy>=low,below,yy)))
            inside=(xx>=px[0])&(xx<=px[-1])&(yy>=anchor)&(yy<=cheek)
            source_y=np.where(inside,remap,source_y)
        return sample(image,xx,source_y)
    for points in actor["eyes"]:
        px,upper,lower=np.array(points).T
        top=np.interp(xx,px,upper)
        bottom=np.interp(xx,px,lower)
        span=np.maximum(0,bottom-top)
        closure=blink+(1-blink)*mood*.34
        meet=bottom-span*.13
        upper_edge=top+closure*(meet-top)
        lower_edge=bottom-closure*(bottom-meet)
        # Move skin and lashes across the eye. Exposed iris and sclera use their
        # original coordinates. The outer brow area and the tear duct stay still.
        upper_shift=(upper_edge-top)*smooth((yy-(top-20))/(upper_edge-top+14))
        lower_shift=(bottom-lower_edge)*smooth(((bottom+12)-yy)/(bottom-lower_edge+9))
        inside=(xx>=px[0]) & (xx<=px[-1])
        source_y=np.where(inside & (yy<=upper_edge),yy-upper_shift,source_y)
        source_y=np.where(inside & (yy>upper_edge) & (yy>=lower_edge),yy+lower_shift,source_y)
    return sample(image,xx,source_y)


def lips(image,actor,opening,mood):
    box=actor.get("mouth_box", MOUTH_BOX)
    x,y=grid(box)
    px,py=np.array(actor["lips"]).T
    # Lower the corners together with the surrounding skin to relax the smile.
    corners=bell(x,y,px[0],py[0],13,13)+bell(x,y,px[-1],py[-1],13,13)
    asymmetry=3*np.sin(mood*np.pi)*bell(x,y,px[-1],py[-1],13,12)
    yy=y-(12*mood*corners+asymmetry)*edge_weight(x,y,box)
    seam=np.interp(x,px,py)
    u=np.clip((x-px[0])/(px[-1]-px[0]),0,1)
    gap=np.maximum(0,np.sin(np.pi*u))**1.6*(1-mood*.25)*opening*3.5
    up,down=seam-gap*.22,seam+gap*.78
    source_y=np.where(yy<up, yy+(seam-up)*smooth((yy-(seam-10))/9),
                      yy-(down-seam)*smooth(((seam+14)-yy)/12))
    patch=sample(image,x,source_y)
    interior=np.clip(np.minimum(yy-up,down-yy)+.35,0,1)*(gap>.3)
    ink=sample(image,x,np.broadcast_to(seam,x.shape))[:,:,:3].astype(float)*[.60,.49,.54]
    patch[:,:,:3]=np.round(patch[:,:,:3]*(1-interior[:,:,None])+ink*interior[:,:,None]).astype(np.uint8)
    return patch


def grip(image,actor,amount):
    box=actor["hand_box"]
    x,y=grid(box)
    weight=bell(x,y,*actor["hand"],*actor["spread"])*edge_weight(x,y,box)*amount
    dx,dy=actor["hand_move"]
    return sample(image,x-dx*weight,y-dy*weight)


def atlas(dest,name,box,rows,cols,frame):
    x,y,r,b=box
    w,h=r-x,b-y
    atlas_image=Image.new("RGBA",(w*cols,h*rows))
    for row in range(rows):
        for col in range(cols):
            atlas_image.paste(Image.fromarray(frame(row,col)),(w*col,h*row))
    if name == "grip":
        atlas_image.save(dest/(name+".webp"),quality=94,method=5,exact=True)
    else:
        atlas_image.save(dest/(name+".webp"),lossless=True,method=5)
    return dict(x=x,y=y,w=w,h=h,rows=rows,cols=cols)


def build(name,actor,originals):
    dest=CAST_DIR/name
    portrait=dest/"portrait.webp"
    if originals:
        source=next(originals.glob(actor["source"]+"*.png"))
        Image.open(source).convert('RGBA').save(portrait,quality=95,method=6,exact=True)
    image=np.array(Image.open(portrait).convert("RGBA"))
    assert image.shape==(1536,1024,4)
    eyes=atlas(dest,"lids",actor.get("eye_box",EYE_BOX),MOODS,BLINKS,
               lambda m,b:eyelids(image,actor,b/(BLINKS-1),m/(MOODS-1)))
    mouth=atlas(dest,"speech",actor.get("mouth_box",MOUTH_BOX),MOODS,MOUTHS,
                lambda m,o:lips(image,actor,o/(MOUTHS-1),m/(MOODS-1)))
    hand=atlas(dest,"grip",actor["hand_box"],3,3,lambda row,col:grip(image,actor,(3*row+col)/8))
    rig=dict(width=1024,height=1536,phase=actor["phase"],side=actor["side"],eyes=eyes,mouth=mouth,hand=hand)
    if "neck_y" in actor:
        rig["neckY"]=actor["neck_y"]
    (dest/"rig.json").write_text(json.dumps(rig,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals",type=Path)
    parser.add_argument("--actor",choices=CAST)
    args=parser.parse_args()
    for name,actor in CAST.items():
        if args.actor is None or args.actor==name:
            build(name,actor,args.originals)
