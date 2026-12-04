/* MELVIA storefront behaviour. Progressive enhancement: every form also works without JS. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // ---- toast
  var toastEl = $("#toast"), toastTimer;
  function toast(msg, isErr) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.toggle("is-err", !!isErr);
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 3200);
  }
  var faDigits = function (n) { return String(n).replace(/\d/g, function (d) { return "۰۱۲۳۴۵۶۷۸۹"[d]; }); };

  // ---- mobile drawer
  var drawer = $("#drawer"), openBtn = $("[data-menu-open]");
  function setDrawer(open) {
    if (!drawer) return;
    drawer.hidden = !open;
    if (openBtn) openBtn.setAttribute("aria-expanded", open ? "true" : "false");
    document.body.style.overflow = open ? "hidden" : "";
    if (open) { var c = $("[data-menu-close].icon-btn", drawer); if (c) c.focus(); } else if (openBtn) { openBtn.focus(); }
  }
  if (openBtn) openBtn.addEventListener("click", function () { setDrawer(true); });
  $$("[data-menu-close]").forEach(function (b) { b.addEventListener("click", function () { setDrawer(false); }); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") { if (drawer && !drawer.hidden) setDrawer(false); closePopup(); } });

  // ---- generic ajax form helper
  // Django may return an HTML 429/403/500 page instead of JSON. Normalize
  // both response types so callbacks can restore buttons and show a useful message.
  function ajaxPost(form, done) {
    var fd = new FormData(form);
    function fallbackMessage(status) {
      if (status === 429) return "درخواست‌های زیادی ثبت شده؛ لطفاً کمی صبر کن و دوباره تلاش کن.";
      if (status === 403) return "درخواست تأیید نشد؛ صفحه را تازه‌سازی کن و دوباره تلاش کن.";
      if (status >= 500) return "خطای موقت سرور رخ داد؛ اطلاعاتت حفظ شده، کمی بعد دوباره تلاش کن.";
      if (status === 0) return "ارتباط با سرور برقرار نشد؛ اتصال اینترنت را بررسی کن.";
      return "درخواست انجام نشد؛ اطلاعات را بررسی و دوباره تلاش کن.";
    }
    return fetch(form.action, { method: "POST", body: fd, headers: { "X-Requested-With": "XMLHttpRequest" }, credentials: "same-origin" })
      .then(function (r) {
        var contentType = r.headers.get("content-type") || "";
        if (contentType.indexOf("json") !== -1) {
          return r.json().catch(function () { return {}; }).then(function (data) {
            if (!data.message && !r.ok) data.message = fallbackMessage(r.status);
            return { ok: r.ok, status: r.status, data: data };
          });
        }
        return { ok: false, status: r.status, data: { message: fallbackMessage(r.status) } };
      })
      .catch(function () {
        return { ok: false, status: 0, data: { message: fallbackMessage(0) } };
      })
      .then(done);
  }

  // Bind storefront AJAX forms both on the initial document and on HTML
  // fragments that are inserted later (e.g. deferred homepage sections).
  function bindAjaxForms(root) {
    var scope = root || document;
    $$("form[data-ajax-cart]", scope).forEach(function (form) {
      if (form.dataset.melviaAjaxBound === "1") return;
      form.dataset.melviaAjaxBound = "1";
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        var btn = $("button[type=submit]", form); if (btn) btn.disabled = true;
        ajaxPost(form, function (res) {
          if (btn) btn.disabled = false;
          toast(res.data.message || "درخواست انجام نشد.", !res.ok);
          if (res.data.count !== undefined) {
            $$("[data-cart-count]").forEach(function (el) { el.textContent = faDigits(res.data.count); el.hidden = !res.data.count; });
          }
        });
      });
    });
    $$("form[data-ajax-fav]", scope).forEach(function (form) {
      if (form.dataset.melviaAjaxBound === "1") return;
      form.dataset.melviaAjaxBound = "1";
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        ajaxPost(form, function (res) {
          if (!res.ok) { toast(res.data.message || "خطا در ثبت علاقه‌مندی.", true); return; }
          var b = $(".fav", form); if (b) b.classList.toggle("is-on", res.data.active);
          toast(res.data.active ? "به علاقه‌مندی‌ها اضافه شد." : "از علاقه‌مندی‌ها حذف شد.");
        });
      });
    });
    $$("form[data-ajax-newsletter]", scope).forEach(function (form) {
      if (form.dataset.melviaAjaxBound === "1") return;
      form.dataset.melviaAjaxBound = "1";
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        var out = $("[data-newsletter-msg]");
        ajaxPost(form, function (res) {
          if (out) out.textContent = res.data.message || "درخواست انجام نشد.";
          if (res.ok) form.reset();
        });
      });
    });
  }
  bindAjaxForms(document);

  // ---- Progressive homepage: the visitor gets the hero/services/categories
  // first. Merchandising, newsletter and latest paintings arrive in a separate
  // request once the browser is idle (or the visitor approaches that section).
  (function loadDeferredHome() {
    var host = $("[data-home-deferred]");
    if (!host) return;
    var endpoint = host.getAttribute("data-url");
    var started = false;
    function showFailure() {
      host.setAttribute("aria-busy", "false");
      host.innerHTML = '<section class="section wrap"><p class="empty">بارگذاری پیشنهادها موقتاً انجام نشد.</p><p class="center"><button class="btn btn--ghost" type="button" data-home-deferred-retry>تلاش دوباره</button> <a class="btn btn--ghost" href="/products/">مشاهده فروشگاه</a></p></section>';
    }
    function load() {
      if (started || !endpoint) return;
      started = true;
      host.setAttribute("aria-busy", "true");
      fetch(endpoint, {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        headers: { "X-Requested-With": "XMLHttpRequest", "Accept": "text/html" }
      }).then(function (response) {
        var expectedPath = new URL(endpoint, window.location.href).pathname;
        var finalPath = response.url ? new URL(response.url, window.location.href).pathname : expectedPath;
        if (!response.ok || finalPath !== expectedPath) throw new Error("home fragment unavailable");
        return response.text();
      }).then(function (html) {
        if (!host.isConnected) return;
        host.innerHTML = html;
        host.setAttribute("aria-busy", "false");
        host.setAttribute("data-loaded", "true");
        bindAjaxForms(host);
      }).catch(function () {
        started = false;
        showFailure();
      });
    }
    host.addEventListener("click", function (event) {
      var retry = event.target && event.target.closest ? event.target.closest("[data-home-deferred-retry]") : null;
      if (!retry) return;
      event.preventDefault();
      host.innerHTML = '<section class="section wrap"><p class="home-deferred__message">در حال تلاش دوباره…</p></section>';
      load();
    });
    var observer = null;
    if ("IntersectionObserver" in window) {
      observer = new IntersectionObserver(function (entries) {
        if (entries.some(function (entry) { return entry.isIntersecting; })) {
          if (observer) observer.disconnect();
          load();
        }
      }, { rootMargin: "700px 0px", threshold: 0.01 });
      observer.observe(host);
    }
    if ("requestIdleCallback" in window) {
      window.requestIdleCallback(function () { if (!document.hidden) load(); }, { timeout: 2200 });
    } else {
      window.setTimeout(function () { if (!document.hidden) load(); }, 850);
    }
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden && !started) load();
    });
  })();

  // ---- product detail: colour swatches switch image + stock
  var vdata = $("#variants-data");
  if (vdata) {
    var variants = JSON.parse(vdata.textContent), img = $("#pdp-image"), nameEl = $("#variant-name"), finishEl = $("#variant-finish"), stockEl = $("#variant-stock"), qty = $("#qty");
    $$("input[name=variant]").forEach(function (r) {
      r.addEventListener("change", function () {
        var v = variants.filter(function (x) { return String(x.id) === r.value; })[0];
        if (!v) return;
        if (img && v.image) { img.src = v.image; img.alt = v.name; }
        if (nameEl) nameEl.textContent = v.name;
        if (finishEl) finishEl.textContent = "جلوه: " + (v.finish || "معمولی");
        if (stockEl) {
          stockEl.className = "stock " + (v.stock > 0 ? "stock--in" : "stock--out");
          stockEl.textContent = v.stock > 0 ? (v.stock <= 5 ? "تنها " + faDigits(v.stock) + " عدد باقی مانده" : "موجود") : "ناموجود";
        }
        if (qty) qty.max = Math.max(1, Math.min(20, v.stock));
      });
    });
  }

  // Product gallery thumbnails: swap the main image without loading a gallery library.
  var galleryMain = $("#pdp-image");
  $$('[data-gallery-image]').forEach(function (button) {
    button.addEventListener("click", function () {
      if (!galleryMain) return;
      galleryMain.src = button.getAttribute("data-gallery-image");
      galleryMain.alt = button.getAttribute("data-gallery-alt") || "تصویر محصول";
      $$('[data-gallery-image]').forEach(function (item) { item.classList.toggle("is-active", item === button); });
    });
  });

  // ---- promo popup: once per browsing session
  var popup = $("#promo-popup");
  function closePopup(event) {
    if (event) {
      event.preventDefault();
      event.stopPropagation();
    }
    if (!popup || popup.hidden) return;
    // A button (not a link) closes only the overlay; the page URL and scroll
    // position remain exactly where the visitor was.
    popup.hidden = true;
    try { sessionStorage.setItem("melvia_popup_seen", "1"); } catch (e) {}
  }
  if (popup) {
    var seen = false;
    try { seen = sessionStorage.getItem("melvia_popup_seen") === "1"; } catch (e) {}
    if (!seen) {
      var delay = Math.max(0, parseInt(popup.getAttribute("data-delay"), 10) || 0) * 1000;
      setTimeout(function () { popup.hidden = false; var c = $(".popup__x", popup); if (c) c.focus(); }, delay);
    }
    $$("[data-popup-close]", popup).forEach(function (el) { el.addEventListener("click", closePopup); });
  }

  // ---- ticket hunt (the wheel stays inside this shared panel; never navigate to /wheel/)
  function updateHuntCount(n, total) {
    $$('[data-hunt-count]').forEach(function (el) { el.textContent = faDigits(n) + '/' + faDigits(total); });
  }
  var bar = $('[data-huntbar]'), pill = bar && $('.huntbar__pill', bar), panel = bar && $('#hunt-panel', bar);
  var wheelScriptRequested = false;
  function loadWheelScript() {
    if (!bar || wheelScriptRequested) return;
    var src = bar.getAttribute('data-wheel-src');
    if (!src) return;
    wheelScriptRequested = true;
    var script = document.createElement('script');
    script.src = src;
    script.async = true;
    script.fetchPriority = 'low';
    script.onerror = function () { wheelScriptRequested = false; };
    document.body.appendChild(script);
  }
  function openHuntPanel() {
    if (!bar || !panel || !pill) return;
    panel.hidden = false;
    pill.setAttribute('aria-expanded', 'true');
    // The canvas and wheel logic are not needed during the first page render.
    // Download them only when a visitor actually opens the ticket panel.
    loadWheelScript();
  }
  $$('form[data-hunt]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      ajaxPost(form, function (res) {
        toast(res.data.message || 'خطا', !res.ok);
        if (!res.ok) return;
        form.classList.add('is-found');
        setTimeout(function () { form.remove(); }, 450);
        updateHuntCount(res.data.found, res.data.total);
        if (res.data.page) {
          var row = $('[data-hunt-page="' + res.data.page + '"]');
          if (row) { row.classList.add('is-found'); var box = $('.huntlist__box', row); if (box) box.textContent = '✅'; }
        }
        if (res.data.unlocked) {
          var wheel = $('[data-hunt-wheel]', bar);
          if (wheel) wheel.hidden = false;
          openHuntPanel();
          toast('هر ۵ بلیت پیدا شد! گردونه همین‌جا باز شد 🎡');
          if (wheel) setTimeout(function () { wheel.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }, 250);
        }
      });
    });
  });
  if (bar && pill && panel) {
    pill.addEventListener('click', function () {
      panel.hidden = !panel.hidden;
      pill.setAttribute('aria-expanded', panel.hidden ? 'false' : 'true');
      if (!panel.hidden) loadWheelScript();
    });

    document.addEventListener('click', function (e) {
      var link = e.target && e.target.closest ? e.target.closest('[data-huntbar-open]') : null;
      if (!link) return;
      e.preventDefault();
      openHuntPanel();
      panel.scrollTop = 0;
    });

    var hintForm = $('form[data-hunt-hint]', bar);
    if (hintForm) {
      hintForm.addEventListener('submit', function (e) {
        e.preventDefault();
        var ticketForm = $('form[data-hunt] input[name="token"]');
        if (!ticketForm) { toast('در این صفحه بلیتی باقی نمانده یا قبلاً پیدایش کردی.'); return; }
        var hidden = $('input[name="token"]', hintForm);
        if (!hidden) { hidden = document.createElement('input'); hidden.type = 'hidden'; hidden.name = 'token'; hintForm.appendChild(hidden); }
        hidden.value = ticketForm.value;
        var hintButton = $('button[type="submit"]', hintForm);
        if (hintButton) hintButton.disabled = true;
        ajaxPost(hintForm, function (res) {
          toast(res.data.message || 'خطا', !res.ok);
          if (!res.ok) { if (hintButton) hintButton.disabled = res.status === 409; return; }
          var holder = ticketForm.closest('form[data-hunt]');
          if (holder) {
            holder.classList.add('is-hinted');
            holder.scrollIntoView({ block: 'center', behavior: 'smooth' });
          }
          var note = $('.huntbar__hint-note', bar);
          if (note) note.textContent = 'راهنما استفاده شد؛ این راهنما فقط یک‌بار قابل استفاده است.';
        });
      });
    }
  }


  // ---- Decorative seasonal particles run only after the first screen is ready.
  // This keeps optional animation work away from the initial paint and main interaction setup.
  (function scheduleSeasonalEffects() {
    function startSeasonalEffects() {
    var body = document.body;
    var host = $('[data-seasonal-effects]');
    if (!host || body.getAttribute('data-season-effects') !== '1' ||
        window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    var season = body.getAttribute('data-season') || 'autumn';
    var symbols = {
      autumn: ['🍂', '🍁', '🍃'], spring: ['🌸', '✿', '❀'],
      summer: ['☀️', '🍋', '🍑', '✨'], winter: ['❄️', '❅', '❆'],
      nowruz: ['🪻', '🥚', '✨', '🌱'], halloween: ['🎃', '🦇', '🎁', '🍫'],
      black_friday: ['✦', '◆', '✧'], yalda: ['🍉', '🔴', '🍉', '✨'],
      chaharshanbe_suri: ['🔥', '✨', '🎇', '🧡'], classic: ['✦', '✧', '❀']
    }[season] || ['✦', '✧'];

    var active = 0;
    var maxActive = 10;
    var refillTimer = null;

    function scheduleRefill() {
      if (refillTimer !== null || document.hidden) return;
      refillTimer = window.setTimeout(function () {
        refillTimer = null;
        fillPool();
      }, 350 + Math.random() * 650);
    }

    function spawn() {
      if (document.hidden || active >= maxActive) return;
      var item = document.createElement('span');
      var fromLeft = Math.random() < 0.5;
      item.className = 'seasonal-particle';
      item.textContent = symbols[Math.floor(Math.random() * symbols.length)];
      item.style.top = (5 + Math.random() * 28) + 'vh';
      item.style[fromLeft ? 'left' : 'right'] = '-1.5rem';
      item.style.setProperty('--season-drift', (fromLeft ? 1 : -1) * (8 + Math.random() * 18) + 'vw');
      item.style.setProperty('--season-duration', (6 + Math.random() * 4) + 's');
      item.style.setProperty('--season-delay', (Math.random() * 0.25) + 's');
      item.style.fontSize = (16 + Math.random() * 17) + 'px';
      host.appendChild(item);
      active += 1;
      item.addEventListener('animationend', function () {
        item.remove();
        active = Math.max(0, active - 1);
        scheduleRefill();
      }, { once: true });
    }

    function fillPool() {
      if (document.hidden) return;
      while (active < maxActive) spawn();
    }

    document.addEventListener('visibilitychange', function () {
      if (!document.hidden) fillPool();
    });
    fillPool();
    }
    if (typeof window.requestIdleCallback === 'function') {
      window.requestIdleCallback(startSeasonalEffects, { timeout: 2500 });
    } else {
      window.setTimeout(startSeasonalEffects, 700);
    }
  })();


  // Storefront category/sort navigation: fetch only the catalog fragment.
  // Requests are debounced and older in-flight requests are aborted so quick
  // filter changes do not pile up unnecessarily in the browser.
  (function catalogAjaxNavigation() {
    var host = document.querySelector("[data-catalog-view]");
    if (!host) return;
    var activeController = null;
    var pendingTimer = null;
    var requestNumber = 0;

    function updateDocumentMetadata(fragment, target) {
      var title = fragment.getAttribute("data-page-title");
      if (title) document.title = title;
      var canonical = document.querySelector('link[rel="canonical"]');
      if (canonical) canonical.href = window.location.origin + target.pathname;
    }

    function navigate(url, pushHistory) {
      var target = new URL(url, window.location.href);
      if (target.origin !== window.location.origin) return;
      if (activeController) activeController.abort();
      activeController = new AbortController();
      var controller = activeController;
      var thisRequest = ++requestNumber;
      host.setAttribute("aria-busy", "true");

      fetch(target.toString(), {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        signal: controller.signal,
        headers: { "X-Requested-With": "XMLHttpRequest", "Accept": "text/html" }
      }).then(function (response) {
        if (!response.ok) {
          var error = new Error("catalog request failed");
          error.status = response.status;
          throw error;
        }
        return response.text();
      }).then(function (html) {
        if (thisRequest !== requestNumber || !host.isConnected) return;
        var parsed = new DOMParser().parseFromString(html, "text/html");
        var fragment = parsed.querySelector("[data-catalog-content]");
        if (!fragment) throw new Error("catalog fragment missing");
        host.innerHTML = fragment.outerHTML;
        if (pushHistory) window.history.pushState({ catalog: true }, "", target.pathname + target.search);
        updateDocumentMetadata(fragment, target);
        bindAjaxForms(host);
      }).catch(function (error) {
        if (error && error.name === "AbortError") return;
        if (thisRequest !== requestNumber) return;
        if (error && error.status === 429) {
          toast("درخواست‌های فیلتر زیاد شده؛ چند لحظه صبر کن و دوباره امتحان کن.", true);
          return;
        }
        // On a genuine network/HTML failure keep the normal server-rendered URL
        // as a fallback, rather than leaving a half-updated catalog on screen.
        window.location.assign(target.toString());
      }).finally(function () {
        if (thisRequest === requestNumber && host.isConnected) host.setAttribute("aria-busy", "false");
      });
    }

    document.addEventListener("click", function (event) {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      var link = event.target && event.target.closest ? event.target.closest("a[data-catalog-link]") : null;
      if (!link || link.hasAttribute("download") || (link.target && link.target !== "_self")) return;
      event.preventDefault();
      navigate(link.href, true);
    });

    document.addEventListener("submit", function (event) {
      var form = event.target && event.target.closest ? event.target.closest("form[data-ajax-sort]") : null;
      if (!form) return;
      event.preventDefault();
      var data = new FormData(form);
      var target = new URL(form.action || window.location.href, window.location.href);
      target.search = new URLSearchParams(data).toString();
      navigate(target, true);
    });

    document.addEventListener("change", function (event) {
      var form = event.target && event.target.closest ? event.target.closest("form[data-ajax-sort]") : null;
      if (!form || !event.target.matches('select[name="sort"], input[name="discounted"]')) return;
      if (pendingTimer) window.clearTimeout(pendingTimer);
      pendingTimer = window.setTimeout(function () {
        pendingTimer = null;
        if (typeof form.requestSubmit === "function") form.requestSubmit();
        else form.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
      }, 180);
    });

    window.addEventListener("popstate", function () {
      navigate(window.location.href, false);
    });
  })();

  // Use a local, tiny SVG if an optional third-party image host is unavailable.
  document.querySelectorAll("img[data-image-fallback]").forEach(function (image) {
    image.addEventListener("error", function () {
      if (image.dataset.fallbackUsed === "1") return;
      image.dataset.fallbackUsed = "1";
      image.src = image.getAttribute("data-image-fallback");
    }, { once: true });
  });

  // Homepage campaign banners: lightweight, accessible carousel.
  document.querySelectorAll("[data-promo-carousel]").forEach(function (carousel) {
    var slides = Array.prototype.slice.call(carousel.querySelectorAll("[data-promo-slide]"));
    var dots = Array.prototype.slice.call(carousel.querySelectorAll("[data-promo-dot]"));
    var previous = carousel.querySelector("[data-promo-prev]");
    var next = carousel.querySelector("[data-promo-next]");
    if (slides.length < 2) return;
    var index = Math.max(0, slides.findIndex(function (slide) { return slide.classList.contains("is-active"); }));
    var timer = null;
    var interval = Math.max(3500, parseInt(carousel.getAttribute("data-interval"), 10) || 5200);
    var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function show(nextIndex) {
      index = (nextIndex + slides.length) % slides.length;
      slides.forEach(function (slide, i) {
        var active = i === index;
        slide.classList.toggle("is-active", active);
        slide.setAttribute("aria-hidden", active ? "false" : "true");
      });
      dots.forEach(function (dot, i) {
        var active = i === index;
        dot.classList.toggle("is-active", active);
        dot.setAttribute("aria-pressed", active ? "true" : "false");
      });
    }
    function stop() { if (timer) { window.clearInterval(timer); timer = null; } }
    function start() {
      stop();
      if (reducedMotion || document.hidden) return;
      timer = window.setInterval(function () { show(index + 1); }, interval);
    }
    if (previous) previous.addEventListener("click", function () { show(index - 1); start(); });
    if (next) next.addEventListener("click", function () { show(index + 1); start(); });
    dots.forEach(function (dot) {
      dot.addEventListener("click", function () {
        var target = parseInt(dot.getAttribute("data-promo-dot"), 10);
        if (!Number.isNaN(target)) show(target);
        start();
      });
    });
    carousel.addEventListener("mouseenter", stop);
    carousel.addEventListener("mouseleave", start);
    carousel.addEventListener("focusin", stop);
    carousel.addEventListener("focusout", function (event) {
      if (!carousel.contains(event.relatedTarget)) start();
    });
    document.addEventListener("visibilitychange", function () { if (document.hidden) stop(); else start(); });
    show(index);
    start();
  });
})();
