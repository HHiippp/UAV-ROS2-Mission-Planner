'use strict';
const missionLabels={hover:'Giữ vị trí',square:'Hình vuông',waypoints:'Theo điểm',rectangle:'Hình chữ nhật',circle:'Vòng tròn theo điểm',survey:'Quét khu vực',altitude_steps:'Thay đổi độ cao'};
function readPattern(){
 const type=$('missionType').value;
 const pattern={length:Number($('routeLength').value),width:Number($('routeWidth').value),radius:Number($('routeRadius').value),lanes:Number($('routeLanes').value),levels:$('routeLevels').value.split(',').map(v=>v.trim()===''?NaN:Number(v))};
 if(type==='altitude_steps'&&(pattern.levels.length>6||pattern.levels.some(v=>!Number.isFinite(v)||v<1||v>10)))throw new Error('Nhập 1–6 mức cao từ 1 đến 10 mét.');
 return ['rectangle','circle','survey','altitude_steps'].includes(type)?pattern:{};
}
function patternPreview(){
 const type=$('missionType').value, c=readPattern();let route=[];
 if(type==='waypoints')return readRoute();
 if(type==='square')return [{x:Number($('side').value),y:0},{x:Number($('side').value),y:Number($('side').value)},{x:0,y:Number($('side').value)},{x:0,y:0}];
 if(type==='rectangle')route=[{x:c.length,y:0},{x:c.length,y:c.width},{x:0,y:c.width},{x:0,y:0}];
 if(type==='circle')for(let i=1;i<=24;i++)route.push({x:c.radius-c.radius*Math.cos(i*2*Math.PI/24),y:c.radius*Math.sin(i*2*Math.PI/24)});
 if(type==='survey')for(let i=0;i<c.lanes;i++)for(const x of (i%2?[c.length,0]:[0,c.length]))route.push({x,y:c.width*i/(c.lanes-1)});
 return route;
}
const originalMissionChange=$('missionType').onchange;
$('missionType').onchange=()=>{originalMissionChange();const type=$('missionType').value;document.querySelector('label[for=altitude]').firstChild.textContent=type==='waypoints'?'Độ cao cất cánh ':'Độ cao mục tiêu ';$('patternFields').hidden=!['rectangle','circle','survey','altitude_steps'].includes(type);$('dimensionsFields').hidden=!['rectangle','survey'].includes(type);$('radiusField').hidden=type!=='circle';$('lanesField').hidden=type!=='survey';$('levelsField').hidden=type!=='altitude_steps';if(type in missionLabels&&['rectangle','circle','survey','altitude_steps'].includes(type))$('missionDescription').textContent='Cất cánh → '+missionLabels[type].toLowerCase()+' → trở về và hạ cánh.';for(const el of $('patternFields').querySelectorAll('input'))el.disabled=!!last?.active||!!el.closest('[hidden]');window.dispatchEvent(new Event('flightdeck:plan'));};
for(const id of ['side','routeLength','routeWidth','routeRadius','routeLanes','routeLevels','altitude','routePoints'])$(id).addEventListener('input',()=>window.dispatchEvent(new Event('flightdeck:plan')));
window.addEventListener('flightdeck:state',e=>{const s=e.detail;$('healthFlow').replaceChildren(...[['Đồng hồ mô phỏng',s.clock_changed],['Vị trí thiết bị',s.pose_received],['Trạng thái bay',s.status_received]].map(([name,stamp])=>{const age=stamp&&s.server_wall_s?Math.max(0,s.server_wall_s-stamp):null;const ok=age!==null&&age<3;const div=node('div','',ok?'fresh':'stale');div.append(node('b',name),node('small',age===null?'Chưa nhận dữ liệu':(ok?'Đang cập nhật':'Dữ liệu chưa đổi')+' · '+age.toFixed(1)+' giây'));return div;}));for(const el of $('patternFields').querySelectorAll('input'))el.disabled=!!s.active||pending||!!el.closest('[hidden]');});
function overlayPlot(id,series,xy=false,unit=''){
 const svg=$(id);svg.replaceChildren();const data=series.flat().filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y));if(!data.length){svg.append(svgEl('text',{x:350,y:130,'text-anchor':'middle'},'Chưa có dữ liệu '+unit));return;}
 const xmin=Math.min(0,...data.map(p=>p.x)),xmax=Math.max(1,...data.map(p=>p.x)),ymin=Math.min(0,...data.map(p=>p.y)),ymax=Math.max(1,...data.map(p=>p.y));
 let sx=600/(xmax-xmin),sy=185/(ymax-ymin);if(xy)sx=sy=Math.min(sx,sy);
 const x=v=>350+(v-(xmin+xmax)/2)*sx,y=v=>120-(v-(ymin+ymax)/2)*sy;
 for(let i=0;i<5;i++){const v=ymin+(ymax-ymin)*i/4;svg.append(svgEl('line',{x1:50,x2:655,y1:y(v),y2:y(v),stroke:'#e4eaf1'}),svgEl('text',{x:43,y:y(v)+4,'text-anchor':'end'},v.toFixed(1)));}
 for(let i=0;i<5;i++){const v=xmin+(xmax-xmin)*i/4;svg.append(svgEl('text',{x:x(v),y:240,'text-anchor':'middle'},v.toFixed(1)));}
 series.forEach((points,i)=>{const valid=points.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y));if(valid.length===1)svg.append(svgEl('circle',{cx:x(valid[0].x),cy:y(valid[0].y),r:4,fill:i?'#d38b35':'#3276bc'}));svg.append(svgEl('polyline',{points:valid.map(p=>x(p.x)+','+y(p.y)).join(' '),fill:'none',stroke:i?'#d38b35':'#3276bc','stroke-width':2.5}));});svg.append(svgEl('text',{x:50,y:15},unit),svgEl('text',{x:650,y:260,'text-anchor':'end'},xy?'X Đông (m)':'Thời gian thực (s)'));
}
// The table and additional charts share one comparison response.
window.addEventListener('flightdeck:compare',e=>{const d=e.detail;
 const extra=[['Sai số đường bay 3D (RMSE)',r=>displayNumber(r.summary.evaluation?.route_3d_rmse_m,' m',3)],['Sai số đường bay 3D lớn nhất',r=>displayNumber(r.summary.evaluation?.route_3d_max_error_m,' m',3)],['Thông số đường bay',r=>describeConfig(r.summary.config??{})],['Thời gian giữ',r=>displayNumber(r.summary.config?.hold,' s')],['Thời gian thực theo mẫu',r=>displayNumber(r.summary.evaluation?.duration_wall_s,' s')],['Sai số độ cao lớn nhất',r=>displayNumber(r.summary.evaluation?.altitude_max_error_m,' m',3)],['Sai số đường bay lớn nhất',r=>displayNumber(r.summary.evaluation?.route_max_error_m,' m',3)],['CPU cao nhất',r=>displayNumber(r.performance?.wsl_cpu_peak,'%')],['Bộ nhớ trung bình',r=>displayNumber(r.performance?.ram_mean_mb,' MB')],['Bộ nhớ cao nhất',r=>displayNumber(r.performance?.ram_peak_mb,' MB')]];
 $('compareRows').append(...extra.map(([label,get])=>cells([label,get(d.left),get(d.right)])));
 overlayPlot('compareXY',[d.left.points,d.right.points].map(s=>s.map(p=>({x:p.x-(s[0]?.x??0),y:p.y-(s[0]?.y??0)}))),true,'Y Bắc (m)');
 for(const [id,key,unit]of [['compareCPU','cpu','CPU (%)'],['compareRAM','ram','Bộ nhớ (MB)']])overlayPlot(id,[d.left,d.right].map(r=>(r.resources??[]).map(p=>({x:p.t,y:p[key]}))),false,unit);
});

function configSignature(c){const type=c.mission_type,p=c.pattern??{},head=[type,c.altitude,c.hold];const extras={square:[c.side],waypoints:[c.points],rectangle:[p.length??6,p.width??4],circle:[p.radius??3],survey:[p.length??6,p.width??4,p.lanes??4],altitude_steps:[p.levels??[2,4,3]]};return [...head,...extras[type]??[]];}



function describeConfig(c){const p=c.pattern??{};switch(c.mission_type){case 'square':return 'Cạnh '+c.side+' m';case 'rectangle':return (p.length??6)+' × '+(p.width??4)+' m';case 'circle':return 'Bán kính '+(p.radius??3)+' m · 24 điểm';case 'survey':return (p.length??6)+' × '+(p.width??4)+' m · '+(p.lanes??4)+' đường quét';case 'altitude_steps':return (p.levels??[2,4,3]).join(' → ')+' m';case 'waypoints':return (c.points??[]).map(v=>'('+v.join(', ')+')').join(' → ');default:return 'Giữ tại điểm cất cánh';}}

function routeWorld(points,origin,altitude){const route=points.map(p=>({x:origin.x+p.x,y:origin.y+p.y,z:p.z??altitude}));const tail=route.at(-1);if(tail&&(tail.x!==origin.x||tail.y!==origin.y))route.push({x:origin.x,y:origin.y,z:tail.z});return [{x:origin.x,y:origin.y,z:altitude},...route];}
function paintHeightProfile(){const svg=$('planHeightProfile');if(!svg)return;svg.replaceChildren();const pts=[{z:Number($('altitude').value)},...planPoints];const x=i=>45+i/Math.max(1,pts.length-1)*510,y=z=>170-z*14;for(const z of [2,4,6,8,10])svg.append(svgEl('line',{x1:45,x2:560,y1:y(z),y2:y(z),stroke:'#e0e7ec'}),svgEl('text',{x:36,y:y(z)+4,'text-anchor':'end'},z+' m'));svg.append(svgEl('polyline',{points:pts.map((p,i)=>x(i)+','+y(p.z)).join(' '),fill:'none',stroke:'#23775f','stroke-width':2}));pts.forEach((p,i)=>svg.append(svgEl('circle',{cx:x(i),cy:y(p.z),r:4,fill:'#23775f'}),svgEl('text',{x:x(i),y:195,'text-anchor':'middle'},i?'P'+i:'Cất cánh')));}
$('planHeightAll').onclick=()=>{try{planEditable();const z=Number($('planDefaultHeight').value);if(!Number.isFinite(z)||z<1||z>10)throw Error('Độ cao từ 1 đến 10 mét.');planPoints.forEach(p=>p.z=z);paintPlan();$('planMessage').textContent='Đã đặt tất cả điểm ở '+z+' m. Bạn vẫn có thể sửa riêng từng điểm.';}catch(e){$('planMessage').textContent=e.message;}};
paintHeightProfile();
