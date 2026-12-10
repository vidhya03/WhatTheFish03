// Small dependency-free force layout that draws the RelateDB graph as SVG.
(function () {
  const TYPE_ORDER = ["Fisherman", "Boat", "Trip", "Kuppam", "Catch", "Scan", "Species", "Customer", "Pack", "Cleaner", "Courier"];
  const STYLE = {
    Trip: { fill: "var(--amber-tint)", stroke: "var(--amber)", r: 12 },
    Catch: { fill: "var(--ice)", stroke: "var(--ink)", r: 16 },
    Customer: { fill: "var(--sea-tint)", stroke: "var(--sea)", r: 9 },
    Pack: { fill: "var(--sea)", stroke: "var(--sea)", r: 8 },
    Scan: { fill: "var(--sea-tint)", stroke: "var(--sea)", r: 11 },
    Species: { fill: "var(--surface-200)", stroke: "var(--sea)", r: 11 },
    _: { fill: "var(--surface-200)", stroke: "var(--ink-muted)", r: 10 },
  };

  function layout(nodes, edges, W, H) {
    const byId = new Map(nodes.map((n) => [n.id, n]));
    const center = nodes.find((n) => n.type === "Catch");
    nodes.forEach((n, i) => {
      const a = (i / nodes.length) * Math.PI * 2;
      n.x = W / 2 + Math.cos(a) * W * 0.35;
      n.y = H / 2 + Math.sin(a) * H * 0.35;
      n.vx = 0; n.vy = 0;
    });
    if (center) { center.x = W / 2; center.y = H / 2; }
    const links = edges.map((e) => ({ s: byId.get(e.source), t: byId.get(e.target), type: e.type })).filter((l) => l.s && l.t);
    for (let it = 0; it < 400; it++) {
      const alpha = 1 - it / 400;
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const a = nodes[i], b = nodes[j];
          let dx = b.x - a.x, dy = b.y - a.y, d2 = dx * dx + dy * dy + 0.01;
          const f = (2600 / d2) * alpha;
          const d = Math.sqrt(d2);
          dx /= d; dy /= d;
          a.vx -= dx * f; a.vy -= dy * f; b.vx += dx * f; b.vy += dy * f;
        }
      }
      links.forEach((l) => {
        const dx = l.t.x - l.s.x, dy = l.t.y - l.s.y, d = Math.sqrt(dx * dx + dy * dy) || 1;
        const k = ((d - 80) / d) * 0.06 * alpha;
        l.s.vx += dx * k; l.s.vy += dy * k; l.t.vx -= dx * k; l.t.vy -= dy * k;
      });
      nodes.forEach((n) => {
        n.vx += (W / 2 - n.x) * 0.004 * alpha; n.vy += (H / 2 - n.y) * 0.004 * alpha;
        if (n === center) { n.vx = 0; n.vy = 0; }
        n.x += n.vx; n.y += n.vy; n.vx *= 0.6; n.vy *= 0.6;
        n.x = Math.max(24, Math.min(W - 24, n.x)); n.y = Math.max(24, Math.min(H - 24, n.y));
      });
    }
    return links;
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c])); }

  window.drawGraph = function (el, data) {
    const W = 380, H = 440;
    const nodes = data.nodes.map((n) => ({ ...n }));
    const links = layout(nodes, data.edges, W, H);
    let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Graph of this catch's journey">`;
    links.forEach((l) => {
      svg += `<line x1="${l.s.x.toFixed(1)}" y1="${l.s.y.toFixed(1)}" x2="${l.t.x.toFixed(1)}" y2="${l.t.y.toFixed(1)}" stroke="var(--ink-muted)" stroke-opacity=".45" stroke-width="1"/>`;
    });
    nodes.forEach((n) => {
      const st = STYLE[n.type] || STYLE._;
      svg += `<g><circle cx="${n.x.toFixed(1)}" cy="${n.y.toFixed(1)}" r="${st.r}" fill="${st.fill}" stroke="${st.stroke}" stroke-width="1.5"><title>${esc(n.type)}: ${esc(n.label)}</title></circle>`;
      if (n.type !== "Pack") {
        svg += `<text x="${n.x.toFixed(1)}" y="${(n.y + st.r + 10).toFixed(1)}" font-family="var(--sans)" font-size="9" font-weight="${n.type === "Catch" ? 700 : 500}" fill="var(--ink)" text-anchor="middle">${esc(n.label)}</text>`;
      }
      svg += `</g>`;
    });
    svg += `</svg>`;
    el.innerHTML = svg;
    const types = [...new Set(nodes.map((n) => n.type))].sort((a, b) => TYPE_ORDER.indexOf(a) - TYPE_ORDER.indexOf(b));
    const legend = types.map((t) => {
      const st = STYLE[t] || STYLE._;
      return `<span><i style="background:${st.fill};border-color:${st.stroke}"></i>${t}</span>`;
    }).join("");
    return { legend, counts: { nodes: nodes.length, edges: links.length } };
  };
})();
