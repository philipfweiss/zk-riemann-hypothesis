(() => {
  'use strict';
  const data=JSON.parse(document.getElementById('bundle').textContent);
  const claim=data.claim, proof=Uint8Array.from(atob(data.proof),c=>c.charCodeAt(0));
  const {n,edges}=claim.graph, rounds=Math.ceil(7*128*edges.length/10);
  const $=id=>document.getElementById(id), fmt=n=>n.toLocaleString('en-US');
  const colorNames=['coral','gold','blue'], colors=['#da7853','#e4bd5a','#629dd3'];
  const svg=$('graph'),ns='http://www.w3.org/2000/svg';
  function element(type, attrs, parent=svg){
    const e=document.createElementNS(ns,type); for(const [key,value] of Object.entries(attrs)) e.setAttribute(key,value); parent.appendChild(e);return e;
  }
  const points=data.points;
  const drawnEdges=edges.map(([u,v])=>element('line',{class:'edge',x1:points[u][0],y1:points[u][1],x2:points[v][0],y2:points[v][1]}));
  const vertices=points.map(([x,y],i)=>{
    const g=element('g',{class:'vertex',transform:`translate(${x},${y})`});
    const circle=element('circle',{r:9},g);element('text',{},g).textContent=i;
    const title=element('title',{},g);title.textContent=`Vertex ${i}`;return {g,circle,title};
  });
  let accepted=null, altered=false, previous=null;
  $('counts').textContent=`${n} vertices · ${edges.length} edges`;
  $('max').textContent=`of ${fmt(rounds)}`;$('round').max=rounds;
  function clearRound(){
    if(previous){const r=previous;drawnEdges[r.edgeIndex].classList.remove('on');for(const i of [r.u,r.v]){vertices[i].g.classList.remove('active');vertices[i].circle.style.fill='';vertices[i].title.textContent=`Vertex ${i}`;}previous=null;}
    $('opened').textContent='The graph shows vertex IDs.';
  }
  function display(){
    clearRound();const k=Number($('round').value);if(!accepted||!Number.isInteger(k)||k<1||k>rounds)return;
    const r=accepted[k-1];previous=r;drawnEdges[r.edgeIndex].classList.add('on');
    for(const [i,c] of [[r.u,r.left],[r.v,r.right]]) {vertices[i].g.classList.add('active');vertices[i].circle.style.fill=colors[c];vertices[i].title.textContent=`Vertex ${i} opened ${colorNames[c]}`;}
    $('opened').textContent=`v${r.u} = ${colorNames[r.left]} · v${r.v} = ${colorNames[r.right]}`;
  }
  $('round').addEventListener('input',display);
  $('alter').addEventListener('click',()=>{
    const pos=76+rounds*32+1;proof[pos]^=1;altered=!altered;accepted=null;clearRound();$('round').disabled=true;
    $('alter').textContent=altered?'Restore original proof':'Alter one proof byte';
    $('status').dataset.mode='';$('status').textContent=altered?'One opening has been changed. Verify to test it.':'Original certificate restored.';
  });
  $('check').addEventListener('click',async()=>{
    accepted=null;clearRound();$('round').disabled=true;$('alter').disabled=true;$('check').disabled=true;$('status').dataset.mode='';$('status').textContent='Checking commitments…';
    const started=performance.now();
    try{
      accepted=await globalThis.RHCheckGMW.verify(claim,data.pin,proof,(i,total)=>{$('status').textContent=`Checking round ${fmt(i)} of ${fmt(total)}…`;});
      $('status').dataset.mode='ok';$('status').textContent=`Verified all ${fmt(rounds)} rounds in ${((performance.now()-started)/1000).toFixed(1)} s.`;$('round').disabled=false;display();
    }catch(e){$('status').dataset.mode='bad';$('status').textContent=`Rejected. ${e.message}.`;}finally{$('check').disabled=false;$('alter').disabled=false;}
  });
})();
