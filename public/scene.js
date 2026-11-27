'use strict';
const $ = id => document.getElementById(id);
const game = $('game'), panel = $('panel'), canvas = $('stage'), ctx = canvas.getContext('2d');
const cast = {
  yunseo:{name:'윤서',bio:'“창가에 책상이 들어갈까요? 줄자는 제가 가져갈게요.”'},
  seorin:{name:'서린',bio:'“정류장에서 직접 걸어갈게요. 골목 입구에서 봬요.”'},
  haejin:{name:'해진'}
};
const s={screen:'title',mode:'guide',actor:'yunseo',session:'',log:[],question:'',draft:'',busy:false,error:'',expired:false};
const refs={},backdrops={},reduction=matchMedia('(prefers-reduced-motion: reduce)');
let clock=0,previous=0,speakUntil=0,currentTension=0,toastTimer=0,lastPaint=-1;
let action='idle',actionStarted=0,displayedLevel=0;
const esc=val=>String(val).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const button=(id,label,style='primary')=>'<button type="button" class="'+style+'" data-action="'+id+'">'+label+'</button>';
const onstage=()=>s.screen==='title'?'yunseo':s.actor;
const centerLayout=()=>['chat','decision'].includes(s.screen);
const background=()=>['title','pick'].includes(s.screen)?'street':'room';
const lastTurn=()=>s.log[s.log.length-1];
const suspicion=()=>lastTurn()?.suspicion||0;
const isTenant=()=>s.mode==='tenant';
const role=()=>isTenant()?'세입자':'사기 조직 신입';
function talk(line) {speakUntil=clock+Math.max(1,Math.min(4.8,line.length*.09));}
function paint(dt=0) {
  clock+=dt;
  const w=canvas.clientWidth,h=canvas.clientHeight;
  if (!w || !h) return;
  const d=Math.min(window.devicePixelRatio||1,1.6);
  if(canvas.width!==Math.round(w*d)||canvas.height!==Math.round(h*d)){canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);}
  ctx.setTransform(canvas.width/w,0,0,canvas.height/h,0,0);
  const bg=backdrops[background()];
  if(bg){const scale=Math.max(w/bg.width,h/bg.height);ctx.drawImage(bg,(w-bg.width*scale)/2,(h-bg.height*scale)*.48,bg.width*scale,bg.height*scale);}
  else ctx.clearRect(0,0,w,h);
  const rig=refs[onstage()]; if(!rig)return;
  const mobile=w<=h, short=h<540&&!mobile, centered=centerLayout();
  const inConsultation=['chat','decision','end'].includes(s.screen);
  const tension=inConsultation ? suspicion()/2 : 0;
  currentTension+= (tension-currentTension)*(reduction.matches?1:1-Math.exp(-dt*5));
  const center=w*(mobile?.52:short&&s.screen==='end'?.75:centered?.53:.692);
  const height=Math.min(h*(mobile?1.18:short?1.58:1.40),w*(mobile?2.42:2.8));
  const top=h*(mobile?.061:short?.015:.053);
  const speaking = clock < speakUntil;
  Rig.draw(ctx,rig,clock,{
    center,height,top,tension:currentTension,motion:!reduction.matches,speaking,
    action,actionAge:clock-actionStarted
  });
}
function tick(ts) {
  if(ts-lastPaint>=32 || lastPaint<0){const dt=previous?Math.min((ts-previous)/1000,.1):0;previous=ts;lastPaint=ts;paint(dt);}
  requestAnimationFrame(tick);
}
function goto(screen){
  const oldPlace=background();
  s.screen=screen;s.error='';game.dataset.scene=screen;
  action=screen==='chat'&&!lastTurn()?'greet':lastTurn()?.raised?'reconsider':lastTurn()?'acknowledge':'idle';
  actionStarted=clock;speakUntil=clock;
  render();
  if(screen==='chat'||screen==='decision')talk(s.question);
  if(oldPlace!==background()&&!reduction.matches)canvas.animate([{filter:'brightness(.76)'},{filter:'brightness(1)'}],{duration:320});
}
function reset(){
  s.session='';s.log=[];s.question='';s.draft='';s.expired=false;
  displayedLevel=0;currentTension=0;
}
function notify(msg){$('toast').textContent=msg;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').textContent='',3000);}
function issue(){return '<p class="notice" role="status">'+esc(s.error)+'</p>';}
function meter(){
  const n=suspicion(),changed=n>displayedLevel,previousLevel=displayedLevel;
  displayedLevel=n;
  const label=isTenant()?'나의 의심':cast[s.actor].name+'의 의심';
  const level=['평온','주의','강한 경계'][n];
  return '<div class="trust-meter level-'+n+(changed?' rise':'')+'" role="progressbar" aria-label="'+label+'" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+n*50+'" aria-valuetext="'+level+', '+n*50+'%"><span>'+label+' <b>'+n*50+'%</b></span><span class="meter-track"><i style="--from:'+previousLevel*50+'%;width:'+n*50+'%"></i></span></div>';
}
const endingNames={stopped:'손님이 발길을 돌렸다',held:'오늘은 계약을 미뤘다',signed:'계약을 진행했다',finished:'302호 방문을 마쳤다'};
function conversation(){
  const last=lastTurn(),finished=s.screen==='decision';
  const where=isTenant()?'302호 · 방을 보러 온 날':'302호 · 손님과의 상담';
  const controls=finished?'<div class="actions">'+button('recap',last.ending==='signed'?'만기일 기록 보기 →':'상담 돌아보기 →')+'</div>':
    '<form class="entry" id="reply-form"><textarea id="reply" aria-label="내 대사" maxlength="400" rows="1" placeholder="'+(isTenant()?'집을 보러 온 내가 해진에게…':cast[s.actor].name+'에게 할 말을 입력하세요')+'"></textarea><button id="send" class="primary" '+(s.busy?'disabled':'')+'>'+(s.busy?'답장 중…':'보내기')+'</button></form>'+
    (s.expired?button('again','다시 방문하기','text-btn'):'');
  return '<section class="dialogue"><div class="meta"><b class="name">'+cast[s.actor].name+'</b><span class="where">'+where+'</span>'+meter()+'</div>'+
    (last?'<p class="last-said"><span>나</span> '+esc(last.answer)+'</p>':'')+
    '<p class="line" aria-live="polite">'+esc(s.question)+'</p>'+controls+issue()+'</section>';
}
function recap(){
  const outcome=lastTurn().ending;
  const lesson=outcome==='signed'?'이 가상 사건에서 집주인은 만기일에 보증금을 돌려주지 못했다. 방문 당시 알 수 있었던 것은 희망 매매가와 보증금의 차이였다.':
    '전단의 1억 원은 집주인이 받고 싶은 가격이다. 보증금이 2천만 원 높다는 사실을 발견했다면 실제 거래 가격과 내 보증금보다 앞선 권리를 확인할 차례다.';
  return '<section class="end"><p class="kicker">'+role()+' · 302호</p><h1>'+endingNames[outcome]+'</h1><p class="lesson">'+lesson+'</p><details><summary>나눈 대화</summary><ul><li>'+cast[s.actor].name+' · '+esc(s.log[0].question)+'</li>'+s.log.map(r=>'<li><p>나 · '+esc(r.answer)+'</p><b>'+cast[s.actor].name+'</b> · '+esc(r.reply)+'</li>').join('')+'</ul></details><div class="actions">'+button('again','다시 대화하기')+button('home','시점 다시 고르기','secondary')+'</div>'+issue()+'</section>';
}
function render(){
  $('home').hidden=s.screen==='title';$('home').disabled=s.busy;
  $('flyer').hidden=!['chat','decision'].includes(s.screen);
  let html;
  switch(s.screen){
    case 'title':
      html='<section class="splash"><p class="kicker">부산 남구 · 전세사기 심리 시뮬레이션</p><h1>계약 전,<br> 읽음.</h1><p class="synopsis">창가에 붙은 작은 전단 한 장.<br>같은 방을 두 사람의 입장에서 만난다.</p><div class="start-modes">'+button('guide','사기꾼으로 전세사기 배우기')+button('tenant','사기 당하기','secondary')+'</div>'+issue()+'</section>';break;
    case 'pick':
      html='<section class="select"><p class="kicker">302호 방문 예약</p><h1>누구에게 사기칠까?</h1><div class="choices">'+['yunseo','seorin'].map(id=>'<button class="choice" data-actor="'+id+'" aria-pressed="'+(id===s.actor)+'"><img alt="" src="art/cast/'+id+'/face.webp">'+cast[id].name+'</button>').join('')+'</div><p class="bio">'+cast[s.actor].bio+'</p>'+button('start',cast[s.actor].name+' 만나기 →')+issue()+'</section>';break;
    case 'chat':case 'decision':html=conversation();break;
    case 'end':html=recap();break;
  }
  panel.innerHTML=html;
  if(s.screen==='chat'){
    $('reply').value=s.draft;
    $('reply').disabled=s.busy||s.expired;$('send').disabled=s.busy||s.expired||!s.draft.trim();
  }else if(s.busy){panel.querySelectorAll('button').forEach(b=>b.disabled=true);}
  paint();
}
async function post(path,data){
  let response;
  try{response=await fetch('/api/episode/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});}
  catch{throw Error('게임 서버에 연결하지 못했어요. 다시 보내 주세요.');}
  const result=await response.json();
  if(!response.ok){const e=Error(result.error||'다시 시도해 주세요.');e.status=response.status;throw e;}
  return result;
}
async function start(mode,actor){
  if(s.busy)return;
  s.busy=true;s.error='';render();
  try{
    const data=await post('start',{mode,actor});
    reset();s.mode=data.mode;s.actor=data.actor;s.session=data.session;s.question=data.question;
    s.busy=false;goto('chat');
  }catch(e){s.busy=false;s.error=e.message;render();}
}
async function send(){
  if(s.busy||s.expired||!s.draft.trim())return;
  const typing=document.activeElement===$('reply');
  s.busy=true;s.error='';render();
  try{
    const r=await post('turn',{session:s.session,turn:s.log.length+1,answer:s.draft.trim()});
    s.log.push(r);s.draft='';s.question=r.reply;s.busy=false;goto(r.ending?'decision':'chat');
  }catch(e){s.busy=false;s.expired=e.status===410;s.error=e.message;render();}
  if(typing&&s.screen==='chat'&&!s.expired)$('reply').focus({preventScroll:true});
}
function home(){if(s.busy)return;reset();s.mode='guide';s.actor='yunseo';goto('title');}
$('home').onclick=home;
panel.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b||b.disabled||s.busy)return;
  if(b.dataset.actor){s.actor=b.dataset.actor;render();return;}
  switch(b.dataset.action){
    case 'guide':case 'tenant':
      if(startWithMusic&&bgm.paused)playMusic();
      if(b.dataset.action==='tenant'){start('tenant','haejin');}
      else{reset();s.mode='guide';s.actor='yunseo';goto('pick');}
      break;
    case 'start':case 'again':start(s.mode,s.actor);break;
    case 'recap':goto('end');break;
    case 'home':home();break;
  }
});
panel.addEventListener('input',e=>{if(e.target.id==='reply'){s.draft=e.target.value;$('send').disabled=!s.draft.trim();}});
panel.addEventListener('submit',e=>{e.preventDefault();send();});
panel.addEventListener('keydown',e=>{if(e.target.id==='reply'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();send();}});
$('flyer').onclick=()=>$('paper').showModal();
$('close-paper').onclick=()=>$('paper').close();
$('paper').addEventListener('click',e=>{if(e.target!==$('paper'))return;const r=$('paper').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('paper').close();});
async function fullscreen(){try{
  if(document.fullscreenElement)await document.exitFullscreen();
  else if(game.requestFullscreen)await game.requestFullscreen();
  else notify('이 브라우저에서는 창 크기에 맞춰 표시돼요.');
}catch{notify('이 브라우저에서는 창 크기에 맞춰 표시돼요.');}}
$('full').onclick=fullscreen;
document.addEventListener('fullscreenchange',()=>{const on=Boolean(document.fullscreenElement);$('full').setAttribute('aria-pressed',on);$('full').setAttribute('aria-label',on?'전체화면 끄기':'전체화면 켜기');paint();});
document.addEventListener('keydown',e=>{if(e.target.matches('textarea,input')||$('paper').open||e.ctrlKey||e.metaKey||e.altKey||e.repeat)return;if(e.key.toLowerCase()==='f')fullscreen();});
const bgm=$('bgm');
bgm.volume=.32;
let startWithMusic=true;
try { startWithMusic=localStorage.getItem('jeonse-bgm')!=='off'; } catch {}
function updateAudio(){
  const on=!bgm.paused;
  $('music').setAttribute('aria-pressed',String(on));
  $('music').setAttribute('aria-label',on?'배경음악 끄기':'배경음악 켜기');
}
async function playMusic(){
  try{await bgm.play();}catch(e){if(e.name!=='AbortError')notify('음표를 눌러 배경음악을 재생해 주세요.');}
}
bgm.addEventListener('play',updateAudio);
bgm.addEventListener('pause',updateAudio);
$('music').onclick=()=>{
  startWithMusic=bgm.paused;
  try { localStorage.setItem('jeonse-bgm',startWithMusic?'on':'off'); } catch {}
  if(startWithMusic)playMusic();else bgm.pause();
};
window.render_game_to_text=()=>JSON.stringify({scene:s.screen,mode:s.mode,actor:onstage(),location:background(),turn:s.log.length,suspicion:suspicion(),question:s.question,ending:lastTurn()?.ending,flyer:!$('flyer').hidden,dialog:$('paper').open,musicPlaying:!bgm.paused,visible:panel.innerText.slice(0,660),coordinates:'origin top left; x right; y down'});
window.advanceTime=ms=>paint(Math.max(0,ms)/1000);
render();
Promise.all([
  ...Object.keys(cast).map(async id=>{refs[id]=await Rig.load(id);paint();}),
  ...['street','room'].map(async id=>{backdrops[id]=await Rig.loadImage('art/'+id+'.webp');paint();})
]).catch(()=>notify('일부 원화를 불러오지 못했어요. 새로고침해 주세요.'));
requestAnimationFrame(tick);
