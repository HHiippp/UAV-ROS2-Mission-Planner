function readRoute(){
 const lines=document.getElementById('routePoints').value.trim().split(/\n/).filter(v=>v.trim());
 if(lines.length<1||lines.length>8)throw new Error('Nhập từ 1 đến 8 điểm.');
 return lines.map((line,i)=>{const v=line.split(',').map(v=>v.trim());if(![2,3].includes(v.length)||v.some(v=>v===''||!Number.isFinite(Number(v)))||v.slice(0,2).some(v=>Math.abs(Number(v))>10)||(v.length===3&&(Number(v[2])<1||Number(v[2])>10)))throw new Error('Điểm '+(i+1)+': nhập X, Y, độ cao; X/Y trong ±10 m, cao 1–10 m.');return {x:Number(v[0]),y:Number(v[1]),...(v.length===3?{z:Number(v[2])}:{})};});
}
$('routePreview').onclick=()=>{try{if(last?.active)throw new Error('Chờ nhiệm vụ đang chạy kết thúc.');const route=readRoute(),o=last?.position??{x:0,y:0};xyChart('routePreviewPlot',[],[o,...route.map(p=>({x:o.x+p.x,y:o.y+p.y})),o]);$('routeError').textContent='Xem trước: '+route.length+' điểm · độ cao '+route.map(p=>(p.z??Number($('altitude').value))+' m').join(' → ')+'. Trở về ở độ cao điểm cuối rồi hạ cánh.';window.dispatchEvent(new Event('flightdeck:plan'));}catch(e){$('routeError').textContent=e.message;}};
const preview=svgEl('svg',{id:'routePreviewPlot',viewBox:'0 0 700 330','aria-label':'Xem trước đường bay'});$('routeField').append(preview);
$('routePoints').addEventListener('input',()=>{$('routeError').textContent='Đường bay đã sửa; bấm Xem trước để cập nhật.';});
