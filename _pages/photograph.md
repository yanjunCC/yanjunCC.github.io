---
permalink: /photograph/
title: "Photography"
excerpt: "A dedicated page for photography."
author_profile: true
page_class: "photography-theme"
---

<div class="photography-page">

<p class="photography-intro">
  Mostly landscapes &mdash; places I walked through and wanted to keep.
  Tap any frame to view it larger; use the arrows to drift through the whole set.
</p>

<nav class="photography-index" aria-label="Photography categories">
{%- for section in site.data.photography.sections %}
  <a href="#{{ section.id }}">{{ section.title }}</a>
{%- endfor %}
</nav>

{% for section in site.data.photography.sections -%}
{%- assign base = '/images/gallery/' | append: section.id -%}
<section class="photo-section" id="{{ section.id }}">
  <div class="photo-section__header">
    <h2 class="photo-section__title">{{ section.title }}</h2>
  </div>
  <div class="photo-grid">
    {%- for photo in section.photos %}
    <a class="photo-card{% if photo.banner %} photo-banner{% endif %}" href="{{ base | append: '/web/' | append: photo.file | relative_url }}">
      {%- if photo.banner %}{% assign size = '/web/' %}{% else %}{% assign size = '/thumb/' %}{% endif %}
      <img src="{{ base | append: size | append: photo.file | relative_url }}" width="{{ photo.w }}" height="{{ photo.h }}" alt="{{ photo.alt }}" loading="lazy" decoding="async">
    </a>
    {%- endfor %}
  </div>
</section>
{% endfor %}
</div>

<script>
  (function () {
    var grids = document.querySelectorAll('.photography-page .photo-grid');
    if (!grids.length || !window.getComputedStyle) return;
    // Interlocking equal-area mosaic with even gaps.
    // Every photo starts at the same area (portraits tall and narrow,
    // landscapes wide and short). The free top edge is kept as a "skyline" of
    // flat segments; the lowest segment is always filled edge to edge with the
    // next photo(s) (looking a few ahead for the best fit, scaling them a
    // little). If a segment is awkward to fill, the photos under it are
    // stretched (object-fit crops, max ~20%) until it joins its neighbour.
    // Segments at the left/right edge may stay short (ragged sides), so gaps
    // are identical everywhere and nothing inside is left empty.
    function pack(ratios, W, gap, perRow) {
      var unit = (W - gap * (perRow - 1)) / perRow / Math.sqrt(1.5);
      var items = ratios.map(function (r) {
        return { w0: unit * Math.sqrt(r), h0: unit / Math.sqrt(r) };
      });
      var STRETCH = 1.2, END_STRETCH = 1.35;
      // segments cover [x, x + w) including the trailing gap; total width W + gap
      var sky = [{ x: 0, w: W + gap, y: 0, tiles: [] }];
      function merge() {
        for (var i = sky.length - 1; i > 0; i--) {
          if (Math.abs(sky[i].y - sky[i - 1].y) < 0.5) {
            sky[i - 1].w += sky[i].w;
            sky[i - 1].tiles = sky[i - 1].tiles.concat(sky[i].tiles);
            sky.splice(i, 1);
          }
        }
      }
      function lowest() {
        var b = 0;
        for (var i = 1; i < sky.length; i++) if (sky[i].y < sky[b].y - 0.5) b = i;
        return b;
      }
      // raise segment i to its lower neighbour by stretching the photos beneath it
      function raise(i, limit) {
        var seg = sky[i], cand = [];
        if (i > 0) cand.push(sky[i - 1].y);
        if (i < sky.length - 1) cand.push(sky[i + 1].y);
        if (!cand.length || !seg.tiles.length) return false;
        var d = Math.min.apply(null, cand) - seg.y;
        if (d <= 0) return false;
        for (var k = 0; k < seg.tiles.length; k++) if (seg.tiles[k].h + d > seg.tiles[k].h0s * limit) return false;
        seg.tiles.forEach(function (t) { t.h += d; });
        seg.y += d;
        merge();
        return true;
      }
      function subsets(n, maxK) {
        var out = [];
        for (var mask = 1; mask < (1 << n); mask++) {
          var pick = [];
          for (var b = 0; b < n; b++) if (mask & (1 << b)) pick.push(b);
          if (pick.length <= maxK) out.push(pick);
        }
        return out;
      }
      var queue = items.slice();
      var guard = 0;
      while (queue.length && guard++ < 2000) {
        var si = lowest(), seg = sky[si];
        var L = Math.min(8, queue.length);
        // segments touching the left/right edge may stay a little short there:
        // the side edges are allowed to be ragged, which keeps photos near
        // their natural size and lets them interlock more freely
        var atLeft = seg.x < 0.5, atRight = seg.x + seg.w > W + gap - 0.5;
        var edge = (atLeft || atRight) && !(atLeft && atRight && seg.y < 0.5);
        var best = null;
        subsets(L, 7).forEach(function (pick) {
          var sum = 0;
          pick.forEach(function (q) { sum += queue[q].w0; });
          var sc = (seg.w - gap * pick.length) / sum, slack = 0;
          if (edge && sc > 1.12) {
            sc = 1.04;
            slack = seg.w - gap * pick.length - sc * sum;
          }
          var skipped = pick[pick.length - 1] + 1 - pick.length;
          var cost = 10 * Math.pow(Math.log(sc), 2) + 3 * slack / (unit * Math.sqrt(1.5)) + 0.04 * skipped + 0.01 * pick[0];
          if (sc < 0.72 || sc > 1.3) cost += 100;
          if (!best || cost < best.cost) best = { cost: cost, pick: pick, s: sc, slack: slack };
        });
        if (Math.abs(Math.log(best.s)) > 0.14 && raise(si, STRETCH)) continue;
        if (best.s > 1.3) {
          // too few photos left to fill this stretch: stretch the photos below
          // it if possible, otherwise keep sizes sane and leave the rest open
          if (raise(si, END_STRETCH)) continue;
          var tot = 0;
          best.pick.forEach(function (q) { tot += queue[q].w0; });
          best.s = Math.min(best.s, 1.5);  // a slightly larger photo beats a hole
          best.slack = seg.w - gap * best.pick.length - best.s * tot;
        }
        // leave the slack on the outer side
        var x = seg.x + (best.slack && atLeft && !atRight ? best.slack : 0), newSegs = [];
        var chosen = best.pick.map(function (q) { return queue[q]; });
        chosen.forEach(function (t) {
          t.x = x; t.y = seg.y; t.w = t.w0 * best.s; t.h = t.h0 * best.s; t.h0s = t.h;
          newSegs.push({ x: x, w: t.w + gap, y: t.y + t.h + gap, tiles: [t] });
          x += t.w + gap;
        });
        // the empty edge strip joins the neighbouring photo's segment (a ragged
        // edge, never filled); also absorbs floating-point drift
        if (best.slack && atLeft && !atRight) {
          newSegs[0].x = seg.x;
          newSegs[0].w += best.slack;
        } else {
          newSegs[newSegs.length - 1].w += (seg.x + seg.w) - x;
        }
        for (var q = best.pick.length - 1; q >= 0; q--) queue.splice(best.pick[q], 1);
        sky.splice.apply(sky, [si, 1].concat(newSegs));
        merge();
      }
      // level the bottom edge as far as the stretch limit allows
      for (var pass = 0; pass < 60 && sky.length > 1; pass++) {
        var order = sky.map(function (sg, i) { return i; }).sort(function (a, b) { return sky[a].y - sky[b].y; });
        var moved = false;
        for (var oi = 0; oi < order.length && !moved; oi++) moved = raise(order[oi], END_STRETCH);
        if (!moved) break;
      }
      var bottom = Math.max.apply(null, sky.map(function (sg) { return sg.y; }));
      var empty = sky.reduce(function (t, sg) { return t + (bottom - sg.y) * sg.w; }, 0);
      var areas = items.map(function (t) { return t.w * t.h; });
      var mean = areas.reduce(function (a, b) { return a + b; }, 0) / areas.length;
      var cv = Math.sqrt(areas.reduce(function (a, b) { return a + (b - mean) * (b - mean); }, 0) / areas.length) / mean;
      return { items: items, height: Math.max(0, bottom - gap), empty: empty / mean, cv: cv };
    }
    // try a range of photo sizes and keep the most even, best-filled result
    function layout(grid) {
      var cs = getComputedStyle(grid);
      var gap = parseFloat(cs.getPropertyValue('--gap')) || 8;
      var perRow = parseFloat(cs.getPropertyValue('--per-row')) || 4;
      var W = grid.clientWidth;
      var cards = Array.prototype.slice.call(grid.children);
      var ratios = cards.map(function (card) {
        var img = card.querySelector('img');
        return (+img.getAttribute('width')) / (+img.getAttribute('height')) || 1.5;
      });
      var best = null;
      for (var f = 0.84; f <= 1.165; f += 0.02) {
        var res = pack(ratios, W, gap, perRow * f);
        res.score = res.empty + 3 * res.cv + 2 * Math.abs(Math.log(f));
        if (!best || res.score < best.score) best = res;
      }
      best.items.forEach(function (t, i) { setBox(cards[i], t.x, t.y, t.w, t.h); });
      grid.style.height = best.height + 'px';
    }
    function setBox(el, x, y, w, h) {
      el.style.left = x + 'px';
      el.style.top = y + 'px';
      el.style.width = w + 'px';
      el.style.height = h + 'px';
    }
    function layoutAll() { Array.prototype.forEach.call(grids, layout); }
    Array.prototype.forEach.call(grids, function (g) { g.classList.add('is-masonry'); });
    layoutAll();
    var pending = false;
    window.addEventListener('resize', function () {
      if (pending) return;
      pending = true;
      window.requestAnimationFrame(function () { pending = false; layoutAll(); });
    });
  })();

  (function () {
    var nav = document.querySelector('.photography-index');
    var head = document.querySelector('.masthead');
    if (!nav) return;
    // jump so the set title lands just below the sticky masthead
    // (capture phase, ahead of the theme's own smooth scroll)
    nav.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a');
      if (!a) return;
      var target = document.getElementById(a.getAttribute('href').slice(1));
      if (!target) return;
      e.preventDefault();
      e.stopPropagation();
      var y = target.getBoundingClientRect().top + window.pageYOffset - (head ? head.offsetHeight : 0) - 16;
      window.scrollTo({ top: y, behavior: 'smooth' });
      if (history.replaceState) history.replaceState(null, '', '#' + target.id);
    }, true);
  })();

  (function () {
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!('IntersectionObserver' in window)) return;
    document.addEventListener('DOMContentLoaded', function () {
      var cards = document.querySelectorAll('.photography-page .photo-card');
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-visible');
            io.unobserve(entry.target);
          }
        });
      }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
      cards.forEach(function (card) {
        card.classList.add('reveal');
        io.observe(card);
      });
    });
  })();
</script>
