(() => {
  const slider = document.getElementById('gimbalPitch');
  const output = document.getElementById('gimbalValue');
  const message = document.getElementById('gimbalMessage');
  const controls = [...document.querySelectorAll('.gimbal-controls button'), slider];
  const update = () => { output.textContent = Number(slider.value).toFixed(1) + '°'; };
  slider.addEventListener('input', () => { update(); message.textContent = 'Góc chọn chưa được gửi. Bấm Áp dụng góc.'; });
  async function send(degrees) {
    controls.forEach(el => { el.disabled = true; });
    slider.value = degrees; update(); message.textContent = 'Đang gửi góc camera…';
    try {
      const res = await fetch('/api/camera/gimbal', {method: 'POST', headers: {'Content-Type': 'application/json', 'X-UAV-Control': 'local'}, body: JSON.stringify({pitch_deg: Number(degrees), smooth: document.getElementById('gimbalSmooth').checked})});
      const data = await res.json();
      if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Góc camera không hợp lệ.');
      message.textContent = data.message + ' Góc yêu cầu: ' + Number(degrees).toFixed(1) + '°. Nếu ảnh chưa đổi, kiểm tra Play và bật camera web.';
    } catch (err) { message.textContent = 'Chưa gửi thành công: ' + err.message; }
    finally { controls.forEach(el => { el.disabled = false; }); }
  }
  document.getElementById('gimbalRead').onclick = async () => {const el=document.getElementById('gimbalActual');el.textContent='Đang đọc…';try{const r=await fetch('/api/camera/gimbal');const d=await r.json();if(!r.ok)throw new Error(d.detail);el.textContent='Góc đo tại lần đọc: '+d.measured_pitch_deg.toFixed(1)+'°';}catch(e){el.textContent=e.message;}};
  document.getElementById('gimbalApply').onclick = () => send(slider.value);
  document.querySelectorAll('[data-pitch]').forEach(el => { el.onclick = () => send(el.dataset.pitch); });
})();
