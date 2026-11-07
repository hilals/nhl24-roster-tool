// ---- compare (issue #25: side-by-side comparison, 2 to 4 players)
// Tray state is in-memory only: player ids picked with the Compare button on a
// player page. A new roster load or a discard empties it. The table is drawn
// into #detail in place of the single-player page; Close returns to the last
// selected player. All controls are reached by one delegated click handler so
// they keep working after #detail is re-rendered.
let CMP={players:[],seen:null,view:null};

function cmpReset(){
  CMP.players=[];CMP.view=null;
  renderCmpTray();
}
function renderCmpTray(){
  const t=$('#cmpTray');
  if(!t)return;
  if(!CMP.players.length){t.style.display='none';return}
  t.style.display='flex';
  $('#cmpChips').innerHTML=CMP.players.map(p=>
    `<span class="chip cmpchip" title="${esc(p.name)}"><b>${esc(p.name)}</b><button class="cmpx" data-id="${p.id}" title="Remove ${esc(p.name)} from the compare">×</button></span>`).join('');
  const go=$('#cmpGo');
  go.disabled=CMP.players.length<2;
  go.textContent='Compare ('+CMP.players.length+')';
  go.title=go.disabled?'Pick at least one more player to compare (2 to 4).':'Open a side-by-side table of the picked players.';
}
function cmpAdd(id){
  if(id==null||!CUR)return;
  if(CMP.players.some(p=>p.id===id))return say('Already in the compare tray.','warn');
  if(CMP.players.length>=4)return say('The compare tray holds at most 4 players. Remove one to add another.','warn');
  const was=CMP.players.length;
  CMP.players.push({id,name:CUR.first+' '+CUR.last});
  renderCmpTray();
  if(was<2&&CMP.players.length===2)say('Two players picked. Press Compare above the list to open the table.');
}
function cmpRemove(id){
  CMP.players=CMP.players.filter(p=>p.id!==id);
  renderCmpTray();
  if(document.querySelector('#detail .cmptbl'))CMP.players.length>=2?openCompare():closeCompare();
}
function clearCmpTray(){
  CMP.players=[];renderCmpTray();
  if(document.querySelector('#detail .cmptbl'))closeCompare();
}
function closeCompare(){
  CMP.view=null;
  if(SEL!=null)select(SEL);
  else $('#detail').innerHTML='<div class="hint">Select a player.</div>';
}
function xfName(code,kind){
  const cat=META.xf[kind==='G'?'goalie':'skater'];
  return cat&&cat[code]?cat[code]:'X-Factor '+code;
}
function xfChip(p,code,tier){
  const who=p.kind==='G'?'goalie':'skater',n=xfName(code,p.kind);
  return `<span class="xfchip ${tier}" data-code="${code}" title="${esc(n)} — ${tier} ${who} ability">${esc(n)}</span>`;
}
const CMP_ROWS=[
  ['ovr','Ovr',p=>'<b>'+p.ovr+'</b>'],
  ['pos','Pos',p=>esc(p.pos)],
  ['hand','Hand',p=>p.hand?esc(p.hand):'<span class="na">—</span>'],
  ['age','Age',p=>p.age],
  ['club','Club',p=>esc(p.club||p.team||'Free agent')],
  ['league','League',p=>esc(p.league_name||p.league||'—')],
  ['role','Role',p=>esc(p.role_name||('role '+p.role))],
  ['pot','Pot',p=>`<span class="tag ${p.pot}">${p.pot}</span>`],
  ['number','Number',p=>(p.number!=null?p.number:p.bio.number)>0?'#'+(p.number!=null?p.number:p.bio.number):'<span class="na">—</span>'],
  ['birth_year','Birth year',p=>p.bio.birth_year],
  ['draft_year','Draft year',p=>p.bio.draft_year],
  ['gold','Gold X-Factor',p=>p.xf.gold?xfChip(p,p.xf.gold,'gold'):'<span class="na">—</span>'],
  ['silver','Silver X-Factors',p=>p.xf.silver&&p.xf.silver.length?p.xf.silver.map(c=>xfChip(p,c,'silver')).join(''):'<span class="na">—</span>'],
];
// Attribute rows shown: the union of the keys present in the pick, in the
// game's own order (skater set first). A key missing from a player renders —.
function cmpAttrKeys(pl){
  const have=new Set();pl.forEach(p=>Object.keys(p.attrs||{}).forEach(k=>have.add(k)));
  return [...META.skater_attrs,...META.goalie_attrs].filter(k=>have.has(k));
}
async function openCompare(){
  if(CMP.players.length<2)return;
  let d;
  try{d=await api('/api/compare/players',{ids:CMP.players.map(p=>p.id)})}
  catch(e){say(e.message,'err');return}
  CMP.view='p';
  const pl=d.players,hot=new Set(d.diff_fields);
  const cols=pl.map(p=>
    `<th><b>${esc(p.first)} ${esc(p.last)}</b><br><small>${esc(p.club||p.team||'Free agent')}${p.league_name?' · '+esc(p.league_name):''}</small><br><small>${esc(p.pos)} · ovr ${p.ovr}</small><br><button class="cmpx" data-id="${p.id}" title="Remove ${esc(p.first+' '+p.last)} from the compare">×</button></th>`).join('');
  const rows=CMP_ROWS.map(([k,label,cell])=>
    `<tr${hot.has(k)?' class="cmpdiff"':''}><td>${label}</td>${pl.map(p=>'<td>'+cell(p)+'</td>').join('')}</tr>`).join('');
  const arows=cmpAttrKeys(pl).map(k=>
    `<tr${hot.has('attr:'+k)?' class="cmpdiff"':''}><td>${PRETTY(k)}</td>${pl.map(p=>p.attrs&&p.attrs[k]!=null?'<td class="num">'+p.attrs[k]+'</td>':'<td><span class="na">—</span></td>').join('')}</tr>`).join('');
  $('#detail').innerHTML=`<h2 style="margin-top:0">Compare ${pl.length} players</h2>
  <div class="sub">Highlighted rows are the ones that differ. <span class="na">—</span> means the field does not apply to that player (a goalie has no skater attributes).</div>
  <table class="cmptbl"><thead><tr><th></th>${cols}</tr></thead><tbody>${rows}${arows}</tbody></table>
  <div class="bar"><button id="cmpPrint" title="Print this comparison (the print view shows only the table)">Print</button><button id="cmpClose" title="Close the comparison and go back to the last player page">Close</button></div>`;
}
document.addEventListener('click',e=>{
  const t=e.target;
  if(t.closest('#cmpBtn')){cmpAdd(SEL);return}
  const rm=t.closest('.cmpx[data-id]');
  if(rm){cmpRemove(+rm.dataset.id);return}
  if(t.closest('#cmpGo')){if(!$('#cmpGo').disabled)openCompare();return}
  if(t.closest('#cmpClear')){clearCmpTray();return}
  if(t.closest('#cmpPrint')){window.print();return}
  if(t.closest('#cmpClose')){closeCompare();return}
});
// A new roster load empties the tray (the ids would point at a different
// roster); the wrapped status handler sees every load/save/discard.
const _cmpStatus=setStatus;
setStatus=function(s){
  if(s.loaded!==CMP.seen){cmpReset();CMP.seen=s.loaded}
  _cmpStatus(s);
};
// Discard reloads the model from disk; clear the tray here too (the load
// path above already covers it when the slot changes).
(()=>{
  const el=$('#discardBtn');
  if(typeof el.onclick==='function'){
    const h=el.onclick;
    el.onclick=async(...a)=>{cmpReset();return h(...a)};
  }
})();
