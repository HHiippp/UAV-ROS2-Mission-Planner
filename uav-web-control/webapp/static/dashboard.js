'use strict';
(() => {
  const finite=Number.isFinite;
  const fmt=(v,u='',n=1)=>finite(v)?v.toLocaleString('vi-VN',{maximumFractionDigits:n})+u:'—';
  const avg=a=>a.length?a.reduce((s,x)=>s+x,0)/a.length:null;
  const pc=x=>finite(x)?100*x:null;
  const el=(tag,text='',cls='')=>node(tag,text,cls);
  const button=(text,fn,cls='secondary')=>{const b=el('button',text,cls);b.onclick=fn;return b;};
  const names={backend:'Ứng dụng',gazebo:'Môi trường 3D',ardupilot:'Điều khiển bay',rviz:'Trình xem 3D',dds:'Kết nối',bridge:'Truyền dữ liệu'};
  let runs=[],tools,graph=null,signature='';
  const nav=[...document.querySelectorAll('aside .nav')];
  window.addEventListener('flightdeck:tab',({detail:id})=>{
    for(const b of nav){
      b.classList.toggle('selected',b.dataset.tab===id);
      if(b.dataset.tab===id){b.setAttribute('aria-current','page');document.title=b.textContent.trim();}
      else b.removeAttribute('aria-current');
    }
    if(id==='compare')compareOptions();
    if(id==='overview'||id==='performance')loadRuns();
    window.scrollTo(0,0);
  });
  function theme(dark){
    document.documentElement.classList.toggle('night',dark);
    $('theme').textContent=dark?'Chế độ sáng':'Chế độ tối';
    try{localStorage.setItem('fd-theme',dark?'dark':'light');}catch{}
  }
  try{theme(localStorage.getItem('fd-theme')==='dark');}catch{}
  $('theme').onclick=()=>theme(!document.documentElement.classList.contains('night'));
  $('printPage').onclick=()=>window.print();
  let restoreTheme=false;
  window.addEventListener('beforeprint',()=>{restoreTheme=document.documentElement.classList.contains('night');document.documentElement.classList.remove('night');});
  window.addEventListener('afterprint',()=>{if(restoreTheme)document.documentElement.classList.add('night');restoreTheme=false;});
  $('reloadDash').onclick=loadRuns;
  $('allHistory').onclick=()=>showWorkspace('history');
  $('allPerf').onclick=()=>showWorkspace('performance');
  $('allROS').onclick=()=>showWorkspace('connections');
  const height=$('planHeightProfile'),left=$('planMap').closest('article');
  height.previousElementSibling.remove();
  const profile=document.createElement('details');
  profile.id='planProfile';
  profile.className='run-section';
  profile.append(el('summary','Độ cao theo điểm'),height);
  left.append(profile);
  const updateProfile=()=>{profile.hidden=!planPoints.length;};
  window.addEventListener('flightdeck:plan-edited',updateProfile);
  updateProfile();
  const signal=(text,ok)=>{$('overviewState').textContent=text;$('signal').textContent=text;$('signal').classList.toggle('online',ok);};
  window.dashboardOffline=()=>signal('Mất kết nối web',false);
  window.addEventListener('flightdeck:state',({detail:s})=>signal(s.simulation_paused?'Đang tạm dừng':s.connected?'Đang nhận dữ liệu':'Chờ dữ liệu mô phỏng',s.connected&&!s.simulation_paused));
  function pair(k,v){const row=el('div','','pair');row.append(el('span',k),el('b',v));return row;}
  window.dashboardPerf=c=>$('liveStats').replaceChildren(
    pair('CPU',fmt(c?.wsl_cpu_percent,'%')),pair('Bộ nhớ',fmt(c?.wsl_ram_used_mb,' MB',0)),
    pair('Tốc độ mô phỏng',fmt(pc(c?.rtf),'%')),pair('Dữ liệu vị trí',fmt(c?.rates?.pose,' Hz')));
  function openRun(id){$('resetFilters').click();showWorkspace('history');selectRun(id);}
  function localTime(r){
    const d=tools.date(r.id);if(!d)return r.id;
    const t=new Date(Date.UTC(+r.id.slice(0,4),+r.id.slice(4,6)-1,+r.id.slice(6,8),+r.id.slice(9,11),+r.id.slice(11,13),+r.id.slice(13,15)));
    return t.toLocaleString('vi-VN',{dateStyle:'short',timeStyle:'short'});
  }
  window.dashboardData=(data,helpers)=>{
    runs=data;tools=helpers;
    $('scope').textContent='Cập nhật lúc '+new Date().toLocaleTimeString('vi-VN');
    const stamp=JSON.stringify(data);if(stamp===signature)return;
    const days=new Map(),types=new Map(),counts=[0,0,0];
    for(const r of runs){
      const day=tools.date(r.id),k=tools.kind(r),i=['success','failed','pending'].indexOf(tools.status(r));
      counts[i]++;types.set(k,(types.get(k)||0)+1);
      if(day){if(!days.has(day))days.set(day,[0,0,0]);days.get(day)[i]++;}
    }
    const [ok,bad,other]=counts;
    $('dashCounts').textContent=runs.length+' phiên · '+ok+' hoàn thành · '+bad+' không hoàn thành'
      +(other?' · '+other+' chưa tổng kết':'');
    const recentDays=[...days].sort().slice(-7),max=Math.max(1,...recentDays.map(([,a])=>a.reduce((s,x)=>s+x,0)));
    $('daily').replaceChildren(...recentDays.map(([day,a])=>{
      const row=el('div','','barRow'),bar=el('div','','track');
      a.forEach((v,i)=>{const part=el('span',v||'');part.style.width=100*v/max+'%';part.title=Object.values(tools.states)[i]+' · '+v;bar.append(part);});
      row.append(el('span',day.split('-').reverse().join('/')),bar,el('b',a.reduce((s,x)=>s+x,0)));return row;
    }));
    if(!days.size)$('daily').textContent='Chưa có phiên có ngày hợp lệ.';
    $('distribution').replaceChildren(...[...types].sort((a,b)=>b[1]-a[1]).map(([k,v])=>{
      const b=button('',()=>{showWorkspace('history');$('resetFilters').click();$('kind').value=k;$('kind').oninput();},'typeRow');
      const meter=el('span','','meter'),fill=el('i');fill.style.width=100*v/runs.length+'%';meter.append(fill);
      b.append(pair(tools.label(k),v+' · '+fmt(100*v/runs.length,'%')),meter);return b;
    }));
    $('recent').replaceChildren(...runs.slice(0,6).map(r=>{
      const b=button('',()=>openRun(r.id),'recentRow'),s=tools.status(r);
      const title=el('div');title.append(el('b',r.title||tools.label(tools.kind(r))),el('small',localTime(r)));
      b.append(title,el('span',tools.states[s],'badge '+s));if(r===runs[0])b.classList.add('latest-run');return b;
    }));
    if(!runs.length)for(const id of ['recent','distribution'])$(id).textContent='Chưa có phiên.';
    const select=$('perfKind'),old=select.value;
    select.replaceChildren(new Option('Tất cả',''),...[...types.keys()].map(k=>new Option(tools.label(k),k)));
    if(types.has(old))select.value=old;
    select.onchange=cross;cross();signature=stamp;
  };
  function cross(){
    const chosen=runs.filter(r=>!$('perfKind').value||tools.kind(r)===$('perfKind').value);
    const values=k=>chosen.map(r=>r.performance?.[k]).filter(finite);
    const box=$('crossStats');box.replaceChildren(el('p','Mỗi phiên có trọng số bằng nhau. Chỉ tính phiên có số liệu tương ứng. Cấu hình khác nhau có thể ảnh hưởng kết quả.','hint'));
    for(const [k,label,u] of [['wsl_cpu_mean','CPU trung bình','%'],['ram_mean_mb','RAM trung bình',' MB'],['rtf_mean','Tốc độ mô phỏng trung bình','%']]){
      const a=values(k).map(v=>k==='rtf_mean'?v*100:v);
      box.append(pair(label+' · '+a.length+'/'+chosen.length+' phiên',a.length?fmt(avg(a),u)+'  ('+fmt(Math.min(...a))+' – '+fmt(Math.max(...a))+u+')':'—'));
    }
    const pts=chosen.map(r=>[r.performance?.wsl_cpu_mean,pc(r.performance?.rtf_mean),localTime(r),r.id]);
    scatter(box,pts,'Mỗi điểm là trung bình của một phiên. Chọn điểm để mở lịch sử.');
  }
  function scatter(box,points,caption){
    const pts=points.filter(([x,y])=>finite(x)&&finite(y)&&y>0);
    box.append(el('h3','CPU và tốc độ mô phỏng'));
    if(!pts.length){box.append(el('p','Chưa có cặp số liệu phù hợp.'));return;}
    const svg=svgEl('svg',{viewBox:'0 0 640 265',class:'scatter','aria-label':'CPU và tốc độ mô phỏng'});
    const top=Math.max(100,...pts.map(p=>p[1]));
    svg.append(svgEl('text',{x:52,y:15},'Tốc độ mô phỏng (%)'),svgEl('text',{x:560,y:258},'CPU (%)'));
    for(let i=0;i<=4;i++){
      const y=215-i*46,x=54+i*139;
      svg.append(svgEl('line',{x1:54,x2:610,y1:y,y2:y,stroke:'#99aabc','stroke-opacity':.35}),svgEl('text',{x:45,y:y+4,'text-anchor':'end'},fmt(top*i/4)),svgEl('text',{x,y:235,'text-anchor':'middle'},i*25));
    }
    for(const [x,y,title,id] of pts){
      const dot=svgEl('circle',{cx:54+5.56*x,cy:215-184*y/top,r:id?5:3,fill:'#16977e',opacity:.75});
      const desc=title+' · CPU '+fmt(x,'%')+' · Tốc độ '+fmt(y,'%');
      dot.append(svgEl('title',{},desc));
      if(id){dot.style.cursor='pointer';dot.setAttribute('tabindex','0');dot.setAttribute('aria-label',desc);dot.onclick=()=>openRun(id);dot.onkeydown=e=>{if(e.key==='Enter')openRun(id);};}
      svg.append(dot);
    }
    const mx=avg(pts.map(p=>p[0])),my=avg(pts.map(p=>p[1]));
    let xx=0,yy=0,xy=0;
    for(const [x,y] of pts){xx+=(x-mx)**2;yy+=(y-my)**2;xy+=(x-mx)*(y-my);}
    box.append(svg,el('p',caption+' Bỏ các cặp thiếu dữ liệu hoặc có tốc độ không dương.','hint'),
      el('p','Hệ số tương quan Pearson r = '+(pts.length>=3&&xx>0&&yy>0?fmt(xy/Math.sqrt(xx*yy),'',3):'—')+' · '+pts.length+' điểm. Tương quan không xác định nguyên nhân.','hint'));
  }
  window.addEventListener('flightdeck:replay',({detail:d})=>{
    $('editMemo').hidden=typeof d.title!=='string';
    const box=$('deepProfile'),rows=d.resources||[];box.replaceChildren();
    if(!rows.length)return;
    const groups=Object.keys(names).filter(k=>rows.some(r=>r.groups?.[k]));
    if(groups.length){
      const select=el('select');select.setAttribute('aria-label','Nhóm tiến trình');
      select.append(...groups.map(k=>new Option(names[k],k)));
      box.append(el('h2','Tài nguyên từng nhóm theo thời gian'),select);
      for(const id of ['groupCpu','groupRam'])box.append(svgEl('svg',{id,viewBox:'0 0 700 260'}));
      select.onchange=()=>{for(const [id,k,u] of [['groupCpu','cpu','CPU / một lõi (%)'],['groupRam','ram','RSS (MB)']])
        overlayPlot(id,[rows.map(r=>({x:r.t,y:r.groups?.[select.value]?.[k]}))],false,u);};
      select.onchange();
      const review=el('div'),limit=el('input');
      limit.type='number';limit.min='1';limit.max='100';limit.value='50';
      const label=el('label','Ngưỡng tốc độ mô phỏng (%) ');
      label.append(limit);
      box.append(el('h3','Nhóm tiến trình cần kiểm tra'),label,review);
      function reviewLoad(){
        review.replaceChildren();
        if(!limit.value||!limit.checkValidity()){review.textContent='Chọn ngưỡng từ 1 đến 100%.';return;}
        const threshold=Number(limit.value),usable=rows.filter(r=>finite(r.rtf)&&r.rtf>0);
        const slow=usable.filter(r=>pc(r.rtf)<threshold),normal=usable.filter(r=>pc(r.rtf)>=threshold);
        review.append(el('p',slow.length+' mẫu dưới ngưỡng · '+normal.length+' mẫu từ ngưỡng trở lên. Bỏ mẫu thiếu tốc độ hoặc có tốc độ không dương.','hint'));
        const mean=(list,k)=>avg(list.map(r=>r.groups?.[k]?.cpu).filter(finite));
        const ranks=groups.map(k=>({k,a:mean(slow,k),b:mean(normal,k)})).filter(r=>finite(r.a)).sort((a,b)=>b.a-a.a);
        if(!ranks.length){review.append(el('p','Chưa có dữ liệu CPU của nhóm ở các mẫu dưới ngưỡng.'));return;}
        const table=el('table'),head=table.createTHead().insertRow(),body=table.createTBody();
        for(const name of ['Nhóm','CPU dưới ngưỡng tốc độ','CPU khi đạt ngưỡng','Chênh lệch'])head.append(el('th',name));
        for(const r of ranks){const tr=body.insertRow();for(const v of [names[r.k],fmt(r.a,'%'),fmt(r.b,'%'),finite(r.b)?fmt(r.a-r.b,' điểm %'):'—'])tr.append(el('td',v));}
        const wrap=el('div','','table-scroll');wrap.append(table);review.append(wrap,el('p','CPU trung bình tính theo một lõi, trên các mẫu hiển thị có số đo của từng nhóm. Nhóm đứng đầu dùng nhiều CPU nhất khi mô phỏng chậm. Cần thử lại cùng cấu hình để xác định nguyên nhân.','hint'));
      }
      limit.oninput=reviewLoad;reviewLoad();
    }
    scatter(box,rows.map(r=>[r.cpu,pc(r.rtf),fmt(r.t,' s')]),'Mỗi điểm là một mẫu hiển thị trong phiên.');
  });
  let graphStamp='';
  function map(){
    const q=$('mapSearch').value.trim().toLowerCase(),box=$('rosMap');
    const list=(graph?.topics||[]).filter(t=>[t.name,...(t.senders||[]),...(t.receivers||[])].join(' ').toLowerCase().includes(q));
    box.replaceChildren();
    if(!list.length){box.textContent=graph?.topics?.length?'Không có liên kết phù hợp.':'Chưa nhận được sơ đồ.';return;}
    const head=el('div','','flowRow flowHead');for(const s of ['Node gửi','Topic','Node nhận'])head.append(el('b',s));box.append(head);
    for(const t of list){
      const row=el('div','','flowRow');
      const side=a=>el('span',a?.length?a.join('\n'):a?'Chưa phát hiện':'Chưa rõ');
      row.append(side(t.senders),button(t.name,()=>{$('networkNode').value='';$('networkNode').onchange();$('linkTopic').value=t.name;$('linkTopic').onchange();$('linkTopic').focus();}),side(t.receivers));box.append(row);
    }
  }
  $('mapSearch').oninput=map;
  window.dashboardGraph=d=>{
    graph=d;
    $('netCount').textContent=!d||d.age_s==null?'Chưa có sơ đồ ROS':d.nodes.length+' node · '+d.total_topics+' topic · cập nhật '+Math.round(d.age_s)+' giây trước';
    const key=JSON.stringify(d?.topics||[]);if(key!==graphStamp){graphStamp=key;map();}
  };
  window.dashboardGraph(graphData);
  openFlightdeckTab(location.hash.slice(1),false);
})();
