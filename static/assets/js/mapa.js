/**
 * MAPA GLOBAL — todos os percursos num só mapa, uma cor por ano.
 *
 * Marcação esperada (ver layouts/mapa/section.html):
 *   #global-map[data-tracks="/tracks.<hash>.json"]   o mapa; o JSON é uma lista de
 *       { title, url, date, year, km, duration, track: [[[lat, lon], ...], ...] }
 *   #map-legend    legenda por ano (preenchida aqui; cada item liga/desliga os percursos desse ano)
 *   #map-status    mensagem quando não há traçados ou o carregamento falha
 */
(() => {
  const el = document.getElementById("global-map");
  if (!el || typeof L === "undefined") return;

  const legend = document.getElementById("map-legend");
  const note = document.getElementById("map-status");
  const PALETTE = ["#2f7d3b", "#c2410c", "#1d4ed8", "#a21caf", "#b45309", "#0e7490", "#be123c", "#4d7c0f"];

  const map = L.map(el).setView([39.6, -8.0], 7);
  const tileLayers = createTileLayers();   // assets/js/map-layers.js
  tileLayers["Rua"].addTo(map);
  L.control.layers(tileLayers, null, { position: "bottomleft" }).addTo(map);
  L.control.scale({ imperial: false }).addTo(map);

  function say(message) { note.textContent = message; note.hidden = false; }

  // Popup montado com DOM (textContent): nunca interpreta HTML
  function popupFor(item) {
    const box = document.createElement("div");
    const link = document.createElement("a");
    link.href = item.url;
    link.textContent = item.title;
    link.style.fontWeight = "700";
    const info = document.createElement("div");
    const date = item.date.split("-").reverse().join("/");
    info.textContent = [date, `${String(item.km).replace(".", ",")} km`, item.duration].filter(Boolean).join(" · ");
    box.append(link, info);
    return box;
  }

  async function init() {
    try {
      const res = await fetch(el.dataset.tracks);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const items = await res.json();
      if (!items.length) { say("Ainda não há traçados para mostrar. Corre gpx_stats.py e volta a gerar o site."); return; }

      const years = [...new Set(items.map(i => i.year))].sort((a, b) => a - b);
      const color = new Map(years.map((y, i) => [y, PALETTE[i % PALETTE.length]]));
      const groups = new Map(years.map(y => [y, L.featureGroup().addTo(map)]));

      items.forEach(item => {
        const base = { color: color.get(item.year), weight: 3.5, opacity: 0.85, lineJoin: "round" };
        const line = L.polyline(item.track, base).bindPopup(popupFor(item)).addTo(groups.get(item.year));
        line.on("mouseover", () => line.setStyle({ weight: 6, opacity: 1 }).bringToFront());
        line.on("mouseout", () => line.setStyle(base));
      });

      // Legenda: um botão por ano
      years.forEach(year => {
        const li = document.createElement("li");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.setAttribute("aria-pressed", "true");
        const dot = document.createElement("span");
        dot.className = "dot";
        dot.style.setProperty("--c", color.get(year));
        btn.append(dot, document.createTextNode(String(year)));
        btn.addEventListener("click", () => {
          const on = btn.getAttribute("aria-pressed") !== "true";
          btn.setAttribute("aria-pressed", String(on));
          if (on) groups.get(year).addTo(map); else map.removeLayer(groups.get(year));
        });
        li.append(btn);
        legend.append(li);
      });

      map.fitBounds(L.featureGroup([...groups.values()]).getBounds(), { padding: [30, 30] });
    } catch (err) {
      console.error(err);
      say(`Não foi possível carregar os traçados (${err.message}).`);
    }
  }

  init();
})();
