import React, { useState } from "react";
import "./trip-form.css";

export const locations = [
  ["Origin", "City, ZIP, or coordinates"],
  ["Destination", "City, ZIP, or coordinates"],
];

function currentPosition() {
  return new Promise((resolve, reject) => {
    if (!("geolocation" in navigator)) {
      reject(new Error("Location is not supported by this browser."));
      return;
    }
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 300000,
    });
  });
}

const geoErrors = {
  1: "Location permission was denied. Type your origin instead.",
  2: "Your location is unavailable right now. Type your origin instead.",
  3: "Finding your location took too long. Try again or type your origin.",
};

export default function TripForm({
  query,
  pick,
  choices,
  departure,
  load,
  spacing,
  busy,
  onQuery,
  onPick,
  onSwap,
  onDeparture,
  onLoad,
  onSpacing,
  onSubmit,
}) {
  const [locating, setLocating] = useState(false);
  const [geoNote, setGeoNote] = useState("");

  async function useCurrentLocation() {
    if (locating) return;
    setGeoNote("");
    setLocating(true);
    try {
      const position = await currentPosition();
      const { latitude, longitude } = position.coords;
      if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) {
        throw new Error("Your location could not be read.");
      }
      if (Math.abs(latitude) > 85 || Math.abs(longitude) > 180) {
        throw new Error("Your location is outside the supported area.");
      }
      const label = `${latitude.toFixed(2)}, ${longitude.toFixed(2)}`;
      onQuery(0, label);
      onPick(0, { label, lat: latitude, lon: longitude });
    } catch (error) {
      setGeoNote(geoErrors[error.code] || error.message);
    } finally {
      setLocating(false);
    }
  }

  return (
    <aside className="sidebar trip-panel" aria-labelledby="trip-title">
      <h1 id="trip-title">Plan a trip</h1>
      <form
        onSubmit={(event) => onSubmit(event, false)}
        noValidate
        aria-label="Trip planner"
      >
        <fieldset disabled={busy} className="trip-fields">
          <legend className="sr-only">Trip details</legend>
          <div className="trip-stops">
            {locations.map(([label, placeholder], index) => (
              <div className="trip-stop" key={label}>
                <span className="trip-stop-marker" aria-hidden="true">
                  {index ? "B" : "A"}
                </span>
                <div className="trip-stop-entry">
                  <label htmlFor={`place-${index}`}>{label}</label>
                  <input
                    id={`place-${index}`}
                    value={query[index]}
                    onChange={(event) => onQuery(index, event.target.value)}
                    placeholder={placeholder}
                    maxLength={100}
                    autoComplete="off"
                    aria-describedby="location-help"
                  />
                  {choices[index].length > 0 && (
                    <select
                      aria-label={`Confirm ${label.toLowerCase()}`}
                      value={pick[index] ? JSON.stringify(pick[index]) : ""}
                      onChange={(event) =>
                        onPick(
                          index,
                          event.target.value
                            ? JSON.parse(event.target.value)
                            : null,
                        )
                      }
                    >
                      <option value="">Select the matching location</option>
                      {choices[index].map((place) => (
                        <option
                          key={`${place.lat},${place.lon}`}
                          value={JSON.stringify(place)}
                        >
                          {place.label}
                        </option>
                      ))}
                    </select>
                  )}
                </div>
              </div>
            ))}
          </div>
          <span className="sr-only" id="location-help">
            Enter a city, postal code, or coordinates.
          </span>
          <div className="trip-location-tools">
            <button
              type="button"
              className="trip-link"
              onClick={useCurrentLocation}
              disabled={locating}
            >
              {locating ? "Locating…" : "Use current location"}
            </button>
            <button
              className="trip-link"
              type="button"
              onClick={onSwap}
              aria-label="Swap origin and destination"
            >
              Swap
            </button>
          </div>
          {geoNote && (
            <p className="trip-hint" role="status">
              {geoNote}
            </p>
          )}

          <div className="trip-settings">
            <div className="trip-setting">
              <div className="trip-setting-label">
                <label htmlFor="departure">Departure</label>
                <span id="departure-zone">Origin local time</span>
              </div>
              <input
                className="trip-input"
                id="departure"
                type="datetime-local"
                value={departure}
                onChange={(event) => onDeparture(event.target.value)}
                aria-describedby="departure-zone departure-help"
              />
              <p id="departure-help" className="trip-hint">
                Leave blank to depart in one hour.
              </p>
            </div>
            <div className="trip-setting">
              <div className="trip-setting-label">
                <label htmlFor="weight">Cargo weight</label>
              </div>
              <div className="trip-weight">
                <input
                  className="trip-input"
                  id="weight"
                  type="number"
                  min="1"
                  max="50000"
                  step="1"
                  inputMode="numeric"
                  value={load}
                  onChange={(event) => onLoad(event.target.value)}
                  aria-describedby="load-help"
                />
                <span aria-hidden="true">lb</span>
              </div>
              <p id="load-help" className="trip-hint">
                Up to 50,000 lb
              </p>
            </div>
            <div className="trip-setting">
              <div className="trip-setting-label" id="spacing-label">
                Checkpoint spacing
              </div>
              <div
                className="trip-spacing"
                role="group"
                aria-labelledby="spacing-label"
              >
                {[null, 10, 25, 50].map((value) => (
                  <button
                    type="button"
                    key={value ?? "auto"}
                    aria-pressed={spacing === value}
                    onClick={() => onSpacing(value)}
                  >
                    {value ? value + " mi" : "Auto"}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <button type="submit" className="trip-submit">
            {busy ? "Comparing routes…" : "Compare routes"}
          </button>
          <div className="trip-examples" role="group" aria-label="Sample trips">
            <button
              className="trip-link"
              type="button"
              onClick={(event) => onSubmit(event, true)}
              aria-label="Try example trip"
            >
              Example trip
            </button>
            <button
              className="trip-link"
              type="button"
              onClick={(event) => onSubmit(event, true, "storm")}
            >
              Storm replay
            </button>
            <button
              className="trip-link"
              type="button"
              onClick={(event) => onSubmit(event, true, "closure")}
            >
              Closure replay
            </button>
          </div>
        </fieldset>
      </form>
    </aside>
  );
}
