(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var fa = function (n) { return Number(n).toLocaleString("fa-IR"); };

  // Per-browser admin theme preference. This is presentation-only and does
  // not change public storefront colors or write to the database.
  var themeButton = $("#admin-theme-toggle");
  if (themeButton) {
    var root = document.documentElement;
    function applyAdminTheme(theme) {
      theme = theme === "dark" ? "dark" : "light";
      root.setAttribute("data-admin-theme", theme);
      themeButton.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
      var icon = themeButton.querySelector("[data-admin-theme-icon]");
      var label = themeButton.querySelector("[data-admin-theme-label]");
      if (icon) icon.textContent = theme === "dark" ? "☀" : "☾";
      if (label) label.textContent = theme === "dark" ? "تم روشن" : "تم تاریک";
    }
    var initialTheme = "light";
    try { initialTheme = localStorage.getItem("melvia-dashboard-theme") || "light"; } catch (e) {}
    applyAdminTheme(initialTheme);
    themeButton.addEventListener("click", function () {
      var next = root.getAttribute("data-admin-theme") === "dark" ? "light" : "dark";
      applyAdminTheme(next);
      try { localStorage.setItem("melvia-dashboard-theme", next); } catch (e) {}
    });
  }

  // mobile sidebar
  var t = $("[data-dside-toggle]"), side = $("#dside");
  if (t && side) t.addEventListener("click", function () {
    var open = side.classList.toggle("open"); t.setAttribute("aria-expanded", open ? "true" : "false");
  });

  // Product editor: add up to 30 color variants or gallery images without reloading.
  document.querySelectorAll("[data-formset]").forEach(function (rows) {
    var section = rows.closest(".formset-section");
    var template = section && section.querySelector("template[data-formset-template]");
    var totalInput = section && section.querySelector('input[name$="-TOTAL_FORMS"]');
    var addButton = section && section.querySelector("[data-formset-add]");
    var maxForms = Math.max(0, parseInt(rows.getAttribute("data-formset-max"), 10) || 30);
    if (!template || !totalInput || !addButton) return;

    function refreshAddButton() {
      var full = parseInt(totalInput.value, 10) >= maxForms;
      addButton.disabled = full;
      addButton.setAttribute("aria-disabled", full ? "true" : "false");
      addButton.title = full ? "حداکثر ۳۰ مورد قابل ثبت است." : "افزودن مورد جدید";
    }

    addButton.addEventListener("click", function () {
      var index = parseInt(totalInput.value, 10) || 0;
      if (index >= maxForms) { refreshAddButton(); return; }
      var html = template.innerHTML.replace(/__prefix__/g, String(index));
      var holder = document.createElement("div");
      holder.innerHTML = html.trim();
      var row = holder.firstElementChild;
      if (!row) return;
      rows.appendChild(row);
      totalInput.value = String(index + 1);
      var firstInput = row.querySelector("input:not([type=hidden]), select, textarea");
      if (firstInput) firstInput.focus();
      refreshAddButton();
    });

    rows.addEventListener("click", function (event) {
      var button = event.target.closest("[data-formset-remove]");
      if (!button) return;
      var row = button.closest("[data-formset-row]");
      if (!row) return;
      var deleteInput = row.querySelector('input[name$="-DELETE"]');
      if (deleteInput) deleteInput.checked = true;
      row.hidden = true;
      refreshAddButton();
    });
    refreshAddButton();
  });

  // sales chart (inline SVG, no external libs)
  var cd = document.getElementById("chart-data"), box = document.getElementById("chart");
  if (cd && box) {
    var data = JSON.parse(cd.textContent), max = Math.max.apply(null, data.map(function (d) { return d.value; }).concat([1]));
    var W = 700, H = 220, pad = 28, bw = (W - pad * 2) / data.length, svg = '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="xMidYMid meet">';
    data.forEach(function (d, i) {
      var h = Math.round((H - pad * 2) * d.value / max), x = pad + i * bw + 6, y = H - pad - h;
      svg += '<rect x="' + x + '" y="' + y + '" width="' + (bw - 12) + '" height="' + h + '" rx="4" fill="#C69A68"><title>' + d.label + ": " + fa(d.value) + ' تومان</title></rect>';
      svg += '<text x="' + (x + (bw - 12) / 2) + '" y="' + (H - 8) + '" font-size="10" text-anchor="middle" fill="#6b4a3a">' + d.label + "</text>";
    });
    box.innerHTML = svg + "</svg>";
    if (max === 1 && data.every(function (d) { return d.value === 0; })) box.insertAdjacentHTML("beforeend", '<p class="muted">در این بازه فروشی ثبت نشده است.</p>');
  }

  // POS
  var pd = document.getElementById("pos-data");
  if (pd) {
    var products = JSON.parse(pd.textContent), list = $("#pos-products"), search = $("#pos-search"), lines = [];
    var tbody = $("#pos-lines tbody"), total = $("#pos-total"), json = $("#items-json"), submit = $("#pos-submit");
    var byId = {}; products.forEach(function (p) { byId[p.id] = p; });
    function esc(s) { var d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

    function renderList() {
      var q = (search.value || "").trim().toLowerCase();
      list.innerHTML = "";
      products.filter(function (p) { return !q || p.name.toLowerCase().indexOf(q) > -1 || p.sku.toLowerCase().indexOf(q) > -1; }).slice(0, 40).forEach(function (p) {
        var li = document.createElement("li");
        var stock = p.variants.length ? p.variants.reduce(function (a, v) { return a + v.stock; }, 0) : p.stock;
        li.innerHTML = "<div><b>" + esc(p.name) + "</b><br><small>" + fa(p.price) + " تومان · موجودی " + fa(stock) + "</small></div>";
        var ctl = document.createElement("div"), sel = null;
        if (p.variants.length) {
          sel = document.createElement("select");
          p.variants.forEach(function (v) { var o = document.createElement("option"); o.value = v.id; o.textContent = v.name + " (" + v.stock + ")"; sel.appendChild(o); });
          ctl.appendChild(sel);
        }
        var b = document.createElement("button"); b.type = "button"; b.className = "btn btn--sm"; b.textContent = "افزودن";
        b.disabled = stock <= 0;
        b.addEventListener("click", function () { add(p.id, sel ? parseInt(sel.value, 10) : null); });
        ctl.appendChild(b); li.appendChild(ctl); list.appendChild(li);
      });
    }
    function add(pid, vid) {
      var l = lines.filter(function (x) { return x.product === pid && x.variant === vid; })[0];
      if (l) l.qty += 1; else lines.push({ product: pid, variant: vid, qty: 1 });
      renderLines();
    }
    function renderLines() {
      tbody.innerHTML = ""; var sum = 0;
      lines.forEach(function (l, i) {
        var p = byId[l.product], vname = "";
        if (l.variant) { var v = p.variants.filter(function (x) { return x.id === l.variant; })[0]; vname = v ? " — " + v.name : ""; }
        sum += p.price * l.qty;
        var tr = document.createElement("tr");
        tr.innerHTML = "<td>" + esc(p.name + vname) + '</td><td><input type="number" min="1" value="' + l.qty + '" style="width:4.5rem"></td><td>' + fa(p.price * l.qty) + '</td><td><button type="button" class="danger">×</button></td>';
        tr.querySelector("input").addEventListener("change", function (e) { l.qty = Math.max(1, parseInt(e.target.value, 10) || 1); renderLines(); });
        tr.querySelector("button").addEventListener("click", function () { lines.splice(i, 1); renderLines(); });
        tbody.appendChild(tr);
      });
      total.textContent = fa(sum); json.value = JSON.stringify(lines); submit.disabled = !lines.length;
    }
    search.addEventListener("input", renderList); renderList(); renderLines();
  }
})();
