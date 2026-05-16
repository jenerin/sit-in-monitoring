// ── Admin Reservation JS ──────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {

  // ── Lab Tabs ──────────────────────────────────────────────
  const tabs = document.querySelectorAll('.lab-tab');
  const panels = document.querySelectorAll('.pc-grid-panel');

  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove('active'));
      panels.forEach(p => p.classList.remove('active'));
      tab.classList.add('active');
      const labId = tab.dataset.lab.replace(/ /g, '-');
      const panel = document.getElementById('panel-' + labId);
      if (panel) panel.classList.add('active');
    });
  });

  // ── PC Status Dropdowns ───────────────────────────────────
  document.querySelectorAll('.pc-status-select').forEach(select => {
    select.addEventListener('change', async () => {
      const lab = select.dataset.lab;
      const pc  = select.dataset.pc;
      const status = select.value;

      // Update cell class immediately for visual feedback
      const cell = select.closest('.pc-cell');
      cell.className = 'pc-cell pc-' + status;

      try {
        const formData = new FormData();
        formData.append('lab', lab);
        formData.append('pc', pc);
        formData.append('status', status);

        const res = await fetch('/admin/reservation/pc-status', {
          method: 'POST',
          body: formData
        });
        const data = await res.json();

        if (!data.success) {
          console.error('Failed to update PC status:', data.error);
          showToast('Failed to update PC status.', 'error');
        } else {
          showToast(`PC ${pc} set to ${status.replace('_', ' ')}.`, 'success');
        }
      } catch (err) {
        console.error('Error updating PC status:', err);
        showToast('Network error. Please try again.', 'error');
      }
    });
  });

  // ── Highlight pending reservations ───────────────────────
  document.querySelectorAll('.badge-pending').forEach(badge => {
    badge.closest('tr')?.style.setProperty('background', 'rgba(245,158,11,.04)');
  });

  // ── Toast helper ─────────────────────────────────────────
  function showToast(msg, type = 'success') {
    const existing = document.querySelector('.pc-toast');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.className = 'pc-toast';
    toast.textContent = msg;
    toast.style.cssText = `
      position: fixed; bottom: 1.5rem; right: 1.5rem; z-index: 9999;
      background: ${type === 'success' ? 'rgba(0,242,195,.15)' : 'rgba(239,68,68,.15)'};
      color: ${type === 'success' ? '#00f2c3' : '#ef4444'};
      border: 1px solid ${type === 'success' ? 'rgba(0,242,195,.35)' : 'rgba(239,68,68,.35)'};
      padding: .65rem 1.25rem; border-radius: 10px;
      font-size: .85rem; font-weight: 600;
      box-shadow: 0 4px 20px rgba(0,0,0,.3);
      animation: fadeInUp .2s ease;
    `;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 2500);
  }

});
