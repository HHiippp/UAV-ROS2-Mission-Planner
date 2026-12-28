(() => {
  const choice = $('savedChoice');
  const feedback = $('savedFeedback');
  const dialog = $('savedPlanDialog');
  let plans = [];
  let opened = null;
  let busy = false;
  function draft() {
    return {
      name: $('savedName').value.trim(),
      altitude: Number($('altitude').value),
      hold: Number($('hold').value),
      points: planPoints.map(({x, y, z}) => ({x, y, z}))
    };
  }
  let baseline = JSON.stringify(draft());
  function dirty() {
    return JSON.stringify(draft()) !== baseline;
  }
  function renderEditor() {
    $('planEditorState').textContent = (opened ? 'Đang mở: ' + opened.name : 'Bản nháp mới')
      + (dirty() ? ' · Có thay đổi chưa lưu' : '');
    $('closePlan').hidden = !opened;
    $('createSaved').hidden = $('savedPlans').hidden || !!opened;
    $('updateSaved').hidden = !opened;
    $('closePlan').disabled = busy;
    $('loadSaved').disabled = $('deleteSaved').disabled = busy || !choice.value;
    $('updateSaved').disabled = busy || !opened || !dirty();
    $('newPlan').disabled = busy;
    $('createSaved').disabled = busy || !planPoints.length;
  }
  function canReplaceDraft() {
    return !dirty() || confirm('Có thay đổi chưa lưu. Bỏ các thay đổi này?');
  }
  function resetEditor(message) {
    if (!canReplaceDraft()) return;
    opened = null;
    planPoints = [];
    $('savedName').value = '';
    baseline = JSON.stringify(draft());
    paintPlan();
    feedback.textContent = message;
    $('planMessage').textContent = message;
  }
  window.addEventListener('flightdeck:plan-edited', renderEditor);
  for (const id of ['savedName', 'altitude', 'hold']) {
    $(id).addEventListener('input', renderEditor);
  }
  const post = (url, data) => api(url, {
    method: 'POST',
    headers: {'Content-Type':'application/json', 'X-UAV-Control':'local'},
    body: JSON.stringify(data)
  });
  async function refresh(selected) {
    plans = await api('/api/plans');
    choice.replaceChildren(new Option('Chọn một kế hoạch',''), ...plans.map(p => new Option(p.name, p.id)));
    if (selected) choice.value = String(selected);
    $('savedPlans').hidden = $('showSavedPlans').hidden = false;
    renderEditor();
  }
  function action(id, callback) {
    $(id).onclick = async () => {
      if (busy) return;
      try {
        planEditable();
        busy = true;
        renderEditor();
        await callback();
      } catch (error) {
        feedback.textContent = error.message;
        $('savedDialogFeedback').textContent = error.message;
        $('planMessage').textContent = error.message;
      } finally {
        busy = false;
        renderEditor();
      }
    };
  }
  function selectedPlan() {
    const plan = plans.find(p => String(p.id) === choice.value);
    if (!plan) throw Error('Chọn một kế hoạch đã lưu.');
    return plan;
  }
  $('showSavedPlans').onclick = () => {
    choice.value = opened ? String(opened.id) : '';
    $('savedDialogFeedback').textContent = plans.length ? '' : 'Chưa có kế hoạch đã lưu.';
    renderEditor();
    dialog.showModal();
  };
  $('cancelSavedPlan').onclick = () => dialog.close();
  choice.onchange = renderEditor;
  window.currentPlanName = () => $('savedName').value.trim();
  action('newPlan', () => resetEditor('Bản nháp trống. Bấm lên lưới để thêm điểm.'));
  action('closePlan', () => resetEditor('Đã đóng kế hoạch. Bản lưu vẫn có trong danh sách.'));
  action('loadSaved', () => {
    const plan = selectedPlan();
    if (!canReplaceDraft()) return;
    planPoints = plan.points.map(p => ({...p}));
    $('altitude').value = plan.altitude;
    $('hold').value = plan.hold;
    $('savedName').value = plan.name;
    opened = plan;
    baseline = JSON.stringify(draft());
    paintPlan();
    dialog.close();
    feedback.textContent = 'Đã mở ' + plan.name + '. Bạn có thể chỉnh điểm, lưu hoặc chuyển sang Điều hành.';
  });
  async function save(update) {
    if (!$('planTakeoff').reportValidity() || !$('planHold').reportValidity()) return;
    const data = draft();
    const {name, points} = data;
    if (!name || !points.length) throw Error('Nhập tên và thêm ít nhất một điểm.');
    if (update && (!opened || !confirm('Cập nhật kế hoạch ' + opened.name + '?'))) return;
    const result = await post('/api/plans', {
      id: update ? opened.id : null, revision: update ? opened.revision : null,
      ...data
    });
    opened = {...result, name};
    baseline = JSON.stringify(data);
    await refresh(result.id);
    feedback.textContent = 'Đã lưu ' + name + '.';
  }
  action('createSaved', () => save(false));
  action('updateSaved', () => save(true));
  action('deleteSaved', async () => {
    const plan = selectedPlan();
    if (!confirm('Xóa kế hoạch ' + plan.name + '?')) return;
    await post('/api/plans/' + plan.id + '/delete?revision=' + plan.revision, {});
    if (opened?.id === plan.id) {
      opened = null;
      baseline = '';
    }
    await refresh();
    feedback.textContent = 'Đã xóa ' + plan.name + '.';
    $('savedDialogFeedback').textContent = feedback.textContent;
  });
  renderEditor();
  refresh().catch(error => console.warn('Kế hoạch đã lưu:', error.message));
})();
