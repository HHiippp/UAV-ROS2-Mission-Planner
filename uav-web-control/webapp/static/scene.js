import * as THREE from './vendor/three.module.js';
// ENU coordinates are kept intact: X east, Y north, Z up.
class FlightScene {
 constructor(id, replay=false){
  this.host=document.getElementById(id);this.replay=replay;this.status=this.host.querySelector('.scene-status');this.mode='orbit';this.angle=-1.05;this.elevation=.65;this.distance=23;this.focus=new THREE.Vector3();this.target=new THREE.Vector3();this.attitude=new THREE.Quaternion();this.lastFrame=0;this.hasPose=false;
  try{this.renderer=new THREE.WebGLRenderer({antialias:true,powerPreference:'low-power'});}catch(e){return new CanvasFlightScene(id,replay);}
  this.renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));this.renderer.setClearColor(0x101e2b);this.host.append(this.renderer.domElement);
  this.scene=new THREE.Scene();this.camera=new THREE.PerspectiveCamera(46,1,.1,400);this.camera.up.set(0,0,1);
  this.scene.add(new THREE.HemisphereLight(0xd7efff,0x4b6960,2.6));const light=new THREE.DirectionalLight(0xffffff,3);light.position.set(3,-6,12);this.scene.add(light);
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(120,120),new THREE.MeshStandardMaterial({color:0x152938,roughness:1}));ground.position.z=-.045;this.scene.add(ground);
  const grid=new THREE.GridHelper(40,40,0x527282,0x294354);grid.rotation.x=Math.PI/2;this.scene.add(grid);
  this.scene.add(new THREE.AxesHelper(2));
  const pad=new THREE.Mesh(new THREE.RingGeometry(.75,.82,48),new THREE.MeshBasicMaterial({color:0x688aa0,side:THREE.DoubleSide}));pad.position.z=.008;this.scene.add(pad);
  this.drone=new THREE.Group();const shell=new THREE.MeshStandardMaterial({color:0xe4edf2,metalness:.25,roughness:.5}),armMat=new THREE.MeshStandardMaterial({color:0x536c82}),accent=new THREE.MeshStandardMaterial({color:0x55d6a2});
  const body=new THREE.Mesh(new THREE.BoxGeometry(.65,.38,.2),shell);this.drone.add(body);const nose=new THREE.Mesh(new THREE.BoxGeometry(.15,.31,.13),accent);nose.position.set(.34,0,.02);this.drone.add(nose);
  for(const [x,y]of [[.48,.48],[.48,-.48],[-.48,.48],[-.48,-.48]]){const arm=new THREE.Mesh(new THREE.BoxGeometry(.72,.065,.07),armMat);arm.rotation.z=Math.atan2(y,x);arm.position.set(x/2,y/2,0);this.drone.add(arm);const motor=new THREE.Mesh(new THREE.CylinderGeometry(.085,.085,.1,12),shell);motor.rotation.x=Math.PI/2;motor.position.set(x,y,.04);this.drone.add(motor);const rotor=new THREE.Mesh(new THREE.RingGeometry(.045,.24,28),new THREE.MeshBasicMaterial({color:x>0?0x76d7b0:0xa9c5e2,side:THREE.DoubleSide,transparent:true,opacity:.65}));rotor.position.set(x,y,.105);this.drone.add(rotor);}
  this.drone.visible=false;this.scene.add(this.drone);this.actual=this.line(0x5ccfa0,false);this.plan=this.line(0xe6b35b,true);this.marker=new THREE.Mesh(new THREE.SphereGeometry(.14,12,8),new THREE.MeshBasicMaterial({color:0xffbb61}));this.marker.visible=false;this.scene.add(this.marker);
  const el=this.renderer.domElement;el.addEventListener('webglcontextlost',e=>{e.preventDefault();this.status.textContent='Cảnh 3D bị ngắt. Tải lại trang hoặc dùng quỹ đạo 2D.';});
  let pointer=null;el.addEventListener('pointerdown',e=>{pointer={x:e.clientX,y:e.clientY};el.setPointerCapture(e.pointerId);});el.addEventListener('pointermove',e=>{if(!pointer)return;this.mode='orbit';this.angle-=(e.clientX-pointer.x)*.008;this.elevation=THREE.MathUtils.clamp(this.elevation+(e.clientY-pointer.y)*.006,.08,1.5);pointer={x:e.clientX,y:e.clientY};});el.addEventListener('pointerup',()=>pointer=null);el.addEventListener('pointercancel',()=>pointer=null);el.addEventListener('wheel',e=>{e.preventDefault();this.distance=THREE.MathUtils.clamp(this.distance*Math.exp(e.deltaY*.001),3,90);},{passive:false});
  this.resize=new ResizeObserver(()=>{const w=this.host.clientWidth,h=this.host.clientHeight;if(!w||!h)return;this.renderer.setSize(w,h,false);this.camera.aspect=w/h;this.camera.updateProjectionMatrix();});this.resize.observe(this.host);
  this.loop=this.loop.bind(this);requestAnimationFrame(this.loop);
 }
 line(color,dashed){const material=dashed?new THREE.LineDashedMaterial({color,dashSize:.35,gapSize:.22}):new THREE.LineBasicMaterial({color});const line=new THREE.Line(new THREE.BufferGeometry(),material);this.scene.add(line);return line;}
 setLine(line,points){line.geometry.dispose();line.geometry=new THREE.BufferGeometry().setFromPoints(points.map(p=>new THREE.Vector3(p.x,p.y,p.z??0)));line.computeLineDistances();}
 fit(points=[]){const all=points.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y));if(!all.length){this.focus.set(0,0,1);this.distance=23;return;}const box=new THREE.Box3().setFromPoints(all.map(p=>new THREE.Vector3(p.x,p.y,p.z??0)));box.getCenter(this.focus);this.distance=THREE.MathUtils.clamp(box.getSize(new THREE.Vector3()).length()*1.7,14,65);}
 update(s){
  if(!this.renderer)return;
  this.hasPose=!!s.position;this.drone.visible=this.hasPose;
  if(s.position){const p=s.position;this.target.set(p.x,p.y,p.z);if(!this.initial){this.drone.position.copy(this.target);this.initial=true;}}
  const q=s.orientation;if(q&&[q.x,q.y,q.z,q.w].every(Number.isFinite))this.attitude.set(q.x,q.y,q.z,q.w).normalize();else this.attitude.identity();
  this.setLine(this.actual,s.path??[]);this.setLine(this.plan,s.route??[]);
  const idx=s.phase?.startsWith('WAYPOINT_')?Number(s.phase.split('_').at(-1)):-1;const dest=s.route?.[idx];this.marker.visible=!!dest;if(dest)this.marker.position.set(dest.x,dest.y,dest.z??0);
  this.status.textContent=this.replay?(s.label??'Phát lại dữ liệu'):!s.position?'Chờ dữ liệu thiết bị':s.simulation_paused?'Ⅱ Đang tạm dừng':s.clock_stalled||!s.connected?'Dữ liệu chưa cập nhật':'● Đang nhận dữ liệu · Cao '+s.position.z.toFixed(2)+' m';
 }
 view(mode){if(mode==='reset'){this.mode='orbit';this.angle=-1.05;this.elevation=.65;this.fit(this.lastRoute??[]);}else this.mode=mode;}
 loop(time){requestAnimationFrame(this.loop);if(this.host.closest('[hidden]')||document.hidden)return;const fps=document.getElementById('lowRender')?.checked?15:30;if(time-this.lastFrame<1000/fps)return;const dt=Math.min(.1,(time-this.lastFrame)/1000);this.lastFrame=time;
  if(this.hasPose){this.drone.position.lerp(this.target,1-Math.exp(-dt*10));this.drone.quaternion.slerp(this.attitude,1-Math.exp(-dt*10));}
  if(this.mode==='follow'&&this.hasPose)this.focus.lerp(this.drone.position,.15);
  if(this.mode==='top'){this.camera.position.set(this.focus.x,this.focus.y-.01,this.focus.z+this.distance);}else{const r=this.distance*Math.cos(this.elevation);this.camera.position.set(this.focus.x+r*Math.cos(this.angle),this.focus.y+r*Math.sin(this.angle),this.focus.z+this.distance*Math.sin(this.elevation));}
  this.camera.lookAt(this.focus);this.renderer.render(this.scene,this.camera);
 }
}
// CPU-projected 3D fallback for browsers without WebGL. Same telemetry, no physics.
class CanvasFlightScene {
 constructor(id,replay=false){this.host=document.getElementById(id);this.status=this.host.querySelector('.scene-status');this.replay=replay;this.renderer={};this.mode='orbit';this.angle=-1.05;this.elevation=.65;this.distance=23;this.focus={x:0,y:0,z:1};this.state={};this.lastFrame=0;this.canvas=document.createElement('canvas');this.host.append(this.canvas);this.ctx=this.canvas.getContext('2d');let drag=null;this.canvas.onpointerdown=e=>{drag=[e.clientX,e.clientY];this.canvas.setPointerCapture(e.pointerId);};this.canvas.onpointermove=e=>{if(!drag)return;this.mode='orbit';this.angle-=(e.clientX-drag[0])*.008;this.elevation=Math.max(.08,Math.min(1.5,this.elevation+(e.clientY-drag[1])*.006));drag=[e.clientX,e.clientY];};this.canvas.onpointerup=this.canvas.onpointercancel=()=>drag=null;this.canvas.addEventListener('wheel',e=>{e.preventDefault();this.distance=Math.max(3,Math.min(90,this.distance*Math.exp(e.deltaY*.001)));},{passive:false});requestAnimationFrame(this.loop.bind(this));this.status.textContent='Chờ dữ liệu thiết bị · Chế độ tương thích';}
 update(s){this.state=s;this.status.textContent=this.replay?(s.label??'Phát lại'):!s.position?'Chờ dữ liệu thiết bị':s.simulation_paused?'Ⅱ Đang tạm dừng':!s.connected||s.clock_stalled?'Dữ liệu chưa cập nhật':'● Cao '+s.position.z.toFixed(2)+' m';}
 fit(points=[]){const a=points.filter(p=>Number.isFinite(p.x)&&Number.isFinite(p.y));if(!a.length)return;const xs=a.map(p=>p.x),ys=a.map(p=>p.y),zs=a.map(p=>p.z??0);this.focus={x:(Math.min(...xs)+Math.max(...xs))/2,y:(Math.min(...ys)+Math.max(...ys))/2,z:(Math.min(...zs)+Math.max(...zs))/2};this.distance=Math.max(14,Math.min(65,Math.hypot(Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys),Math.max(...zs)-Math.min(...zs))*1.7));}
 view(m){if(m==='reset'){this.angle=-1.05;this.elevation=.65;this.mode='orbit';this.fit(this.lastRoute??[]);}else this.mode=m;}
 loop(t){requestAnimationFrame(this.loop.bind(this));if(this.host.closest('[hidden]')||document.hidden||t-this.lastFrame<1000/(document.getElementById('lowRender')?.checked?15:30))return;this.lastFrame=t;const w=this.host.clientWidth,h=this.host.clientHeight;if(!w||!h)return;const ratio=Math.min(devicePixelRatio,1.5);if(this.canvas.width!==Math.round(w*ratio)||this.canvas.height!==Math.round(h*ratio)){this.canvas.width=Math.round(w*ratio);this.canvas.height=Math.round(h*ratio);}const ctx=this.ctx;ctx.setTransform(ratio,0,0,ratio,0,0);ctx.fillStyle='#101e2b';ctx.fillRect(0,0,w,h);const s=this.state;if(this.mode==='follow'&&s.position)this.focus={...s.position};const el=this.mode==='top'?1.56:this.elevation,ca=Math.cos(this.angle),sa=Math.sin(this.angle),ce=Math.cos(el),se=Math.sin(el),f=this.focus;
 const project=p=>{const x=p.x-f.x,y=p.y-f.y,z=(p.z??0)-f.z;const depth=this.distance-(x*ca*ce+y*sa*ce+z*se);const scale=Math.min(w,h)*1.15/Math.max(1,depth);return {x:w/2+(-x*sa+y*ca)*scale,y:h/2-(-x*ca*se-y*sa*se+z*ce)*scale};};
 const line=(pts,color,width=1,dash=[])=>{if(!pts.length)return;ctx.beginPath();ctx.setLineDash(dash);pts.forEach((p,i)=>{const q=project(p);if(i===0)ctx.moveTo(q.x,q.y);else ctx.lineTo(q.x,q.y);});ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();ctx.setLineDash([]);};
 for(let i=-20;i<=20;i+=2){line([{x:i,y:-20,z:0},{x:i,y:20,z:0}],i===0?'#527282':'#233b4e');line([{x:-20,y:i,z:0},{x:20,y:i,z:0}],i===0?'#527282':'#233b4e');}
 line(s.route??[],'#e6b35b',2,[6,5]);line(s.path??[],'#5ccfa0',2.5);
 for(const [end,label,color]of [[{x:2,y:0,z:0},'E','#a5bfdb'],[{x:0,y:2,z:0},'N','#69ba9d'],[{x:0,y:0,z:2},'Z','#a5bfdb']]){line([{x:0,y:0,z:0},end],color,2);const q=project(end);ctx.fillStyle=color;ctx.font='12px Segoe UI';ctx.fillText(label,q.x+5,q.y);}
 if(s.position){const p=s.position;line([{...p,z:0},p],'#698599',1,[3,4]);const quat=s.orientation;const orient=v=>{if(!quat)return v;const q=new THREE.Quaternion(quat.x,quat.y,quat.z,quat.w).normalize();const r=new THREE.Vector3(v.x,v.y,v.z).applyQuaternion(q);return r;};const local=v=>{const r=orient(v);return {x:p.x+r.x,y:p.y+r.y,z:p.z+r.z};};for(const [x,y]of [[.5,.5],[.5,-.5],[-.5,.5],[-.5,-.5]]){line([p,local({x,y,z:0})],'#dce8ef',4);const rotor=[];for(let i=0;i<=24;i++)rotor.push(local({x:x+.23*Math.cos(i*Math.PI/12),y:y+.23*Math.sin(i*Math.PI/12),z:.08}));line(rotor,x>0?'#70d4ac':'#a5bfdb',2);}const body=[{x:.3,y:.2,z:0},{x:.3,y:-.2,z:0},{x:-.3,y:-.2,z:0},{x:-.3,y:.2,z:0},{x:.3,y:.2,z:0}];line(body.map(local),'#e5edf3',4);line([p,local({x:.55,y:0,z:0})],'#70d4ac',5);}
 }
}

const live=new FlightScene('liveScene'),replay=new FlightScene('replayScene',true);
let liveRun=null,lastState=null,previewAfterCompletion=false;

function updateLive(state){
 const runChanged=state.run_id!==liveRun;
 if(runChanged||state.active)previewAfterCompletion=false;
 lastState=state;

 const altitude=Number(document.getElementById('altitude').value);
 let route=(state.route??[]).map(point=>({...point,z:point.z??altitude}));
 const showPreview=!state.active&&(state.phase!=='DONE'||previewAfterCompletion);
 if(showPreview){
  try{
   const origin=state.position??{x:0,y:0};
   if(document.getElementById('missionType').value==='altitude_steps'){
    route=readPattern().levels.map(z=>({x:origin.x,y:origin.y,z}));
   }else{
    route=routeWorld(patternPreview(),origin,altitude);
   }
  }catch{
   route=[];
  }
 }

 const path=previewAfterCompletion?[]:state.path??[];
 live.lastRoute=route;
 live.update({...state,route,path});
 if(runChanged){
  liveRun=state.run_id;
  live.fit([...route,...path]);
 }
}
window.addEventListener('flightdeck:state',event=>updateLive(event.detail));
window.addEventListener('flightdeck:plan',()=>{
 if(!lastState||lastState.active)return;
 if(lastState.phase==='DONE')previewAfterCompletion=true;
 updateLive(lastState);
});
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>{live.view(b.dataset.view);document.querySelectorAll('[data-view]').forEach(el=>el.classList.toggle('active',el===b));};
if(window.flightdeckState)updateLive(window.flightdeckState);
let replayData=[],replayRoute=[],replayMarkers=[],currentMarker=null,playing=false,cursor=0,lastTime=0;
const byId=id=>document.getElementById(id);
function seek(){if(!replayData.length)return;const start=replayData[0].t,end=replayData.at(-1).t,t=start+cursor*(end-start);let i=0;while(i<replayData.length-2&&replayData[i+1].t<=t)i++;const a=replayData[i],b=replayData[Math.min(i+1,replayData.length-1)],f=b.t>a.t?Math.max(0,Math.min(1,(t-a.t)/(b.t-a.t))):0;const position={x:a.x+(b.x-a.x)*f,y:a.y+(b.y-a.y)*f,z:a.z+(b.z-a.z)*f};replay.update({position,path:[...replayData.slice(0,i+1),position],route:replayRoute,label:(t-start).toFixed(1)+' s · '+phaseName(a.phase)});byId('replayTime').textContent=(t-start).toFixed(1)+' / '+(end-start).toFixed(1)+' s';byId('replaySeek').value=Math.round(cursor*1000);
 const marker=replayMarkers.findLast(mark=>mark.time<=t)?.button;
 if(marker!==currentMarker){
   currentMarker?.removeAttribute('aria-current');
   marker?.setAttribute('aria-current','step');
   currentMarker=marker;
 }
}
function renderReplayPhases() {
 const bar=byId('replayPhases');
 bar.replaceChildren();
 replayMarkers=[];currentMarker=null;
 if(replayData.length<2)return;
 const start=replayData[0].t, duration=replayData.at(-1).t-start;
 if(duration<=0)return;
 replayData.forEach((point,index)=>{
   if(!point.phase||point.phase===replayData[index-1]?.phase)return;
   const marker=document.createElement('button');
   marker.type='button';
   marker.className='secondary';
   marker.textContent=(point.t-start).toFixed(1)+' s · '+phaseName(point.phase);
   marker.onclick=()=>{
     playing=false;
     byId('replayPlay').textContent='Phát lại';
     cursor=(point.t-start)/duration;
     seek();
   };
   replayMarkers.push({time:point.t,button:marker});
   bar.append(marker);
 });
}
window.addEventListener('flightdeck:replay',e=>{playing=false;cursor=0;replayData=(e.detail.points??[]).filter(p=>[p.t,p.x,p.y,p.z].every(Number.isFinite));const c=e.detail.summary.config??{},o=replayData[0];replayRoute=[];if(o){const offsets=c.mission_type==='square'?[{x:c.side,y:0},{x:c.side,y:c.side},{x:0,y:c.side}]:['waypoints','rectangle','circle','survey'].includes(c.mission_type)?(c.points??[]).map(p=>({x:p[0],y:p[1],z:p[2]??c.altitude})):[];replayRoute=routeWorld(offsets,o,c.altitude);}byId('replayPlay').disabled=byId('replaySeek').disabled=replayData.length<2;byId('replayPlay').textContent='Phát lại';byId('replaySeek').value=0;byId('replayTime').textContent='—';renderReplayPhases();if(replay.renderer){replay.fit([...replayData,...replayRoute]);if(replayData.length)seek();else replay.update({position:null,path:[],route:[],label:'Phiên này chưa có dữ liệu vị trí'});}});
byId('replayPlay').onclick=()=>{if(cursor>=1)cursor=0;playing=!playing;lastTime=performance.now();byId('replayPlay').textContent=playing?'Tạm dừng':'Phát lại';seek();};byId('replaySeek').oninput=()=>{cursor=Number(byId('replaySeek').value)/1000;seek();};
function replayLoop(t){requestAnimationFrame(replayLoop);if(!playing||byId('history').hidden||document.hidden){lastTime=t;return;}const duration=replayData.at(-1).t-replayData[0].t;if(duration<=0)return;cursor=Math.min(1,cursor+(t-lastTime)/1000*Number(byId('replaySpeed').value)/duration);lastTime=t;seek();if(cursor>=1){playing=false;byId('replayPlay').textContent='Phát lại';}}
requestAnimationFrame(replayLoop);
