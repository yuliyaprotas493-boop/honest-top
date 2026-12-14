/* Honest Top — 纯渲染逻辑：数字全部来自 pipeline 算好的 audit JSON，
   这里不做任何计算（v4 独立重算时再由另一套脚本验算）。
   v3：自选窗口（按上线日切批）+ 全量生死表（launchpad 筛选）+
   样本内外切分 + 一键复制 X 串文 / 下载报告（文案见 share.js）。 */

(function () {
  "use strict";

  var FALLBACK = { audit: "audit-20261208.json", snapshot: "snapshot-20261208.json" };
  var currentAudit = null;
  var currentAuditFile = FALLBACK.audit;
  var currentSnapshotFile = FALLBACK.snapshot;
  var lpFilter = "";

  function pct(value) {
    if (value === null || value === undefined) return "—";
    var sign = value > 0 ? "+" : "";
    var num = Math.abs(value) >= 10000
      ? value.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })
      : value.toFixed(1);
    return sign + num + "%";
  }

  function esc(text) {
    return String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function row(rank, token, ret, alive) {
    var cls = ret === null || ret === undefined ? "" : (ret >= 0 ? "pos" : "neg");
    var badge = alive
      ? '<span class="badge">活</span>'
      : '<span class="badge dead">死</span>';
    return "<tr><td>" + rank + "</td><td>" + esc(token) + badge +
      '</td><td class="num ' + cls + '">' + pct(ret === null ? null : ret * 100) + "</td></tr>";
  }

  function renderBoard(tbodyId, list) {
    document.getElementById(tbodyId).innerHTML = list.map(function (e) {
      return row(e.rank, e.token, e.return_age, e.alive);
    }).join("");
  }

  function renderDistribution(dist) {
    var html = "";
    dist.buckets.forEach(function (label, i) {
      var full = dist.full_cohort[i];
      var surv = dist.survivors_only[i];
      var max = Math.max.apply(null, dist.full_cohort.concat([1]));
      html += '<div class="dist-row"><span>' + esc(label) + "</span>" +
        '<span><span class="dist-bar" style="display:block;width:' +
        Math.round(full / max * 100) + '%"></span>' +
        '<span class="dist-bar survivor" style="display:block;width:' +
        Math.round(surv / max * 100) + '%"></span></span>' +
        '<span class="dist-n">' + full + " / " + surv + "</span></div>";
    });
    html += '<p class="dist-legend">每行两条：上为全队列支数，下为只看活着的支数；右为 全队列 / 幸存者。</p>';
    document.getElementById("distribution").innerHTML = html;
  }

  function renderTrend(trend) {
    var body = document.getElementById("trend-body");
    body.innerHTML = trend.cohorts.map(function (c) {
      return "<tr><td>" + esc(c.launch_date) + "</td>" +
        '<td class="num">' + c.n + "</td>" +
        '<td class="num">' + c.dead_share_pct.toFixed(1) + "%</td>" +
        '<td class="num">' + c.zero_share_pct.toFixed(1) + "%</td>" +
        '<td class="num neg">' + pct(c.cohort_median_pct) + "</td>" +
        '<td class="num pos">' + pct(c.survivor_top10_mean_pct) + "</td>" +
        '<td class="num">' + c.inflation_vs_median_pp.toLocaleString("en-US") + " 个百分点</td></tr>";
    }).join("");
    var lp = document.getElementById("launchpad-body");
    var combined = trend.launchpad_combined;
    lp.innerHTML = Object.keys(combined).sort().map(function (name) {
      var r = combined[name];
      return "<tr><td>" + esc(name) + "</td>" +
        '<td class="num">' + r.n + "</td>" +
        '<td class="num">' + r.n_alive + "</td>" +
        '<td class="num">' + r.dead_share_pct.toFixed(1) + "%</td></tr>";
    }).join("");
    document.getElementById("trend-note").textContent = trend.note;
  }

  function renderHalves(audit) {
    var h1 = audit.halves && audit.halves.first;
    var h2 = audit.halves && audit.halves.second;
    var body = document.getElementById("halves-body");
    function halfRow(label, h) {
      if (!h) return "<tr><td>" + label + "</td><td>—</td><td>—</td><td>—</td></tr>";
      return "<tr><td>" + label + "</td><td>" + h.n + "</td><td>" +
        pct(h.median === null ? null : h.median * 100) + "</td><td>" +
        pct(h.mean === null ? null : h.mean * 100) + "</td></tr>";
    }
    body.innerHTML = halfRow("前半窗口（先上线的一半）", h1) +
      halfRow("后半窗口（后上线的一半）", h2);
    // 切分结论只说数字本身算出来的那句，见 share.js 的 halvesSentence。
    document.getElementById("halves-note").textContent =
      "前半窗口建出的结论，要在后半窗口里同样成立才算数。" +
      "中位数看死法，均值容易被一两支暴涨的币带偏。";
  }

  function shortTime(iso) {
    if (!iso) return "—";
    // "2026-12-08T17:23:57Z" -> "12-08 17:23"
    var m = iso.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
    return m ? m[2] + "-" + m[3] + " " + m[4] + ":" + m[5] : esc(iso);
  }

  function renderCoinTable(audit) {
    var entries = audit.entries || [];
    var counts = {};
    entries.forEach(function (e) { counts[e.token] = (counts[e.token] || 0) + 1; });
    var select = document.getElementById("lp-filter");
    var launchpads = [];
    entries.forEach(function (e) {
      var name = e.launchpad || "unknown";
      if (launchpads.indexOf(name) === -1) launchpads.push(name);
    });
    launchpads.sort();
    var current = select.value;
    select.innerHTML = '<option value="">全部</option>' + launchpads.map(function (name) {
      return '<option value="' + esc(name) + '">' + esc(name) + "</option>";
    }).join("");
    // 切批后筛选回到“全部”，不带着上一批的 launchpad 走。
    select.value = "";
    lpFilter = "";
    function draw() {
      var shown = entries.filter(function (e) {
        return !lpFilter || (e.launchpad || "unknown") === lpFilter;
      });
      document.getElementById("coin-count").textContent =
        "共 " + entries.length + " 支，当前显示 " + shown.length + " 支";
      document.getElementById("coin-table").innerHTML = shown.map(function (e) {
        var token = e.token;
        // 同名代币太多：名字后跟池子地址前 4 位区分。
        if (counts[token] > 1) token += " · " + String(e.pool).slice(0, 4);
        var cls = e.return_age === null ? "" : (e.return_age >= 0 ? "pos" : "neg");
        var badge = e.alive
          ? '<span class="badge">活</span>'
          : '<span class="badge dead">死</span>';
        return "<tr><td>" + e.rank + "</td><td>" + esc(token) + badge + "</td>" +
          "<td>" + esc(e.launchpad || "unknown") + "</td>" +
          "<td>" + shortTime(e.launched_at) + "</td>" +
          "<td>" + (e.alive ? "活" : "死") + "</td>" +
          '<td class="num ' + cls + '">' +
          pct(e.return_age === null ? null : e.return_age * 100) + "</td></tr>";
      }).join("");
    }
    select.onchange = function () { lpFilter = select.value; draw(); };
    draw();
  }

  function renderShare(audit) {
    var share = window.HonestTopShare;
    if (!share) return;
    var thread = share.buildThread(audit);
    document.getElementById("thread-preview").textContent = thread.join("\n\n");
    document.getElementById("share-status").textContent = "";
    document.getElementById("copy-thread").onclick = function () {
      var text = thread.join("\n\n");
      function done(ok) {
        document.getElementById("share-status").textContent =
          ok ? "已复制：6 条，可直接粘到 X。" : "复制失败：请手动选中上方文字复制。";
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
      } else {
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        var ok = false;
        try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
        document.body.removeChild(ta);
        done(ok);
      }
    };
    document.getElementById("download-report").onclick = function () {
      var text = share.buildReport(audit);
      var blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = "honest-top-" + audit.cohort.window.start + ".txt";
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
      document.getElementById("share-status").textContent = "报告已下载。";
    };
  }

  function renderAudit(audit) {
    currentAudit = audit;
    var h = audit.headline;
    var age = audit.method.age_days;
    Array.prototype.forEach.call(
      document.querySelectorAll(".ret-header"),
      function (th) { th.textContent = age + " 日涨幅"; });
    document.getElementById("inflation").textContent =
      h.inflation_vs_median_pp.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
    document.getElementById("inflation-text").textContent =
      h.inflation_vs_median_pp.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " 个百分点";
    document.getElementById("survivor-mean").textContent = pct(h.survivor_top10_mean_pct);
    document.getElementById("cohort-median").textContent = pct(h.cohort_median_pct);
    document.getElementById("cohort-mean").textContent = pct(h.cohort_mean_pct);
    document.getElementById("dead-share").textContent =
      (audit.dead_share * 100).toFixed(1) + "%";
    document.getElementById("down-share").textContent =
      (audit.down_half_share * 100).toFixed(1) + "%";
    var cohortN = document.getElementById("cohort-n");
    cohortN.textContent =
      audit.cohort.n + " 支（" + audit.cohort.n_alive + " 活 / " +
      audit.cohort.n_dead + " 死）";
    cohortN.classList.add("small");
    var w = audit.cohort.window;
    var windowEl = document.getElementById("window");
    // 单日窗口起止是同一天，只写一天，不写 "A ~ A"。
    windowEl.textContent = w.start === w.end ? w.start : w.start + " ~ " + w.end;
    windowEl.classList.add("small");

    renderBoard("survivor-board", audit.survivor_top10);
    renderBoard("honest-board", audit.honest_top10);

    var twin = audit.twin;
    document.getElementById("twin-alive-n").textContent = twin.survivors_only.n;
    document.getElementById("twin-alive-median").textContent = pct(twin.survivors_only.median * 100);
    document.getElementById("twin-alive-mean").textContent = pct(twin.survivors_only.mean * 100);
    document.getElementById("twin-full-n").textContent = twin.full_cohort.n;
    document.getElementById("twin-full-median").textContent = pct(twin.full_cohort.median * 100);
    document.getElementById("twin-full-mean").textContent = pct(twin.full_cohort.mean * 100);

    renderDistribution(audit.distribution);
    renderHalves(audit);
    renderCoinTable(audit);
    renderShare(audit);

    document.getElementById("limits").innerHTML = audit.method.limits.map(function (l) {
      return "<li>" + esc(l) + "</li>";
    }).join("");
    document.getElementById("banner-cohort").textContent =
      w.start + " 上线的 Solana 新池，" + age + " 日审计（GeckoTerminal 免 key 实取，非演示数）。";
  }

  function loadCohort(auditFile, snapshotFile) {
    currentAuditFile = auditFile;
    currentSnapshotFile = snapshotFile;
    document.getElementById("footer-audit").textContent = "data/" + auditFile;
    document.getElementById("footer-snapshot").textContent = "data/" + snapshotFile;
    Array.prototype.forEach.call(
      document.querySelectorAll("#cohort-picker button"),
      function (btn) {
        btn.classList.toggle("active", btn.dataset.audit === auditFile);
      });
    return fetch("../data/" + auditFile)
      .then(function (resp) {
        if (!resp.ok) throw new Error("audit JSON 加载失败：" + resp.status);
        return resp.json();
      })
      .then(function (audit) {
        renderAudit(audit);
        return fetch("../data/" + snapshotFile);
      })
      .then(function (resp) { return resp.ok ? resp.json() : null; })
      .then(function (snap) {
        if (snap && snap.fetched_at) {
          // 取数时间只到秒，不带毫秒。
          var fetched = snap.fetched_at.replace("T", " ").replace("Z", " UTC")
            .replace(/\.\d+ UTC$/, " UTC");
          document.getElementById("fetch-info").textContent =
            "取数时间 " + fetched + "；队列 " +
            snap.pools.length + " 支。";
        }
      });
  }

  function buildPicker(trend, defaultAudit) {
    var picker = document.getElementById("cohort-picker");
    picker.innerHTML = "";
    trend.cohorts.forEach(function (c) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = c.launch_date + " 上线（" + c.n + " 支）";
      btn.dataset.audit = c.audit;
      btn.dataset.snapshot = c.snapshot;
      if (c.audit === defaultAudit) btn.classList.add("active");
      btn.addEventListener("click", function () {
        if (btn.dataset.audit === currentAuditFile) return;
        loadCohort(btn.dataset.audit, btn.dataset.snapshot).catch(function (err) {
          document.getElementById("load-error").hidden = false;
          console.error(err);
        });
      });
      picker.appendChild(btn);
    });
  }

  // 最新一批由 data/latest.json 指（每天 09:25 收数时 run_audit.py 更新）；
  // 读不到就退回 2026-12-08 那批，页面不断。
  fetch("../data/latest.json")
    .then(function (resp) { return resp.ok ? resp.json() : FALLBACK; })
    .catch(function () { return FALLBACK; })
    .then(function (latest) {
      var auditFile = latest.audit || FALLBACK.audit;
      var snapshotFile = latest.snapshot || FALLBACK.snapshot;
      return fetch("../data/trend.json")
        .then(function (resp) { return resp.ok ? resp.json() : null; })
        .then(function (trend) {
          if (trend) {
            renderTrend(trend);
            buildPicker(trend, auditFile);
          }
          return loadCohort(auditFile, snapshotFile);
        });
    })
    .catch(function (err) {
      document.getElementById("load-error").hidden = false;
      console.error(err);
    });

  // 取数说明：快照是构建时取的真实数据，不是页面现取的。
  document.getElementById("try-live").addEventListener("click", function () {
    document.getElementById("live-status").textContent =
      "快照取于构建时（GeckoTerminal 免 key，见页面顶部取数时间）。重新取数：cd honest-top && python3 pipeline/build_snapshot.py && python3 pipeline/run_audit.py data/snapshot-YYYYMMDD.json data/audit-YYYYMMDD.json && python3 pipeline/build_trend.py；页面自动读最新一批。";
  });
})();
