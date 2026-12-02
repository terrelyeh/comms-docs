/* Comms Docs — project gallery filters and lightbox. No dependencies. */
(function () {
  const root = document.querySelector('.doc.gallery');
  if (!root) return;

  const chips = Array.from(document.querySelectorAll('.gallery-filters [data-tag]'));
  const cards = Array.from(document.querySelectorAll('.gallery-card'));
  const groups = Array.from(document.querySelectorAll('.gallery-group'));
  const empty = document.querySelector('.gallery-empty-filter');
  const dialog = document.getElementById('gallery-lightbox');
  if (!dialog) return;

  const img = dialog.querySelector('.gallery-lb-stage img');
  const elId = dialog.querySelector('[data-lb="id"]');
  const elTitle = dialog.querySelector('[data-lb="title"]');
  const elDate = dialog.querySelector('[data-lb="date"]');
  const elNote = dialog.querySelector('[data-lb="note"]');
  const elTags = dialog.querySelector('[data-lb="tags"]');
  const elDl = dialog.querySelector('[data-lb="download"]');
  const elOpen = dialog.querySelector('[data-lb="open-tab"]');
  const frame = dialog.querySelector('[data-lb="frame"]');
  const btnPrev = dialog.querySelector('[data-lb="prev"]');
  const btnNext = dialog.querySelector('[data-lb="next"]');
  const btnClose = dialog.querySelector('[data-lb="close"]');

  let activeTag = '';
  let current = -1;

  function visibleCards() {
    return cards.filter(function (c) { return !c.hidden; });
  }

  function applyFilter() {
    cards.forEach(function (c) {
      const tags = (c.getAttribute('data-tags') || '').split('|').filter(Boolean);
      c.hidden = !!(activeTag && tags.indexOf(activeTag) === -1);
    });
    groups.forEach(function (g) {
      const any = Array.from(g.querySelectorAll('.gallery-card')).some(function (c) { return !c.hidden; });
      g.hidden = !any;
    });
    if (empty) empty.classList.toggle('show', visibleCards().length === 0);
    chips.forEach(function (b) {
      b.setAttribute('aria-pressed', (b.getAttribute('data-tag') === activeTag) ? 'true' : 'false');
    });
  }

  chips.forEach(function (b) {
    b.addEventListener('click', function () {
      const tag = b.getAttribute('data-tag') || '';
      activeTag = (activeTag === tag) ? '' : tag;
      if (tag === '') activeTag = '';
      applyFilter();
    });
  });

  function openAt(index, updateHash) {
    const vis = visibleCards();
    if (!vis.length) return;
    if (index < 0) index = 0;
    if (index >= vis.length) index = vis.length - 1;
    current = index;
    const c = vis[index];
    const src = c.getAttribute('data-src');
    const title = c.getAttribute('data-title') || '';
    const kind = c.getAttribute('data-kind') || 'image';
    const isPdf = kind === 'pdf';
    dialog.classList.toggle('is-pdf', isPdf);
    if (isPdf) {
      img.removeAttribute('src');
      img.alt = '';
      img.hidden = true;
      if (frame) {
        frame.hidden = false;
        frame.src = src;
      }
    } else {
      if (frame) {
        frame.hidden = true;
        frame.src = 'about:blank';
      }
      img.hidden = false;
      img.src = src;
      img.alt = title;
    }
    elId.textContent = c.getAttribute('data-id') || '';
    elTitle.textContent = title;
    elDate.textContent = c.getAttribute('data-date') || '';
    const note = c.getAttribute('data-note') || '';
    elNote.textContent = note;
    elNote.hidden = !note;
    const tags = (c.getAttribute('data-tags') || '').split('|').filter(Boolean);
    elTags.textContent = tags.join(' · ');
    elDl.href = src;
    elDl.setAttribute('download', c.getAttribute('data-filename') || '');
    elDl.lastChild && elDl.lastChild.nodeType === 3
      ? (elDl.lastChild.textContent = isPdf ? ' 下載 PDF' : ' 下載原檔')
      : null;
    if (elOpen) {
      elOpen.href = src;
      elOpen.hidden = !isPdf;
    }
    btnPrev.disabled = index <= 0;
    btnNext.disabled = index >= vis.length - 1;
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', '');
    }
    if (updateHash !== false) {
      history.replaceState(null, '', '#' + (c.getAttribute('data-id') || ''));
    }
  }

  function closeLb() {
    if (dialog.open && dialog.close) dialog.close();
    else dialog.removeAttribute('open');
    if (frame) frame.src = 'about:blank';
    dialog.classList.remove('is-pdf');
    if (location.hash) history.replaceState(null, '', location.pathname + location.search);
  }

  function indexOfId(id) {
    const vis = visibleCards();
    return vis.findIndex(function (c) { return c.getAttribute('data-id') === id; });
  }

  cards.forEach(function (c) {
    c.addEventListener('click', function (e) {
      e.preventDefault();
      const vis = visibleCards();
      openAt(vis.indexOf(c));
    });
  });

  btnClose.addEventListener('click', closeLb);
  dialog.addEventListener('click', function (e) {
    if (e.target === dialog) closeLb();
  });
  btnPrev.addEventListener('click', function () { openAt(current - 1); });
  btnNext.addEventListener('click', function () { openAt(current + 1); });

  document.addEventListener('keydown', function (e) {
    if (!dialog.open) return;
    if (e.key === 'Escape') closeLb();
    if (e.key === 'ArrowLeft') openAt(current - 1);
    if (e.key === 'ArrowRight') openAt(current + 1);
  });

  function fromHash() {
    const id = decodeURIComponent((location.hash || '').replace(/^#/, ''));
    if (!id) return;
    // If the hashed item is hidden by a filter, clear the filter first.
    const all = cards.find(function (c) { return c.getAttribute('data-id') === id; });
    if (all && all.hidden) {
      activeTag = '';
      applyFilter();
    }
    const i = indexOfId(id);
    if (i >= 0) openAt(i, false);
  }

  window.addEventListener('hashchange', fromHash);
  fromHash();
})();
