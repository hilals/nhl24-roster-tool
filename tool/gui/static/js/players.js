['q','team','pos','lvl'].forEach(id=>$('#'+id).addEventListener(id=='q'?'input':'change',()=>{clearTimeout(timer);timer=setTimeout(refresh,id=='q'?200:0)}));
$('#pleague').addEventListener('change',()=>{   // a league means "everyone in that league", which spans several levels
  if($('#pleague').value)$('#lvl').value='all';
  clearTimeout(timer);timer=setTimeout(refresh,0)});
['hand','xf','fa'].forEach(id=>$('#'+id).addEventListener('change',()=>{clearTimeout(timer);timer=setTimeout(refresh,0)}));
['agemin','agemax','ovmin','ovmax'].forEach(id=>$('#'+id).addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(refresh,300)}));
async function refresh(){
  const clubMode=$('#lvl').value!='nhl'||!!$('#pleague').value;
  const p=new URLSearchParams({q:$('#q').value,team:$('#team').value,pos:$('#pos').value,lvl:$('#pleague').value?'all':$('#lvl').value,limit:1000,sort:SORT.k,dir:SORT.desc?'desc':'asc'});
  if($('#pleague').value)p.set('league',$('#pleague').value);
  ['agemin','agemax','ovmin','ovmax','hand','xf'].forEach(id=>{const v=$('#'+id).value.trim();if(v)p.set(id,v)});
  if($('#fa').checked)p.set('fa','1');
  try{const r=await api('/api/players?'+p);
    if(r.players.length&&r.players[0].role_name===undefined)say('The editor server is out of date. Close its window and start run_gui.bat again, then reload this page.','err');
    $('#list').innerHTML=(r.players.length?'<div class="row hd'+(clubMode?' club':'')+'">'+[['name','Player',''],['club','Club',''],['pos','Pos',''],['age','Age','num'],['role','Role',''],['pot','Pot',''],['ovr','Ovr','num']].map(([k,t,c])=>`<div data-k="${k}" class="${c}${SORT.k===k?' on':''}">${t}${SORT.k===k?(SORT.desc?' ▼':' ▲'):''}</div>`).join('')+'</div>':'')+r.players.map(s=>`<div class="row${clubMode?' club':''}${s.id===SEL?' sel':''}" data-id="${s.id}"><div class="n">${esc(s.first)} <b>${esc(s.last)}</b> <small>${s.team||(s.parent?s.parent+({pros:' prospect',ahl:' AHL',other:' rights (not a prospect)'}[s.lvl]||'')+' · ':'')+(s.club||'')}</small>${s.edited?' <span class="dot">●</span>':''}${XF.chips(s)}</div>${clubMode?`<div class="c">${esc(s.club||'')}</div>`:''}<div>${s.pos}<span class="hmark" title="${s.hand=='R'?'Right-handed':'Left-handed'}">${s.hand}</span></div><div class="num">${s.age}</div><div>${roleName(s)}</div><div class="tag ${s.pot}">${s.pot}</div><div class="num"><b>${s.ovr}</b></div></div>`).join('')||'<div class="hint">No players match.</div>';
    $('#total').textContent=r.total>r.players.length?`Showing top ${r.players.length} of ${r.total}. Narrow the search.`:r.total+' players';
    document.querySelectorAll('.row:not(.hd)').forEach(el=>el.onclick=()=>select(+el.dataset.id));
    document.querySelectorAll('.row.hd [data-k]').forEach(el=>el.onclick=()=>{const k=el.dataset.k;if(SORT.k===k)SORT.desc=!SORT.desc;else{SORT.k=k;SORT.desc=['ovr','role','pot'].includes(k)}refresh()});
  }catch(e){$('#list').innerHTML='<div class="hint">'+esc(e.message)+'</div>'}
}
async function select(id){SEL=id;try{CUR=await api('/api/player/'+id);render();document.querySelectorAll('.row:not(.hd)').forEach(el=>el.classList.toggle('sel',+el.dataset.id===id))}catch(e){say(e.message,'err')}}
function roleName(s){return s.role_name||('role '+s.role)}
const PRETTY=k=>k.replace(/([A-Z])/g,' $1').replace(/^./,c=>c.toUpperCase());
function abilOpts(kind,val){const cat=META.xf[kind=='G'?'goalie':'skater'];const items=Object.entries(cat).map(([c,n])=>[+c,n]).sort((a,b)=>a[1].localeCompare(b[1]));
  return '<option value="0">— none —</option>'+items.map(([c,n])=>`<option value="${c}"${c==val?' selected':''}>${esc(n)}</option>`).join('')}
function render(){
  const p=CUR,g=p.kind==='G',n=p.xf_slots.silver;
  const inTeam=p.number>0&&p.league&&p.league!='unknown';   // free agents and unknown-bucket players have no team page in the Teams tab
  const attrs=(g?META.goalie_attrs:META.skater_attrs).map(k=>`<div class="attr" data-k="${k}"><span>${PRETTY(k)}</span><input type="number" min="1" max="99" value="${p.attrs[k]}" data-orig="${p.attrs[k]}"></div>`).join('');
  const sil=Array.from({length:n},(_,i)=>`<label class="f">Silver ${i+1}<select class="sil xfsel" data-xfkind="${g?'G':'S'}">${abilOpts(p.kind,p.xf.silver[i]||0)}</select><span class="xfdesc" id="silDesc${i}"></span></label>`).join('');
  const roles=Object.entries(p.role_labels).map(([k,v])=>`<option value="${k}"${+k===p.role?' selected':''}>${k} — ${esc(v)}</option>`).join('');
  $('#detail').innerHTML=`<div class="phead"><div class="pthumb" id="pThumb" title="Click to upload a photo"><span>Upload<br>photo</span></div><div style="flex:1;min-width:0"><h2 style="margin-top:0">${esc(p.first)} ${esc(p.last)}</h2>
  <div class="sub">${p.team||((p.parent?p.parent+({pros:' prospect',ahl:' AHL',other:' rights'}[p.lvl]||'')+' · ':'')+(p.club||'no NHL team'))} · ${p.pos} (${p.hand}-handed) · age ${p.age} · #${p.bio.number} · born ${p.bio.birth_year} · drafted ${p.bio.draft_year} (round ${p.bio.draft_round}, pick ${p.bio.draft_pick})</div>
  <div style="margin-top:6px"><label class="btnlike" for="pPick" title="Choose an image file from your computer to use as this player's portrait">Upload photo</label><input type="file" id="pPick" accept="image/*" style="display:none"> <span class="sub">or drop an image anywhere on this panel, or paste one with Ctrl+V</span></div></div></div>
  <div class="grid2">
    <label class="f">Overall<input id="ovr" type="number" min="40" max="99" value="${p.ovr}"><span class="ovrnote" id="ovrNote">follows the attributes you edit</span></label>
    <label class="f">Role (word under POTENTIAL)<select id="role">${roles}</select></label>
    <label class="f">Potential tag<select id="pot">${['HIGH','MED','LOW'].map(t=>`<option${t===p.pot?' selected':''}>${t}</option>`).join('')}</select></label>
  </div>
  <div class="ovrwarn" id="ovrWarn" style="display:none"></div>
  <h3>X-Factors</h3>
  <div class="grid2 xf"><label class="f"><span class="g">Gold (zone) ability</span><select id="gold" class="xfsel" data-xfkind="${g?'G':'S'}">${abilOpts(p.kind,p.xf.gold)}</select><span class="xfdesc" id="goldDesc"></span></label>${sil}</div>
  <div class="sub" style="margin-top:6px">${g?'Goalies show one gold and up to 4 silver.':'Skaters show one gold and up to 5 silver.'} Only abilities the game itself uses are listed.</div>
  <h3>${g?'Goalie':'Skater'} attributes</h3><div class="attrs">${attrs}</div>
  <div class="sub" style="margin-top:8px">The game does not recalculate overall, so this tool does it for you: editing an attribute moves the overall by the change our own estimate of the formula predicts. You can still type an overall; a warning shows when it does not fit the attributes.</div>
  <div class="bar"><button class="primary" id="apply" title="Write the edits on this screen to the player in memory. Use Save in the top bar to write them to the game file.">Apply to this player</button><button id="rev" title="Discard the edits you made on this screen and reload the player's current values.">Undo changes to this player</button>${inTeam?'<button id="teamBtn" title="Open this player\'s team page in the Teams tab">Show in team</button>':''}<button id="tradeBtn" title="Move this player to another team (opens a team picker). Dressed status and lines are fixed up for you.">Trade</button><button id="replBtn" title="Put a different player in this player's place on the roster, so the new one inherits the roster spot and lines.">Swap in another player</button><button id="relBtn" title="Release this player to free agency (opens a confirmation first).">Release</button><button id="portBtn" title="Add, replace or remove this player's portrait image.">Portrait</button><button id="cmpBtn" title="Add this player to the compare tray above the list (pick 2 to 4 players, then press Compare)">Compare</button></div>`;
  $('#pPick').onchange=e=>{const f=e.target.files[0];e.target.value='';if(f)doPortrait(f)};$('#pThumb').onclick=()=>$('#pPick').click();fillThumb();$('#relBtn').onclick=()=>doRelease();$('#portBtn').onclick=()=>doPortrait();$('#tradeBtn').onclick=()=>doTrade();$('#replBtn').onclick=()=>doReplace();
  if($('#teamBtn'))$('#teamBtn').onclick=()=>{   // hand off to the Teams tab globals and let loadTeams() open the right page
    LEAGUE=p.league=='nhl'?'nhl':p.league;
    TEAM=p.league=='nhl'?p.team:String(p.number);
    try{sessionStorage.setItem('nhl24.league',LEAGUE)}catch(e){}
    const lsel=$('#league');if(lsel)lsel.value=LEAGUE;
    showTab('T');
  };
  document.querySelectorAll('.attr input').forEach(i=>i.oninput=()=>{i.parentElement.classList.toggle('chg',i.value!==i.dataset.orig);ovrPreview(false)});
  $('#ovr').oninput=()=>ovrPreview(true);showOvrWarn(p.ovr_check&&p.ovr_check.warning);
  $('#apply').onclick=apply;$('#rev').onclick=async()=>{try{const r=await api('/api/player/'+SEL,{revert:true});CUR=r.player;render();setStatus(r);refresh();say('Reverted')}catch(e){say(e.message,'err')}};
  // X-Factor pickers: a one-line description of the selected ability under each
  // select, updated live on change (issue #15); the shared tooltip also covers
  // hover/focus of the selects via the .xfsel wiring in xfinfo.js
  const xnote=(sel,id)=>{const el=$(id);if(!el)return;const c=+sel.value;el.textContent=c?XF.info(c).description:''};
  const gsel=$('#gold');
  xnote(gsel,'#goldDesc');gsel.addEventListener('change',()=>xnote(gsel,'#goldDesc'));
  document.querySelectorAll('.sil').forEach((s2,i)=>{xnote(s2,'#silDesc'+i);s2.addEventListener('change',()=>xnote(s2,'#silDesc'+i))});
}
function showOvrWarn(w){const el=$('#ovrWarn');if(!el)return;el.style.display=w?'':'none';el.className='ovrwarn '+(w?w.level:'');el.textContent=w?(w.level==='loud'?'Warning: ':'Note: ')+w.message:''}
let ovrTimer=null;
// live overall: the server applies the same delta rule as the save (tool/ovr_calc.py), so there is one formula.
function ovrPreview(typed){clearTimeout(ovrTimer);ovrTimer=setTimeout(async()=>{
  const at={};document.querySelectorAll('.attr').forEach(el=>{at[el.dataset.k]=+el.querySelector('input').value});
  try{const r=await api('/api/ovrpreview/'+SEL,typed?{attrs:at,ovr:+$('#ovr').value}:{attrs:at});
    if(!typed){$('#ovr').value=r.ovr;$('#ovrNote').textContent='follows the attributes you edit'}else $('#ovrNote').textContent='typed by hand';
    showOvrWarn(r.warning)}catch(e){}},150)}
async function apply(){
  const p=CUR,ch={};
  const ovr=+$('#ovr').value;if(ovr!==p.ovr)ch.ovr=ovr;
  const role=+$('#role').value;if(role!==p.role)ch.role=role;
  const pot=$('#pot').value;if(pot!==p.pot)ch.pot=pot;
  const at={};document.querySelectorAll('.attr').forEach(el=>{const v=+el.querySelector('input').value;if(v!==p.attrs[el.dataset.k])at[el.dataset.k]=v});if(Object.keys(at).length)ch.attrs=at;
  const gold=+$('#gold').value,sil=[...document.querySelectorAll('.sil')].map(s=>+s.value).filter(Boolean);
  if(gold!==p.xf.gold||JSON.stringify(sil)!==JSON.stringify(p.xf.silver))ch.xf={gold,silver:sil};
  if(!Object.keys(ch).length)return say('Nothing changed for this player.','warn');
  try{const r=await api('/api/player/'+SEL,ch);CUR=r.player;render();setStatus(r);refresh();say('Applied (not saved yet): '+r.changes.join('; '))}catch(e){say(e.message,'err')}
}
$('#saveBtn').onclick=async()=>{
  const t=$('#target').value;
  if(!confirmSave){confirmSave=true;$('#saveBtn').textContent='Click again to back up and save to '+$('#target').selectedOptions[0].textContent;return}
  confirmSave=false;$('#saveBtn').textContent='Save';
  const main=t===META.main_slot;
  if(main&&!confirm('That is your MAIN roster. It will be overwritten (its current content is backed up first). Continue?'))return;   // issue #30
  const body={target:t};if(main)body.confirm_main=true;
  try{const r=await api('/api/save',body);setStatus(r);refresh();if(SEL!==null)select(SEL);
    say(`Saved to ${r.saved_label}. Backup of the old slot: ${r.backup||'none (new slot)'}. CRC check: ${r.crc_bad.length?'FAILED '+r.crc_bad.join(','):'ok'}.`,r.crc_bad.length?'err':'ok')}catch(e){say(e.message,'err')}
};
$('#discardBtn').onclick=async()=>{try{const s=await api('/api/discard',{});setStatus(s);refresh();if(SEL!==null)select(SEL);say('All unsaved edits discarded')}catch(e){say(e.message,'err')}};
$('#target').onchange=()=>{confirmSave=false;$('#saveBtn').textContent='Save'};

