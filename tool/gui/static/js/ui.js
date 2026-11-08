function setStatus(s){
  if(typeof TAB!=='undefined'&&TAB==='T')setTimeout(loadTeams,0);
  $('#loaded').textContent=s.loaded?('Loaded: '+s.label):'nothing loaded';
  $('#editedCount').textContent=s.edited+' player'+(s.edited==1?'':'s')+' edited';
  $('#saveBtn').disabled=!s.loaded||!s.edited;$('#discardBtn').disabled=!s.edited;
  if(!s.edited){confirmSave=false;$('#saveBtn').textContent='Save'}
  $('#log').innerHTML=s.log&&s.log.length?'<b>Unsaved changes</b><br>'+s.log.map(l=>esc(l.who)+': '+esc(l.what)).reverse().join('<br>'):'';
  // a save/copy/restore made a new backup - refresh the Backups section if it is on screen (issue #30)
  if(typeof bkLoad==='function'){const nb=document.querySelector('#toolsNav button[data-sec=backups]');if(nb&&nb.classList.contains('on'))bkLoad()}
}
function fillMeta(){
  const sl=META.slots;
  $('#src').innerHTML=sl.map(s=>`<option value="${s.slot}">${esc(s.label)}${s.note?' — '+esc(s.note)+' (read-only)':''}</option>`).join('');
  $('#src').value=sl.some(s=>s.slot=='RosterCustom4')?'RosterCustom4':(sl[0]?sl[0].slot:'');
  $('#target').innerHTML=sl.filter(s=>s.writable).map(s=>`<option value="${s.slot}">${esc(s.label)}</option>`).join('');
  $('#team').innerHTML='<option value="">All teams</option>'+META.teams.map(t=>`<option>${t}</option>`).join('');
  $('#pleague').innerHTML='<option value="">All leagues</option>'+(META.leagues||[]).map(l=>`<option value="${esc(l.key)}">${esc(l.name)}${l.playable?'':' (not playable)'}</option>`).join('');
  const xfopt=c=>Object.entries(META.xf[c]||{}).map(([k,n])=>[+k,n]).sort((a,b)=>a[1].localeCompare(b[1])).map(([k,n])=>`<option value="${k}">${esc(n)}</option>`).join('');
  $('#xf').innerHTML='<option value="0">— any X-Factor —</option><optgroup label="Skater abilities">'+xfopt('skater')+'</optgroup><optgroup label="Goalie abilities">'+xfopt('goalie')+'</optgroup>';
  const P=META.paths||{};
  $('#pathsInfo').innerHTML=P.ok?`<div>Roster saves</div><div><code>${esc(P.saves)}</code></div><div>Backups</div><div><code>${esc(P.backups)}</code></div><div>Portrait folder</div><div><code>${esc(P.portraits)}</code></div><div>Rosters found</div><div>${P.slots} (${P.writable.length} can be saved to)</div><div>How it was found</div><div>${P.source=='chosen'||P.source=='remembered'?'You picked this folder':'Found automatically'}</div>`:'<div>Status</div><div>No game folder set</div>';
  const hv=$('#helpVer');if(hv)hv.textContent=META.version||'unknown';
}
function showSetup(first,err){
  const P=META.paths||{};
  $('#setupTitle').textContent=first?'Where is your NHL 24 game?':'Change game folder';
  $('#setupCancel').style.display=first?'none':'';
  $('#setupPath').value='';$('#setupErr').textContent=err||'';
  const L=P.looked||[];$('#setupLookedBox').style.display=L.length?'':'none';
  $('#setupLooked').innerHTML=L.map(x=>`<div><code>${esc(x)}</code></div>`).join('');
  $('#setup').classList.add('show');setTimeout(()=>$('#setupPath').focus(),50);
}
$('#setupCancel').onclick=()=>$('#setup').classList.remove('show');
$('#changeFolder').onclick=()=>showSetup(false);
async function useFolder(path){
  $('#setupErr').textContent='';
  try{
    const r=await api('/api/setpaths',{path});
    META=r.meta;fillMeta();CUR=null;SEL=null;
    $('#setup').classList.remove('show');$('#list').innerHTML='';$('#detail').innerHTML='<div class="hint">Select a player.</div>';
    setStatus(await api('/api/status'));
    say('Using '+META.paths.saves+' — '+META.paths.slots+' rosters found. Pick one and press Load.');
  }catch(e){$('#setupErr').textContent=e.message}
}
$('#setupGo').onclick=()=>{const v=$('#setupPath').value.trim();if(!v){$('#setupErr').textContent='Type or paste a folder path, or press Browse.';return}useFolder(v)};
$('#setupPath').addEventListener('keydown',e=>{if(e.key==='Enter')$('#setupGo').click()});
$('#setupBrowse').onclick=async()=>{
  const b=$('#setupBrowse');b.disabled=true;b.textContent='Waiting for the folder window…';$('#setupErr').textContent='';
  try{const r=await api('/api/browse',{});if(r.path){$('#setupPath').value=r.path;useFolder(r.path)}}
  catch(e){$('#setupErr').textContent=e.message}
  finally{b.disabled=false;b.textContent='Browse…'}
};
async function init(){
  META=await api('/api/meta');fillMeta();
  if(!META.paths||!META.paths.ok){showSetup(true);return}
  if(META.loaded){setStatus(await api('/api/status'));refresh()}
}
async function fillCopy(){
  const b=(await api('/api/backups')).backups;
  $('#copySrc').innerHTML='<optgroup label="Rosters">'+META.slots.map(x=>`<option value="${x.slot}">${esc(x.label)}</option>`).join('')+'</optgroup><optgroup label="Backups (newest first)">'+b.map(x=>`<option value="backup:${esc(x.name)}">${esc(x.name)} — ${x.when}${x.from?' — was '+esc(x.from):''}</option>`).join('')+'</optgroup>';
  $('#copyDst').innerHTML=META.slots.filter(x=>x.writable).map(x=>`<option value="${x.slot}">${esc(x.label)}</option>`).join('');
}
$('#copyToggle').onclick=async()=>{const p=$('#copyPanel');if(p.style.display==='none'){await fillCopy();p.style.display='block'}else p.style.display='none'};
let confirmCopy=false;
function resetCopy(){confirmCopy=false;$('#copyBtn').textContent='Copy'}
$('#copyCancel').onclick=()=>{resetCopy();$('#copyPanel').style.display='none'};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('#copyPanel').style.display!=='none')$('#copyCancel').click()});
['copySrc','copyDst'].forEach(id=>$('#'+id).onchange=()=>{confirmCopy=false;$('#copyBtn').textContent='Copy'});
$('#copyBtn').onclick=async()=>{
  const src=$('#copySrc').value,dst=$('#copyDst').value;
  if(!confirmCopy){confirmCopy=true;$('#copyBtn').textContent='Click again to overwrite '+$('#copyDst').selectedOptions[0].textContent;return}
  confirmCopy=false;$('#copyBtn').textContent='Copy';
  const main=dst===META.main_slot;
  if(main&&!confirm('That is your MAIN roster. It will be overwritten (its current content is backed up first). Continue?'))return;   // issue #30
  const body={source:src,target:dst};if(main)body.confirm_main=true;
  try{const r=await api('/api/copy',body);setStatus(r);refresh();if(SEL!==null)select(SEL).catch(()=>{});
    say(`Copied into ${r.saved_label}. Backup of what was there: ${r.backup||'none'}. Check: ${r.crc_bad.length?'FAILED '+r.crc_bad.join(','):'ok'}.`,r.crc_bad.length?'err':'ok')}catch(e){say(e.message,'err')}
};
$('#loadBtn').onclick=async()=>{try{setStatus(await api('/api/load',{slot:$('#src').value}));SEL=null;$('#detail').innerHTML='<div class="hint">Select a player.</div>';refresh();say('Loaded '+$('#src').selectedOptions[0].textContent.split(' — ')[0])}catch(e){say(e.message,'err')}};
