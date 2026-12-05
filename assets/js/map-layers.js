/**
 * Camadas de mosaicos partilhadas pelos mapas (página de trilho e mapa global).
 * Requer o Leaflet (L) já carregado. Devolve um objeto novo em cada chamada, porque uma camada
 * do Leaflet só pode estar num mapa de cada vez.
 */
function createTileLayers() {
  return {
    "Rua": L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap" }),
    "Satélite": L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, attribution: "&copy; Esri" }),
    "Topográfico": L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", { maxZoom: 17, attribution: "&copy; OpenTopoMap" })
  };
}
