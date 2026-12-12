/**
 * @module   features/geo/mapTiles
 * @layer    ui
 * @stability stable
 *
 * Tile sources for the 2D map. Both are public tile servers; the map keeps working (alignment + pins on a neutral
 * grid) when they are unreachable, which is common on intranets.
 */
export const TILES = {
  sat: { label: "Satellite", url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", attr: "Imagery &copy; Esri, Maxar, Earthstar Geographics", max: 18 },
  street: { label: "Street", url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png", attr: "&copy; OpenStreetMap contributors", max: 19 },
};
