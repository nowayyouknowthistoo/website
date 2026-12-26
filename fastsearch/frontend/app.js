"use strict";

// ---- config ----
var DEBOUNCE_MS = 120;
var LIMIT = 100;

// ---- state ----
var seq = 0;             // request sequence: only the latest render wins
var lastRendered = -1;   // highest seq already rendered
var allListings = [];    // last successful full result set
var lastData = null;     // last successful response payload (for status re-render)
var sourcesOn = { ebay: true, etsy: true };

// ---- dom ----
var input = document.getElementById("q");
var grid = document.getElementById("grid");
var statusEl = document.getElementById("status");
var emptyEl = document.getElementById("empty");
var chipsEl = document.getElementById("chips");

// ---- helpers ----
function escapeHtml(s) {
  return String(s == null ? "" : s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function fmtPrice(price, currency) {
  if (price == null || isNaN(price)) return null;
  var sym = { USD: "$", GBP: "\u00a3", EUR: "\u20ac", CAD: "$", AUD: "$" }[currency];
  var n = Number(price);
  var body = n.toLocaleString(undefined, {
    minimumFractionDigits: n % 1 ? 2 : 0,
    maximumFractionDigits: 2
  });
  return { text: (sym || "") + body, cur: sym ? "" : (currency || "") };
}

var PH_ICON =
  '<svg class="phicon" viewBox="0 0 24 24" fill="none" stroke="currentColor"' +
  ' stroke-width="1.5"><rect x="3" y="4" width="18" height="16" rx="2"/>' +
  '<circle cx="9" cy="10" r="1.6"/><path d="M4 18l5-5 4 4 3-3 4 4"/></svg>';

// Build one card as a DOM node.
function buildCard(it) {
  var a = document.createElement("a");
  a.className = "card";
  a.href = it.url || "#";
  a.target = "_blank";
  a.rel = "noopener noreferrer";

  var src = it.source === "etsy" ? "etsy" : "ebay";
  var label = src === "etsy" ? "Etsy" : "eBay";

  var thumb = document.createElement("div");
  thumb.className = "thumb";

  if (it.image) {
    var img = document.createElement("img");
    img.loading = "lazy";
    img.decoding = "async";
    img.alt = "";
    // On error, fall back to the neutral placeholder (never a broken icon).
    img.onerror = function () {
      img.remove();
      thumb.classList.add("ph");
      thumb.insertAdjacentHTML("afterbegin", PH_ICON);
    };
    img.src = it.image;
    thumb.appendChild(img);
  } else {
    thumb.classList.add("ph");
    thumb.innerHTML = PH_ICON;
  }

  var badge = document.createElement("span");
  badge.className = "badge " + src;
  badge.textContent = label;
  thumb.appendChild(badge);

  var meta = document.createElement("div");
  meta.className = "meta";

  var title = document.createElement("div");
  title.className = "title";
  title.textContent = it.title || "Untitled listing";
  title.title = it.title || "";

  var price = document.createElement("div");
  var p = fmtPrice(it.price, it.currency);
  if (p) {
    price.className = "price";
    price.innerHTML = escapeHtml(p.text) +
      (p.cur ? '<span class="cur">' + escapeHtml(p.cur) + "</span>" : "");
  } else {
    price.className = "price none";
    price.textContent = "Price n/a";
  }

  meta.appendChild(title);
  meta.appendChild(price);
  a.appendChild(thumb);
  a.appendChild(meta);
  return a;
}

// Render whatever is in allListings, applying the client-side source filter.
// Returns the number of visible cards.
function render() {
  var items = allListings.filter(function (it) {
    return sourcesOn[it.source] !== false;
  });

  var frag = document.createDocumentFragment();
  for (var i = 0; i < items.length; i++) frag.appendChild(buildCard(items[i]));

  // Atomic swap: only replace children once the new fragment is ready.
  grid.replaceChildren(frag);
  emptyEl.hidden = items.length > 0;
  return items.length;
}

function renderStatus(data, visibleCount) {
  var parts = [];
  parts.push(visibleCount + (visibleCount === 1 ? " result" : " results"));
  if (data && typeof data.took_ms === "number") {
    parts.push(Math.round(data.took_ms) + " ms");
  }
  if (data && data.cached) parts.push("cached");

  var html = parts.map(escapeHtml).join('<span class="dot">\u00b7</span>');

  // Non-alarming per-source error notes.
  if (data && data.sources) {
    Object.keys(data.sources).forEach(function (name) {
      var s = data.sources[name];
      if (s && s.error) {
        var short = String(s.error).replace(/^[a-z]+:\s*/i, "");
        html += '<span class="note">' +
          escapeHtml(name.charAt(0).toUpperCase() + name.slice(1)) + ": " +
          escapeHtml(short) + "</span>";
      }
    });
  }
  statusEl.innerHTML = html;
}

// ---- fetch ----
function runSearch(q) {
  var mySeq = ++seq;
  var url = "/api/search?q=" + encodeURIComponent(q) +
    "&newest=true&limit=" + LIMIT;

  fetch(url, { headers: { Accept: "application/json" } })
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (data) {
      // Ignore out-of-order / stale responses.
      if (mySeq < lastRendered) return;
      lastRendered = mySeq;

      lastData = data || null;
      allListings = (data && Array.isArray(data.listings)) ? data.listings : [];
      var visible = render();
      renderStatus(data, visible);
    })
    .catch(function () {
      if (mySeq < lastRendered) return;
      lastRendered = mySeq;
      // Keep previous listings visible; just note the trouble quietly.
      statusEl.innerHTML = '<span class="note">Search unavailable \u2014 retrying as you type.</span>';
    });
}

// ---- events ----
var tmr = null;
function schedule() {
  if (tmr) clearTimeout(tmr);
  tmr = setTimeout(function () {
    tmr = null;
    runSearch(input.value.trim());
  }, DEBOUNCE_MS);
}

input.addEventListener("input", schedule);
input.addEventListener("keydown", function (e) {
  if (e.key === "Enter") {
    if (tmr) { clearTimeout(tmr); tmr = null; }
    runSearch(input.value.trim());
  }
});

chipsEl.addEventListener("click", function (e) {
  var btn = e.target.closest(".chip");
  if (!btn) return;
  var src = btn.dataset.source;
  sourcesOn[src] = !sourcesOn[src];
  btn.classList.toggle("is-on", sourcesOn[src]);
  // Instant client-side re-filter, no refetch; keep the status count in step.
  var visible = render();
  renderStatus(lastData, visible);
});

// ---- initial load ----
runSearch("");
