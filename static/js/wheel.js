/* The server determines and stores every wheel result. */
(function () {
  "use strict";
  var data = document.getElementById("hunt-prizes-data");
  var canvas = document.getElementById("hunt-wheel-canvas");
  var form = document.getElementById("hunt-spin-form");
  if (!data || !canvas || !form) return;

  var prizes = JSON.parse(data.textContent);
  var ctx = canvas.getContext("2d");
  var btn = document.getElementById("hunt-spin-btn");
  var out = document.getElementById("hunt-spin-result");
  var muteBtn = document.getElementById("hunt-wheel-mute");
  var settings = document.getElementById("hunt-settings-data");
  var options = settings ? JSON.parse(settings.textContent) : {sound: true};
  var n = prizes.length, size = canvas.width, c = size / 2;
  var seg = 2 * Math.PI / n, segDeg = 360 / n, current = 0;
  var muted = false, audioContext = null;
  try { muted = localStorage.getItem("melvia_wheel_muted") === "1"; } catch (e) {}
  if (muteBtn) {
    muteBtn.setAttribute("aria-pressed", muted ? "true" : "false");
    muteBtn.textContent = muted ? "🔇 صدای جشن: خاموش" : "🔊 صدای جشن: روشن";
    muteBtn.addEventListener("click", function () {
      muted = !muted;
      try { localStorage.setItem("melvia_wheel_muted", muted ? "1" : "0"); } catch (e) {}
      muteBtn.setAttribute("aria-pressed", muted ? "true" : "false");
      muteBtn.textContent = muted ? "🔇 صدای جشن: خاموش" : "🔊 صدای جشن: روشن";
    });
  }

  function draw() {
    ctx.clearRect(0, 0, size, size);
    prizes.forEach(function (p, i) {
      var a0 = -Math.PI / 2 + i * seg, a1 = a0 + seg;
      ctx.beginPath(); ctx.moveTo(c, c); ctx.arc(c, c, c - 4, a0, a1); ctx.closePath();
      ctx.fillStyle = p.color || (i % 2 ? "#603526" : "#C69A68"); ctx.fill();
      ctx.strokeStyle = "rgba(248,235,221,.6)"; ctx.lineWidth = 2; ctx.stroke();
      ctx.save(); ctx.translate(c, c); ctx.rotate(a0 + seg / 2); ctx.textAlign = "right";
      ctx.fillStyle = "#F8EBDD"; ctx.font = "bold " + Math.round(size / 26) + "px Vazirmatn, Tahoma, sans-serif";
      ctx.shadowColor = "rgba(0,0,0,.7)"; ctx.shadowBlur = 4; ctx.fillText(p.label, c - 30, 6); ctx.restore();
    });
    ctx.beginPath(); ctx.arc(c, c, 26, 0, 2 * Math.PI); ctx.fillStyle = "#2B100B"; ctx.fill();
    ctx.strokeStyle = "#C69A68"; ctx.lineWidth = 4; ctx.stroke();
  }
  draw();

  function esc(value) { var d = document.createElement("div"); d.textContent = value; return d.innerHTML; }
  function show(html) { out.hidden = false; out.innerHTML = html; }
  function playCelebration() {
    if (!options.sound || muted || (!window.AudioContext && !window.webkitAudioContext)) return;
    try {
      var AudioCtor = window.AudioContext || window.webkitAudioContext;
      audioContext = audioContext || new AudioCtor();
      if (audioContext.state === "suspended") audioContext.resume();
      var notes = [880, 1175, 1397, 1760];
      notes.forEach(function (freq, i) {
        var osc = audioContext.createOscillator(), gain = audioContext.createGain();
        osc.type = "sine"; osc.frequency.value = freq;
        gain.gain.setValueAtTime(0.0001, audioContext.currentTime + i * 0.11);
        gain.gain.exponentialRampToValueAtTime(0.12, audioContext.currentTime + i * 0.11 + 0.025);
        gain.gain.exponentialRampToValueAtTime(0.0001, audioContext.currentTime + i * 0.11 + 0.22);
        osc.connect(gain); gain.connect(audioContext.destination);
        osc.start(audioContext.currentTime + i * 0.11); osc.stop(audioContext.currentTime + i * 0.11 + 0.24);
      });
    } catch (e) { /* Audio is optional; never block a reward. */ }
  }
  function celebrate() {
    var host = document.getElementById("hunt-wheel");
    if (!host || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    var layer = document.createElement("div");
    layer.className = "wheel-celebration"; layer.setAttribute("aria-hidden", "true");
    var symbols = ["✦", "✧", "❀", "✿", "🎉", "✨"];
    for (var i = 0; i < 24; i++) {
      var bit = document.createElement("span"); bit.textContent = symbols[i % symbols.length];
      bit.style.setProperty("--x", (Math.random() * 100) + "%");
      bit.style.setProperty("--delay", (Math.random() * 0.7) + "s");
      bit.style.setProperty("--spin", (Math.random() * 520 - 260) + "deg");
      layer.appendChild(bit);
    }
    host.appendChild(layer); window.setTimeout(function () { layer.remove(); }, 2600);
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (btn.disabled) return;
    btn.disabled = true; out.hidden = true;
    fetch(form.action, { method: "POST", body: new FormData(form), credentials: "same-origin", headers: { "X-Requested-With": "XMLHttpRequest" } })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, data: j }; }); })
      .then(function (res) {
        if (!res.ok) { show("<p class='warn'>" + esc(res.data.message || "خطا") + "</p>"); btn.disabled = false; return; }
        var d = res.data, idx = prizes.findIndex(function (p) { return p.id === d.prize_id; });
        var desired = ((360 - (idx + 0.5) * segDeg) % 360 + 360) % 360;
        var cur = ((current % 360) + 360) % 360;
        current += 360 * 6 + (((desired - cur) % 360) + 360) % 360;
        canvas.style.transform = "rotate(" + current + "deg)";
        var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        window.setTimeout(function () {
          if (d.is_demo) {
            show("<h3>" + esc(options.demo_title || "چرخش آزمایشی: پوچ 😅") + "</h3><p class='muted'>" + esc(options.demo_text || "این چرخش نمایشی بود و جزو قرعه‌کشی واقعی نیست؛ حالا یک شانس واقعی داری.") + "</p>");
            var phoneInput = document.getElementById("hunt-spin-phone");
            if (phoneInput) phoneInput.readOnly = true;
            btn.disabled = false; btn.textContent = "شانس واقعی من";
          } else if (d.coupon) {
            show("<h3>تبریک! " + esc(d.label) + " تخفیف 🎉</h3><p>کد تخفیف شما:</p><p class='code' dir='ltr'>" + esc(d.coupon.code) +
              "</p><p class='muted'>اعتبار تا " + esc(d.coupon.expires) + " · فقط با همین شماره موبایل و یک‌بار قابل استفاده است.</p>");
            celebrate(); playCelebration(); btn.disabled = true;
          } else {
            show("<h3>" + esc(d.label) + "</h3><p class='muted'>" + esc(options.second_chance_text || "این بار جایزه‌ای به دست نیامد. از پیشنهادهای دیگر ملویا دیدن کنید.") + "</p>");
            btn.disabled = true;
          }
        }, reduce ? 50 : 5200);
      })
      .catch(function () { show("<p class='warn'>خطا در ارتباط با سرور.</p>"); btn.disabled = false; });
  });
})();
