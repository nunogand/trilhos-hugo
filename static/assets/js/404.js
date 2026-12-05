/**
 * 404 — o "trilho que se perde".
 *
 * O traçado é inventado: arranca no ponto de partida real do GR 34 (Rio, Minho), segue para
 * noroeste até à foz do Minho, em Caminha, e depois sai do continente e continua por cima do
 * Atlântico, até acabar onde não há nada. A página diz que é ficção; este ficheiro só desenha.
 *
 * As camadas de mosaicos vêm de assets/js/map-layers.js, por isso as atribuições
 * (OpenStreetMap, Esri, OpenTopoMap) têm uma única fonte de verdade.
 */
(() => {
  const el = document.getElementById("lost-map");
  const card = document.getElementById("lost-map-card");
  if (!el || !card || typeof L === "undefined") return;

  // O cartão do mapa só aparece se o Leaflet estiver disponível (ver layouts/404.html).
  // Tem de ser antes de L.map(): um contentor escondido não tem dimensão.
  card.hidden = false;

  // Rio (início do GR 34) → Serra do Soajo → Caminha → mar aberto.
  const TRACK = [
    [41.818, -8.260], [41.825, -8.345], [41.824, -8.415], [41.812, -8.480],
    [41.798, -8.540], [41.816, -8.585], [41.842, -8.655], [41.866, -8.685],
    [41.880, -8.748], [41.872, -8.802], [41.863, -8.852], [41.884, -8.893],
    [41.898, -8.945], [41.912, -9.010], [41.930, -9.085], [41.944, -9.160],
    [41.952, -9.240], [41.960, -9.320]
  ];

  const map = L.map(el);
  createTileLayers()["Rua"].addTo(map);

  L.polyline(TRACK, { color: "#2f7d3b", weight: 4, opacity: 0.9, lineJoin: "round" }).addTo(map);

  // Início: o mesmo círculo do trilho (assets/js/trilho.js).
  L.circleMarker(TRACK[0], { radius: 7, color: "#ffffff", weight: 3, fillColor: "#3f7d46", fillOpacity: 1 })
    .addTo(map).bindPopup("Início — daqui parte o GR 34.");

  // Fim: onde a coisa já não dá a lado nenhum.
  L.marker(TRACK[TRACK.length - 1], {
    icon: L.divIcon({
      className: "lost-pin",
      html: "?",
      iconSize: [28, 28],
      iconAnchor: [14, 14]
    })
  }).addTo(map).bindPopup("Fim. Aqui já não há nada.");

  map.fitBounds(L.polyline(TRACK).getBounds(), { padding: [40, 40] });
})();
