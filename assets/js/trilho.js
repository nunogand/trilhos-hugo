/**
 * TRILHO — lógica específica da página (mapa, GPX, gráfico, galeria, lightbox).
 * A navegação e o botão "voltar ao topo" estão em assets/js/site.js (partilhado).
 *
 * Os dados vêm do HTML gerado por layouts/trilhos/page.html:
 *   <main id="conteudo" data-gpx="/trilhos/<slug>/ficheiro.gpx" data-folder="content/trilhos/<slug>/"
 *         data-photo-offset="0">                                     (minutos a somar à hora EXIF das fotografias)
 *   <button class="gallery-item" data-srcset="..." data-caption="..."
 *           data-taken="1561104843" data-lat="41.1" data-lon="-8.3">   (uma por fotografia; data-* opcionais)
 *   <script type="application/json" id="track-data">...</script>      (traçado e perfil, ver "DADOS EM LINHA")
 */
const trailRoot = document.getElementById("conteudo");
const GPX_URL = trailRoot.dataset.gpx || "";
const TRAIL_FOLDER = trailRoot.dataset.folder || "";
const PHOTO_OFFSET_MS = (Number(trailRoot.dataset.photoOffset) || 0) * 60000;

/**
 * MAP SETUP
 */
const map = L.map("map").setView([41.2, -8.3], 12);
const tileLayers = createTileLayers();   // assets/js/map-layers.js
tileLayers["Rua"].addTo(map);
const layersControl = L.control.layers(tileLayers, null, { position: "bottomleft" }).addTo(map);

let elevationChart, elevationMarker = null, trackPoints = [], chartDataPoints = [];

const createIcon = (color) => L.divIcon({
  className: 'custom-pin',
  html: `<svg viewBox="0 0 24 24" width="40" height="40" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M12 2C8.13 2 5 5.13 5 9c0 5.25 7 13 7 13s7-7.75 7-13c0-3.87-3.13-7-7-7z" fill="${color}" stroke="white" stroke-width="2"/>
          <circle cx="12" cy="9" r="2.5" fill="white"/>
         </svg>`,
  iconSize: [40, 40], iconAnchor: [20, 40], popupAnchor: [0, -40]
});

function getXmlElements(parent, tagName) { return Array.from(parent.getElementsByTagName(tagName)); }
function getXmlText(parent, tagName) { const el = parent.getElementsByTagName(tagName)[0]; return el ? el.textContent.trim() : null; }
function haversineDistance(a, b) {
  const R = 6371000, lat1 = a.lat * Math.PI / 180, lat2 = b.lat * Math.PI / 180;
  const dLat = (b.lat - a.lat) * Math.PI / 180, dLon = (b.lon - a.lon) * Math.PI / 180;
  const v = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return R * 2 * Math.atan2(Math.sqrt(v), Math.sqrt(1 - v));
}
function formatDuration(ms) {
  if (!ms || ms <= 0) return "N/A"; const m = Math.round(ms / 60000), h = Math.floor(m / 60), min = m % 60;
  return h === 0 ? `${min} min` : `${h}h ${min}m`;
}
function downsample(data, max = 300) { if (data.length <= max) return data; const s = Math.ceil(data.length / max); return data.filter((_, i) => i % s === 0); }

function hideLoader() { document.getElementById("page-loader").classList.add("is-hidden"); }

function setStatus(kind, message) {
  const el = document.getElementById("status");
  el.className = `trail-status is-${kind}`;
  el.textContent = message; // textContent: nunca interpreta HTML
}

function updateStats(stats) {
  document.getElementById("distance").textContent = `${stats.distanceKm.toFixed(2)} km`;
  document.getElementById("elevationGain").textContent = `${Math.round(stats.elevationGain)} m`;
  document.getElementById("elevationLoss").textContent = `${Math.round(stats.elevationLoss)} m`;
  document.getElementById("duration").textContent = formatDuration(stats.durationMs);
  document.getElementById("points").textContent = stats.pointsCount.toLocaleString();
  setStatus("ok", "✓ Dados carregados");
  setTimeout(() => { hideLoader(); }, 500);
}

function renderElevationChart(elevationData) {
  if (typeof Chart === 'undefined') return;
  const canvas = document.getElementById("elevationChart"), container = canvas.parentElement;
  canvas.width = container.offsetWidth; canvas.height = container.offsetHeight;
  const ctx = canvas.getContext("2d"), sampledData = downsample(elevationData);
  chartDataPoints = sampledData;
  if (elevationChart) elevationChart.destroy();

  elevationChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: sampledData.map(i => i.distanceKm.toFixed(1)),
      datasets: [{ label: "Elevation", data: sampledData.map(i => i.elevation), borderColor: "#3f7d46", backgroundColor: "rgba(63, 125, 70, 0.25)", borderWidth: 2, pointRadius: 0, pointHoverRadius: 5, pointHoverBackgroundColor: "#fff", pointHoverBorderColor: "#1f3d2b", pointHoverBorderWidth: 2, fill: true, tension: 0.4 }]
    },
    options: {
      responsive: true, maintainAspectRatio: false, interaction: { intersect: false, mode: "index" },
      onHover: (e, elements) => {
        if (elements.length) {
          const p = sampledData[elements[0].index];
          const c = trackPoints.reduce((prev, curr) => Math.abs((curr.distanceFromStart / 1000) - p.distanceKm) < Math.abs((prev.distanceFromStart / 1000) - p.distanceKm) ? curr : prev);
          updateMapMarker(c.lat, c.lon);
        } else removeMapMarker();
      },
      plugins: { legend: { display: false }, tooltip: { backgroundColor: "rgba(31, 61, 43, 0.95)", titleFont: { size: 11 }, bodyFont: { size: 11, weight: 'bold' }, padding: 8, cornerRadius: 6, displayColors: false, callbacks: { title: () => '', label: (i) => `${Math.round(i.raw)} m` } } },
      scales: {
        x: { display: true, title: { display: true, text: "km", color: "#6d7c6d", font: { size: 10 } }, grid: { display: false }, ticks: { color: "#6d7c6d", font: { size: 9 }, maxTicksLimit: 4 }, border: { display: false } },
        y: { display: true, title: { display: true, text: "m", color: "#6d7c6d", font: { size: 10 } }, grid: { color: "rgba(31, 61, 43, 0.06)" }, ticks: { color: "#6d7c6d", font: { size: 9 }, maxTicksLimit: 3 }, border: { display: false } }
      }
    }
  });
}

function updateMapMarker(lat, lng) {
  if (!elevationMarker) elevationMarker = L.circleMarker([lat, lng], { radius: 8, color: "#ffffff", weight: 3, fillColor: "#3f7d46", fillOpacity: 1 }).addTo(map);
  else elevationMarker.setLatLng([lat, lng]);
  map.panTo([lat, lng], { animate: true, duration: 0.5 });
}
function removeMapMarker() { if (elevationMarker) { map.removeLayer(elevationMarker); elevationMarker = null; } }

/**
 * FOTOGRAFIAS NO MAPA
 * Cada botão da galeria pode trazer a posição (data-lat/data-lon, do GPS da câmara) ou o instante da captura
 * (data-taken, segundos Unix). Sem GPS, a fotografia é colocada na posição do percurso nesse instante (interpolada
 * entre os dois pontos vizinhos), somado o desvio data-photo-offset. Fotografias fora do intervalo do percurso
 * (com uma folga) não são colocadas.
 * Fotografias muito próximas partilham um marcador, que mostra quantas são; clicar abre a lightbox na 1.ª.
 */
const PHOTO_MATCH_TOLERANCE_MS = 10 * 60 * 1000;
const PHOTO_CLUSTER_METERS = 25;
const CAMERA_SVG = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>`;

// timed: pontos com instante, por ordem crescente; t: instante da fotografia (ms) → { lat, lon } ou null
function positionAtTime(timed, t) {
  const n = timed.length;
  if (!n || t < timed[0].tMs - PHOTO_MATCH_TOLERANCE_MS || t > timed[n - 1].tMs + PHOTO_MATCH_TOLERANCE_MS) return null;
  if (t <= timed[0].tMs) return timed[0];
  if (t >= timed[n - 1].tMs) return timed[n - 1];
  let lo = 0, hi = n - 1;                                   // timed[lo].tMs <= t < timed[hi].tMs
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (timed[mid].tMs <= t) lo = mid; else hi = mid; }
  const a = timed[lo], b = timed[hi];
  const f = b.tMs === a.tMs ? 0 : (t - a.tMs) / (b.tMs - a.tMs);
  return { lat: a.lat + (b.lat - a.lat) * f, lon: a.lon + (b.lon - a.lon) * f };
}

// photos: [{ index, lat, lon }] → [{ lat, lon, items: [index, ...] }]
function clusterPhotos(photos) {
  const clusters = [];
  photos.forEach(p => {
    const near = clusters.find(c => haversineDistance(c, p) <= PHOTO_CLUSTER_METERS);
    if (near) near.items.push(p.index); else clusters.push({ lat: p.lat, lon: p.lon, items: [p.index] });
  });
  return clusters;
}

function addPhotoMarkers() {
  if (!lightbox) return;
  const timed = trackPoints.filter(p => Number.isFinite(p.tMs)).sort((a, b) => a.tMs - b.tMs);
  const placed = [];
  document.querySelectorAll(".gallery-item").forEach((btn, index) => {
    const lat = parseFloat(btn.dataset.lat), lon = parseFloat(btn.dataset.lon);
    if (Number.isFinite(lat) && Number.isFinite(lon)) { placed.push({ index, lat, lon }); return; }
    if (!btn.dataset.taken) return;
    const point = positionAtTime(timed, Number(btn.dataset.taken) * 1000 + PHOTO_OFFSET_MS);
    if (point) placed.push({ index, lat: point.lat, lon: point.lon });
  });
  if (!placed.length) return;

  const layer = L.layerGroup();
  clusterPhotos(placed).forEach(c => {
    const n = c.items.length;
    const icon = L.divIcon({ className: "photo-pin", html: `<span>${CAMERA_SVG}${n > 1 ? `<b>${n}</b>` : ""}</span>`, iconSize: [34, 34], iconAnchor: [17, 17] });
    L.marker([c.lat, c.lon], { icon, title: n > 1 ? `Ver ${n} fotografias` : "Ver fotografia", riseOnHover: true, zIndexOffset: 400 })
      .on("click", () => lightbox.open(c.items[0]))
      .addTo(layer);
  });
  layer.addTo(map);
  layersControl.addOverlay(layer, "Fotografias");
  console.info(`Mapa: ${placed.length} de ${document.querySelectorAll(".gallery-item").length} fotografias colocadas.`);
}

/**
 * DADOS EM LINHA
 * Se a página trouxer <script type="application/json" id="track-data"> (o data/gpx/<slug>.json do trilho, gerado
 * por gpx_stats.py), o mapa, o gráfico e as fotografias usam esses dados e o GPX nem chega a ser descarregado
 * (≈ 15 KB em vez de centenas). As estatísticas e o estado já vêm escritos no HTML pelo Hugo. Campos usados:
 *   track:      [[[lat, lon], ...], ...]                                    segmentos simplificados
 *   profile:    [[distância m, altitude m, lat, lon, segundos], ...]        altitude e segundos podem ser null
 *   started_at: "2020-06-21T08:13:35Z"                                      origem dos segundos
 * Sem estes dados (JSON gerado antes desta funcionalidade), usa-se o GPX (loadGPX).
 */
function readInlineTrack() {
  const el = document.getElementById("track-data");
  if (!el) return null;
  try {
    const d = JSON.parse(el.textContent);
    const valid = d && Array.isArray(d.track) && d.track.some(seg => seg.length > 1) && Array.isArray(d.profile) && d.profile.length > 1;
    return valid ? d : null;
  } catch (err) {
    console.warn("track-data inválido; a usar o GPX", err);
    return null;
  }
}

function loadInlineTrack(d) {
  const segments = d.track.filter(seg => seg.length > 1);
  segments.forEach(seg => L.polyline(seg, { color: "#2f7d3b", weight: 4, opacity: 0.9, lineJoin: "round" }).addTo(map));
  const firstSegment = segments[0], lastSegment = segments[segments.length - 1];
  L.marker(firstSegment[0], { icon: createIcon('#3f7d46') }).addTo(map).bindPopup("Início");
  L.marker(lastSegment[lastSegment.length - 1], { icon: createIcon('#1f3d2b') }).addTo(map).bindPopup("Fim");
  map.fitBounds(L.polyline(segments.flat()).getBounds(), { padding: [40, 40] });

  const t0 = Date.parse(d.started_at || "");
  trackPoints = d.profile.map(([dist, ele, lat, lon, t]) => ({
    lat, lon, elevation: ele, distanceFromStart: dist,
    tMs: t != null && Number.isFinite(t0) ? t0 + t * 1000 : NaN
  }));
  addPhotoMarkers();

  const eData = trackPoints.filter(p => Number.isFinite(p.elevation)).map(p => ({ distanceKm: p.distanceFromStart / 1000, elevation: p.elevation }));
  if (eData.length > 1) renderElevationChart(eData);
  hideLoader();
}

async function loadGPX() {
  try {
    if (!GPX_URL) throw new Error(`Nenhum ficheiro .gpx encontrado em ${TRAIL_FOLDER || "(pasta não definida)"}`);
    const res = await fetch(GPX_URL);
    if (!res.ok) throw new Error(`Ficheiro GPX não encontrado (HTTP ${res.status})`);
    const xml = new DOMParser().parseFromString(await res.text(), "application/xml");
    if (xml.querySelector("parsererror")) throw new Error("GPX XML inválido");

    const pts = getXmlElements(xml, "trkpt");
    if (!pts.length) throw new Error("Sem pontos no GPX");

    trackPoints = pts.map(p => ({ lat: parseFloat(p.getAttribute("lat")), lon: parseFloat(p.getAttribute("lon")), elevation: parseFloat(getXmlText(p, "ele")) || null, time: new Date(getXmlText(p, "time")) || null, tMs: Date.parse(getXmlText(p, "time") || "") })).filter(p => Number.isFinite(p.lat) && Number.isFinite(p.lon));
    if (trackPoints.length < 2) throw new Error("Pontos insuficientes");

    let totalDist = 0, gain = 0, loss = 0; const eData = [];
    for (let i = 0; i < trackPoints.length; i++) {
      const c = trackPoints[i]; if (i > 0) { const p = trackPoints[i-1]; totalDist += haversineDistance(p, c); if (Number.isFinite(c.elevation) && Number.isFinite(p.elevation)) { const d = c.elevation - p.elevation; if (d > 0) gain += d; else loss += Math.abs(d); } }
      c.distanceFromStart = totalDist; if (Number.isFinite(c.elevation)) eData.push({ distanceKm: totalDist / 1000, elevation: c.elevation });
    }

    const validT = trackPoints.filter(p => p.time instanceof Date && !Number.isNaN(p.time));
    const dur = validT.length >= 2 ? validT[validT.length-1].time - validT[0].time : null;

    const ll = trackPoints.map(p => [p.lat, p.lon]);
    L.polyline(ll, { color: "#2f7d3b", weight: 4, opacity: 0.9, lineJoin: "round" }).addTo(map);
    L.marker(ll[0], { icon: createIcon('#3f7d46') }).addTo(map).bindPopup("Início");
    L.marker(ll[ll.length-1], { icon: createIcon('#1f3d2b') }).addTo(map).bindPopup("Fim");
    map.fitBounds(L.polyline(ll).getBounds(), { padding: [40, 40] });
    addPhotoMarkers();

    updateStats({ distanceKm: totalDist / 1000, elevationGain: gain, elevationLoss: loss, durationMs: dur, pointsCount: trackPoints.length });
    if (eData.length > 1) renderElevationChart(eData);
    else hideLoader();

  } catch (err) {
    console.error(err);
    setStatus("error", `Erro: ${err.message}`);
    hideLoader();
  }
}

/**
 * GALERIA / LIGHTBOX
 * As miniaturas (<picture>) já vêm no HTML, geradas pelo Hugo (layouts/_partials/picture.html). Cada botão leva
 * data-srcset com as várias larguras da fotografia ampliada; aqui só se liga o lightbox e se
 * diz ao browser que tamanho a imagem terá no ecrã (atributo sizes), para ele descarregar
 * apenas a versão necessária (ecrã pequeno → ficheiro pequeno).
 */
function initLightbox() {
  const MAX_W = 0.9;   // iguais ao CSS de .modal-content img (max-width: 90vw; max-height: 85vh)
  const MAX_H = 0.85;

  // Quanto se aceita esticar a melhor versão disponível (1 = nunca além dos píxeis reais do ecrã).
  // As versões geradas nunca ampliam a imagem: se a fonte for pequena, a maior versão gerada também é
  // pequena, e esticá-la até ao tamanho do ecrã só a deixa desfocada. Sobe para 1.25–1.5 se preferires
  // uma imagem maior e ligeiramente mais suave em vez de uma mais pequena e nítida.
  const MAX_UPSCALE = 1;

  const items = Array.from(document.querySelectorAll(".gallery-item"));
  const images = items.map(btn => {
    const img = btn.querySelector("img");
    const srcset = (btn.dataset.srcset || "").trim();
    const w = Number(img.getAttribute("width")), h = Number(img.getAttribute("height"));
    return {
      srcset,
      maxW: Math.max(0, ...Array.from(srcset.matchAll(/\s(\d+)w/g), m => Number(m[1]))),  // maior versão gerada (px)
      src: srcset.split(",")[0].trim().split(/\s+/)[0] || img.currentSrc || img.src, // recurso: 1.ª versão
      ratio: w && h ? w / h : 1.5,                                                // proporção da fotografia
      alt: img.alt,
      caption: btn.dataset.caption || img.alt
    };
  });
  if (!images.length) return null;

  const modal = document.getElementById("modal");
  const mImg = document.getElementById("modalImg");
  const mCap = document.getElementById("modalCaption");
  let current = 0, lastFocus = null;

  // Largura (px CSS) a que a imagem fica no ecrã. O atributo sizes define também o tamanho com que o
  // browser a desenha, por isso é limitado por três coisas:
  //   1. a largura disponível (90vw)
  //   2. a altura disponível (85vh), dada a proporção da fotografia
  //   3. a resolução real da maior versão gerada (maxW px físicos ÷ densidade de píxeis do ecrã)
  const displayWidth = d => {
    const fit = Math.min(window.innerWidth * MAX_W, window.innerHeight * MAX_H * d.ratio);
    const sharp = d.maxW ? (d.maxW / (window.devicePixelRatio || 1)) * MAX_UPSCALE : Infinity;
    return Math.round(Math.min(fit, sharp));
  };

  function apply(target, d) {
    target.sizes = `${displayWidth(d)}px`;   // antes de srcset e src
    if (d.srcset) target.srcset = d.srcset;
    target.src = d.src;
  }

  function update() {
    const d = images[current];
    apply(mImg, d);
    const wanted = Math.round(Math.min(window.innerWidth * MAX_W, window.innerHeight * MAX_H * d.ratio) * (window.devicePixelRatio || 1));
    if (d.maxW && d.maxW < wanted && !d.warned) {
      d.warned = true;
      console.info(`Lightbox: esta fotografia só tem versões até ${d.maxW}px de largura e este ecrã pedia ~${wanted}px. ` +
                   `A imagem-fonte é pequena (as versões geradas nunca ampliam), por isso é mostrada sem a esticar.`);
    }
    mImg.alt = d.alt;
    mCap.textContent = d.caption;
    if (images.length > 1) apply(new Image(), images[(current + 1) % images.length]); // pré-carrega a seguinte
  }

  function open(i) {
    lastFocus = document.activeElement;
    current = i; update();
    modal.classList.add("open"); document.body.classList.add("modal-open");
    document.getElementById("modalClose").focus();
  }
  function close() {
    modal.classList.remove("open"); document.body.classList.remove("modal-open");
    setTimeout(() => { mImg.removeAttribute("srcset"); mImg.removeAttribute("sizes"); mImg.removeAttribute("src"); }, 300);
    lastFocus?.focus();
  }
  function next(e) { if (e) e.stopPropagation(); current = (current + 1) % images.length; update(); }
  function prev(e) { if (e) e.stopPropagation(); current = (current - 1 + images.length) % images.length; update(); }

  items.forEach((btn, i) => btn.addEventListener("click", () => open(i)));
  document.getElementById("modalClose").addEventListener("click", close);
  document.getElementById("modalNext").addEventListener("click", next);
  document.getElementById("modalPrev").addEventListener("click", prev);
  modal.addEventListener("click", e => { if (e.target === modal) close(); });
  document.addEventListener("keydown", e => {
    if (!modal.classList.contains("open")) return;
    if (e.key === "Escape") close();
    if (e.key === "ArrowRight") next();
    if (e.key === "ArrowLeft") prev();
  });
  // Rodar o telemóvel ou redimensionar a janela com o modal aberto: recalcula o tamanho
  window.addEventListener("resize", () => {
    if (modal.classList.contains("open")) mImg.sizes = `${displayWidth(images[current])}px`;
  });

  return { open };   // usado pelos marcadores de fotografias no mapa
}

document.getElementById('pip-chart-container').addEventListener('mousedown', e => e.stopPropagation());
document.getElementById('pip-chart-container').addEventListener('touchstart', e => e.stopPropagation(), {passive: false});

const lightbox = initLightbox();
const inlineTrack = readInlineTrack();
if (inlineTrack) {
  try { loadInlineTrack(inlineTrack); }
  catch (err) { console.error(err); setStatus("error", `Erro: ${err.message}`); hideLoader(); }
} else {
  loadGPX();
}