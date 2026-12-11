/* u-FIR landing page: language switch and hand-off into the app.
   No libraries, no outside requests. English is in the HTML; Telugu sits beside it in data-te attributes. */
(function () {
  "use strict";

  var root = document.documentElement;
  var STORE_KEY = "ufir-lang";
  var LANGS = ["en", "te"];
  var ATTRS = ["aria-label", "content", "alt", "title"];

  var textNodes = Array.prototype.slice.call(document.querySelectorAll("[data-te]"));
  textNodes.forEach(function (el) {
    el.setAttribute("data-en", el.textContent);
  });

  var attrNodes = ATTRS.map(function (attr) {
    var list = Array.prototype.slice.call(document.querySelectorAll("[data-te-" + attr + "]"));
    list.forEach(function (el) {
      el.setAttribute("data-en-" + attr, el.getAttribute(attr) || "");
    });
    return { attr: attr, list: list };
  });

  var switches = Array.prototype.slice.call(document.querySelectorAll("[data-lang]"));
  var demoLinks = Array.prototype.slice.call(document.querySelectorAll("[data-demo]"));
  demoLinks.forEach(function (a) {
    a.setAttribute("data-base-href", a.getAttribute("href"));
  });

  function readSaved() {
    try {
      return window.localStorage.getItem(STORE_KEY);
    } catch (e) {
      return null;
    }
  }

  function save(lang) {
    try {
      window.localStorage.setItem(STORE_KEY, lang);
    } catch (e) {
      /* storage can be unavailable; the switch still works for this visit */
    }
  }

  function withLang(href, lang) {
    try {
      var url = new URL(href, window.location.href);
      url.searchParams.set("lang", lang);
      return url.href;
    } catch (e) {
      return href;
    }
  }

  function apply(lang) {
    if (LANGS.indexOf(lang) === -1) lang = "en";
    var te = lang === "te";
    root.setAttribute("lang", lang);

    textNodes.forEach(function (el) {
      el.textContent = te ? el.getAttribute("data-te") : el.getAttribute("data-en");
    });
    attrNodes.forEach(function (group) {
      group.list.forEach(function (el) {
        el.setAttribute(group.attr, te ? el.getAttribute("data-te-" + group.attr) : el.getAttribute("data-en-" + group.attr));
      });
    });
    switches.forEach(function (btn) {
      btn.setAttribute("aria-pressed", String(btn.getAttribute("data-lang") === lang));
    });
    /* The app opens in the same language as the page */
    demoLinks.forEach(function (a) {
      a.setAttribute("href", withLang(a.getAttribute("data-base-href"), lang));
    });
    document.dispatchEvent(new CustomEvent("ufir:lang"));
  }

  switches.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var lang = btn.getAttribute("data-lang");
      apply(lang);
      save(lang);
      /* Keep the address in step, so a reload or a shared link opens in the same language */
      try {
        var url = new URL(window.location.href);
        url.searchParams.set("lang", lang);
        window.history.replaceState(null, "", url.href);
      } catch (e) {
        /* file:// and some embedded views refuse replaceState; the switch still works */
      }
    });
  });

  var fromUrl = new URLSearchParams(window.location.search).get("lang");
  apply(fromUrl || readSaved() || "en");

  /* Hand-off: the page folds into the app's colour, then the sign-in page opens */
  var handoff = document.getElementById("handoff");
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  demoLinks.forEach(function (a) {
    a.addEventListener("click", function (event) {
      if (!handoff || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      var rect = a.getBoundingClientRect();
      handoff.style.setProperty("--x", Math.round(rect.left + rect.width / 2) + "px");
      handoff.style.setProperty("--y", Math.round(rect.top + rect.height / 2) + "px");
      handoff.classList.add("is-open");
      var target = a.href;
      window.setTimeout(function () {
        window.location.assign(target);
      }, reduceMotion ? 150 : 650);
    });
  });

  /* Coming back with the browser's Back button shows the page again, not the hand-off */
  window.addEventListener("pageshow", function () {
    if (handoff) handoff.classList.remove("is-open");
  });

  /* Top bar: transparent over the sky, solid once the page scrolls */
  var topbar = document.getElementById("topbar");
  function onScroll() {
    if (topbar) topbar.setAttribute("data-scrolled", String(window.scrollY > 8 || menuOpen));
  }
  window.addEventListener("scroll", onScroll, { passive: true });

  /* Menu below 1024 px: a disclosure button; Escape or a link closes it and focus returns to the button */
  var toggle = document.querySelector("[data-menu-toggle]");
  var menu = document.getElementById("menu");
  var menuOpen = false;

  function setMenu(open, returnFocus) {
    if (!toggle || !menu) return;
    menuOpen = open;
    menu.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
    var te = root.getAttribute("lang") === "te";
    toggle.setAttribute("aria-label", open ? (te ? "మెనూ మూసివేయండి" : "Close menu") : (te ? "మెనూ తెరవండి" : "Open menu"));
    toggle.setAttribute("data-en-aria-label", open ? "Close menu" : "Open menu");
    toggle.setAttribute("data-te-aria-label", open ? "మెనూ మూసివేయండి" : "మెనూ తెరవండి");
    toggle.querySelector("[data-menu-open]").classList.toggle("hidden", open);
    toggle.querySelector("[data-menu-close]").classList.toggle("hidden", !open);
    onScroll();
    if (!open && returnFocus) toggle.focus();
  }

  if (toggle && menu) {
    toggle.addEventListener("click", function () {
      setMenu(!menuOpen, false);
    });
    menu.addEventListener("click", function (event) {
      if (event.target.closest("a[href^='#']")) setMenu(false, false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && menuOpen) setMenu(false, true);
    });
    window.matchMedia("(min-width: 64rem)").addEventListener("change", function (mq) {
      if (mq.matches && menuOpen) setMenu(false, false);
    });
  }
  onScroll();

  /* How it works: on wide screens, draw the lines between the steps from the real positions of the boxes,
     so they stay joined whatever the screen width or language. Below 1024 px the steps stack instead. */
  var flowEl = document.querySelector("[data-flow]");
  var flowSvg = document.querySelector("[data-flow-links]");
  if (flowEl && flowSvg) {
    var NS = "http://www.w3.org/2000/svg";
    var flowCard = flowSvg.parentElement;
    var mk = function (tag, attrs) {
      var el = document.createElementNS(NS, tag);
      Object.keys(attrs).forEach(function (k) { el.setAttribute(k, attrs[k]); });
      flowSvg.appendChild(el);
      return el;
    };
    var drawFlow = function () {
      while (flowSvg.firstChild) flowSvg.removeChild(flowSvg.firstChild);
      if (window.getComputedStyle(flowSvg).display === "none") return;
      var box = flowCard.getBoundingClientRect();
      var at = function (el) {
        var r = el.getBoundingClientRect();
        return { l: r.left - box.left, r: r.right - box.left, y: r.top - box.top + r.height / 2 };
      };
      flowSvg.setAttribute("viewBox", "0 0 " + box.width + " " + box.height);
      var link = function (a, b, done) {
        var dx = (b.l - a.r) * 0.55;
        var d = "M" + a.r + " " + a.y + " C" + (a.r + dx) + " " + a.y + " " + (b.l - dx) + " " + b.y + " " + b.l + " " + b.y;
        mk("path", { d: d });
        mk("path", { d: d, "class": done ? "flow-pulse flow-pulse-done" : "flow-pulse" });
        mk("circle", { cx: a.r, cy: a.y, r: 3.5 });
        mk("circle", { cx: b.l, cy: b.y, r: 3.5 });
      };
      var hub = at(flowEl.querySelector("[data-flow-hub]"));
      var officer = at(flowEl.querySelector("[data-flow-officer]"));
      flowEl.querySelectorAll("[data-flow-in]").forEach(function (el) { link(at(el), hub); });
      flowEl.querySelectorAll("[data-flow-out]").forEach(function (el) {
        var o = at(el);
        link(hub, o);
        link(o, officer, true);
      });
    };
    var flowQueued = false;
    var queueFlow = function () {
      if (!flowQueued) { flowQueued = true; window.requestAnimationFrame(function () { flowQueued = false; drawFlow(); }); }
    };
    if (window.ResizeObserver) new ResizeObserver(queueFlow).observe(flowCard);
    window.addEventListener("resize", queueFlow);
    document.addEventListener("ufir:lang", queueFlow);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(queueFlow);
    queueFlow();
  }

  /* Trust: on wide screens the section holds in place while the four quarters light up one by one,
     then the page scrolls on. On small screens each card lights as it reaches the middle of the screen.
     With reduced motion (or no JavaScript) all four are shown lit. */
  var trust = document.querySelector("[data-trust]");
  if (trust) {
    var points = Array.prototype.slice.call(trust.querySelectorAll("[data-step]"));
    var wedges = Array.prototype.slice.call(trust.querySelectorAll(".trust-wedge"));
    var countEl = trust.querySelector("[data-trust-count]");
    var stage = trust.querySelector(".trust-stage");
    var wide = window.matchMedia("(min-width: 48rem)");
    var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
    var steps = points.length;
    var current = -1;
    var pinned = false;
    var queued = false;

    var setStep = function (n) {
      if (n === current) return;
      current = n;
      trust.setAttribute("data-active", String(n));
      points.forEach(function (li, i) { li.classList.toggle("is-on", i < n); });
      wedges.forEach(function (w, i) { w.classList.toggle("is-on", i < n); });
      if (countEl) countEl.textContent = n + " / " + steps;
    };

    var update = function () {
      queued = false;
      if (reduce.matches) { setStep(steps); return; }
      if (pinned) {
        var travel = trust.offsetHeight - window.innerHeight;
        var progress = Math.min(1, Math.max(0, -trust.getBoundingClientRect().top / travel));
        setStep(Math.min(steps, Math.floor(progress * (steps + 1))));
      } else {
        var line = window.innerHeight * 0.65;
        var n = 0;
        points.forEach(function (li) { if (li.getBoundingClientRect().top < line) n += 1; });
        setStep(n);
      }
    };

    var layout = function () {
      trust.classList.remove("is-pinned");
      pinned = false;
      if (wide.matches && !reduce.matches) {
        // hold the section only when the whole map fits on screen under the top bar
        var fits = stage.firstElementChild.offsetHeight + 104 <= window.innerHeight;
        if (fits) {
          trust.style.setProperty("--trust-height", (100 + steps * 60) + "vh");
          trust.classList.add("is-pinned");
          pinned = true;
        }
      }
      update();
    };

    window.addEventListener("scroll", function () {
      if (!queued) { queued = true; window.requestAnimationFrame(update); }
    }, { passive: true });
    window.addEventListener("resize", layout);
    if (reduce.addEventListener) reduce.addEventListener("change", layout);
    layout();
  }
})();
