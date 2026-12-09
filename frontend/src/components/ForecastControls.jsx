import React from "react";
import { riskNames, riskColor, time } from "../lib";

function RiskLegend({ showUnknown }) {
  const labels = showUnknown ? [...riskNames, "Unknown"] : riskNames;
  return (
    <div className="forecast-legend" aria-label="Weather risk legend">
      <span className="forecast-legend-title">Weather risk</span>
      <ul>
        {labels.map((name, index) => (
          <li key={name}>
            <i
              style={{ backgroundColor: riskColor(index === 5 ? null : index) }}
            />
            {name}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function ForecastControls({
  result,
  hour,
  selected,
  cells,
  heatStatus,
  heat,
  onHour,
  onHeat,
}) {
  if (!result) {
    return (
      <div className="forecast forecast-idle">
        <RiskLegend />
      </div>
    );
  }
  const route = result.routes.find((r) => r.id === selected);
  const at = Date.parse(result.heatStart) + hour * 3600000;
  const forecastTime = time(at, result.zone);
  const start =
    (Date.parse(result.departure) - Date.parse(result.heatStart)) / 3600000;
  const end = start + (route?.seconds ?? 0) / 3600;
  const hasUnknown =
    cells.some((cell) => cell.risk[hour] == null) ||
    result.routes.some((r) => r.summary.unknownMiles > 0);
  return (
    <section className="forecast" aria-label="Corridor forecast">
      <div className="forecast-heading">
        <h3>Corridor forecast</h3>
        <label className="forecast-switch">
          <input
            type="checkbox"
            role="switch"
            checked={heat}
            onChange={(e) => onHeat(e.target.checked)}
          />
          <span aria-hidden="true" />
          Heatmap
        </label>
      </div>
      <div className="forecast-time">
        <time dateTime={new Date(at).toISOString()}>{forecastTime}</time>
        <output aria-live="off">+{hour}h</output>
      </div>
      <div className="forecast-track">
        <input
          aria-label="Forecast hours from now"
          aria-valuetext={`Plus ${hour} hours, ${forecastTime}`}
          type="range"
          min="0"
          max="48"
          value={hour}
          disabled={!cells.length || !heat}
          onChange={(e) => onHour(Number(e.target.value))}
        />
        {start <= 48 && end >= 0 && (
          <span
            className="drive-window"
            role="img"
            aria-label="Trip window on forecast timeline"
            style={{
              left: Math.max(0, (start / 48) * 100) + "%",
              width:
                ((Math.min(end, 48) - Math.max(start, 0)) / 48) * 100 + "%",
            }}
          />
        )}
      </div>
      <div className="forecast-ticks">
        <span>{result.scenario ? "Replay start" : "Now"}</span>
        <span>12h</span>
        <span>24h</span>
        <span>36h</span>
        <span>48h</span>
      </div>
      <div className="forecast-bottom">
        <RiskLegend showUnknown={hasUnknown} />
        {start <= 48 && end >= 0 && (
          <span className="drive-key">Drive window</span>
        )}
      </div>
      {heatStatus && (
        <p className="forecast-status" role="status">
          {heatStatus}
        </p>
      )}
    </section>
  );
}
