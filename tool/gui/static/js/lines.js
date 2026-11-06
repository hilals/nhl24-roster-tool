function doRelease(){const p=CUR;if(!p.team&&p.lvl!=='ahl'&&p.lvl!=='pros')return say('Only players with a roster row can be released.','warn');
  modal(`<h3 style="margin-top:0">Release ${esc(p.first)} ${esc(p.last)}?</h3><div class="sub">He becomes a free agent (there is no way to delete a player from the game). A spare free agent of the same position takes his roster row, jersey and line spot so nothing is left empty. Use Discard before saving, or restore a backup, to undo.</div><div class="bar"><button class="primary" id="rgo" title="Release the player to free agency">Release</button><button id="mc">Cancel</button></div>`);
  $('#mc').onclick=closeModal;$('#rgo').onclick=async()=>{closeModal();try{opDone(await api('/api/release',{id:p.id}))}catch(e){say(e.message,'err')}}}
function doTrade(){const p=CUR;if(!p.team&&p.lvl!=='ahl'&&p.lvl!=='pros')return say('Trades work between players that have a roster row (NHL / AHL / prospects).','warn');
  pickPlayer('Trade '+p.first+' '+p.last+' for…','Same position group. The two players swap teams, owning NHL clubs, jersey numbers and line spots.',GRP[p.pos],'nhl',async id=>{try{opDone(await api('/api/trade',{a:p.id,b:id}))}catch(e){say(e.message,'err')}})}
function doReplace(){const p=CUR;
  pickPlayer('Swap in a player for '+p.first+' '+p.last,'He takes '+p.first+"'s roster row (team, jersey, line spot). "+p.first+' goes to the new player\'s old team, or becomes a free agent if he had none.',GRP[p.pos],'other',async id=>{try{opDone(await api('/api/replace',{out:p.id,in:id}))}catch(e){say(e.message,'err')}})}
async function openLines(tri){
  try{const r=await api('/api/lines/'+tri);const by=g=>r.players.filter(p=>p.group===g).sort((a,b)=>b.ovr-a.ovr);
    const PL={};r.players.forEach(p=>PL[p.id]=p);
    const sel=(g,i,lab,def)=>`<label>${lab}<select class="ls" data-g="${g}">${by(g).map(p=>`<option value="${p.id}"${p.id===def?' selected':''}>${esc(p.name)} (${p.pos} ${p.hand} ${p.ovr})</option>`).join('')}</select></label>`;
    let F='';for(let k=0;k<4;k++)['LW','C','RW'].forEach((pp,j)=>F+=sel('F',k,`Line ${k+1} · ${pp}`,r.default.F[3*k+j]));
    let D='';for(let k=0;k<3;k++)['LD','RD'].forEach((pp,j)=>D+=sel('D',k,`Pair ${k+1} · ${pp==='LD'?'left D':'right D'}`,r.default.D[2*k+j]));
    const Gg=sel('G',0,'Starter',r.default.G[0])+sel('G',1,'Backup',r.default.G[1]);
    const SP=(r.modes||[]).map(md=>`<details class="spd" style="margin:.4em 0"><summary style="cursor:pointer">${esc(md.label)}</summary><div class="lg">${md.slots.map((sl,j)=>`<label>${esc(sl)}<select class="sp" data-m="${md.key}" data-j="${j}" data-cur="${md.values[j]==null?'':md.values[j]}"></select></label>`).join('')}</div></details>`).join('');
    const note=r.real_lines?'Everything below is read from the roster, in the same order the game shows. Each pick goes into exactly that slot. A player keeps his power-play, penalty-kill and extra roles when he changes line; a player who stops dressing hands his roles to whoever takes his even-strength spot. Everyone not picked becomes a scratch.':'<b style="color:#e66">Warning: this team\'s line slots could not be read'+(r.lines_problem?' ('+esc(r.lines_problem)+')':'')+', so the order below is only a guess and power-play / penalty-kill lines cannot be edited. Pressing Set lines re-deals the slots by a statistical rule that may not match what the game shows, and can undo lines you set in game.</b> Everyone not picked becomes a scratch.';
    modal(`<h3 style="margin-top:0">${tri} lines</h3><div class="sub">${note}</div>
      <h3>Forwards</h3><div class="lg">${F}</div><h3>Defence (3 pairs)</h3><div class="lg lg2">${D}</div><h3>Goalies</h3><div class="lg">${Gg}</div>
      ${r.modes?`<h3>Power play, penalty kill and extra lines</h3><div class="sub">Open a section to change it. Only the 20 players picked above can be used. A slot left on "(replacement takes over)" goes to whoever takes over the even-strength spot of the player who held it.</div>${SP}`:''}
      <div class="bar"><button class="primary" id="lgo" title="Apply the lines chosen above">Set lines</button><button id="mc">Cancel</button></div>`);
    const fillSp=()=>{const ids=[...document.querySelectorAll('.ls')].map(s=>+s.value);
      document.querySelectorAll('select.sp').forEach(s=>{const want=s.dataset.cur;
        s.innerHTML='<option value="">(replacement takes over)</option>'+ids.map(id=>`<option value="${id}">${esc(PL[id].name)} (${PL[id].pos} ${PL[id].hand} ${PL[id].ovr})</option>`).join('');
        s.value=(want!==''&&ids.includes(+want))?want:''})};
    document.querySelectorAll('select.sp').forEach(s=>s.onchange=()=>{s.dataset.cur=s.value});
    document.querySelectorAll('.ls').forEach(s=>s.onchange=fillSp);fillSp();
    $('#mc').onclick=closeModal;
    $('#lgo').onclick=async()=>{const g=k=>[...document.querySelectorAll('.ls[data-g="'+k+'"]')].map(s=>+s.value);
      const special={};document.querySelectorAll('select.sp').forEach(s=>{(special[s.dataset.m]=special[s.dataset.m]||[])[+s.dataset.j]=s.value===''?null:+s.value});
      try{closeModal();opDone(await api('/api/lines/'+tri,{F:g('F'),D:g('D'),G:g('G'),special:r.modes?special:undefined}))}catch(e){say(e.message,'err')}}
  }catch(e){say(e.message,'err')}}
