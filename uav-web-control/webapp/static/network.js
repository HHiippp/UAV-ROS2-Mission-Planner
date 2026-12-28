'use strict';
function saveCSV(name,rows){
  const quote=value=>{
    let s=String(value??'');
    if(typeof value==='string' && /^\s*[=+@-]/.test(s) && !/^-\d+(\.\d+)?$/.test(s))s="'"+s;
    return '"'+s.replaceAll('"','""')+'"';
  };
  const csv=rows.map(row=>row.map(quote).join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob(['\ufeff',csv],{type:'text/csv;charset=utf-8'}));
  const a=node('a','');a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
}
function paintEndpointGraph(data){
  const filter=$('networkNode'),choice=$('linkTopic'),old=filter.value;
  filter.replaceChildren(new Option('Tất cả',''),...data.nodes.map(n=>new Option(n.name,n.name)));
  if(data.nodes.some(n=>n.name===old))filter.value=old;
  function draw(){
    const t=data.topics.find(v=>v.name===choice.value),box=$('endpointFlow');
    box.replaceChildren();
    if(!t){box.append(node('p','Chưa có liên kết phù hợp.','hint'));return;}
    for(const [title,names] of [['Bên gửi',t.senders],['Luồng dữ liệu',[t.name,...t.types]],['Bên nhận',t.receivers]]){
      const col=node('div','');col.append(node('small',title));
      for(const name of names?.length?names:[names?'Chưa phát hiện':'Chưa có dữ liệu'])col.append(node('div',name));
      box.append(col);
    }
  }
  function choose(){
    const before=choice.value;
    const list=data.topics.filter(t=>!filter.value||[...(t.senders||[]),...(t.receivers||[])].includes(filter.value));
    choice.replaceChildren(...list.map(t=>new Option(t.name,t.name)));
    if(list.some(t=>t.name===before))choice.value=before;
    draw();
  }
  choice.onchange=draw;filter.onchange=choose;choose();
}
(() => {
  let previous=null,state='';
  const events=[];
  function add(message){
    events.unshift([new Date().toLocaleString('vi-VN'),message]);
    events.splice(100);
    $('networkLog').replaceChildren(...events.map(row=>node('li',row.join(' · '))));
  }
  window.networkWatch=d=>{
    window.dashboardGraph?.(d);
    const next=!d?'Không lấy được dữ liệu web':d.error||(!d.worker_ready?'Đang chờ kết nối':d.refresh_deferred?'Tạm ngừng cập nhật sơ đồ':d.age_s==null?'Đang chờ danh sách':'Đang cập nhật sơ đồ');
    if(next!==state){add(next);state=next;}
    if(!d||d.error||d.age_s==null||d.refresh_deferred||!d.worker_ready)return;
    const now=new Map(d.nodes.map(n=>['Thành phần '+n.name,'']));
    for(const t of d.topics)now.set('Luồng '+t.name,JSON.stringify([t.publishers,t.subscribers,t.senders,t.receivers]));
    if(previous){
      for(const [k,v] of now)if(!previous.has(k))add('Xuất hiện · '+k);else if(previous.get(k)!==v)add('Liên kết thay đổi · '+k);
      for(const k of previous.keys())if(!now.has(k))add('Không còn trong danh sách · '+k);
    }else add(d.nodes.length+' thành phần · '+d.total_topics+' luồng');
    previous=now;
  };
  window.renderRates=r=>{
    const hz=k=>Number.isFinite(r?.[k])?r[k].toFixed(1)+' Hz':'—';
    $('rxRates').textContent='Tần suất nhận trong 5 giây gần đây · Vị trí '+hz('pose')+' · Trạng thái '+hz('status');
  };
  $('exportLog').onclick=()=>saveCSV('ket-noi.csv',[['Thời gian trên máy','Thay đổi'],...events]);
  if(graphData){paintEndpointGraph(graphData);window.networkWatch(graphData);}
})();
