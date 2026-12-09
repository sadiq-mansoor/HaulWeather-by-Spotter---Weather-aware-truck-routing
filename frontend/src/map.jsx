import React, { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { duration, miles, riskColor, riskName } from "./lib";
import { addReferenceMap } from "./reference-map";
import "./map-workspace.css";

function escapeHtml(t) {
  return String(t).replace(
    /[&<>"']/g,
    (x) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        x
      ],
  );
}

function splitAtDateline(coords) {
  // Leaflet draws straight lines in raw lon space, so a route crossing
  // ±180 renders as a line across the whole map. Split into segments.
  const segments = [[]];
  for (let i = 0; i < coords.length; i++) {
    const current = coords[i];
    const previous = coords[i - 1];
    if (previous && Math.abs(current[1] - previous[1]) > 180) {
      segments.push([]);
    }
    segments[segments.length - 1].push(current);
  }
  return segments.filter((segment) => segment.length > 1);
}

export function MapView({
  result,
  selected,
  hour,
  heat,
  cells,
  time,
  onSelect,
}) {
  const [tileError, setTileError] = useState(false);
  const host = useRef(),
    state = useRef();
  useEffect(() => {
    const m = L.map(host.current, {
      preferCanvas: true,
      scrollWheelZoom: false,
      zoomControl: false,
      zoomAnimation: false,
      fadeAnimation: false,
      minZoom: 2,
      maxZoom: 19,
      zoomSnap: 0.25,
      attributionControl: false,
    }).fitBounds(
      [
        [26, -124],
        [49, -67],
      ],
      { padding: [12, 12] },
    );
    const removeReference = addReferenceMap(m);
    L.control
      .attribution({ prefix: false })
      .addTo(m)
      .addAttribution(
        '<a href="https://www.naturalearthdata.com/">Natural Earth</a> · US Census',
      );
    L.control
      .scale({ metric: false, position: "bottomleft", maxWidth: 84 })
      .addTo(m);
    L.control.zoom({ position: "bottomright" }).addTo(m);
    const tiles = L.tileLayer(
      "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
      {
        minZoom: 6,
        maxZoom: 19,
        referrerPolicy: "strict-origin-when-cross-origin",
        attribution:
          '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      },
    ).addTo(m);
    tiles.on("tileerror", () => setTileError(true));
    tiles.on("loading", () => setTileError(false));
    m.on("zoomend", () => {
      if (m.getZoom() < 6) setTileError(false);
    });
    const pane = m.createPane("weatherHeat");
    pane.style.zIndex = 350;
    pane.style.pointerEvents = "none";
    const grid = L.layerGroup().addTo(m);
    const lines = L.layerGroup().addTo(m),
      marks = L.layerGroup().addTo(m),
      ends = L.layerGroup().addTo(m);
    state.current = { m, grid, lines, marks, ends, lineStyles: [] };
    const observer = new ResizeObserver(() => {
      m.invalidateSize({ pan: false });
    });
    observer.observe(host.current);
    return () => {
      observer.disconnect();
      removeReference();
      m.remove();
      state.current = null;
    };
  }, []);
  useEffect(() => {
    if (!state.current) return;
    const { m, lines, marks, ends } = state.current;
    lines.clearLayers();
    marks.clearLayers();
    ends.clearLayers();
    state.current.lineStyles = [];
    if (!result) return;
    const bounds = L.latLngBounds([]);
    result.routes.forEach((route) => {
      const coords = route.geometry.coordinates.map(([lon, lat]) => [lat, lon]);
      bounds.extend(L.latLngBounds(coords));
      for (const section of route.sections)
        for (const segment of splitAtDateline(
          section.coords.map(([lon, lat]) => [lat, lon]),
        )) {
          const line = L.polyline(segment, {
            color: riskColor(section.risk),
            weight: 5,
            opacity: 0.76,
            dashArray: route.id === 2 ? "9 5" : route.id === 3 ? "3 5" : null,
          }).addTo(lines);
          line.on("click", () => onSelect(route.id));
          line.bindTooltip("Route " + route.id, { sticky: true });
          line.bindPopup(
            "<b>Route " +
              route.id +
              (route.id === result.recommended ? " · Preferred" : "") +
              "</b><br>" +
              miles(route.mile) +
              " mi · " +
              duration(route.seconds) +
              "<br>Arrive " +
              escapeHtml(time(route.eta)) +
              "<br>Highest risk: " +
              riskName(route.summary.worst) +
              "<br>" +
              miles(route.summary.riskMiles[3]) +
              " severe mi · " +
              miles(route.summary.riskMiles[2]) +
              " high mi" +
              (route.summary.unknownMiles > 0
                ? "<br>Missing forecast: " +
                  miles(route.summary.unknownMiles) +
                  " mi"
                : "") +
              (result.scenario
                ? "<br><em>Illustrative route · recorded weather</em>"
                : result.demo
                  ? "<br><em>Simulated route and weather</em>"
                  : ""),
          );
          state.current.lineStyles.push([line, route.id]);
        }
    });
    const first = result.routes[0].points;
    [
      [first[0], "A", "Origin"],
      [first[first.length - 1], "B", "Destination"],
    ].forEach(([point, label, title]) => {
      L.marker([point.lat, point.lon], {
        title,
        icon: L.divIcon({
          className: "endpoint-icon",
          html: label,
          iconSize: [24, 24],
          iconAnchor: [12, 12],
        }),
        zIndexOffset: 1000,
      })
        .bindTooltip(title)
        .addTo(ends);
    });
    if (bounds.isValid()) {
      const lons = result.routes.flatMap((r) =>
        r.geometry.coordinates.map((c) => c[0]),
      );
      const crossesDateline = lons.some((lon) => Math.abs(lon - lons[0]) > 180);
      if (crossesDateline) {
        m.setView([20, 0], 2);
      } else {
        m.fitBounds(bounds, {
          paddingTopLeft: [42, 60],
          paddingBottomRight: [42, 40],
          maxZoom: 12,
          animate: false,
        });
      }
    }
  }, [result]);
  useEffect(() => {
    if (!state.current || !result) return;
    const { marks, lineStyles } = state.current;
    marks.clearLayers();
    for (const [line, id] of lineStyles) {
      line.setStyle({
        weight: id === selected ? 6 : 4,
        opacity: id === selected ? 1 : 0.38,
      });
      if (id === selected) line.bringToFront();
    }
    [...result.routes]
      .sort((a, b) => (a.id === selected) - (b.id === selected))
      .forEach((route) => {
        for (const p of route.points) {
          const w = p.weather,
            marker = L.circleMarker([p.lat, p.lon], {
              radius: route.id === selected ? 4.5 : 3,
              weight: route.id === selected ? 2 : 1.5,
              color: "#fff",
              fillColor: riskColor(p.risk),
              fillOpacity: 1,
            }).addTo(marks);
          marker.bindPopup(
            "<b>Route " +
              route.id +
              " · mile " +
              p.mile.toFixed(1) +
              "</b><br>" +
              escapeHtml(time(p.eta)) +
              "<br>ETA risk: " +
              riskName(p.base) +
              " → " +
              riskName(p.risk) +
              (p.why ? "<br>Rule: " + escapeHtml(p.why) : "") +
              (w
                ? "<br>Wind " +
                  w.wind.toFixed(1) +
                  " mph" +
                  (w.gust != null
                    ? " · gusts " + w.gust.toFixed(1) + " mph"
                    : "") +
                  "<br>Rain " +
                  w.rain.toFixed(2) +
                  " in/hr<br>Snow " +
                  w.snow.toFixed(2) +
                  " in/hr"
                : "<br>No forecast at ETA"),
          );
        }
      });
  }, [result, selected]);
  useEffect(() => {
    const { grid } = state.current;
    grid.clearLayers();
    for (const cell of cells) {
      L.rectangle(cell.bounds, {
        pane: "weatherHeat",
        stroke: false,
        interactive: false,
        fillColor: riskColor(null),
        fillOpacity: 0,
      }).addTo(grid);
    }
  }, [cells]);
  useEffect(() => {
    state.current.grid.getLayers().forEach((layer, i) => {
      layer.setStyle({
        fillColor: riskColor(cells[i].risk[hour]),
        fillOpacity: heat ? 0.34 : 0,
      });
    });
  }, [cells, heat, hour]);
  useEffect(() => {
    if (!result) return;
    const route = result.routes.find((r) => r.id === selected);
    const elapsed =
      (Date.parse(result.heatStart) - Date.parse(result.departure)) / 1000 +
      hour * 3600;
    if (elapsed < 0 || elapsed > route.seconds) return;
    const section = route.sections.find((s) => s.elapsed.at(-1) >= elapsed);
    if (!section) return;
    const end = Math.max(
      1,
      section.elapsed.findIndex((t) => t >= elapsed),
    );
    const [a, b] = section.coords.slice(end - 1, end + 1);
    const f =
      (elapsed - section.elapsed[end - 1]) /
      (section.elapsed[end] - section.elapsed[end - 1] || 1);
    const lon = a[0] + (((b[0] - a[0] + 540) % 360) - 180) * f;
    const marker = L.marker([a[1] + (b[1] - a[1]) * f, lon], {
      title: "Estimated truck position",
      icon: L.divIcon({
        className: "truck-marker",
        html: "T",
        iconSize: [24, 24],
      }),
    }).addTo(state.current.m);
    marker.bindTooltip("Estimated truck position");
    return () => marker.remove();
  }, [result, selected, hour]);
  return (
    <>
      <div
        className="map"
        aria-label="Map of route alternatives and weather checkpoints"
        ref={host}
      />
      {tileError && (
        <p className="map-warning" role="status">
          Street detail unavailable
        </p>
      )}
    </>
  );
}
