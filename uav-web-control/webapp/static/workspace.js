'use strict';
function showWorkspace(id){const b=document.querySelector('[data-tab="'+id+'"]');if(b)b.click();}
$('openPlanner').onclick=()=>showWorkspace('planner');
let planPoints=[],graphData=null,loadedPlan=null;
function planEditable(){if(last?.active)throw new Error('Chờ nhiệm vụ kết thúc trước khi sửa đường bay.');}
function paintPlanGeometry(){
 for(const [planner,control] of [['planTakeoff','altitude'],['planHold','hold']]){
   const field=$(planner);
   if(field&&document.activeElement!==field)field.value=$(control).value;
 }
 const summary=$('planSummary');
 if(summary){
   $('planUse').disabled=!planPoints.length;
   $('planAdd').disabled=planPoints.length>=8;
   for(const id of ['planClear','planSave','planUndo','planHeightAll'])$(id).disabled=!planPoints.length;
   const heights=planPoints.map(p=>p.z);
   const circuit=[{x:0,y:0},...planPoints,{x:0,y:0}];
   const distance=circuit.slice(1).reduce((sum,p,i)=>sum+Math.hypot(p.x-circuit[i].x,p.y-circuit[i].y),0);
   summary.textContent=heights.length
     ? planPoints.length+'/8 điểm · '+Math.min(...heights)+'–'+Math.max(...heights)+' m · '+distance.toFixed(1)+' m theo mặt bằng, gồm đường về'
     : 'Thêm ít nhất một điểm để chuyển sang Điều hành.';
 }

 const svg=$('planMap');svg.replaceChildren();const pos=p=>({x:300+p.x*17,y:210-p.y*17});
 for(let v=-10;v<=10;v+=2){const n=pos({x:v,y:v});svg.append(svgEl('line',{x1:n.x,x2:n.x,y1:40,y2:380,stroke:v===0?'#a5b5cb':'#e4eaf1'}),svgEl('line',{x1:130,x2:470,y1:n.y,y2:n.y,stroke:v===0?'#a5b5cb':'#e4eaf1'}),svgEl('text',{x:n.x,y:402,'text-anchor':'middle'},v),svgEl('text',{x:112,y:n.y+4,'text-anchor':'end'},v));}
 const route=[{x:0,y:0},...planPoints,{x:0,y:0}];svg.append(svgEl('polyline',{points:route.map(p=>{const q=pos(p);return q.x+','+q.y;}).join(' '),fill:'none',stroke:'#2459a9','stroke-width':2,'stroke-dasharray':'5 4'}));
 svg.append(svgEl('circle',{cx:300,cy:210,r:6,fill:'#2b805d'}),svgEl('text',{x:309,y:228},'Cất cánh / trở về'));
 route.slice(1).forEach((point,i)=>{
   const a=pos(route[i]),b=pos(point),dx=b.x-a.x,dy=b.y-a.y,length=Math.hypot(dx,dy);
   if(length<18)return;
   const x=(a.x+b.x)/2,y=(a.y+b.y)/2,ux=dx/length,uy=dy/length;
   svg.append(svgEl('path',{d:'M '+(x-5*ux-4*uy)+' '+(y-5*uy+4*ux)+' L '+x+' '+y+' L '+(x-5*ux+4*uy)+' '+(y-5*uy-4*ux),stroke:'#2459a9','stroke-width':2,fill:'none'}));
 });
 planPoints.forEach((p,i)=>{const q=pos(p);const mark=svgEl('circle',{cx:q.x,cy:q.y,r:7,fill:'#2459a9',tabindex:0,role:'button','aria-label':'Chỉnh điểm '+(i+1)});
 const select=e=>{e.stopPropagation();$('planList').children[i]?.querySelector('input')?.focus();};
 mark.onclick=select;
 mark.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();select(e);}};
 svg.append(mark,svgEl('text',{id:'planLabel'+i,x:q.x+9,y:q.y-8},'P'+(i+1)+' · '+p.z+' m'));});
}
function paintPlan(){
 window.dispatchEvent(new Event('flightdeck:plan-edited'));
 $('planMessage').textContent=planPoints.length?'Đã chọn '+planPoints.length+'/8 điểm.':'';
 paintPlanGeometry();if(typeof paintHeightProfile==='function')paintHeightProfile();$('planList').replaceChildren();if(!planPoints.length)$('planList').append(node('p','Bấm lên lưới để thêm điểm.','hint'));
 planPoints.forEach((point,i)=>{const row=node('div','','point-row');row.append(node('b','P'+(i+1)));for(const axis of ['x','y','z']){const input=document.createElement('input');input.type='number';input.min=axis==='z'?1:-10;input.max=10;input.step=.1;input.value=point[axis];input.setAttribute('aria-label','Điểm '+(i+1)+(axis==='z'?' độ cao':' tọa độ '+axis));input.oninput=()=>{try{planEditable();const v=Number(input.value);if(input.value===''||!Number.isFinite(v)||(axis==='z'?(v<1||v>10):Math.abs(v)>10))return;point[axis]=v;window.dispatchEvent(new Event('flightdeck:plan-edited'));paintPlanGeometry();paintHeightProfile();const label=$('planLabel'+i);if(label)label.textContent='P'+(i+1)+' · '+point.z+' m';}catch(e){$('planMessage').textContent=e.message;}};input.onchange=()=>{try{planEditable();const v=Number(input.value);if(input.value===''||!Number.isFinite(v)||(axis==='z'?(v<1||v>10):Math.abs(v)>10))throw new Error(axis==='z'?'Độ cao từ 1 đến 10 mét.':'X và Y trong ±10 mét.');point[axis]=v;paintPlan();}catch(e){$('planMessage').textContent=e.message;input.value=point[axis];}};row.append(input);}const del=node('button','Xóa','secondary');del.onclick=()=>{try{planEditable();planPoints.splice(i,1);paintPlan();}catch(e){$('planMessage').textContent=e.message;}};const actions=node('div','','point-actions');
 for(const [offset,label] of [[-1,'Lên'],[1,'Xuống']]){
   const move=node('button',label,'secondary');
   const to=i+offset;
   move.disabled=to<0||to>=planPoints.length;
   move.setAttribute('aria-label','Chuyển P'+(i+1)+' '+label.toLowerCase());
   move.onclick=()=>{
     try {
       planEditable();
       [planPoints[i],planPoints[to]]=[planPoints[to],planPoints[i]];
       paintPlan();
       $('planList').children[to]?.querySelector('input')?.focus();
     } catch(e){$('planMessage').textContent=e.message;}
   };
   actions.append(move);
 }
 del.setAttribute('aria-label','Xóa P'+(i+1));
 actions.append(del);row.append(actions);$('planList').append(row);});
}
$('planMap').onclick=e=>{try{planEditable();if(planPoints.length>=8)throw new Error('Đã đủ 8 điểm. Xóa một điểm để thêm.');const point=$('planMap').createSVGPoint();point.x=e.clientX;point.y=e.clientY;const q=point.matrixTransform($('planMap').getScreenCTM().inverse());const x=Math.round((q.x-300)/17*10)/10,y=Math.round((210-q.y)/17*10)/10;if(Math.abs(x)>10||Math.abs(y)>10)return;const z=Number($('planDefaultHeight').value);if(!Number.isFinite(z)||z<1||z>10)throw new Error('Độ cao điểm mới phải từ 1 đến 10 mét.');planPoints.push({x,y,z});$('planMessage').textContent='Đã thêm điểm '+planPoints.length+'.';paintPlan();}catch(err){$('planMessage').textContent=err.message;}};
$('planAdd').onclick=()=>{
 try {
  planEditable();
  if(planPoints.length>=8)return;
  const z=Number($('planDefaultHeight').value);
  if(!Number.isFinite(z)||z<1||z>10)throw Error('Độ cao điểm mới phải từ 1 đến 10 mét.');
  planPoints.push({x:0,y:0,z});
  paintPlan();
  $('planList').lastElementChild?.querySelector('input')?.focus();
 } catch(error){$('planMessage').textContent=error.message;}
};
$('planUndo').onclick=()=>{try{planEditable();planPoints.pop();paintPlan();}catch(e){$('planMessage').textContent=e.message;}};
$('planClear').onclick=()=>{try{planEditable();planPoints=[];paintPlan();}catch(e){$('planMessage').textContent=e.message;}};
for(const [planner,control] of [['planTakeoff','altitude'],['planHold','hold']]){
 const field=$(planner);
 field.addEventListener('input',()=>{
   if(last?.active||!field.checkValidity())return;
   $(control).value=field.value;
   $(control).dispatchEvent(new Event('input'));
   paintHeightProfile();
 });
}
window.addEventListener('flightdeck:tab',e=>{
 if(e.detail==='planner')paintPlan();
});
$('planUse').onclick=()=>{try{planEditable();if(!planPoints.length)throw new Error('Thêm ít nhất một điểm.');if(!$('planTakeoff').reportValidity()||!$('planHold').reportValidity())return;$('routePoints').value=planPoints.map(p=>p.x+', '+p.y+', '+p.z).join('\n');$('missionType').value='waypoints';$('missionType').onchange();loadedPlan={name:window.currentPlanName?.(),route:$('routePoints').value,altitude:$('altitude').value,hold:$('hold').value};
 updateMissionBrief();
 $('routePreview').click();showWorkspace('control');notify('Đã chọn đường bay. Kiểm tra độ cao và bấm Bắt đầu khi sẵn sàng.');}catch(e){$('planMessage').textContent=e.message;}};
function updateMissionBrief(){
 const type=$('missionType').value, settings=[$('routePoints').value,$('altitude').value,$('hold').value];
 const unchanged=type==='waypoints'&&loadedPlan&&settings.every((value,i)=>value===[loadedPlan.route,loadedPlan.altitude,loadedPlan.hold][i]);
 const label=unchanged?(loadedPlan.name||'Bản nháp đã nạp'):'Nhiệm vụ tùy chỉnh';
 const count=type==='waypoints'?settings[0].split('\n').filter(line=>line.trim()).length:0;
 $('missionBrief').textContent=label+' · '+(missionLabels[type]??type)+(count?' · '+count+' điểm':'')
   +' · '+settings[1]+' m · Giữ '+settings[2]+' giây';
}
$('missionForm').addEventListener('input',updateMissionBrief);
$('missionForm').addEventListener('change',updateMissionBrief);
window.addEventListener('flightdeck:tab',e=>{if(e.detail==='control')updateMissionBrief();});
$('planSave').onclick=()=>{if(!planPoints.length){$('planMessage').textContent='Chưa có điểm bay.';return;}const url=URL.createObjectURL(new Blob([JSON.stringify({coordinates:'XY offsets from takeoff; Z metres above home',points:planPoints,return_to_start:true,return_altitude:'last waypoint',takeoff_altitude:Number($('altitude').value)},null,2)],{type:'application/json'}));const a=node('a','');a.href=url;a.download='duong-bay.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
function paintGraph(){if(!graphData)return;if(typeof paintEndpointGraph==='function')paintEndpointGraph(graphData);const q=$('graphSearch').value.toLowerCase();$('nodeList').replaceChildren(...graphData.nodes.filter(n=>n.name.toLowerCase().includes(q)).map(n=>node('div',n.name)));$('topicRows').replaceChildren(...graphData.topics.filter(t=>(t.name+' '+t.types.join(' ')).toLowerCase().includes(q)).map(t=>cells([t.name,t.types.join(', '),t.publishers??'—',t.subscribers??'—'])));$('nodeCount').textContent=graphData.age_s===null?'—':graphData.nodes.length;$('topicCount').textContent=graphData.age_s===null?'—':graphData.total_topics;$('graphAge').textContent=graphData.age_s===null?'Chưa có bản ghi':'Cập nhật cách đây '+graphData.age_s.toFixed(0)+' giây';$('graphMessage').textContent=graphData.error??(!graphData.worker_ready?'Đang chờ kết nối hệ thống.':graphData.refresh_deferred?'Nhiệm vụ đang chạy; danh sách giữ bản ghi gần nhất.':'Tự cập nhật khoảng 8 giây khi không có nhiệm vụ.');}
$('graphSearch').oninput=paintGraph;
async function graphPoll(){try{graphData=await api('/api/connections');paintGraph();window.networkWatch?.(graphData);}catch(e){window.networkWatch?.(null);$('graphMessage').textContent='Chưa lấy được danh sách kết nối.';}finally{setTimeout(graphPoll,5000);}}
let compareRuns=[],comparisonRequest=0,compareListRequest=0;
$('compareGo').disabled=true;
function runOption(run){
 const state=({'success':'Hoàn thành','failed':'Không hoàn thành'})[run.summary.outcome]??'Chưa tổng kết';
 const name=runDisplayName(run.id,run.summary);
 return new Option([run.title,name,state].filter(Boolean).join(' · '),run.id);
}
function renderCompareB(){
 const field=$('compareB'), selected=field.value;
 const left=compareRuns.find(run=>run.id===$('compareA').value);
 const matches=[],others=[];
 const key=run=>run?.summary.config?.mission_type?JSON.stringify(configSignature(run.summary.config)):null;
 for(const run of compareRuns){
   if(run.id===left?.id)continue;
   (key(left)!==null&&key(run)===key(left)?matches:others).push(runOption(run));
 }
 field.replaceChildren(new Option('Chọn một phiên',''));
 for(const [label,options] of [['Cùng thông số nhiệm vụ',matches],['Các phiên khác',others]]){
   if(!options.length)continue;
   const group=document.createElement('optgroup');
   group.label=label;group.append(...options);field.append(group);
 }
 if([...field.options].some(option=>option.value===selected))field.value=selected;
}
function clearComparison(){
 comparisonRequest++;
 $('compareDetails').hidden=$('compareCharts').hidden=$('delta').hidden=true;
 $('compareGo').disabled=!$('compareA').value||!$('compareB').value;
 $('compareNotice').textContent=compareRuns.length<2?'Cần ít nhất hai phiên để đối chiếu.':'Chọn hai phiên. Các phiên cùng thông số được gợi ý ở đầu danh sách B.';
}
$('compareA').onchange=()=>{renderCompareB();clearComparison();};
$('compareB').onchange=clearComparison;
async function compareOptions(selected){
 const request=++compareListRequest;
 try{
   const a=$('compareA'),old=typeof selected==='string'?selected:a.value;
   const previous=a.value,before=$('compareB').value;
   const runs=await api('/api/runs');
   if(request!==compareListRequest)return;
   compareRuns=runs;
   a.replaceChildren(new Option('Chọn một phiên',''),...compareRuns.map(runOption));
   if(compareRuns.some(run=>run.id===old))a.value=old;
   if(typeof selected==='string')$('compareB').value='';
   renderCompareB();
   if(typeof selected==='string'||previous!==a.value||before!==$('compareB').value||$('delta').hidden)clearComparison();
 }catch(error){if(request===compareListRequest)$('compareNotice').textContent=error.message;}
}
$('compareRefresh').onclick=compareOptions;
function comparisonPlot(left,right){const svg=$('comparePlot');svg.replaceChildren();const series=[left,right].map(points=>{const f=points.filter(p=>Number.isFinite(p.t)&&Number.isFinite(p.z));const t=f[0]?.t??0;return f.map(p=>({t:p.t-t,z:p.z}));});const all=series.flat(),maxT=Math.max(1,...all.map(p=>p.t)),maxZ=Math.max(4,...all.map(p=>p.z)),minZ=Math.min(0,...all.map(p=>p.z)),x=t=>50+t/maxT*610,y=z=>220-(z-minZ)/(maxZ-minZ)*190;for(let i=0;i<5;i++){const z=minZ+(maxZ-minZ)*i/4;svg.append(svgEl('line',{x1:50,x2:660,y1:y(z),y2:y(z),stroke:'#e4eaf1'}),svgEl('text',{x:42,y:y(z)+4,'text-anchor':'end'},z.toFixed(1)));}series.forEach((points,i)=>{if(points.length)svg.append(svgEl('polyline',{points:points.map(p=>x(p.t)+','+y(p.z)).join(' '),fill:'none',stroke:i?'#c77e2b':'#2459a9','stroke-width':2.5}));});svg.append(svgEl('text',{x:50,y:250},'0 giây'),svgEl('text',{x:660,y:250,'text-anchor':'end'},maxT.toFixed(1)+' giây mô phỏng'));}
$('compareGo').onclick=async()=>{const a=$('compareA').value,b=$('compareB').value;if(!a||!b||a===b){$('compareNotice').textContent='Chọn hai phiên khác nhau.';return;}const request=++comparisonRequest;$('compareNotice').textContent='Đang tải kết quả so sánh…';try{const d=await api('/api/compare?a='+encodeURIComponent(a)+'&b='+encodeURIComponent(b));if(request!==comparisonRequest)return;$('compareDetails').hidden=$('compareCharts').hidden=false;const rows=[['Kết quả',r=>r.summary.outcome==='success'?'Hoàn thành':r.summary.outcome==='failed'?'Chưa hoàn thành':'Chưa có tổng kết'],['Loại nhiệm vụ',r=>missionLabels[r.summary.config?.mission_type]??'—'],['Độ cao mục tiêu',r=>displayNumber(r.summary.config?.altitude,' m')],['Thời gian theo mẫu',r=>displayNumber(r.summary.evaluation?.duration_sim_s,' s')],['Sai số độ cao (RMSE)',r=>displayNumber(r.summary.evaluation?.altitude_rmse_m,' m',3)],['Sai số đường bay XY (RMSE)',r=>r.summary.config?.mission_type==='hover'?'Không áp dụng':displayNumber(r.summary.evaluation?.route_rmse_m,' m',3)],['Quãng đường lấy mẫu',r=>displayNumber(r.summary.evaluation?.distance_sampled_m,' m',2)],['CPU trung bình',r=>displayNumber(r.performance?.wsl_cpu_mean,'%')],['Tốc độ mô phỏng',r=>displayNumber(r.performance?.rtf_mean==null?null:r.performance.rtf_mean*100,'%')],['Số mẫu tài nguyên',r=>r.performance?.samples??'—']];$('compareRows').replaceChildren(...rows.map(([label,get])=>cells([label,get(d.left),get(d.right)])));$('compareNotice').textContent=d.warning?('Khác hoặc thiếu thông số · A: '+(missionLabels[d.left.summary.config?.mission_type]??'Chưa rõ')+' · B: '+(missionLabels[d.right.summary.config?.mission_type]??'Chưa rõ')+'. '+d.warning):'Thông số nhiệm vụ khớp nhau. Vẫn cần giữ điều kiện máy và phần mềm tương đương khi đánh giá.';comparisonPlot(d.left.points,d.right.points);window.dispatchEvent(new CustomEvent('flightdeck:compare',{detail:d}));}catch(e){if(request===comparisonRequest)$('compareNotice').textContent=e.message;}};
paintPlan();graphPoll();
