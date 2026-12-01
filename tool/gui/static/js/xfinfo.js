// ---- X-Factor descriptions (issue #15): one shared tooltip for every X-Factor
// chip and picker on the page. Names and descriptions come from META.xf_info
// (tool/xfdata.py reading data/xfactors.json, issue #14); a code missing from
// the table falls back to "Unknown ability (code N)" exactly like the Python
// side, so the GUI never errors on a code it cannot name.
// Chips are rendered by XF.chips() and carry data-xf-code / data-xf-kind;
// picker selects carry class .xfsel. The tooltip follows mouse hover and
// keyboard focus, can be pinned by tapping a chip (a second tap, Escape, or
// scrolling closes it), and is always clamped inside the viewport.
const XF={
  info(code){
    const t=META.xf_info&&META.xf_info[String(code)];
    if(t)return t;
    return{name:'Unknown ability (code '+code+')',tier:'X-Factor',applies_to:'unknown',
      description:"This code is not in the tool's X-Factor table (data/xfactors.json). It may be an ability the game can hold that is not catalogued yet - run scripts/dump_xfactors.py on a save that holds it and add the code to the table."};
  },
  name(code){return this.info(code).name},
  a11y(code){const e=this.info(code);const m=e.name+' ('+e.tier+(e.applies_to&&e.applies_to!=='unknown'?' '+e.applies_to:'')+')';return m+' — '+e.description},
  // codes a player shows: [gold, ...silver] minus empties. Handles both payload
  // shapes: detail/summary dicts (p.xf {gold,silver}) and search rows
  // (xf_gold / xf_silver, issue #34).
  codes(p){
    if(!p)return[];
    if(p.xf)return[p.xf.gold, ...(p.xf.silver||[])].filter(Boolean);
    return[(p.xf_gold||0), ...(p.xf_silver||[])].filter(Boolean);
  },
  chipHtml(code,kind,tier){
    return'<span class="xfchip '+tier+'" data-xf-code="'+code+'" data-xf-kind="'+kind+'" tabindex="0" aria-label="'+esc(this.a11y(code))+'">'+esc(this.name(code))+'</span>';
  },
  chips(p){
    const cs=this.codes(p);if(!cs.length)return'';
    const k=p.kind==='G'?'G':'S';
    // codes() drops empty slots, so the first chip is gold only when the player really has a gold ability
    const hasGold=!!(p.xf?p.xf.gold:p.xf_gold);
    return'<span class="xflist">'+cs.map((c,i)=>this.chipHtml(c,k,hasGold&&i===0?'gold':'silver')).join('')+'</span>';
  }
};
let xfTipEl=null,xfTipSrc=null,xfTipPinned=false;
function xfTip(){
  if(!xfTipEl){
    xfTipEl=document.createElement('div');
    xfTipEl.id='xfTip';xfTipEl.setAttribute('role','tooltip');
    document.body.appendChild(xfTipEl);
  }
  return xfTipEl;
}
function xfTipTarget(el){
  if(!el||!el.classList)return null;
  if(el.classList.contains('xfsel'))return{code:+el.value,kind:el.dataset.xfkind};
  if(el.classList.contains('xfchip'))return{code:+el.dataset.xfCode,kind:el.dataset.xfKind};
  return null;
}
function xfTipShow(el){
  const t=xfTipTarget(el);if(!t||!t.code)return;
  const info=XF.info(t.code);
  const tip=xfTip();
  tip.innerHTML='<b>'+esc(info.name)+'</b><div class="xftipmeta">'+esc(info.tier)+
    (info.applies_to&&info.applies_to!=='unknown'?' · '+esc(info.applies_to):'')+
    '</div><div class="xftipdesc">'+esc(info.description)+'</div>';
  tip.style.display='block';
  const r=el.getBoundingClientRect(),pad=8,w=tip.offsetWidth,h=tip.offsetHeight;
  let x=Math.max(pad,Math.min(r.left+r.width/2-w/2,window.innerWidth-w-pad));
  let y=r.bottom+6;
  if(y+h>window.innerHeight-pad)y=Math.max(pad,r.top-h-6);   // no room below: flip above
  y=Math.max(pad,Math.min(y,window.innerHeight-h-pad));
  tip.style.left=x+'px';tip.style.top=y+'px';
  if(xfTipSrc!==el)xfTipPinned=false;  // hover moved to a different chip
  xfTipSrc=el;
}
function xfTipHide(){if(xfTipEl)xfTipEl.style.display='none';xfTipSrc=null;xfTipPinned=false}
// One delegated set of listeners survives the innerHTML re-renders of the
// list, the editor and the compare table (the same pattern compare.js uses).
document.addEventListener('mouseover',e=>{
  const el=e.target.closest?e.target.closest('.xfchip,select.xfsel'):null;
  if(el&&(!xfTipPinned||xfTipSrc===el))xfTipShow(el);
});
document.addEventListener('mouseout',e=>{
  if(xfTipPinned)return;
  const el=e.target.closest?e.target.closest('.xfchip,select.xfsel'):null;
  if(el&&(!e.relatedTarget||!el.contains(e.relatedTarget)))xfTipHide();
});
document.addEventListener('focusin',e=>{
  const el=e.target.closest?e.target.closest('.xfchip,select.xfsel'):null;
  if(el)xfTipShow(el);
});
document.addEventListener('focusout',e=>{
  if(xfTipPinned)return;
  const el=e.target.closest?e.target.closest('.xfchip,select.xfsel'):null;
  if(el)xfTipHide();
});
document.addEventListener('click',e=>{
  const c=e.target.closest?e.target.closest('.xfchip'):null;
  if(!c)return;
  e.stopPropagation();   // a tap on a chip must not also select the row behind it
  if(xfTipPinned&&xfTipSrc===c)xfTipHide();
  else{xfTipShow(c);xfTipPinned=true}
},{capture:true});
document.addEventListener('keydown',e=>{if(e.key==='Escape')xfTipHide()});
// a pinned tooltip would drift away from its chip; a live one is stale too
window.addEventListener('scroll',()=>{if(!xfTipPinned)xfTipHide()},{capture:true});
window.addEventListener('resize',()=>{if(!xfTipPinned)xfTipHide()});
// a tab switch (showTab) hides it explicitly; this catches the in-place
// re-renders: when the chip or picker the tooltip points at is removed
// (another player/team page, closing a compare, a roster load), close it.
new MutationObserver(()=>{if(xfTipSrc&&!xfTipSrc.isConnected)xfTipHide()})
  .observe(document.body,{subtree:true,childList:true});
