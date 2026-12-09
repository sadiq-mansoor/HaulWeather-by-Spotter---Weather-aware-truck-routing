import React, { useState } from "react";
import {
  duration,
  exportCheckpoints,
  miles,
  riskColor,
  riskName,
  riskNames,
  time as formatTime,
} from "../lib";
import "./comparison.css";

function routeStatus(route, recommended) {
  if (route.id === recommended) return "Recommended";
  if (route.summary.worst === 4) return "No Travel";
  if (route.summary.unknownMiles > 0) return "Incomplete";
  return "";
}

function RiskProfile({ summary }) {
  const bands = [...summary.riskMiles, summary.unknownMiles]
    .map((distance, index) => ({
      distance,
      label: riskNames[index] ?? "Unknown",
      color: riskColor(index === riskNames.length ? null : index),
    }))
    .filter(({ distance }) => distance > 0);

  return (
    <div className="exposure-profile">
      <div className="exposure-track" aria-hidden="true">
        {bands.map(({ distance, label, color }) => (
          <span key={label} style={{ flexGrow: distance, background: color }} />
        ))}
      </div>
      <div className="exposure-values">
        {bands.map(({ distance, label }) => (
          <span key={label}>
            {miles(distance)} mi {label.toLowerCase()}
          </span>
        ))}
      </div>
    </div>
  );
}

function CheckpointDetails({ result, route }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <section
      className="checkpoint-report"
      aria-label={`Route ${route.id} details`}
    >
      <div className="report-toolbar">
        <h3>
          <button
            type="button"
            className="report-disclosure"
            aria-expanded={expanded}
            aria-controls="checkpoint-table checkpoint-metrics"
            onClick={() => setExpanded(!expanded)}
          >
            <span className="sr-only">{expanded ? "Hide" : "View"} </span>
            Route {route.id} checkpoints
            <span className="reading-count" aria-hidden="true">
              ({route.points.length})
            </span>
          </button>
        </h3>
        <button
          className="report-link export-button"
          type="button"
          onClick={() => exportCheckpoints(result, route)}
        >
          Export checkpoints
        </button>
      </div>
      <dl
        id="checkpoint-metrics"
        className={`detail-metrics ${expanded ? "" : "screen-hidden"}`}
      >
        <div>
          <dt>Peak risk</dt>
          <dd>
            <i style={{ background: riskColor(route.summary.worst) }} />
            {riskName(route.summary.worst)}
          </dd>
        </div>
        <div>
          <dt>Average risk</dt>
          <dd>
            {route.summary.averageRisk == null
              ? "Unavailable"
              : `${route.summary.rankedAverage.toFixed(1)} / 4`}
          </dd>
        </div>
        <div>
          <dt>Unknown miles</dt>
          <dd>{miles(route.summary.unknownMiles)} mi</dd>
        </div>
      </dl>
      {!route.preciseEta && (
        <p className="report-note">
          Arrival times are estimated from distance because segment timing was
          unavailable.
        </p>
      )}
      <div
        className={`checkpoint-readings ${expanded ? "" : "screen-hidden"}`}
        id="checkpoint-table"
        tabIndex="0"
        role="region"
        aria-label="Route checkpoint details"
      >
        <table>
          <caption>
            Route {route.id} weather at arrival
            {result.scenario
              ? " · Recorded weather"
              : result.demo
                ? " · Simulated data"
                : ""}
          </caption>
          <thead>
            <tr>
              <th scope="col">Mile</th>
              <th scope="col">Arrival time</th>
              <th scope="col">Risk</th>
              <th scope="col">
                Wind <span>mph</span>
              </th>
              <th scope="col">
                Gusts <span>mph</span>
              </th>
              <th scope="col">
                Rain <span>in/hr</span>
              </th>
              <th scope="col">
                Snow <span>in/hr</span>
              </th>
              <th scope="col">Rule triggered</th>
            </tr>
          </thead>
          <tbody>
            {route.points.map((point, index) => (
              <tr key={index}>
                <td>{miles(point.mile)}</td>
                <td>{formatTime(point.eta, result.zone)}</td>
                <td>
                  <span className="reading-risk">
                    <i style={{ background: riskColor(point.risk) }} />
                    {riskName(point.risk)}
                  </span>
                </td>
                <td>{point.weather?.wind.toFixed(1) ?? "—"}</td>
                <td>{point.weather?.gust?.toFixed(1) ?? "—"}</td>
                <td>{point.weather?.rain.toFixed(2) ?? "—"}</td>
                <td>{point.weather?.snow.toFixed(2) ?? "—"}</td>
                <td>{point.why ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function RouteComparison({ result, selected, onSelect }) {
  const route = result.routes.find((item) => item.id === selected);
  return (
    <section className="route-ledger" aria-labelledby="comparison-title">
      <h2 className="sr-only" id="comparison-title">
        Route comparison
      </h2>
      <ul className="route-options">
        {result.routes.map((item) => {
          const active = item.id === selected;
          const status = routeStatus(item, result.recommended);
          return (
            <li key={item.id} className={active ? "selected-option" : ""}>
              <div className="option-heading">
                <button
                  className={`route-card ${active ? "active" : ""}`}
                  type="button"
                  aria-pressed={active}
                  onClick={() => onSelect(item.id)}
                >
                  Route {item.id}
                </button>
                {status && (
                  <span
                    className={`route-status ${status.toLowerCase().replace(" ", "-")}`}
                  >
                    {status}
                  </span>
                )}
                <strong className="option-duration">
                  {duration(item.seconds)}
                </strong>
              </div>
              <div className="option-meta">
                <span>{miles(item.mile)} mi</span>
                <span>Arrive {formatTime(item.eta, result.zone)}</span>
                {item.detour && <span>Detour</span>}
              </div>
              <RiskProfile summary={item.summary} />
              <p className="option-reason">{item.reason}</p>
            </li>
          );
        })}
      </ul>
      <CheckpointDetails route={route} result={result} />
    </section>
  );
}
