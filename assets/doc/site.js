/* Comms Docs — 待辦清單（確認清單）可勾選，狀態存在這個瀏覽器的 localStorage。 */
(function () {
  var boxes = document.querySelectorAll('ul.tasks input[type=checkbox]');
  if (!boxes.length) return;
  var base = 'comms-docs-check:' + location.pathname + ':';
  boxes.forEach(function (b, i) {
    var key = base + i;
    try { if (localStorage.getItem(key) === '1') b.checked = true; } catch (e) {}
    b.addEventListener('change', function () {
      try { localStorage.setItem(key, b.checked ? '1' : '0'); } catch (e) {}
    });
  });
})();
