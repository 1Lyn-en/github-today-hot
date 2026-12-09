/* 单一用途分类：仅切换 hidden，不移动卡片、不更改热度顺序。 */
(function () {
  function init(doc) {
    var bar = doc.getElementById("category-filters");
    if (!bar) return;
    var buttons = Array.prototype.slice.call(bar.querySelectorAll("button[data-category]"));
    var cards = Array.prototype.slice.call(doc.querySelectorAll(".card"));
    var count = doc.getElementById("count");
    var empty = doc.getElementById("empty");
    function select(category) {
      var shown = 0;
      cards.forEach(function (card) {
        var hit = !category || card.getAttribute("data-category") === category;
        card.hidden = !hit;
        if (hit) shown++;
      });
      buttons.forEach(function (button) {
        button.setAttribute("aria-pressed", String(button.getAttribute("data-category") === category));
      });
      if (count) count.textContent = shown + " 个项目";
      if (empty) empty.hidden = shown !== 0;
    }
    buttons.forEach(function (button) {
      button.disabled = false;
      button.addEventListener("click", function () { select(button.getAttribute("data-category") || ""); });
    });
    select("");
  }
  if (typeof module !== "undefined" && module.exports) module.exports = { init: init };
  if (typeof document !== "undefined") init(document);
})();
