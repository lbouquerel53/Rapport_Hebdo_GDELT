"""
Générateur HTML autonome pour le Globe Géopolitique 3D interactif (Globe.gl / Three.js).
Conçu pour s'intégrer proprement dans Streamlit via st.iframe().
"""

import json
from typing import Any


def build_globe_html(
    events: list[dict[str, Any]],
    arcs: list[dict[str, Any]],
    date_range: str = "",
    show_arcs: bool = True,
) -> str:
    """Construit le document HTML complet du globe 3D interactif."""
    payload = {
        "events": events,
        "arcs": arcs if show_arcs else [],
        "dateRange": date_range,
        "showArcs": show_arcs,
    }
    # Échappement sécurisé pour éviter toute fermeture prématurée de balise <script>
    safe_json = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Globe Géopolitique 3D</title>
  <style>
    :root {{
      --bg: #0b0f17;
      --panel: rgba(15, 21, 33, 0.84);
      --panel-hover: rgba(30, 41, 59, 0.9);
      --border: rgba(148, 163, 184, 0.18);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --tension: #ff4b4b;
      --friction: #f59e0b;
      --neutral: #38bdf8;
      --cooperation: #22c55e;
      --font: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    html, body {{
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: radial-gradient(circle at 55% 45%, #111a2c 0%, #090d14 70%, #05070b 100%);
      color: var(--text);
      font-family: var(--font);
      user-select: none;
    }}

    #globeViz {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      cursor: grab;
    }}
    #globeViz:active {{ cursor: grabbing; }}

    /* Top Controls */
    .top-right {{
      position: absolute;
      top: 14px;
      right: 16px;
      z-index: 20;
      display: flex;
      gap: 8px;
      align-items: center;
    }}

    .btn {{
      background: var(--panel);
      border: 1px solid var(--border);
      color: var(--text);
      font-family: var(--font);
      font-size: 12.5px;
      font-weight: 500;
      padding: 7px 12px;
      border-radius: 9px;
      cursor: pointer;
      backdrop-filter: blur(10px);
      transition: border-color 0.2s, background 0.2s;
    }}

    .btn:hover {{
      border-color: rgba(56, 189, 248, 0.55);
      background: var(--panel-hover);
    }}

    .btn.active {{
      border-color: rgba(56, 189, 248, 0.65);
      color: #7dd3fc;
    }}

    /* Left News Sidebar */
    .sidebar {{
      position: absolute;
      top: 14px;
      left: 14px;
      bottom: 14px;
      width: 300px;
      z-index: 20;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      backdrop-filter: blur(12px);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      transition: transform 0.28s ease;
    }}

    .sidebar.collapsed {{
      transform: translateX(-316px);
    }}

    .sidebar-head {{
      padding: 14px 14px 10px 14px;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}

    .sidebar-title-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}

    .sidebar-title {{
      font-size: 13.5px;
      font-weight: 700;
      letter-spacing: 0.02em;
    }}

    .badge-count {{
      font-size: 11px;
      font-weight: 600;
      color: #7dd3fc;
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.3);
      padding: 2px 8px;
      border-radius: 999px;
    }}

    .search-input {{
      width: 100%;
      background: rgba(9, 13, 20, 0.78);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 10px;
      color: var(--text);
      font-size: 12.5px;
      outline: none;
      font-family: var(--font);
    }}

    .search-input:focus {{
      border-color: rgba(56, 189, 248, 0.6);
    }}

    .news-list {{
      flex: 1;
      overflow-y: auto;
      padding: 8px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}

    .news-list::-webkit-scrollbar {{ width: 5px; }}
    .news-list::-webkit-scrollbar-thumb {{
      background: rgba(148, 163, 184, 0.25);
      border-radius: 4px;
    }}

    .news-item {{
      padding: 9px 10px;
      border-radius: 9px;
      border: 1px solid transparent;
      background: rgba(15, 23, 42, 0.45);
      cursor: pointer;
      transition: background 0.18s, border-color 0.18s;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}

    .news-item:hover {{
      background: rgba(30, 41, 59, 0.72);
      border-color: rgba(148, 163, 184, 0.28);
    }}

    .news-item.selected {{
      background: rgba(56, 189, 248, 0.12);
      border-color: rgba(56, 189, 248, 0.55);
    }}

    .news-item-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      font-size: 11px;
      color: var(--muted);
    }}

    .dot-label {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }}

    .dot {{
      width: 7px;
      height: 7px;
      border-radius: 50%;
      flex-shrink: 0;
    }}

    .news-item-title {{
      font-size: 12.5px;
      line-height: 1.38;
      color: var(--text);
      font-weight: 500;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}

    /* Legend bottom-left (next to sidebar) */
    .legend {{
      position: absolute;
      bottom: 14px;
      left: 328px;
      z-index: 15;
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 12px;
      backdrop-filter: blur(10px);
      display: flex;
      gap: 12px;
      align-items: center;
      font-size: 11.5px;
      color: var(--muted);
      transition: left 0.28s ease;
    }}

    .legend.shifted {{ left: 16px; }}

    .legend-item {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
    }}

    /* Detail Card (bottom-right) */
    .detail-card {{
      position: absolute;
      right: 16px;
      bottom: 14px;
      width: 350px;
      max-width: calc(100vw - 32px);
      z-index: 25;
      background: rgba(13, 19, 31, 0.94);
      border: 1px solid rgba(56, 189, 248, 0.35);
      border-radius: 14px;
      padding: 16px 18px;
      backdrop-filter: blur(14px);
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);
      display: none;
      flex-direction: column;
      gap: 10px;
      user-select: text;
    }}

    .detail-card.visible {{ display: flex; }}

    .detail-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}

    .tone-pill {{
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      padding: 3px 9px;
      border-radius: 999px;
    }}

    .close-btn {{
      background: transparent;
      border: none;
      color: var(--muted);
      font-size: 18px;
      line-height: 1;
      cursor: pointer;
      padding: 2px 6px;
      border-radius: 6px;
    }}
    .close-btn:hover {{ color: var(--text); background: rgba(148, 163, 184, 0.14); }}

    .detail-title {{
      font-size: 15px;
      font-weight: 650;
      line-height: 1.4;
      color: #ffffff;
    }}

    .detail-meta {{
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 12.5px;
      color: var(--muted);
      border-top: 1px solid var(--border);
      border-bottom: 1px solid var(--border);
      padding: 9px 0;
    }}

    .detail-meta strong {{ color: #e2e8f0; font-weight: 500; }}

    .detail-link {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      text-decoration: none;
      background: #ff4b4b;
      color: #ffffff;
      font-size: 13px;
      font-weight: 600;
      padding: 9px 14px;
      border-radius: 9px;
      transition: filter 0.18s;
    }}
    .detail-link:hover {{ filter: brightness(1.1); }}

    .fallback-msg {{
      position: absolute;
      inset: 0;
      display: none;
      align-items: center;
      justify-content: center;
      text-align: center;
      padding: 24px;
      color: var(--muted);
      font-size: 14px;
    }}
  </style>
</head>
<body>
  <div id="globeViz"></div>
  <div class="fallback-msg" id="fallbackMsg">
    Impossible de charger le moteur 3D WebGL (vérifiez votre connexion Internet ou l'activation WebGL du navigateur).
  </div>

  <!-- Left news drawer -->
  <aside class="sidebar" id="sidebar">
    <div class="sidebar-head">
      <div class="sidebar-title-row">
        <span class="sidebar-title">Actualités sur le globe</span>
        <span class="badge-count" id="countBadge">0</span>
      </div>
      <input type="text" class="search-input" id="searchInput" placeholder="Filtrer par pays, ville ou sujet..." />
    </div>
    <div class="news-list" id="newsList"></div>
  </aside>

  <!-- Top-right controls -->
  <div class="top-right">
    <button class="btn" id="btnToggleList">Liste</button>
    <button class="btn active" id="btnRotate">Rotation</button>
    <button class="btn" id="btnReset">Recentrer</button>
  </div>

  <!-- Legend -->
  <div class="legend" id="legend">
    <span class="legend-item"><span class="dot" style="background:#ff4b4b"></span>Forte tension</span>
    <span class="legend-item"><span class="dot" style="background:#f59e0b"></span>Frictions</span>
    <span class="legend-item"><span class="dot" style="background:#38bdf8"></span>Factuel</span>
    <span class="legend-item"><span class="dot" style="background:#22c55e"></span>Coopératif</span>
  </div>

  <!-- Selected News Card -->
  <section class="detail-card" id="detailCard" aria-live="polite">
    <div class="detail-top">
      <span class="tone-pill" id="detailTone"></span>
      <button class="close-btn" id="btnCloseDetail" title="Fermer">&times;</button>
    </div>
    <div class="detail-title" id="detailTitle"></div>
    <div class="detail-meta" id="detailMeta"></div>
    <a class="detail-link" id="detailLink" href="#" target="_blank" rel="noopener noreferrer">
      Lire l'article source ↗
    </a>
  </section>

  <script src="https://unpkg.com/globe.gl@2.35.1/dist/globe.gl.min.js"></script>
  <script>
    const DATA = {safe_json};
    const COLORS = {{
      tension: "#ff4b4b",
      friction: "#f59e0b",
      neutral: "#38bdf8",
      cooperation: "#22c55e"
    }};

    const newsListEl = document.getElementById("newsList");
    const countBadge = document.getElementById("countBadge");
    const searchInput = document.getElementById("searchInput");
    const detailCard = document.getElementById("detailCard");
    const detailTone = document.getElementById("detailTone");
    const detailTitle = document.getElementById("detailTitle");
    const detailMeta = document.getElementById("detailMeta");
    const detailLink = document.getElementById("detailLink");
    const sidebar = document.getElementById("sidebar");
    const legend = document.getElementById("legend");
    const btnRotate = document.getElementById("btnRotate");
    const btnReset = document.getElementById("btnReset");
    const btnToggleList = document.getElementById("btnToggleList");
    const btnCloseDetail = document.getElementById("btnCloseDetail");

    let selectedId = null;
    let autoRotate = true;
    let world = null;

    function getColor(cat) {{
      return COLORS[cat] || COLORS.neutral;
    }}

    function showDetail(ev) {{
      selectedId = ev.id;
      const color = getColor(ev.category);

      detailTone.textContent = ev.tone_label;
      detailTone.style.background = color + "26";
      detailTone.style.color = color;
      detailTone.style.border = "1px solid " + color + "66";

      detailTitle.textContent = ev.title;

      detailMeta.replaceChildren();
      const rows = [
        ["Lieu", ev.location],
        ["Date", ev.date],
        ["Acteurs", ev.actors],
        ["Écho", ev.sources + " sources · " + ev.mentions + " mentions" + (ev.source_domain ? " (" + ev.source_domain + ")" : "")]
      ];
      rows.forEach(([k, v]) => {{
        const div = document.createElement("div");
        const strong = document.createElement("strong");
        strong.textContent = k + " : ";
        div.appendChild(strong);
        div.appendChild(document.createTextNode(v));
        detailMeta.appendChild(div);
      }});

      detailLink.href = ev.url;
      detailCard.classList.add("visible");

      if (world) {{
        autoRotate = false;
        world.controls().autoRotate = false;
        btnRotate.classList.remove("active");
        world.pointOfView({{ lat: ev.lat, lng: ev.lon, altitude: 1.55 }}, 850);
      }}

      renderList(searchInput.value);
    }}

    function renderList(filterText = "") {{
      const q = filterText.trim().toLowerCase();
      const filtered = DATA.events.filter(ev => {{
        if (!q) return true;
        return (
          ev.title.toLowerCase().includes(q) ||
          ev.location.toLowerCase().includes(q) ||
          ev.actors.toLowerCase().includes(q)
        );
      }});

      countBadge.textContent = filtered.length + " news";
      newsListEl.replaceChildren();

      filtered.forEach(ev => {{
        const item = document.createElement("div");
        item.className = "news-item" + (ev.id === selectedId ? " selected" : "");
        item.addEventListener("click", () => showDetail(ev));

        const top = document.createElement("div");
        top.className = "news-item-top";

        const locWrap = document.createElement("span");
        locWrap.className = "dot-label";
        const dot = document.createElement("span");
        dot.className = "dot";
        dot.style.background = getColor(ev.category);
        locWrap.appendChild(dot);
        locWrap.appendChild(document.createTextNode(ev.location));

        const dateSpan = document.createElement("span");
        dateSpan.textContent = ev.date;

        top.appendChild(locWrap);
        top.appendChild(dateSpan);

        const title = document.createElement("div");
        title.className = "news-item-title";
        title.textContent = ev.title;

        item.appendChild(top);
        item.appendChild(title);
        newsListEl.appendChild(item);
      }});
    }}

    searchInput.addEventListener("input", (e) => renderList(e.target.value));
    btnCloseDetail.addEventListener("click", () => {{
      detailCard.classList.remove("visible");
      selectedId = null;
      renderList(searchInput.value);
    }});

    btnToggleList.addEventListener("click", () => {{
      sidebar.classList.toggle("collapsed");
      legend.classList.toggle("shifted");
    }});

    btnRotate.addEventListener("click", () => {{
      autoRotate = !autoRotate;
      btnRotate.classList.toggle("active", autoRotate);
      if (world) world.controls().autoRotate = autoRotate;
    }});

    btnReset.addEventListener("click", () => {{
      if (world) {{
        world.pointOfView({{ lat: 25, lng: 18, altitude: 2.25 }}, 900);
      }}
    }});

    renderList("");

    try {{
      if (typeof Globe === "undefined") {{
        throw new Error("Globe.gl unavailable");
      }}

      const container = document.getElementById("globeViz");
      world = Globe()(container)
        .width(container.clientWidth)
        .height(container.clientHeight)
        .backgroundColor("rgba(0,0,0,0)")
        .globeImageUrl("https://unpkg.com/three-globe/example/img/earth-night.jpg")
        .bumpImageUrl("https://unpkg.com/three-globe/example/img/earth-topology.png")
        .atmosphereColor("#38bdf8")
        .atmosphereAltitude(0.18)
        .pointsData(DATA.events)
        .pointLat("lat")
        .pointLng("lon")
        .pointColor(d => getColor(d.category))
        .pointAltitude(d => 0.015 + d.size * 0.055)
        .pointRadius(d => 0.35 + d.size * 0.35)
        .pointLabel(d =>
          '<div style="background:rgba(13,19,31,0.92);border:1px solid rgba(148,163,184,0.28);padding:8px 10px;border-radius:8px;max-width:260px;font-family:Inter,sans-serif;font-size:12px;color:#f1f5f9;">' +
          '<div style="font-weight:600;margin-bottom:3px;">' + d.title.replace(/</g, "&lt;") + '</div>' +
          '<div style="color:#94a3b8;font-size:11px;">' + d.location.replace(/</g, "&lt;") + ' · ' + d.date + '</div>' +
          '</div>'
        )
        .onPointClick(ev => showDetail(ev))
        .ringsData(DATA.events.filter(e => e.category === "tension"))
        .ringLat("lat")
        .ringLng("lon")
        .ringColor(() => t => "rgba(255, 75, 75, " + (1 - t) + ")")
        .ringMaxRadius(4.2)
        .ringPropagationSpeed(1.8)
        .ringRepeatPeriod(1400)
        .arcsData(DATA.arcs)
        .arcColor(d => [getColor(d.category) + "aa", "#38bdf855"])
        .arcDashLength(0.45)
        .arcDashGap(0.35)
        .arcDashAnimateTime(2600)
        .arcStroke(0.45)
        .arcAltitudeAutoScale(0.35);

      world.pointOfView({{ lat: 26, lng: 18, altitude: 2.25 }}, 0);
      world.controls().autoRotate = true;
      world.controls().autoRotateSpeed = 0.45;
      world.controls().enableDamping = true;

      // Pause auto-rotation when user drags
      container.addEventListener("pointerdown", () => {{
        if (autoRotate) {{
          autoRotate = false;
          world.controls().autoRotate = false;
          btnRotate.classList.remove("active");
        }}
      }});

      window.addEventListener("resize", () => {{
        if (world) {{
          world.width(container.clientWidth).height(container.clientHeight);
        }}
      }});
    }} catch (err) {{
      document.getElementById("fallbackMsg").style.display = "flex";
    }}
  </script>
</body>
</html>
"""
