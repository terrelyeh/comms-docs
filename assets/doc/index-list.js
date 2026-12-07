/* Comms Docs — list-layout index: search and category chips. No dependencies. */
(function () {
  var root = document.querySelector('.doc.index-list');
  if (!root) return;

  var input = root.querySelector('#index-q');
  var chips = Array.from(root.querySelectorAll('.index-filters [data-group]'));
  var groups = Array.from(root.querySelectorAll('.page-group'));
  var empty = root.querySelector('.index-filter-empty');
  var activeGroup = '';

  function rowText(row) {
    var t = row.querySelector('.t');
    var d = row.querySelector('.d');
    var title = '';
    if (t) {
      // Title text only (skip the "從這開始" tag)
      var star = t.querySelector('.star');
      title = star ? t.textContent.replace(star.textContent, '') : t.textContent;
    }
    var desc = d ? d.textContent : '';
    return (title + ' ' + desc).toLowerCase();
  }

  function apply() {
    var q = ((input && input.value) || '').trim().toLowerCase();
    var any = false;
    groups.forEach(function (g) {
      var name = g.getAttribute('data-group') || '';
      var catOk = !activeGroup || name === activeGroup;
      var groupAny = false;
      Array.from(g.querySelectorAll('.page-row')).forEach(function (row) {
        var item = row.closest('li') || row;
        var match = catOk && (!q || rowText(row).indexOf(q) !== -1);
        item.hidden = !match;
        if (match) groupAny = true;
      });
      g.hidden = !groupAny;
      if (groupAny) any = true;
    });
    if (empty) empty.hidden = any;
    chips.forEach(function (b) {
      var g = b.getAttribute('data-group') || '';
      b.setAttribute('aria-pressed', g === activeGroup ? 'true' : 'false');
    });
  }

  chips.forEach(function (b) {
    b.addEventListener('click', function () {
      var g = b.getAttribute('data-group') || '';
      activeGroup = (g === '' || g === activeGroup) ? '' : g;
      apply();
    });
  });

  if (input) input.addEventListener('input', apply);
})();
