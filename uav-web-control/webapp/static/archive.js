'use strict';
const archiveView = (() => {
  let rows=[], selected='', signature;
  const fields=['term','day','kind','result'];
  const fold=s=>(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replaceAll('đ','d');
  const kind=r=>r.summary?.config?.mission_type||'unknown';
  const label=k=>missionLabels[k]|| (k==='unknown'?'Chưa rõ':k);
  const status=r=>['success','failed'].includes(r.summary?.outcome)?r.summary.outcome:'pending';
  const states={success:'Hoàn thành',failed:'Không hoàn thành',pending:'Chưa tổng kết'};
  function date(id){
    const m=id.match(/^(\d{4})(\d\d)(\d\d)T(\d\d)(\d\d)(\d\d)Z/);
    if(!m)return '';
    const d=new Date(Date.UTC(+m[1],+m[2]-1,+m[3],+m[4],+m[5],+m[6]));
    return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');
  }
  function render(){
    const scroll=$('runs').scrollTop;
    const [q,day,type,out]=fields.map(k=>$(k).value.trim());
    const list=rows.filter(r=>(!day||date(r.id)===day)&&(!type||kind(r)===type)&&(!out||status(r)===out)
      &&fold([r.id,r.title,r.note,label(kind(r))].join(' ')).includes(fold(q)));
    $('exportRuns').disabled=!list.length;
    $('exportRuns').onclick=()=>saveCSV('lich-su.csv',[['Mã','Ngày','Tên','Ghi chú','Nhiệm vụ','Kết quả','Thời gian mô phỏng (s)'],...list.map(r=>[r.id,date(r.id),r.title,r.note,label(kind(r)),states[status(r)],r.summary?.evaluation?.duration_sim_s])]);
    const count=s=>list.filter(r=>status(r)===s).length;
    const ok=count('success'),bad=count('failed');
    $('totals').replaceChildren(...[['Phiên phù hợp',list.length],['Hoàn thành',ok],['Không hoàn thành',bad],['Chưa tổng kết',count('pending')]].map(([k,v])=>{
      const a=node('article','');a.append(node('label',k),node('strong',v));return a;
    }));
    const durations=list.map(r=>r.summary?.evaluation?.duration_sim_s).filter(Number.isFinite);
    $('durationTotal').textContent=durations.length?'Tổng thời gian có mẫu · '+durations.reduce((a,b)=>a+b,0).toFixed(1)+' giây mô phỏng ('+durations.length+'/'+list.length+' phiên có số liệu)':'Chưa có thời lượng cho các phiên đang lọc.';
    $('runs').replaceChildren(...list.map(r=>{
      const b=node('button','','run'); b.classList.toggle('chosen',r.id===selected);
      b.append(node('strong',r.title||label(kind(r))),node('small',[date(r.id),states[status(r)]].filter(Boolean).join(' · ')),node('small',r.id));
      b.onclick=()=>selectRun(r.id);return b;
    }));
    $('runs').scrollTop=scroll;
    if(!list.length)$('runs').append(node('p','Không có phiên phù hợp.'));
  }
  $('compareRun').onclick=()=>{
    const id=selected;
    if(!id)return;
    showWorkspace('compare');
    compareOptions(id);
  };
  const removeDialog=$('removeRunDialog');
  let pendingRemoval='';
  $('removeRun').onclick=()=>{
    if(!selected)return;
    pendingRemoval=selected;
    const title=rows.find(r=>r.id===selected)?.title;
    $('removeRunDescription').textContent=(title ? title+' · ' : '')+selected
      +'. Phiên sẽ biến mất khỏi danh sách và thống kê. Tệp dữ liệu gốc vẫn được giữ.';
    removeDialog.returnValue='';
    removeDialog.showModal();
  };
  removeDialog.addEventListener('close',async()=>{
    const id=pendingRemoval;
    pendingRemoval='';
    if(!id||removeDialog.returnValue!=='remove')return;
    $('removeRun').disabled=true;
    try {
      await api('/api/runs/'+encodeURIComponent(id)+'/remove',{
        method:'POST',headers:{'X-UAV-Control':'local'}
      });
      if(selected===id){
        selected='';
        $('runContent').hidden=true;
        $('detailTitle').textContent='Chọn một phiên chạy';
        $('detailText').textContent='Đã xóa phiên '+id+' khỏi lịch sử.';
        window.dispatchEvent(new CustomEvent('flightdeck:replay',{detail:{summary:{},points:[]}}));
      }
      rows=rows.filter(r=>r.id!==id);
      signature=undefined;
      render();
      await loadRuns();
      if(rows.some(r=>r.id===id))await loadRuns();
    }catch(error){
      if(selected===id)$('detailText').textContent=error.message;
    }finally{$('removeRun').disabled=false;}
  });
  fields.forEach(k=>$(k).oninput=render);
  $('resetFilters').onclick=()=>{fields.forEach(k=>$(k).value='');render();};
  $('memo').onsubmit=async e=>{
    e.preventDefault();
    const id=selected,body=JSON.stringify({title:$('runTitle').value,note:$('runNote').value});
    try{
      await api('/api/annotations/'+encodeURIComponent(id),{method:'POST',headers:{'Content-Type':'application/json','X-UAV-Control':'local'},body});
      if(selected===id)$('memoStatus').textContent='Đã lưu thông tin phiên.';
      await loadRuns();
    }catch(err){if(selected===id)$('memoStatus').textContent=err.message;}
  };
  const fmt=(v,u='')=>Number.isFinite(v)?v.toFixed(1)+u:'—';
  function table(parent,headers,rows){
    const t=node('table',''),head=t.createTHead().insertRow(),body=t.createTBody();
    headers.forEach(h=>head.append(node('th',h)));
    rows.forEach(row=>{const tr=body.insertRow();row.forEach(x=>tr.append(node('td',x)));});
    parent.append(t);
  }
  const series=(d,key)=> (d.resources||[]).map(p=>({x:p.t,y:Number.isFinite(p[key])?p[key]*(key==='rtf'?100:1):null}));
  window.addEventListener('flightdeck:replay',({detail:d})=>{
    if(!d.id)return;
    selected=d.id;render();
    $('memo').hidden=typeof d.title!=='string';
    $('runTitle').value=d.title||'';$('runNote').value=d.note||'';$('memoStatus').textContent='';
    const p=$('profile');p.replaceChildren();
    if(!d.performance&&!d.resources?.length)return;
    p.append(node('h2','Hiệu năng theo thời gian thực'));
    for(const [k,u] of [['cpu','CPU (%)'],['ram','RAM (MB)'],['rtf','Tốc độ mô phỏng (%)']]){
      const id='profile'+k;
      p.append(svgEl('svg',{id,viewBox:'0 0 700 260','aria-label':u}));
      overlayPlot(id,[series(d,k)],false,u);
    }
    const valid=series(d,'rtf').filter(v=>Number.isFinite(v.x)&&v.y>0).sort((a,b)=>a.y-b.y);
    if(valid.length)p.append(node('p','Tốc độ dương thấp nhất trong các mẫu hiển thị là '+fmt(valid[0].y,'%')+' tại giây '+fmt(valid[0].x)+'. Mẫu bằng 0 có thể do tạm dừng.'));
    const names={backend:'Ứng dụng',gazebo:'Môi trường 3D',ardupilot:'Điều khiển bay',rviz:'Trình xem 3D',dds:'Kết nối',bridge:'Truyền dữ liệu'};
    const groups=Object.entries(d.performance?.groups||{}).sort((a,b)=>(b[1].cpu_percent_1core_mean??-1)-(a[1].cpu_percent_1core_mean??-1));
    if(groups.length){
      p.append(node('h2','Mức sử dụng trung bình theo nhóm'));
      table(p,['Nhóm','CPU / một lõi','RSS'],groups.map(([g,v])=>[names[g]||g,fmt(v.cpu_percent_1core_mean,'%'),fmt(v.rss_mb_mean,' MB')]));
      p.append(node('p','Xếp theo CPU trung bình. Cần đối chiếu nhiều lần chạy cùng cấu hình để xác định nguyên nhân làm chậm mô phỏng.','hint'));
    }
  });
  window.addEventListener('flightdeck:compare',({detail:{left,right}})=>{
    overlayPlot('compareSpeed',[left,right].map(d=>series(d,'rtf')),false,'Tốc độ (%)');
    const p=$('delta');p.hidden=false;p.replaceChildren(node('h2','Chênh lệch chính'));
    const download=node('button','Xuất so sánh CSV','secondary');
    const pair=[left.id,right.id];
    download.onclick=()=>saveCSV('so-sanh.csv',[['Phiên A',pair[0]],['Phiên B',pair[1]],['Điều kiện',$('compareNotice').textContent],['Chỉ số','A','B'],...Array.from($('compareRows').rows,r=>Array.from(r.cells,c=>c.textContent)),...Array.from(p.querySelectorAll('tr'),r=>Array.from(r.cells,c=>c.textContent))]);
    p.append(download);
    const measures=[
      ['Thời gian thực','duration_wall_s',' s'],
      ['Sai số độ cao (RMSE)','altitude_rmse_m',' m'],
      ['Sai số đường bay (RMSE)','route_rmse_m',' m']
    ];
    const number=(v,u)=>Number.isFinite(v)?v.toFixed(u===' m'?3:1)+u:'—';
    const flightRows=measures.map(([label,key,unit])=>{
      const [a,b]=[left,right].map(run=>run.summary.evaluation?.[key]);
      return [label,number(a,unit),number(b,unit),Number.isFinite(a)&&Number.isFinite(b)?number(b-a,unit):'—'];
    });
    const resourceRows=[['CPU trung bình','wsl_cpu_mean'],['CPU cao nhất','wsl_cpu_peak'],['RAM trung bình','ram_mean_mb'],['RAM cao nhất','ram_peak_mb'],['Tốc độ trung bình','rtf_mean']].map(([name,k])=>{
      const ram=k.startsWith('ram'),u=ram?' MB':'%',scale=k==='rtf_mean'?100:1;
      const [a,b]=[left,right].map(d=>Number.isFinite(d.performance?.[k])?d.performance[k]*scale:null);
      return [name,fmt(a,u),fmt(b,u),a===null||b===null?'—':(b>a?'+':'')+fmt(b-a,ram?' MB':' điểm %')];
    });
    table(p,['Chỉ số','A','B','B − A'],[...flightRows,...resourceRows]);
  });
  return {set(data){
    const next=JSON.stringify(data);
    if(next===signature)return;
    signature=next;
    rows=data;window.dashboardData?.(data,{date,label,kind,status,states});const old=$('kind').value;
    $('kind').replaceChildren(new Option('Tất cả',''),...[...new Set(rows.map(kind))].map(k=>new Option(label(k),k)));
    $('kind').value=old;if($('kind').selectedIndex<0)$('kind').selectedIndex=0;render();
  }};
})();
loadRuns();
