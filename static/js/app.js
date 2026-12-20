(function () {
  const form = document.getElementById('cardForm');
  const card = document.getElementById('cardPreview');
  const $ = (s) => document.querySelector(s);
  const field = (n) => form.elements[n];
  const socialMap = [['linkedin', 'in'], ['github', 'GH'], ['twitter', 'X'], ['facebook', 'f']];

  function initials(name) {
    return (name || '?').trim().split(/\s+/).slice(0, 2).map(p => p[0]).join('').toUpperCase() || '?';
  }
  function updatePreview() {
    $('#pvName').textContent = field('name').value || 'Your Name';
    $('#pvTitle').textContent = field('title').value;
    $('#pvCompany').textContent = field('company').value;
    $('#pvTagline').textContent = field('tagline').value;
    $('#pvInitials').textContent = initials(field('name').value);
    document.querySelectorAll('.pv-contacts li').forEach(li => {
      const v = field(li.dataset.row).value.trim();
      li.style.display = v ? '' : 'none';
      li.querySelector('span').textContent = v;
    });
    $('#pvSocials').innerHTML = socialMap
      .filter(([k]) => field(k).value.trim())
      .map(([, label]) => `<b>${label}</b>`).join('');
    const theme = field('theme').value, layout = field('layout').value;
    card.className = `card theme-${theme === 'custom' ? 'gold' : theme} layout-${layout}`;
    if (theme === 'custom') {
      card.style.setProperty('--accent', field('custom_color').value);
      card.style.setProperty('--accent2', field('custom_color').value);
    } else {
      card.style.removeProperty('--accent');
      card.style.removeProperty('--accent2');
    }
    $('#previewMeta').textContent =
      `${layout[0].toUpperCase() + layout.slice(1)} · ${theme[0].toUpperCase() + theme.slice(1)}`;
  }
  form.addEventListener('input', updatePreview);

  document.querySelectorAll('.swatch').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.swatch').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      field('theme').value = btn.dataset.theme;
      updatePreview();
    });
  });
  $('#customColor').addEventListener('input', () => {
    document.querySelectorAll('.swatch').forEach(b => b.classList.remove('active'));
    field('theme').value = 'custom';
    updatePreview();
  });
  document.querySelectorAll('.layout-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.layout-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      field('layout').value = btn.dataset.layout;
      updatePreview();
    });
  });

  function previewFile(inputId, imgId, fallbackId) {
    $(inputId).addEventListener('change', (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const img = $(imgId);
      img.src = URL.createObjectURL(file);
      img.hidden = false;
      if (fallbackId) $(fallbackId).hidden = true;
    });
  }
  previewFile('#photoInput', '#pvPhoto', '#pvInitials');
  previewFile('#logoInput', '#pvLogo', null);

  function showError(msg) {
    const el = $('#formError');
    el.textContent = msg || '';
    el.hidden = !msg;
    $('#formOk').hidden = true;
  }
  function renderRecent(items) {
    const list = $('#recentList');
    if (!items.length) {
      list.innerHTML = '<p class="empty">No cards yet — generate your first card and it will appear here.</p>';
      return;
    }
    list.innerHTML = items.map(c => `
      <article class="recent-item" data-id="${c.id}">
        <img src="${c.thumb}" alt="">
        <div class="recent-meta"><strong></strong><span></span>
          <small>Generated on:<br>${c.created_label}</small></div>
        <div class="recent-actions">
          <button type="button" data-act="load">Load</button>
          <a href="${c.png_url}">PNG</a><a href="${c.pdf_url}">PDF</a>
          <button type="button" data-act="delete" class="danger">Delete</button>
        </div>
      </article>`).join('');
    list.querySelectorAll('.recent-item').forEach((el, i) => {
      el.querySelector('strong').textContent = items[i].name;
      el.querySelector('.recent-meta span').textContent = items[i].title || '';
    });
    bindRecent();
  }
  function bindRecent() {
    document.querySelectorAll('.recent-item').forEach(item => {
      const id = item.dataset.id;
      item.querySelector('[data-act="load"]').addEventListener('click', async () => {
        const res = await fetch(`/api/recent/${id}`);
        if (!res.ok) return showError('Could not load that card.');
        const { data } = await res.json();
        Object.keys(data).forEach(k => { if (field(k)) field(k).value = data[k] || ''; });
        $('#photoExisting').value = data.photo_file || '';
        $('#logoExisting').value = data.logo_file || '';
        document.querySelectorAll('.swatch').forEach(b =>
          b.classList.toggle('active', b.dataset.theme === data.theme));
        document.querySelectorAll('.layout-btn').forEach(b =>
          b.classList.toggle('active', b.dataset.layout === data.layout));
        if (data.photo_file) {
          const img = $('#pvPhoto');
          img.src = `/static/uploads/${data.photo_file}`;
          img.hidden = false; $('#pvInitials').hidden = true;
        }
        window.scrollTo({ top: 0, behavior: 'smooth' });
        updatePreview();
      });
      item.querySelector('[data-act="delete"]').addEventListener('click', async () => {
        if (!confirm('Delete this recent card?')) return;
        const body = new FormData();
        body.append('csrf_token', field('csrf_token').value);
        const res = await fetch(`/recent/${id}/delete`, { method: 'POST', body });
        const out = await res.json().catch(() => ({}));
        if (!res.ok) return showError(out.error || 'Delete failed.');
        renderRecent(out.recent);
      });
    });
  }
  bindRecent();

  $('#viewAll').addEventListener('click', async () => {
    const res = await fetch('/api/recent?limit=50');
    const out = await res.json();
    renderRecent(out.recent);
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');
    const btn = $('#generateBtn');
    btn.disabled = true;
    btn.textContent = 'Generating…';
    try {
      const res = await fetch('/generate', { method: 'POST', body: new FormData(form) });
      const out = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(out.error || 'Generation failed. Please try again.');
      const png = $('#downloadPng'), pdf = $('#downloadPdf');
      png.href = out.png_url; pdf.href = out.pdf_url;
      png.classList.remove('disabled'); pdf.classList.remove('disabled');
      renderRecent(out.recent);
      const ok = $('#formOk');
      ok.textContent = '✓ Card generated at 1050×600 (300 DPI). Use Download PNG / PDF.';
      ok.hidden = false;
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = '✦ Generate Card';
    }
  });

  updatePreview();
})();
