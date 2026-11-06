// ---- teams tab
let TEAM=null,TAB='P';
function showTab(t){TAB=t;$('#tabP').classList.toggle('on',t==='P');$('#tabT').classList.toggle('on',t==='T');$('#tabX').classList.toggle('on',t==='X');
  document.querySelector('main:not(#teamsMain):not(#toolsMain)').style.display=t==='P'?'':'none';$('#teamsMain').style.display=t==='T'?'grid':'none';$('#toolsMain').style.display=t==='X'?'grid':'none';
  if(t==='T')loadTeams()}
$('#tabP').onclick=()=>showTab('P');$('#tabT').onclick=()=>showTab('T');$('#tabX').onclick=()=>showTab('X');
async function loadTeams(){
  try{const r=await api('/api/teams');
    $('#teamList').innerHTML='<div class="trow hd"><div>Team</div><div>Status</div><div class="num">Skaters</div><div class="num">Goalies</div></div>'+r.teams.map(t=>`<div class="trow${TEAM===t.team?' sel':''}" data-t="${t.team}" title="${esc(t.issues.join('\n'))}"><b>${t.team}</b><div class="${t.ok?'ok':'bad'}">${t.ok?'OK':t.issues.length+' issue'+(t.issues.length>1?'s':'')}</div><div class="num ${t.dressed_skaters==18?'ok':'bad'}">${t.dressed_skaters}/18</div><div class="num ${t.dressed_goalies==2?'ok':'bad'}">${t.dressed_goalies}/2</div></div>`).join('');
    document.querySelectorAll('.trow:not(.hd)').forEach(el=>el.onclick=()=>openTeam(el.dataset.t));
    if(TEAM)openTeam(TEAM)}
  catch(e){$('#teamList').innerHTML='<div class="hint">'+esc(e.message)+'</div>'}
}
async function openTeam(t){
  TEAM=t;document.querySelectorAll('.trow:not(.hd)').forEach(el=>el.classList.toggle('sel',el.dataset.t===t));
  try{const r=await api('/api/team/'+t);const G={F:'Forwards',D:'Defence',G:'Goalies'};let h=`<h2 style="margin:12px 10px 0">${t} <button id="linesBtn" style="font-size:12px;margin-left:10px" title="Open the line editor for this team (forward, defence, goalie lines, power play and penalty kill)">Edit lines</button></h2><div class="sub" style="margin:0 10px">${r.players.length} players on the NHL roster · dressed ${r.dressed_skaters} skaters + ${r.dressed_goalies} goalies</div>`;
    if(r.issues.length)h+='<div class="issues">'+r.issues.map(x=>'<div>⚠ '+esc(x)+'</div>').join('')+'<div style="margin-top:6px"><button id="fixBtn" style="font-size:12px" title="Rebuild the lines of this team automatically">Fix lines</button> <small>re-deals the default 18 skaters + 2 goalies from the players who have roster rows</small></div></div>';
    for(const g of ['F','D','G']){const L=r.players.filter(p=>p.group===g);const d=L.filter(p=>p.dressed).length;
      h+=`<div class="grp"><span>${G[g]}</span><span>${d} dressed of ${L.length}</span></div>`+L.map(p=>`<div class="prow${p.dressed?'':' off'}" data-id="${p.id}"><span class="dr" title="${p.dressed?'dressed':'not dressed (scratched)'}">${p.dressed?'●':'○'}</span><div>${esc(p.first)} ${esc(p.last)}${p.edited?' <span class="dot">●</span>':''}</div><div>${p.pos}</div><div>${esc(roleName(p))}</div><div class="tag ${p.pot}">${p.pot}</div><div class="num">${p.age}</div><div class="num"><b>${p.ovr}</b></div></div>`).join('')}
    if(r.not_dressable.length)h+='<div class="grp"><span>On the team but without a roster row (cannot be dressed)</span></div>'+r.not_dressable.map(p=>`<div class="prow off" data-id="${p.id}"><span>–</span><div>${esc(p.first)} ${esc(p.last)}</div><div>${p.pos}</div><div>${esc(roleName(p))}</div><div class="tag ${p.pot}">${p.pot}</div><div class="num">${p.age}</div><div class="num"><b>${p.ovr}</b></div></div>`).join('');
    $('#teamDetail').innerHTML=h;$('#linesBtn').onclick=()=>openLines(t);if($('#fixBtn'))$('#fixBtn').onclick=async()=>{try{opDone(await api('/api/autofix',{team:t}));openTeam(t)}catch(e){say(e.message,'err')}};
    document.querySelectorAll('.prow').forEach(el=>el.onclick=()=>{showTab('P');select(+el.dataset.id)})}
  catch(e){$('#teamDetail').innerHTML='<div class="hint">'+esc(e.message)+'</div>'}
}

