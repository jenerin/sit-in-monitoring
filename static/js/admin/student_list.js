// ── Student List JS ───────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  // Client-side filter for the student table
  const rows = document.querySelectorAll('.data-table tbody tr');
  const filterInput = document.getElementById('tableFilter');
  if (!filterInput) return;

  filterInput.addEventListener('input', () => {
    const q = filterInput.value.toLowerCase();
    rows.forEach(row => {
      row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  });
});
