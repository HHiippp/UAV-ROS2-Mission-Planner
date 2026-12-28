'use strict';
const $ = id => document.getElementById(id);
let last = null, apiOnline = false, pending = false, points = [], previousSim = null, lastSampleSim = null;
const modes = {0:'Ổn định',4:'Điều khiển tự động',9:'Hạ cánh',5:'Giữ vị trí',6:'Trở về'};
const phases = ['CONNECT','GUIDED','PREARM','ARM','TAKEOFF','HOLD','LAND','DONE'];
function node(tag, text, cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e;}
function readable(text){return String(text??'').replace(/Gazebo/gi,'môi trường mô phỏng').replace(/WSL/gi,'môi trường chạy').replace(/ROS 2|ROS/gi,'hệ thống').replace(/backend/gi,'ứng dụng').replace(/disarm/gi,'tắt động cơ').replace(/failsafe/gi,'cảnh báo an toàn').replace(/\bLAND\b/g,'hạ cánh');}
function phaseName(p){if(p?.startsWith('LEVEL_'))return 'Mức cao '+p.split('_').at(-1);if(p?.startsWith('WAYPOINT_'))return 'Điểm '+p.split('_').at(-1);return ({IDLE:'Sẵn sàng',QUEUED:'Đang chuẩn bị',CONNECT:'Kết nối',GUIDED:'Tự động',PREARM:'Kiểm tra',ARM:'Bật động cơ',TAKEOFF:'Cất cánh',HOLD:'Giữ độ cao',LAND:'Hạ cánh',DONE:'Hoàn thành',FAILED:'Chưa hoàn thành',ABORT:'Dừng nhiệm vụ',RECOVERY_LAND:'Hạ cánh phục hồi',RECOVERY_RESULT:'Kết quả phục hồi',CHECK_ROUTE:'Kiểm tra đường bay',PLAN:'Đường bay',SIM_PAUSE:'Tạm dừng',SIM_RESUME:'Tiếp tục',REQUEST:'Yêu cầu',ERROR:'Có lỗi'})[p]??readable(p);}
function notify(text,bad=false){const message=readable(text);if($('notice').textContent!==message)$('notice').textContent=message;$('notice').classList.toggle('bad',bad);}
async function api(url,options={}){const response=await fetch(url,{cache:'no-store',...options});const d=await response.json();if(!response.ok)throw new Error(typeof d.detail==='string'?d.detail:'Yêu cầu không hợp lệ. Kiểm tra thông số.');return d;}
function buttons(){const s=last?.status;const ready=apiOnline&&last?.connected&&last?.simulation_paused!==true;$('start').disabled=!ready||pending||last.active||!s||s.armed||s.flying||s.failsafe.length>0||Math.abs(last.position?.z??99)>.5;$('controlROS').hidden=!apiOnline||!!last?.connected||last?.simulation_paused===true;
 $('pauseSim').hidden=last?.simulation_paused===true;
 $('resumeSim').hidden=last?.simulation_paused!==true;
 $('missionResult').hidden=!last?.run_id||last.active||!['DONE','FAILED'].includes(last.phase);
 for(const id of ['planTakeoff','planHold'])$(id).disabled=!!last?.active||pending;
 $('land').disabled=!ready||pending;$('altitude').disabled=$('hold').disabled=$('missionType').disabled=$('side').disabled=$('autoPause').disabled=!!last?.active||pending;$('pauseSim').disabled=!ready||pending||last.active||!s||s.armed||s.flying;$('resumeSim').disabled=!apiOnline||pending||!!last?.active;}
function svgEl(tag,attrs,text){const e=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v]of Object.entries(attrs))e.setAttribute(k,v);if(text!==undefined)e.textContent=text;return e;}
function chart(id,data){const svg=$(id);svg.replaceChildren();const W=700,H=250,L=45,R=15,T=15,B=35;let finite=data.filter(p=>Number.isFinite(p.t)&&Number.isFinite(p.z));let lo=finite.length?Math.min(...finite.map(p=>p.t)):0;let hi=finite.length?Math.max(...finite.map(p=>p.t)):10;if(hi<=lo)hi=lo+1;let zmin=Math.min(0,...finite.map(p=>p.z)),zmax=Math.max(4,...finite.map(p=>p.z));const x=t=>L+(t-lo)/(hi-lo)*(W-L-R),y=z=>H-B-(z-zmin)/(zmax-zmin)*(H-T-B);for(let i=0;i<5;i++){let z=zmin+(zmax-zmin)*i/4;svg.append(svgEl('line',{x1:L,y1:y(z),x2:W-R,y2:y(z),stroke:'#e7ede9'}),svgEl('text',{x:L-8,y:y(z)+4,'text-anchor':'end'},z.toFixed(1)));}svg.append(svgEl('text',{x:L,y:245},lo.toFixed(1)+' s'),svgEl('text',{x:W-R,y:245,'text-anchor':'end'},hi.toFixed(1)+' s'),svgEl('text',{x:5,y:12},'m'));if(finite.length){svg.append(svgEl('polyline',{points:finite.map(p=>x(p.t)+','+y(p.z)).join(' '),fill:'none',stroke:'#17755f','stroke-width':2.5,'stroke-linejoin':'round'}));}}
function formatFlightDuration(seconds){
  if(!Number.isFinite(seconds))return '—';
  const total=Math.floor(seconds);
  return String(Math.floor(total/60)).padStart(2,'0')+':'+String(total%60).padStart(2,'0');
}
function render(s){last=s;window.flightdeckState=s;window.dispatchEvent(new CustomEvent("flightdeck:state",{detail:s}));$('control').classList.toggle('has-data',!!s.position);const good=s.connected;const status=s.status, pos=s.position;$('connection').textContent=s.simulation_paused===true?'Ⅱ Mô phỏng tạm dừng':good?'● UAV đã kết nối':'● Chưa có dữ liệu mới';$('connection').classList.toggle('online',good);$('height').textContent=pos?pos.z.toFixed(2)+' m':'—';$('x').textContent=pos?pos.x.toFixed(2):'—';$('y').textContent=pos?pos.y.toFixed(2):'—';$('mode').textContent=status?(modes[status.mode]??'MODE '+status.mode):'—';$('armed').textContent=status?(status.armed?'Động cơ đang bật':'Động cơ đang tắt'):'Chưa có dữ liệu';$('flight').textContent=status?(status.flying?'Đang bay':'Trên mặt đất'):'—';$('failsafe').textContent=status?(status.failsafe.length?'Cảnh báo: '+status.failsafe.join(', '):'Không có cảnh báo'):'Chờ dữ liệu';$('flightDuration').textContent=formatFlightDuration(s.flight_duration_s);$('flightDurationState').textContent=s.flight_timing_active?'Đang bay':Number.isFinite(s.flight_duration_s)?'Chuyến bay gần nhất':'Chưa cất cánh';$('simState').textContent=s.simulation_paused===true?'TẠM DỪNG':s.clock_stalled?'ĐỒNG HỒ CHƯA TIẾN':'ĐANG CHẠY';$('missionElapsed').textContent=s.mission_elapsed_s==null?'—':s.mission_elapsed_s.toFixed(1);$('phase').textContent=phaseName(s.phase);$('runLabel').textContent=s.run_id??'Chưa có nhiệm vụ web';if(previousSim!==null&&s.sim_s<previousSim){points=[];lastSampleSim=null;}if(good&&pos&&s.sim_s!==lastSampleSim){points.push({t:s.sim_s,z:pos.z});points=points.slice(-400);lastSampleSim=s.sim_s;}previousSim=s.sim_s;chart('livePlot',points);xyChart('xyPlot',s.path,s.route);$('plotEmpty').hidden=points.length>0;$('progress').replaceChildren(...(s.route?.length?[...phases.slice(0,6),...s.route.slice(1).map((_,i)=>'WAYPOINT_'+(i+1)),...phases.slice(6)]:phases).map(p=>node('span',phaseName(p),'step'+(p===s.phase?' current':''))));$('events').replaceChildren(...s.events.slice().reverse().map(e=>{let row=node('div','','event');row.append(node('time',e.time),node('b',phaseName(e.phase)),node('span',e.phase==='ERROR'||e.phase==='ABORT'||e.phase==='RECOVERY_RESULT'?readable(e.message):'Đã ghi nhận: '+phaseName(e.phase).toLowerCase()));return row;}));if(!s.events.length)$('events').append(node('p','Chưa có sự kiện.','muted'));buttons();}
async function poll(){try{const s=await api('/api/status');apiOnline=true;render(s);if(s.error)notify(s.error,true);
 else if(s.simulation_paused===true)notify('Mô phỏng đang tạm dừng. Bấm Tiếp tục để chạy.');
 else if(!s.connected)notify(!s.pose_received&&!s.status_received?'Đang chờ Gazebo và dữ liệu UAV.':'Dữ liệu mô phỏng chưa cập nhật. Xem kết nối ROS.');
 else if(s.active)notify('Đang thực hiện · '+phaseName(s.phase));
 else if(s.phase==='DONE')notify('Nhiệm vụ hoàn thành. UAV đã hạ cánh và tắt động cơ.');
 else if(s.status?.failsafe?.length)notify('Cảnh báo UAV · '+s.status.failsafe.join(', '),true);
 else if($('start').disabled)notify('Chờ UAV ở mặt đất và tắt động cơ.');
 else notify('Sẵn sàng bắt đầu nhiệm vụ mô phỏng.');}catch(e){apiOnline=false;window.dashboardOffline?.();buttons();$('connection').textContent='● Mất kết nối ứng dụng';$('connection').classList.remove('online');notify('Không kết nối được ứng dụng. Kiểm tra terminal chạy chương trình web. Dữ liệu trên màn hình có thể đã cũ.',true);}finally{setTimeout(poll,!document.hidden&&last?.active?250:700);}}
async function command(url,body){pending=true;buttons();try{const result=await api(url,{method:'POST',headers:{'Content-Type':'application/json','X-UAV-Control':'local'},body:JSON.stringify(body??{})});notify(result.message??(result.paused?'Đã yêu cầu tạm dừng Môi trường mô phỏng.':'Đã yêu cầu tiếp tục Môi trường mô phỏng.'));}catch(e){notify(e.message,true);}finally{pending=false;buttons();}}
$('missionForm').addEventListener('submit',e=>{e.preventDefault();if($('start').disabled)return;let route=[],pattern={};try{pattern=readPattern();if($('missionType').value==='waypoints')route=readRoute();}catch(err){notify(err.message,true);return;}command('/api/mission',{altitude:Number($('altitude').value),hold:Number($('hold').value),mission_type:$('missionType').value,side:Number($('side').value),auto_pause:$('autoPause').checked,points:route,...pattern});});$('land').onclick=()=>command('/api/land');$('pauseSim').onclick=()=>command('/api/simulation',{paused:true});$('resumeSim').onclick=()=>command('/api/simulation',{paused:false});$('missionType').onchange=()=>{$('sideField').hidden=$('missionType').value!=='square';$('routeField').hidden=$('missionType').value!=='waypoints';$('missionDescription').textContent=$('missionType').value==='waypoints'?'Cất cánh → giữ độ cao → các điểm đã nhập → trở về → hạ cánh.':$('missionType').value==='square'?'Cất cánh → giữ độ cao → 4 góc hình vuông → hạ cánh.':'Cất cánh → giữ độ cao → hạ cánh.';};
$('missionResult').onclick=()=>{
  if(!last?.run_id)return;
  $('resetFilters').click();
  showWorkspace('history');
  selectRun(last.run_id);
};
function runDisplayName(id,summary){
  const name=missionLabels[summary?.config?.mission_type]??'Phiên mô phỏng';
  const parts=id.match(/^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z/);
  if(!parts)return name+' · '+id;
  const [,year,month,day,hour,minute,second]=parts.map(Number);
  const date=new Date(Date.UTC(year,month-1,day,hour,minute,second));
  return name+' · '+date.toLocaleString('vi-VN',{dateStyle:'short',timeStyle:'short'});
}
let runRequest=0; async function selectRun(id){const seq=++runRequest;$('runContent').hidden=true;$('detailTitle').textContent=id;$('detailText').textContent='Đang tải phiên…';try{const d=await api('/api/runs/'+encodeURIComponent(id));if(seq!==runRequest)return;$('runContent').hidden=false;window.dispatchEvent(new CustomEvent('flightdeck:replay',{detail:d}));$('detailTitle').textContent=d.title||runDisplayName(id,d.summary);$('detailText').textContent='Kết quả: '+(d.summary.outcome==='success'?'Hoàn thành':d.summary.outcome==='failed'?'Chưa hoàn thành':'Đang chờ kết quả');if(d.summary.outcome==='failed'&&d.summary.reason)$('detailText').textContent+=' · '+readable(d.summary.reason);if(Number.isFinite(d.summary.flight_duration_sim_s))$('detailText').textContent+=' · Thời lượng chuyến bay: '+formatFlightDuration(d.summary.flight_duration_sim_s);if(d.summary.evaluation){const ev=d.summary.evaluation;$('detailText').textContent+=' · Sai số độ cao (RMSE): '+(ev.altitude_rmse_m==null?'—':ev.altitude_rmse_m.toFixed(3)+' m')+' · Sai số đường bay (RMSE): '+(ev.route_rmse_m==null?'—':ev.route_rmse_m.toFixed(3)+' m')+' · Quãng đường lấy mẫu: '+ev.distance_sampled_m.toFixed(2)+' m';}chart('historyPlot',d.points);let route=[];const c=d.summary.config;if(c?.mission_type==='square'&&d.points.length){const {x,y}=d.points[0],s=c.side;route=[{x,y},{x:x+s,y},{x:x+s,y:y+s},{x,y:y+s},{x,y}];}if(['waypoints','rectangle','circle','survey'].includes(c?.mission_type)&&d.points.length){const o=d.points[0];route=[o,...(c.points??[]).map(v=>({x:o.x+v[0],y:o.y+v[1]})),o];}xyChart('historyXY',d.points,route);$('historyPerf').textContent=d.performance?'Hiệu năng: '+d.performance.samples+' mẫu · CPU môi trường chạy TB: '+(d.performance.wsl_cpu_mean==null?'—':d.performance.wsl_cpu_mean.toFixed(1)+'%')+' · Tốc độ mô phỏng TB: '+(d.performance.rtf_mean==null?'—':(d.performance.rtf_mean*100).toFixed(1)+'%')+' · Xem tệp dữ liệu để phân tích chi tiết.':'Phiên này chưa có tổng kết hiệu năng.';$('downloads').replaceChildren(...['telemetry.csv','events.jsonl','summary.json',...(d.performance?['performance.csv','performance_summary.json']:[])].map(file=>{const a=node('a','↓ '+file);a.href='/api/runs/'+encodeURIComponent(id)+'/download/'+file;a.download='';return a;}));}catch(e){if(seq===runRequest){$('runContent').hidden=true;$('detailText').textContent='Không tải được phiên. '+e.message;}}}
let historyRequest;
function loadRuns() {
  if(historyRequest)return historyRequest;
  historyRequest=(async()=>{
    try {archiveView.set(await api('/api/runs'));}
    catch(e){$('scope').textContent='Không thể làm mới lịch sử. '+e.message;}
    finally {historyRequest=null;}
  })();
  return historyRequest;
}
setInterval(()=>{
  if(!document.hidden&&['history','overview','performance'].some(id=>!$(id).hidden))loadRuns();
},10000);
function openFlightdeckTab(id, record=true) {
  const tabs=[...document.querySelectorAll('.tab')];
  if(!tabs.some(tab=>tab.id===id))id='overview';
  for(const tab of tabs)tab.hidden=tab.id!==id;
  if(record&&location.hash!=='#'+id)history.pushState(null,'','#'+id);
  if(id==='history')loadRuns();
  window.dispatchEvent(new CustomEvent('flightdeck:tab',{detail:id}));
}
for(const button of document.querySelectorAll('[data-tab]')){
  button.onclick=()=>openFlightdeckTab(button.dataset.tab);
}
window.addEventListener('hashchange',()=>openFlightdeckTab(location.hash.slice(1),false));$('refresh').onclick=loadRuns;chart('historyPlot',[]);xyChart('historyXY',[],[]);poll();

function xyChart(id,data,route=[]){
 const svg=$(id);svg.replaceChildren();const actual=data.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)),planned=route.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)),all=[...actual,...planned];
 const W=700,H=330,L=55,R=30,T=25,B=35;let xmin=Math.min(0,...all.map(p=>p.x)),xmax=Math.max(1,...all.map(p=>p.x)),ymin=Math.min(0,...all.map(p=>p.y)),ymax=Math.max(1,...all.map(p=>p.y));
 const scale=Math.min((W-L-R)/(xmax-xmin+2),(H-T-B)/(ymax-ymin+2)),cx=(xmin+xmax)/2,cy=(ymin+ymax)/2,px=x=>(L+W-R)/2+(x-cx)*scale,py=y=>(T+H-B)/2-(y-cy)*scale;
 for(let i=0;i<5;i++){let x=xmin+(xmax-xmin)*i/4,y=ymin+(ymax-ymin)*i/4;svg.append(svgEl('line',{x1:px(x),x2:px(x),y1:T,y2:H-B,stroke:'#edf1ee'}),svgEl('text',{x:px(x),y:H-12,'text-anchor':'middle'},x.toFixed(1)),svgEl('line',{x1:L,x2:W-R,y1:py(y),y2:py(y),stroke:'#edf1ee'}),svgEl('text',{x:L-8,y:py(y)+4,'text-anchor':'end'},y.toFixed(1)));}
 svg.append(svgEl('text',{x:W-R,y:H-12},'X →'),svgEl('text',{x:10,y:15},'Y ↑'));
 if(planned.length){svg.append(svgEl('polyline',{points:planned.map(p=>px(p.x)+','+py(p.y)).join(' '),fill:'none',stroke:'#a2b7ad','stroke-width':2,'stroke-dasharray':'6 5'}));planned.slice(1).forEach((p,i)=>svg.append(svgEl('text',{x:px(p.x)+7,y:py(p.y)-8},'P'+(i+1))));}
 if(id==='xyPlot'&&last?.active&&last.phase?.startsWith('WAYPOINT_')){const i=Number(last.phase.split('_').at(-1)),target=planned[i];if(target)svg.append(svgEl('circle',{cx:px(target.x),cy:py(target.y),r:10,fill:'none',stroke:'#c77e2b','stroke-width':2}),svgEl('text',{x:px(target.x)+13,y:py(target.y)+15},'Điểm đích'));}
 if(actual.length){svg.append(svgEl('polyline',{points:actual.map(p=>px(p.x)+','+py(p.y)).join(' '),fill:'none',stroke:'#17755f','stroke-width':2.5}));let p=actual[actual.length-1];svg.append(svgEl('circle',{cx:px(p.x),cy:py(p.y),r:4,fill:'#17755f'}));if(actual.length>1){const prev=actual[actual.length-2],dx=p.x-prev.x,dy=p.y-prev.y;if(Math.hypot(dx,dy)>.002){svg.append(svgEl('path',{d:'M 10 0 L -6 -5 L -3 0 L -6 5 Z',fill:'#2459a9',transform:'translate('+px(p.x)+' '+py(p.y)+') rotate('+(Math.atan2(-dy,dx)*180/Math.PI)+')'}));}}}else svg.append(svgEl('text',{x:W/2,y:H/2,'text-anchor':'middle'},'Chờ dữ liệu quỹ đạo'));
}
