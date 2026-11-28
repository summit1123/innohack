'use strict';
const $ = id => document.getElementById(id);
const game = $('game'), panel = $('panel'), canvas = $('stage'), ctx = canvas.getContext('2d');
const cast = {
  yunseo:{name:'윤서',bio:'“처음 구하는 제 집이라 그런지, 입구에서부터 좀 떨리네요.”'},
  seorin:{name:'서린',bio:'“정류장에서 직접 걸어갈게요. 골목 입구에서 봬요.”'},
  daon:{name:'다온',bio:'“이 골목은 그려 봤어요. 여기서 살게 될 줄은 몰랐지만요.”'},
  haejin:{name:'해진'}
};
const stories={
  yunseo:{id:'underwater',title:'깡통전세', quote:'“제 첫 집이에요. 창가에 붙은 전단도 이 방 거예요?”'},
  seorin:{id:'mortgage',title:'선순위 근저당', quote:'“수첩엔 적어 왔어요. 그런데 은행이 먼저라면요?”'},
  daon:{id:'proxy',title:'대리인과 위임장', quote:'“발령이 코앞이긴 한데… 집주인하고 통화는 해 봐야죠?”'}
};
const signedReviews={
  underwater:{
    heading:'집을 팔아도 윤서의 보증금이 모자란다면?',
    clue:'창가 전단의 1억 원은 집주인의 매매 희망가예요. 계약한 보증금은 그보다 높은 1억 2천만 원이에요.',
    risk:'집주인이 돈을 돌려주지 못하면 집을 팔아도 보증금이 부족할 수 있어요. 전단만으로 실제 손실액을 정할 수는 없어요.',
    check:'근처 비슷한 집이 실제로 얼마에 팔렸는지 보고, 등기부에서 내 보증금보다 앞선 권리를 확인해요.',
    source:'https://m.khug.or.kr/jeonse/web/s03/s030104.jsp', sourceTitle:'HUG · 집값 확인하기',
    reflection:'“그날 창가에서 본 건 집주인이 받고 싶은 가격이었어요. 실제로 팔린 가격도 찾아볼걸요.”'
  },
  mortgage:{
    heading:'서린보다 은행이 먼저 돈을 받는다면?',
    clue:'등기부에 적힌 은행 담보 한도 1억 원에 보증금 1억 원을 더하면, 추정 집값 1억 5천만 원을 넘어요.',
    risk:'집이 경매로 넘어가면 먼저 설정된 근저당 때문에 은행에 먼저 배당되고, 서린 몫이 부족할 수 있어요. 담보 한도와 실제 남은 빚은 다를 수 있어요.',
    check:'남은 대출액을 확인하고 잔금일 말소를 계약 조건에 적어요. 상환 약속이 지켜졌는지 등기부에서 말소까지 확인해요.',
    source:'https://www.khug.or.kr/jeonse/web/s03/s030105.jsp', sourceTitle:'HUG · 등기부 읽기',
    reflection:'“‘곧 갚겠다’는 말은 수첩에 남았는데, 은행 근저당이 정말 지워졌는지는 확인하지 못했어요.”'
  },
  proxy:{
    heading:'다온의 보증금을 받을 권한은 누구에게 있었을까?',
    clue:'위임장에는 소유자 인감이 없고 증빙도 빠져 있어요. 보증금 1억 1천만 원을 받을 계좌에는 대리인 이름이 적혀 있어요.',
    risk:'계약을 대신할 권한과 돈을 받을 권한은 별개예요. 수령 권한이 없는 사람에게 보내면 집주인에게 보증금을 지급했는지 다툼이 생길 수 있어요.',
    check:'위임장과 본인 증빙을 대조하고 집주인에게 직접 계약 조건과 수령인을 확인해요. 확인될 때까지 송금은 멈춰요.',
    source:'https://m.khug.or.kr/jeonse/web/s03/s030203.jsp', sourceTitle:'HUG · 대리인 확인하기',
    reflection:'“집주인이 계약을 맡겼다는 말만 들었어요. 제 보증금을 누가 받아도 되는지는 따로 물어볼걸요.”'
  }
};
const clearedVisits=new Set();
function clearKey(id){
  // Yunseo's original guide clear already required a signature.
  if(s.mode==='guide' && id==='yunseo')return 'jeonse.guide-clear.v1.yunseo';
  return 'jeonse.clear.v2.'+s.mode+'.'+id;
}
function isCleared(id){
  const key=clearKey(id);
  try{if(localStorage.getItem(key)==='1')clearedVisits.add(key);}catch{}
  return clearedVisits.has(key);
}
function saveClear(id){
  const key=clearKey(id);
  clearedVisits.add(key);
  try{localStorage.setItem(key,'1');}catch{}
}
const offerLine='그럼 계약할까요?';
const s={screen:'title',mode:'guide',actor:'yunseo',guest:'yunseo',priceNote:'',paperLine:'',maxTurns:5,caseFile:null,story:'underwater',session:'',log:[],question:'',draft:'',busy:false,error:'',expired:false};
const refs={},backdrops={},reduction=matchMedia('(prefers-reduced-motion: reduce)');
const aftermathImages=new Map();
let aftermathGuest=null;
let clock=0,previous=0,speakUntil=0,currentTension=0,toastTimer=0,lastPaint=-1;
let action='idle',actionStarted=0,displayedLevel=0;
let listenStarted=null,listenDepth=0;
const esc=val=>String(val).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const button=(id,label,style='primary')=>'<button type="button" class="'+style+'" data-action="'+id+'">'+label+'</button>';
const onstage=()=>s.screen==='pick'?s.guest:s.screen==='title'?'yunseo':s.actor;
const centerLayout=()=>['chat','decision'].includes(s.screen);
const background=()=>['title','pick'].includes(s.screen)?'street':'room';
const lastTurn=()=>s.log[s.log.length-1];
const suspicion=()=>lastTurn()?.suspicion||0;
const isTenant=()=>s.mode==='tenant';
const role=()=>isTenant()?'세입자 시점':'사기꾼 시점';
function updatePortrait(){
  const clearedPick=s.screen==='pick' && !isTenant() && isCleared(s.guest);
  const signedEnding=['decision','end'].includes(s.screen) && !isTenant() && lastTurn()?.ending==='signed';
  aftermathGuest=clearedPick || signedEnding ? s.guest : null;
  if(!aftermathGuest || aftermathImages.has(aftermathGuest))return;
  const id=aftermathGuest;
  aftermathImages.set(id,null);
  Rig.loadImage(Rig.assetUrl(id,'aftermath.webp')).then(image=>{
    aftermathImages.set(id,image);
    if(aftermathGuest===id)paint();
  }).catch(()=>aftermathImages.delete(id));
}
function talk(line) {speakUntil=clock+Math.max(1,Math.min(4.8,line.length*.09));}
function nodBeat(age,duration){
  if(age<=0 || age>=duration)return 0;
  return Math.sin(Math.PI*age/duration)**2;
}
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
  const mobile=w<=h, short=h<540&&!mobile, centered=centerLayout();
  const inConsultation=['chat','decision','end'].includes(s.screen);
  const tension=inConsultation && !isTenant() ? suspicion()/2 : 0;
  currentTension+= (tension-currentTension)*(reduction.matches?1:1-Math.exp(-dt*5));
  const center=w*(mobile?.52:short&&s.screen==='end'?.75:centered?.53:.692);
  const height=Math.min(h*(mobile?1.18:short?1.58:1.40),w*(mobile?2.42:2.8));
  const top=h*(mobile?.061:short?.015:.053);
  const illustration=aftermathImages.get(aftermathGuest);
  if(illustration){
    const width=height*illustration.naturalWidth/illustration.naturalHeight;
    ctx.drawImage(illustration,center-width/2,top,width,height);
    return;
  }
  const rig=refs[onstage()]; if(!rig)return;
  const listening=s.screen==='chat' && s.busy && listenStarted!==null;
  const listenAge=listening?clock-listenStarted:0;
  const target=nodBeat(listenAge-.08,.78)+.5*nodBeat(listenAge-.96,.64);
  // Let an in-flight nod settle into the reply, even when the network responds mid-beat.
  listenDepth=reduction.matches?0:listenDepth+(target-listenDepth)*(1-Math.exp(-dt*15));
  if(!target && listenDepth<.001)listenDepth=0;
  const speaking = !listening && clock < speakUntil;
  Rig.draw(ctx,rig,clock,{
    center,height,top,tension:currentTension,motion:!reduction.matches,speaking,listenDepth,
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
  const turn=lastTurn();
  action=turn?'acknowledge':screen==='chat'?'greet':'idle';
  if(turn && (screen==='chat'||screen==='decision')){
    if(turn.events?.some(e=>e.kind==='pressure'||e.kind==='unsupported'))action='startle';
    else if(turn.misconception || (!turn.ending && /[?？]/.test(turn.reply)))action='curious';
  }
  actionStarted=clock;speakUntil=clock;
  render();
  if(screen==='chat'||screen==='decision')talk(s.question);
  if(oldPlace!==background()&&!reduction.matches)canvas.animate([{filter:'brightness(.76)'},{filter:'brightness(1)'}],{duration:320});
}
function reset(){
  clearPendingTurn();
  s.session='';s.priceNote='';s.paperLine='';s.caseFile=null;s.story='underwater';s.log=[];s.question='';s.draft='';s.expired=false;
  displayedLevel=0;currentTension=0;listenStarted=null;listenDepth=0;
}
function notify(msg){$('toast').textContent=msg;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').textContent='',3000);}
function issue(){return '<p class="notice" role="status">'+esc(s.error)+'</p>';}
const eventLabels={exposure:'담보와 보증금 합계',priority:'은행의 배당 순서',release:'잔금일 말소 조건',registry:'말소 등기 확인',guarantee:'반환보증 가능 여부',mandate:'위임장과 위임 범위',seal_cert:'인감 증빙',identity:'신분증 대조',direct:'소유자 직접 확인',account:'입금 계좌 확인',unsupported:'근거 없이 장담한 말',pressure:'확인을 막거나 계약을 재촉한 말',price:'가격 근거',document:'확인할 자료'};
function meter(){
  const n=suspicion(),changed=n>displayedLevel,previousLevel=displayedLevel;
  displayedLevel=n;
  if(!isTenant()){
    const end=lastTurn()?.ending;
    const name=cast[s.actor].name, state=end?contractResult(end):['대화 중','경계 중','상담 중단'][n];
    const hearts=[0,1].map(i=>'<span class="heart '+(i<2-n?'full':'empty')+'" aria-hidden="true">'+(i<2-n?'♥︎':'♡')+'</span>').join('');
    return '<div class="boss-hud level-'+n+(changed?' hit':'')+'" role="meter" aria-label="'+name+'의 의심도" aria-valuemin="0" aria-valuemax="2" aria-valuenow="'+n+'" aria-valuetext="'+state+', 남은 기회 '+(2-n)+'회">'+
      '<img class="boss-face" src="'+Rig.assetUrl(s.actor,end==='signed'?'cleared.webp':'face.webp')+'" alt=""><div class="boss-info"><div class="boss-title"><strong>'+name+'</strong><span>'+state+'</span></div>'+
      '<div class="boss-lives"><span>남은 기회</span><b>'+hearts+'</b></div></div></div>';
  }
  const level=['아직 안 짚음','한 가지 확인','두 가지 확인'][n];
  return '<div class="trust-meter checks level-'+n+(changed?' rise':'')+'" role="meter" aria-label="확인한 단서" aria-valuemin="0" aria-valuemax="2" aria-valuenow="'+n+'" aria-valuetext="'+level+'"><div class="meter-top"><strong>확인한 단서</strong><span class="meter-count">'+n+'<small> / 2</small></span></div><span class="meter-track"><i style="--from:'+previousLevel*50+'%;width:'+n*50+'%"></i></span><span class="meter-state">'+level+'</span></div>';
}
function contractResult(ending){
  if(ending==='signed')return '계약 체결';
  return (ending==='held'||ending==='reviewed')?'계약 보류':'계약 미체결';
}
const endingNames={declined:'위험을 알아채고 돌아갔다',reviewed:'확인할 항목을 정리했다',stopped:'손님이 발길을 돌렸다',held:'오늘은 서명하지 않았다',signed:'계약서에 서명했다',finished:'서명 없이 방문을 마쳤다'};
function won(turn){
  if(!turn.ending || turn.timed_out)return false;
  return isTenant()?['held','finished'].includes(turn.ending):turn.ending==='signed';
}
function resultHeading(last){
  const success=won(last);
  const reason=last.timed_out?'결정 없이 상담 종료':contractResult(last.ending);
  return '<div class="result-heading '+(success?'won':'lost')+'"><p class="result-role">'+role()+'</p><h2 class="verdict">'+(success?'성공':'실패')+'</h2><span class="contract-result">'+reason+(last.timed_out?' · 계약 미체결':'')+'</span></div>';
}
function decision(){
  const last=lastTurn(), signed=last.ending==='signed';
  const review=signed && !isTenant() && signedReviews[s.story];
  const note=review?'<section class="signed-review" aria-labelledby="review-title"><h3 id="review-title">'+review.heading+'</h3><dl>'+
    [['계약서의 단서',review.clue],['피해가 생기는 이유',review.risk],['서명 전 확인',review.check]].map(([label,copy])=>
      '<div><dt>'+label+'</dt><dd>'+copy+'</dd></div>').join('')+'</dl><a href="'+review.source+'" target="_blank" rel="noopener noreferrer">'+review.sourceTitle+'</a></section>':'';
  return '<section class="dialogue decision'+(review?' with-review':'')+'"><div class="decision-beat">'+resultHeading(last)+
    '<b class="name">'+cast[s.actor].name+'</b><p class="line" aria-live="polite">'+esc(last.reply)+'</p></div>'+note+
    '<div class="actions">'+button('characters','캐릭터 선택으로','secondary')+button('recap',signed?(s.caseFile?'계약 뒤 기록 보기':'만기일 기록 보기'):'상담 돌아보기')+'</div></section>';
}
function conversation(){
  const last=lastTurn();
  const where=isTenant()?'나 · '+cast[s.guest].name:'손님과의 상담';
  const prompt=isTenant()?'집을 보러 온 내가 해진에게…':cast[s.actor].name+'에게 할 말을 입력하세요';
  const material=s.caseFile?.paper.tab||'매물 메모';
  const nextAction=!isTenant() && last?.paper_ready
    ? button('offer','계약 제안하기','evidence-link offer-link')
    : (!isTenant() || s.caseFile) ? button('evidence',isTenant()?material:'자료 보여주기','evidence-link') : '';
  const controls='<form class="entry" id="reply-form"><textarea id="reply" aria-label="내 대사" maxlength="400" rows="1" placeholder="'+prompt+'"></textarea><button id="send" class="primary" '+(s.busy?'disabled':'')+'>'+(s.busy?'답장 중…':'보내기')+'</button></form>'+
    (s.expired?button('again','다시 방문하기','text-btn'):'');
  const checks=last?.checks||[];
  const note=s.caseFile?(isTenant()?'확인한 단서 ':'손님이 파악한 위험 ')+checks.length+' / 2'+(checks.length?' · '+checks.map(k=>s.caseFile.labels[k]).join(' · '):''):isTenant()?(checks.length?checks.map(k=>eventLabels[k]).join(' · '):''):(last?.events||[]).map(e=>eventLabels[e.kind]).join(' · ');
  return '<section class="dialogue"><div class="meta"><b class="name">'+cast[s.actor].name+'</b><span class="where">'+where+'</span>'+nextAction+'</div>'+
    (note?'<p class="meter-note">'+esc(note)+'</p>':'')+
    (last?'<p class="last-said"><span>나</span> '+esc(last.answer)+'</p>':'')+
    '<p class="line" aria-live="polite">'+esc(s.question)+'</p>'+(last?.prepared?'<small>준비된 대사</small>':'')+controls+issue()+'</section>';
}
function recap(){
  const outcome=lastTurn().ending;
  const lesson=s.caseFile?(lastTurn().aftermath||s.caseFile.lesson):outcome==='signed'?'만기일에 집주인은 보증금을 돌려주지 못했다. 나중에 드러난 사건 기록에는 조직이 세입자 보증금 일부를 자기 몫으로 빼간 사실이 남았다. 집을 처분한 돈으로도 보증금 전액을 메울 수 없었다. 방문 때 본 2천만 원의 가격 차이만으로 조직의 수익이나 피해액을 정할 수는 없었다.':
    '이웃집의 거래가는 참고할 단서다. 전단의 1억 원은 집주인이 받고 싶은 가격이다. 보증금이 2천만 원 높다는 사실을 발견했다면 실제 거래 가격과 내 보증금보다 앞선 권리를 확인할 차례다.';
  return '<section class="end">'+resultHeading(lastTurn())+'<h3>'+endingNames[outcome]+'</h3><p class="lesson">'+esc(lesson)+'</p>'+(s.caseFile?'<a class="case-source" href="'+esc(s.caseFile.source[1])+'" target="_blank" rel="noopener noreferrer">'+esc(s.caseFile.source[0])+'</a>':'')+'<details><summary>나눈 대화와 판단 근거</summary><ul><li>'+cast[s.actor].name+' · '+esc(s.log[0].question)+'</li>'+s.log.map(r=>'<li><p>나 · '+esc(r.answer)+'</p><b>'+cast[s.actor].name+'</b> · '+esc(r.reply)+(r.events||[]).map(e=>'<p class="judgment">'+eventLabels[e.kind]+' · “'+esc(e.quote)+'”</p>').join('')+(r.misconception?'<p class="judgment">다시 볼 점 · '+esc(s.caseFile?r.reason:'희망가나 등기만으로 돌려받을 금액을 확정할 수 없어요.')+'</p>':'')+'</li>').join('')+'</ul></details><div class="actions">'+button('again','다시 대화하기')+button('characters','캐릭터 선택으로','secondary')+'</div>'+issue()+'</section>';
}
function characterPicker(){
  const guide=!isTenant(), selected=s.guest;
  const cards=Object.keys(stories).map(id=>{
    const done=isCleared(id);
    return '<button class="choice" data-actor="'+id+'" aria-pressed="'+(id===selected)+'"><img alt="" src="'+Rig.assetUrl(id,done?'cleared.webp':'face.webp')+'"><span><strong>'+cast[id].name+'</strong>'+
      '<small>'+stories[id].title+'</small></span>'+(done?'<b class="cleared-stamp">클리어</b>':'')+'</button>';
  }).join('');
  return '<section class="select guide-select"><p class="kicker">'+role()+'</p><h1>'+(guide?'누구에게 사기칠까?':'누구로 플레이할까?')+'</h1><div class="choices">'+cards+'</div>'+
    '<p class="bio">'+(guide && isCleared(selected)?signedReviews[stories[selected].id].reflection:stories[selected].quote)+'</p><p class="goal">'+(guide?'자료를 보여준 뒤 계약을 제안하세요. 손님이 서명하면 성공이에요.':'성공 조건 · 위험한 계약을 보류하거나 자리를 떠나세요.')+'</p><div class="pick-actions">'+
    button('start',cast[selected].name+(guide?' 만나기':'로 방문하기'))+button('home','시점 다시 고르기','text-btn')+'</div>'+issue()+'</section>';
}
function setEvidence(){
  const paper=s.caseFile?.paper, target=$('flyer');
  target.classList.toggle('case-paper',Boolean(paper));
  target.querySelector('img').hidden=Boolean(paper);
  $('paper-tab').hidden=!paper;
  $('paper-tab').textContent=paper?.tab||'';
  target.setAttribute('aria-label',paper?paper.tab+' 살펴보기':'창가 매매 전단 살펴보기');
  $('paper-spot').textContent=paper?.spot||'창가에서 찾은 단서';
  $('paper-title').textContent=paper?.title||'매매 전단';
  document.querySelector('.paper-image').hidden=Boolean(paper);
  $('paper-rows').hidden=!paper;
  $('paper-rows').innerHTML=paper?paper.rows.map(([k,v])=>'<div><dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd></div>').join(''):'';
  $('note-title').textContent=paper?.note_title||'전단 뒷면 · 집주인 메모';
  $('price-note').textContent=paper?.note||s.priceNote;
}
function render(){
  updatePortrait();
  const handoff=$('show-paper');
  handoff.hidden=isTenant() || s.screen!=='chat' || !s.paperLine || Boolean(lastTurn()?.paper_ready);
  handoff.disabled=s.busy || s.expired;
  if(!handoff.hidden)handoff.textContent=s.log.length+1===s.maxTurns?'자료 보여주고 계약 제안하기':cast[s.actor].name+'에게 보여주기';
  $('home').hidden=s.screen==='title';$('home').disabled=s.busy;
  $('flyer').hidden=!['chat','decision'].includes(s.screen);
  const showMeter=['chat','decision'].includes(s.screen);
  $('hud').hidden=!showMeter;
  document.querySelector('.mark').hidden=showMeter;
  const meterKey=[s.mode,s.actor,suspicion(),lastTurn()?.ending].join(':');
  if(showMeter && ($('hud').dataset.value!==meterKey || !$('hud').firstChild)){
    $('hud').innerHTML=meter();
    $('hud').dataset.value=meterKey;
  }else if(!showMeter){$('hud').replaceChildren();delete $('hud').dataset.value;}
  let html;
  switch(s.screen){
    case 'title':
      html='<section class="splash"><p class="kicker">부산 남구 · 전세사기 심리 시뮬레이션</p><h1>전세역전</h1><p class="synopsis">방을 보러 온 세 사람. <br>서명하기 전, 어떤 말을 주고받을까.</p><div class="start-modes">'+button('guide','사기꾼 모드')+button('tenant','피해자 모드','secondary')+'</div>'+issue()+'</section>';break;
    case 'pick':
      html=characterPicker();break;
    case 'chat':html=conversation();break;
    case 'decision':html=decision();break;
    case 'end':html=recap();break;
  }
  panel.innerHTML=html;
  if(s.screen==='chat'){
    $('reply').value=s.draft;
    $('reply').disabled=s.busy||s.expired;$('send').disabled=s.busy||s.expired||!s.draft.trim();
    const offer=panel.querySelector('[data-action=offer]');
    if(offer)offer.disabled=s.busy||s.expired;
  }else if(s.busy){panel.querySelectorAll('button').forEach(b=>b.disabled=true);}
  paint();
}
async function request(path,data){
  const controller=new AbortController();
  const timer=setTimeout(()=>controller.abort(),path==='turn'?90000:30000);
  try{
    const response=await fetch('/api/episode/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:controller.signal});
    const result=await response.json().catch(()=>null);
    if(!response.ok || !result){
      const error=Error(result?.error||'답장을 받지 못했어요. 입력한 대사는 그대로예요. 다시 보내 주세요.');
      error.status=response.status;error.code=result?.code;throw error;
    }
    return result;
  }catch(e){
    if(e.status)throw e;
    throw Error(controller.signal.aborted?'답장이 늦어지고 있어요. 같은 대사를 다시 보내 확인해 주세요.':'게임 서버에 연결하지 못했어요. 다시 보내 주세요.');
  }finally{clearTimeout(timer);}
}
async function post(path,data){
  if(path!=='turn')return request(path,data);
  const deadline=Date.now()+105000;
  let retries=0;
  while(true){
    try{return await request(path,data);}
    catch(error){
      const pending=error.code==='turn_pending';
      const disconnected=!error.status || ([408,500,502,503,504].includes(error.status) && !error.code);
      if(Date.now()>=deadline || (!pending && (!disconnected || retries>=2)))throw error;
      if(!pending)retries++;
      s.error='보낸 대사를 확인하고 있어요. 잠시만 기다려 주세요.';render();
      await new Promise(resolve=>setTimeout(resolve,pending?2200:1200*retries));
    }
  }
}
const pendingKey='jeonse.pending-turn.v1';
function clearPendingTurn(){
  try{sessionStorage.removeItem(pendingKey);}catch{}
}
function rememberPendingTurn(answer){
  const {session,mode,actor,guest,log,question,caseFile,story,priceNote,paperLine,maxTurns}=s;
  try{sessionStorage.setItem(pendingKey,JSON.stringify({session,mode,actor,guest,log,question,caseFile,story,priceNote,paperLine,maxTurns,draft:answer,at:Date.now()}));}catch{}
}
function restorePendingTurn(){
  try{
    const saved=JSON.parse(sessionStorage.getItem(pendingKey));
    if(!saved)return;
    if(Date.now()-saved.at>7200000 || !saved.session || !saved.draft){clearPendingTurn();return;}
    Object.assign(s,saved);setEvidence();goto('chat');void send();
  }catch{clearPendingTurn();}
}
async function start(){
  if(s.busy)return;
  s.busy=true;s.error='';render();
  try{
    const data=await post('start',{mode:s.mode,actor:isTenant()?'haejin':s.guest,guest:isTenant()?s.guest:null});
    reset();s.mode=data.mode;s.actor=data.actor;s.session=data.session;s.question=data.question;s.priceNote=data.price_note;s.paperLine=data.paper_line;s.maxTurns=data.max_turns||5;s.caseFile=data.case_file||null;s.story=data.story||'underwater';setEvidence();
    s.busy=false;goto('chat');
  }catch(e){s.busy=false;s.error=e.message;render();}
}
async function send(line=s.draft){
  if(s.busy||s.expired||!line.trim())return;
  const typing=document.activeElement===$('reply');
  listenStarted=clock;speakUntil=clock;
  s.busy=true;s.error='';render();
  try{
    rememberPendingTurn(line.trim());
    const r=await post('turn',{session:s.session,turn:s.log.length+1,answer:line.trim()});
    clearPendingTurn();
    s.log.push(r);if(won(r))saveClear(s.guest);if(line===s.draft)s.draft='';s.question=r.reply;s.busy=false;goto(r.ending?'decision':'chat');
  }catch(e){if(e.code==='ai_unavailable'||[400,409,410].includes(e.status))clearPendingTurn();s.busy=false;s.expired=e.status===410;s.error=e.message;render();}
  finally{listenStarted=null;}
  if(typing&&s.screen==='chat'&&!s.expired)$('reply').focus({preventScroll:true});
}
function home(){if(s.busy)return;reset();s.mode='guide';s.actor='yunseo';s.guest='yunseo';goto('title');}
$('home').onclick=home;
panel.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b||b.disabled||s.busy)return;
  if(b.dataset.actor){s.guest=b.dataset.actor;render();return;}
  switch(b.dataset.action){
    case 'guide':case 'tenant':
      if(startWithMusic&&bgm.paused)playMusic();
      reset();s.mode=b.dataset.action;s.guest='yunseo';goto('pick');break;
    case 'evidence':$('paper').showModal();break;
    case 'offer':send(offerLine);break;
    case 'start':case 'again':start();break;
    case 'characters':reset();goto('pick');break;
    case 'recap':goto('end');break;
    case 'home':home();break;
  }
});
panel.addEventListener('input',e=>{if(e.target.id==='reply'){s.draft=e.target.value;$('send').disabled=!s.draft.trim();}});
panel.addEventListener('submit',e=>{e.preventDefault();send();});
panel.addEventListener('keydown',e=>{if(e.target.id==='reply'&&e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&e.keyCode!==229){e.preventDefault();send();}});
$('flyer').onclick=()=>$('paper').showModal();
$('close-paper').onclick=()=>$('paper').close();
$('show-paper').onclick=()=>{
  $('paper').close();
  send(s.log.length+1===s.maxTurns?s.paperLine+' '+offerLine:s.paperLine);
};
$('paper').addEventListener('click',e=>{if(e.target!==$('paper'))return;const r=$('paper').getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)$('paper').close();});
async function fullscreen(){try{
  if(document.fullscreenElement)await document.exitFullscreen();
  else if(game.requestFullscreen)await game.requestFullscreen();
  else notify('이 브라우저에서는 창 크기에 맞춰 표시돼요.');
}catch{notify('이 브라우저에서는 창 크기에 맞춰 표시돼요.');}}
$('full').onclick=fullscreen;
document.addEventListener('fullscreenchange',()=>{const on=Boolean(document.fullscreenElement);$('full').setAttribute('aria-pressed',on);$('full').setAttribute('aria-label',on?'전체화면 끄기':'전체화면 켜기');paint();});
document.addEventListener('keydown',e=>{if(e.target.matches('textarea,input')||document.querySelector('dialog[open]')||e.ctrlKey||e.metaKey||e.altKey||e.repeat)return;if(e.key.toLowerCase()==='f')fullscreen();});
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
window.render_game_to_text=()=>JSON.stringify({scene:s.screen,mode:s.mode,actor:onstage(),guest:s.guest,verdict:panel.querySelector('.verdict')?.textContent,gesture:action,portrait:aftermathImages.get(aftermathGuest)?'aftermath':'consultation',location:background(),turn:s.log.length,suspicion:suspicion(),question:s.question,ending:lastTurn()?.ending,flyer:!$('flyer').hidden,dialog:$('paper').open,story:s.story,checks:lastTurn()?.checks||[],cleared:Object.keys(stories).filter(isCleared),musicPlaying:!bgm.paused,visible:panel.innerText.slice(0,660),coordinates:'origin top left; x right; y down'});
window.advanceTime=ms=>paint(Math.max(0,ms)/1000);
render();
Promise.all([
  ...Object.keys(cast).map(async id=>{refs[id]=await Rig.load(id);paint();}),
  ...['street','room'].map(async id=>{backdrops[id]=await Rig.loadImage('art/'+id+'.webp');paint();})
]).catch(()=>notify('일부 원화를 불러오지 못했어요. 새로고침해 주세요.'));
requestAnimationFrame(tick);
restorePendingTurn();
