'use strict';

const Rig = (() => {
  function loadImage(url) {
    return new Promise((resolve,reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error(url));
      img.src = url;
    });
  }

  async function load(name) {
    const dir = 'art/cast/' + name + '/';
    const res = await fetch(dir + 'rig.json');
    if (!res.ok) throw new Error('캐릭터 자료 로드 실패');
    const rig = await res.json();
    const [portrait,lids,speech,grip] = await Promise.all(
      ['portrait','lids','speech','grip'].map(id => loadImage(dir+id+'.webp'))
    );
    return {...rig,name,portrait,lids,speech,grip};
  }

  const clamp = x => Math.max(0,Math.min(1,x));
  function ease(v) { const t=clamp(v);return t*t*(3-2*t); }

  function blinkAt(t) {
    const cycle=t%22.4;
    for (const start of [2.9,7.85,13.9,18.25]) {
      const age=cycle-start;
      if(age<0 || age>.236) continue;
      if(age<.078) return ease(age/.078);
      return 1-ease((age-.100)/.136);
    }
    return 0;
  }

  function tile(ctx,image,box,col,row) {
    ctx.drawImage(image,col*box.w,row*box.h,box.w,box.h,box.x,box.y,box.w,box.h);
  }

  // Rebuild only the hand region when its pose changes. Drawing expressions onto
  // the same registered portrait keeps the eyes, mouth, hair and shoulders together.
  const figure=document.createElement('canvas');
  const ink=figure.getContext('2d');
  let lastRig=null, lastHand=-1, lastEyes=-1, lastMouth=-1;

  function compose(rig,mood,blink,opening,grip) {
    if(lastRig!==rig){
      figure.width=rig.width;figure.height=rig.height;
      ink.drawImage(rig.portrait,0,0);
      lastRig=rig;lastHand=lastEyes=lastMouth=-1;
    }
    const box=rig.hand, count=box.rows*box.cols;
    const handStep=Math.round(clamp(grip)*(count-1)*4);
    if(lastHand!==handStep){
      const unit=handStep/4,lower=Math.floor(unit),mix=unit-lower;
      ink.clearRect(box.x,box.y,box.w,box.h);
      if(handStep===0){
        ink.drawImage(rig.portrait,box.x,box.y,box.w,box.h,box.x,box.y,box.w,box.h);
      } else {
        // Sum premultiplied colors from adjacent grip poses without doubling
        // opacity at the moving sleeve or the outline of the bag.
        ink.save();
        ink.globalCompositeOperation='lighter';
        ink.globalAlpha=1-mix;
        tile(ink,rig.grip,box,lower%box.cols,Math.floor(lower/box.cols));
        if(mix){
          const next=lower+1;ink.globalAlpha=mix;
          tile(ink,rig.grip,box,next%box.cols,Math.floor(next/box.cols));
        }
        ink.restore();
      }
      lastHand=handStep;
    }
    const emotion=Math.round(clamp(mood)*(rig.eyes.rows-1));
    const eye=Math.round(blink*(rig.eyes.cols-1));
    const eyesKey=emotion*rig.eyes.cols+eye;
    if(lastEyes!==eyesKey){
      tile(ink,rig.lids,rig.eyes,eye,emotion);
      lastEyes=eyesKey;
    }
    const mouth=Math.round(opening*(rig.mouth.cols-1));
    const mouthKey=emotion*rig.mouth.cols+mouth;
    if(lastMouth!==mouthKey){
      tile(ink,rig.speech,rig.mouth,mouth,emotion);
      lastMouth=mouthKey;
    }
    return figure;
  }

  function draw(ctx,rig,t,pose) {
    const age=pose.actionAge;
    const curious=pose.action==='curious', surprised=pose.action==='startle';
    const hold=clamp(age/.24)*clamp((1.85-age)/.5);
    const emphasis=(curious||surprised)?ease(hold):0;
    const mood=clamp(pose.tension+emphasis*(curious?.24:.12));
    const blink=pose.motion?blinkAt(t+rig.phase):0;
    const beat=pose.motion&&pose.speaking ? (t+rig.phase)%1.08 : 1.08;
    const syllable=Math.max(0,1-Math.abs(beat-.19)/.15, .68*(1-Math.abs(beat-.54)/.16));
    const action=pose.motion && age>=0 && age<1.2 ? Math.sin(Math.PI*ease(age/1.2)) : 0;
    const nod=pose.action==='greet'||pose.action==='acknowledge' ? action : 0;
    const pull=surprised ? action : 0;
    const offer=pose.action==='handoff' ? action : 0;
    const breath=pose.motion ? Math.sin(t*1.45+rig.phase) : 0;
    const grip=mood+pull*.15+offer*.42+nod*.08;
    const sprite=compose(rig,mood,blink,syllable,grip);
    const scale=pose.height/rig.height;
    const distance=1-.045*mood-.016*pull;
    const angle=rig.side*(Math.sin(mood*Math.PI)*.026+mood*.027+pull*.014)+nod*.004;
    ctx.save();
    // Anchor below the ribs. The face and all of its features share one transform.
    ctx.translate(pose.center,pose.top+scale*1030);
    ctx.scale(scale*distance,scale*distance*(1+breath*.0012-nod*.002));
    ctx.rotate(angle);
    ctx.translate(-rig.width/2,-1030+nod*3.2);
    const tilt=pose.motion?emphasis*rig.side*(curious?.105:surprised?-.048:0):0;
    if(tilt){
      // Ease the head turn into the shoulders; the lower torso stays planted.
      const neck=rig.neckY||420, blend=100;
      for(let bottom=neck-blend; bottom<neck; bottom+=10){
        const top=bottom===neck-blend?0:bottom;
        const end=bottom+10;
        ctx.save();
        ctx.beginPath();ctx.rect(-rig.width,top,rig.width*3,end-top);ctx.clip();
        ctx.translate(rig.width/2,neck);ctx.rotate(tilt*ease((neck-bottom)/blend));ctx.translate(-rig.width/2,-neck);
        ctx.drawImage(sprite,0,0);ctx.restore();
      }
      ctx.drawImage(sprite,0,neck,rig.width,rig.height-neck,0,neck,rig.width,rig.height-neck);
    }else ctx.drawImage(sprite,0,0);
    if(emphasis>.02){
      ctx.save();
      ctx.globalAlpha=emphasis;
      const x=rig.eyes.x+rig.eyes.w+65;
      const y=rig.eyes.y-8-(pose.motion?(1-emphasis)*12:0);
      ctx.translate(x,y);ctx.rotate(curious?.17:-.12);
      ctx.font='bold 68px Georgia, serif';ctx.lineJoin='round';ctx.lineWidth=7;
      ctx.strokeStyle='#473c43';ctx.fillStyle=curious?'#fff5d3':'#ffcf90';
      const glyph=curious?'?':'!';
      ctx.strokeText(glyph,0,0);ctx.fillText(glyph,0,0);ctx.restore();
    }
    ctx.restore();
    return {blink,emotion:mood,grip:clamp(grip)};
  }
  return {loadImage,load,draw};
})();
