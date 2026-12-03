// Base map providers for the interactive hazard map.
//
// Everything a provider needs lives here so a tile source can be swapped in one
// place: URL template, attribution, and the zoom ceiling. Both are keyless.
//
// `maxzoom` matters: Esri's World Imagery does not cover some areas above zoom
// 17 and answers with "Map Data Not Yet Available" tiles, so the source is
// capped and MapLibre over-zooms the last real tile instead.
export const MAP_BASEMAPS = {
  street: {
    id: 'street',
    label: 'Street',
    description: 'OpenStreetMap street map',
    tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
    tileSize: 256,
    maxzoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  },
  satellite: {
    id: 'satellite',
    label: 'Satellite',
    description: 'Esri World Imagery satellite view',
    tiles: ['https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
    tileSize: 256,
    // Capped below Esri's "Map Data Not Yet Available" tiles.
    maxzoom: 17,
    attribution: 'Imagery &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community',
  },
}

export const MAP_BASEMAP_LIST = Object.values(MAP_BASEMAPS)
export const DEFAULT_BASEMAP_ID = 'street'

// Elevation tiles for the 3D terrain toggle (Mapzen "terrarium" encoding).
export const MAP_TERRAIN = {
  sourceId: 'terrain-dem',
  hillshadeLayerId: 'terrain-hillshade',
  tiles: ['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],
  encoding: 'terrarium',
  tileSize: 256,
  maxzoom: 14,
  attribution: 'Elevation &copy; Mapzen, Amazon Web Services',
  // Bohol's relief is gentle; a little exaggeration makes the terrain legible.
  exaggeration: 1.4,
  defaultPitch: 55,
}

// Hazard polygons are semi-transparent tints, so they need to work against both
// backgrounds: slightly lighter over imagery, with a darker edge for contrast.
export const HAZARD_PAINT = {
  street: { fillOpacity: 0.55, outlineColor: 'rgba(15, 23, 42, 0.25)' },
  satellite: { fillOpacity: 0.42, outlineColor: 'rgba(15, 23, 42, 0.85)' },
}
