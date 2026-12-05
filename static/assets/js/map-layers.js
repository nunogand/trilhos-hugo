/**
 * Camadas de mosaicos partilhadas pelos mapas (página de trilho e mapa global).
 * Requer o Leaflet (L) já carregado. Devolve um objeto novo em cada chamada, porque uma camada
 * do Leaflet só pode estar num mapa de cada vez.
 *
 * Atribuições: são as que cada fornecedor exige.
 * - OpenStreetMap (ODbL): "© OpenStreetMap contributors", com ligação à página de direitos.
 * - Esri: créditos do serviço World_Imagery, lidos nos metadados do serviço.
 * - OpenTopoMap (CC-BY-SA): o desenho do mapa usa dados do OpenStreetMap e do SRTM, por isso o
 *   crédito do OpenStreetMap também entra aqui. O Leaflet troca a atribuição ao mudar de camada,
 *   e sem esta parte o OpenStreetMap ficava sem crédito no desenho topográfico.
 */
const OSM_ATTRIBUTION =
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>';

const ESRI_ATTRIBUTION =
  'Tiles &copy; Esri &mdash; Source: Esri, Vantor, Earthstar Geographics, and the GIS User Community';

const OPENTOPOMAP_ATTRIBUTION =
  'Map data: &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, SRTM | ' +
  'Map style: &copy; <a href="https://opentopomap.org">OpenTopoMap</a> (CC-BY-SA)';

function createTileLayers() {
  return {
    "Rua": L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: OSM_ATTRIBUTION }),
    "Satélite": L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { maxZoom: 19, attribution: ESRI_ATTRIBUTION }),
    "Topográfico": L.tileLayer("https://tile.opentopomap.org/{z}/{x}/{y}.png", { maxZoom: 17, attribution: OPENTOPOMAP_ATTRIBUTION })
  };
}
