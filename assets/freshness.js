/* 新鲜度仅依赖页面内时间戳和本机时钟，无网络请求。 */
(function (root) {
  "use strict";
  function freshnessState(timestamp, now, archived, hours) {
    if (archived) return { state: "archive", text: "历史归档，非实时数据" };
    var collected = Date.parse(timestamp);
    if (!Number.isFinite(collected)) return { state: "unknown", text: "采集时间未知" };
    var age = now - collected;
    if (age < -300000) return { state: "unknown", text: "时间异常，请检查设备时钟" };
    if (age > hours * 3600000) {
      return { state: "stale", text: "数据已过期，可能停更，请检查自动任务" };
    }
    return { state: "fresh", text: "采集时间正常" };
  }
  if (typeof module !== "undefined" && module.exports) module.exports = { freshnessState: freshnessState };
  if (!root.document) return;
  function refresh() {
    root.document.querySelectorAll(".freshness").forEach(function (bar) {
      var result = freshnessState(bar.dataset.collectedAt, Date.now(),
        bar.dataset.archived === "true", Number(bar.dataset.staleHours) || 26);
      bar.dataset.state = result.state;
      bar.querySelector(".freshness-status").textContent = result.text;
    });
  }
  refresh();
  root.setInterval(refresh, 60000);
  root.addEventListener("focus", refresh);
  root.document.addEventListener("visibilitychange", refresh);
})(typeof window === "undefined" ? globalThis : window);
