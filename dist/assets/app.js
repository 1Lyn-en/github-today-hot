/* GitHub 今日热点唯一脚本：当前页卡片关键词筛选，约 0.5KB */
(function () {
  var input = document.getElementById("filter");
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var count = document.getElementById("count");
  var empty = document.getElementById("empty");
  if (!input || !cards.length) return;

  input.addEventListener("input", function () {
    var kw = input.value.trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (card) {
      var hit = !kw || card.getAttribute("data-keywords").indexOf(kw) !== -1;
      card.hidden = !hit;
      if (hit) shown++;
    });
    count.textContent = shown + " 个项目";
    empty.hidden = shown !== 0;
  });
})();
