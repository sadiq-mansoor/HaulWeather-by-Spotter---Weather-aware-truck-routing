import React from "react";
import { riskNames, riskColor } from "../lib";

const bands = [
  ["Below 25", "Below 0.10", "Below 0.5"],
  ["25 to <35", "0.10 to <0.25", "0.5 to <1"],
  ["35 to <45", "0.25 to <0.50", "1 to <2"],
  ["45 to <55", "0.50 to 1.00", "2 to 3"],
  ["55 or more", "Above 1.00", "Above 3"],
];

export default function MethodGuide({ rulesRef }) {
  return (
    <section
      className="method"
      id="how-it-works"
      aria-labelledby="method-title"
    >
      <details className="risk-rules" ref={rulesRef}>
        <summary id="method-title">Risk rules and assumptions</summary>
        <div className="rules-body">
          <p>Each checkpoint uses the highest wind, rain, or snow risk band.</p>
          <div
            className="table-wrap"
            tabIndex="0"
            role="region"
            aria-label="Weather risk thresholds"
          >
            <table>
              <caption className="sr-only">
                Project weather risk thresholds
              </caption>
              <thead>
                <tr>
                  <th scope="col">Risk</th>
                  <th scope="col">Wind · mph</th>
                  <th scope="col">Rain · in/hr</th>
                  <th scope="col">Snow · in/hr</th>
                </tr>
              </thead>
              <tbody>
                {bands.map((band, index) => (
                  <tr key={index}>
                    <th scope="row">
                      <span className="risk-label">
                        <i style={{ background: riskColor(index) }} />
                        {riskNames[index]}
                      </span>
                    </th>
                    {band.map((value, column) => (
                      <td key={column}>{value}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            <strong>Load adjustments:</strong> wind from 35 to below 45 mph
            becomes Severe above 40,000 lb. Wind from 45 to below 55 mph becomes
            No Travel above 30,000 lb. Exactly 40,000 or 30,000 lb does not
            trigger that adjustment.
          </p>
          <p>
            Checkpoints split route miles with their neighbors. Routes rank by
            Severe miles, High miles, average risk, then drive time. No Travel
            routes are excluded.
          </p>
        </div>
      </details>
    </section>
  );
}
