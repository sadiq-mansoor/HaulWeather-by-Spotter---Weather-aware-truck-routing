import L from "leaflet";
import referenceUrl from "../cartography/reference-map.json?url";

// The reference layer sits below street tiles, so a failed tile exposes the
// same geography without covering any neighboring tiles that did load.
export function addReferenceMap(map) {
  const pane = "referenceGeography";
  map.createPane(pane).style.zIndex = 170;
  map.createPane("referenceLabels").style.zIndex = 180;
  const controller = new AbortController();
  const renderer = L.canvas({ pane, padding: 0.15 }).addTo(map);
  const base = L.layerGroup().addTo(map);
  const labels = L.layerGroup().addTo(map);
  let updateLabels;

  async function load() {
    const response = await fetch(referenceUrl, { signal: controller.signal });
    if (!response.ok) return;
    const { land, water, borders, roads, states, cities } =
      await response.json();
    if (controller.signal.aborted) return;
    const path = { renderer, pane, interactive: false };
    L.polygon(
      land.map((ring) => [ring]),
      {
        ...path,
        color: "#b8c5c9",
        weight: 0.8,
        fillColor: "#f3f3ef",
        fillOpacity: 1,
      },
    ).addTo(base);
    L.polyline(borders, {
      ...path,
      color: "#adbabd",
      weight: 1,
      dashArray: "4 3",
      opacity: 0.85,
    }).addTo(base);
    const highways = L.polyline(roads, {
      ...path,
      color: "#d6caba",
      weight: 1.3,
      opacity: 0.95,
    }).addTo(base);
    L.polygon(
      water.map((ring) => [ring]),
      {
        ...path,
        stroke: false,
        fillColor: "#d0e0e4",
        fillOpacity: 1,
      },
    ).addTo(base);

    updateLabels = () => {
      labels.clearLayers();
      const zoom = map.getZoom();
      highways.setStyle({
        opacity: zoom < 5 ? 0.55 : 0.95,
        weight: zoom < 5 ? 0.7 : 1.5,
      });
      const visible = map.getBounds();
      const occupied = [];
      function label(name, lat, lng, kind) {
        if (!visible.contains([lat, lng])) return;
        const { x, y } = map.latLngToContainerPoint([lat, lng]);
        const state = kind === "state";
        const width = name.length * (state ? 8 : 6.5) + 13;
        const left = x - (state ? width / 2 : 3);
        const rect = [left - 4, y - 9, left + width + 4, y + 10];
        if (
          occupied.some(
            ([l, t, r, b]) =>
              l < rect[2] && r > rect[0] && t < rect[3] && b > rect[1],
          )
        )
          return;
        occupied.push(rect);
        const text = document.createElement("span");
        text.textContent = name;
        L.marker([lat, lng], {
          pane: "referenceLabels",
          interactive: false,
          keyboard: false,
          icon: L.divIcon({
            className: "reference-label " + kind,
            html: text,
            iconSize: [width, 16],
            iconAnchor: [state ? width / 2 : 3, 8],
          }),
        }).addTo(labels);
      }
      if (zoom >= 3 && zoom <= 7)
        states.forEach(([name, lat, lng]) => label(name, lat, lng, "state"));
      for (const [name, lat, lng, minZoom] of cities) {
        if (minZoom > zoom + 0.4) break;
        label(name, lat, lng, "city");
      }
    };
    updateLabels();
    map.on("moveend resize", updateLabels);
  }
  load().catch(() => {
    /* Street tiles can render independently. */
  });
  return () => {
    controller.abort();
    if (updateLabels) map.off("moveend resize", updateLabels);
  };
}
