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
        "source": "exec-60509ce0", "eyes": [
            [(385,335,335),(395,331,335),(405,321,337),(414,310,341),(425,301,345),(435,296,343),(446,294,340),(457,296,336),(467,298,333),(474,305,331),(477,314,324),(480,319,319)],
            [(551,292,292),(556,286,300),(563,280,308),(569,277,315),(578,274,317),(590,272,318),(602,274,319),(613,278,318),(623,284,314),(632,289,308),(641,293,299),(650,294,294)]],
        "brows": [(430,242),(573,220)], "lips": [(504,396),(513,399),(523,400),(534,400),(546,398),(555,394),(565,388)],
        "eye_box": (365,185,674,359), "mouth_box": (480,365,589,429),
        "hand_box": (529,959,856,1242), "hand": (677,1119), "hand_move": (-8,-14), "spread": (76,83),
        "head_split": [(0,493),(395,493),(445,482),(478,480),(487,476),(488,449),(503,453),(527,461),(541,464),(548,463),(557,459),(575,446),(591,434),(599,428),(596,471),(596,482),(621,483),(683,492),(1024,492)],
        "blink_source": "daon-blink.webp",
        "closed_lashes": [[335,331,331,330,327,324,322,319,318,319,320,321],
                          [318,316,313,311,309,307,307,309,310,310,307,302]], "neck_columns": (488,597), "hair_tips": (394,657,326), "face_crop": (233,0,775,542),
        "neck_pivot": (542,490), "hair_pivot": (521,294),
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


def illustrated_eyelids(image,actor,xx,yy,closure):
    # Keep the irises still as the hand-registered lid painting moves over
    # them. Sampling the skin above these large eyes would stretch the fringe.
    out=sample(image,xx,yy).astype(float)
    if not closure:
        return out.astype(np.uint8)
    x0,y0,_,_=actor["eye_box"]
    closed=actor["closed_patch"]
    painted=sample(closed,xx-x0,yy-y0)
    for points,closed_lash in zip(actor["eyes"],actor["closed_lashes"]):
        px,upper,lower=np.array(points).T
        top=np.interp(xx,px,upper)
        bottom=np.interp(xx,px,lower)
        shut=np.interp(xx,px,closed_lash)
        lid=top+(shut-top)*closure
        rim=bottom+(shut-bottom)*closure
        area=(smooth((xx-px[0]+10)/8)*smooth((px[-1]+12-xx)/8)*
              smooth((yy-top+21)/9)*smooth((bottom+14-yy)/7))
        upper_y=yy+(shut-lid)*smooth((yy-top+20)/np.maximum(1,lid-top+20))
        upper_paint=sample(closed,xx-x0,upper_y-y0)
        lower_y=yy+(bottom-rim)*smooth((bottom+13-yy)/np.maximum(1,bottom-rim+13))
        lower_paint=sample(image,xx,lower_y)
        for paint,coverage in ((lower_paint,smooth((yy-rim+1)/3)),
                               (upper_paint,smooth((lid+3-yy)/3))):
            mix=(area*coverage*smooth(closure/.18))[:,:,None]
            out=out*(1-mix)+paint*mix
        mix=(area*smooth((closure-.65)/.35))[:,:,None]
        out=out*(1-mix)+painted*mix
    return np.rint(out).astype(np.uint8)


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
    if "closed_patch" in actor:
        return illustrated_eyelids(image,actor,xx,yy,blink+(1-blink)*mood*.22)
    source_y=yy.copy()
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


def build_parts(dest, image, actor):
    # Trace the two sides of the neck and the underside of the chin on the source.
    # The body extends behind the jaw so turning the head never opens a gap.
    h,w=image.shape[:2]
    x=np.arange(w)
    y=np.arange(h)[:,None]
    split=np.rint(np.interp(x,*np.asarray(actor["head_split"]).T)).astype(int)
    head=image.copy()
    head[:,:,3]=np.where(y<=split,head[:,:,3],0)
    torso=image.copy()
    torso[:,:,3]=np.where(y>split,torso[:,:,3],0)
    for col in range(*actor["neck_columns"]):
        start=split[col]-16
        torso[start:split[col]+1,col]=image[split[col]+6,col]
    # Register the loose ends of the bob under the crown with a narrow overlap
    # in the opaque strands. They can lag the head without moving the face.
    left,right,top=actor["hair_tips"]
    tips=(((x<left)|(x>right)) & (y>top)).astype(np.uint8)*255
    tips=cv2.GaussianBlur(tips,(0,0),4)
    hair=head.copy()
    hair[:,:,3]=head[:,:,3].astype(float)*cv2.dilate(tips,np.ones((9,9),np.uint8))/255
    head[:,:,3]=head[:,:,3].astype(float)*(255-tips)/255
    parts={}
    for name,layer in (("head",head),("hair",hair),("torso",torso)):
        sprite=Image.fromarray(layer)
        box=sprite.getchannel("A").getbbox()
        encoding = {"quality": 97, "method": 6} if name == "torso" else {"lossless": True, "method": 5}
        sprite.crop(box).save(dest/(name+".webp"), **encoding)
        parts[name]=dict(x=box[0],y=box[1])
    Image.fromarray(image).crop(actor["face_crop"]).resize((256,256),Image.Resampling.LANCZOS).save(dest/"face.webp",quality=93)
    return dict(parts=parts,neckPivot=actor["neck_pivot"],hairPivot=actor["hair_pivot"])


def build(name,actor,originals):
    dest=CAST_DIR/name
    portrait=dest/"portrait.webp"
    if originals:
        source=next(originals.glob(actor["source"]+"*.png"))
        Image.open(source).convert('RGBA').save(portrait,quality=95,method=6,exact=True)
    image=np.array(Image.open(portrait).convert("RGBA"))
    assert image.shape==(1536,1024,4)
    if "blink_source" in actor:
        patch=Path(__file__).with_name(actor["blink_source"])
        actor={**actor,"closed_patch":np.array(Image.open(patch).convert("RGBA"))}
    eyes=atlas(dest,"lids",actor.get("eye_box",EYE_BOX),MOODS,BLINKS,
               lambda m,b:eyelids(image,actor,b/(BLINKS-1),m/(MOODS-1)))
    mouth=atlas(dest,"speech",actor.get("mouth_box",MOUTH_BOX),MOODS,MOUTHS,
                lambda m,o:lips(image,actor,o/(MOUTHS-1),m/(MOODS-1)))
    hand=atlas(dest,"grip",actor["hand_box"],3,3,lambda row,col:grip(image,actor,(3*row+col)/8))
    rig=dict(width=1024,height=1536,phase=actor["phase"],side=actor["side"],eyes=eyes,mouth=mouth,hand=hand)
    if "head_split" in actor:
        rig.update(build_parts(dest,image,actor))
    (dest/"rig.json").write_text(json.dumps(rig,indent=2)+"\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals",type=Path)
    parser.add_argument("--actor",choices=CAST)
    args=parser.parse_args()
    for name,actor in CAST.items():
        if args.actor is None or args.actor==name:
            build(name,actor,args.originals)
