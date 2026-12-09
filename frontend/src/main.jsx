import React, { Component, useEffect, useRef, useState } from "react";
import "./style.css";
import { createRoot } from "react-dom/client";
import { MapView } from "./map";
import { api, csrfToken, time } from "./lib";
import TripForm, { locations } from "./components/TripForm";
import ForecastControls from "./components/ForecastControls";
import RouteComparison from "./components/RouteComparison";
import MethodGuide from "./components/MethodGuide";

class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error) {
    console.error("HaulWeather crashed:", error);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="message" role="alert">
          <strong>Something went wrong.</strong>
          <span>
            The planner hit an unexpected error. Your last comparison is gone;
            reload to start again.
          </span>
          <button
            type="button"
            className="secondary"
            onClick={() => window.location.reload()}
          >
            Reload the planner
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

function App() {
  const [query, setQuery] = useState(["", ""]);
  const [pick, setPick] = useState([null, null]);
  const [choices, setChoices] = useState([[], []]);
  const [departure, setDeparture] = useState("");
  const [cells, setCells] = useState([]);
  const [heatStatus, setHeatStatus] = useState("");
  const [waking, setWaking] = useState(false);
  const [load, setLoad] = useState("42000");
  const [spacing, setSpacing] = useState(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState("");
  const [note, setNote] = useState("");
  const [result, setResult] = useState(null);
  const [selected, setSelected] = useState(1);
  const [hour, setHour] = useState(0);
  const [heat, setHeat] = useState(true);
  const errorRef = useRef(null);
  const rulesRef = useRef(null);
  const mapTitle = useRef(null);
  const requestInFlight = useRef(false);
  const patch = (setter, index, value) =>
    setter((previous) =>
      previous.map((old, position) => (position === index ? value : old)),
    );

  useEffect(() => {
    if (note) errorRef.current?.focus();
  }, [note]);

  function changeQuery(index, value) {
    patch(setQuery, index, value);
    patch(setPick, index, null);
    patch(setChoices, index, []);
  }

  function swapLocations() {
    setQuery((previous) => [...previous].reverse());
    setPick((previous) => [...previous].reverse());
    setChoices((previous) => [...previous].reverse());
  }

  useEffect(() => {
    const scenario = new URLSearchParams(window.location.search).get(
      "scenario",
    );
    if (["storm", "closure"].includes(scenario)) submit(null, true, scenario);
  }, []);
  useEffect(() => {
    if (!busy) {
      setWaking(false);
      return;
    }
    const timer = setTimeout(() => setWaking(true), 4000);
    return () => clearTimeout(timer);
  }, [busy]);
  useEffect(() => {
    if (!result) return;
    let current = true;
    setHeatStatus("Loading corridor forecasts…");
    api("/api/heat/" + result.heatId + "/")
      .then((data) => {
        if (current) {
          setCells(data.cells);
          setHeatStatus("");
        }
      })
      .catch((error) => {
        if (current) setHeatStatus(error.message);
      });
    return () => {
      current = false;
    };
  }, [result]);
  async function submit(event, demo, scenario = null, resample = null) {
    event?.preventDefault();
    if (requestInFlight.current) return;
    setNote("");
    if (
      load.trim() === "" ||
      !Number.isFinite(Number(load)) ||
      Number(load) <= 0 ||
      Number(load) > 50000
    ) {
      setNote("Enter a load above 0 and at most 50,000 lb.");
      return;
    }
    if (!resample && !demo && query.some((value) => value.trim().length < 2)) {
      setNote(
        "Enter both an origin and a destination, or try the example trip.",
      );
      return;
    }
    requestInFlight.current = true;
    setBusy(true);
    setProgress(
      demo ? "Preparing the example trip…" : "Finding your locations…",
    );
    try {
      const matches =
        demo || resample
          ? [null, null]
          : await Promise.all(
              query.map(async (value, index) => {
                if (pick[index]) return pick[index];
                const data = await api(
                  `/api/places/?q=${encodeURIComponent(value.trim())}`,
                );
                if (!data.places.length)
                  throw new Error(
                    `No ${locations[index][0].toLowerCase()} found. Try the city with its full state or country name, or use latitude, longitude.`,
                  );
                if (data.places.length === 1) {
                  patch(setPick, index, data.places[0]);
                  return data.places[0];
                }
                patch(setChoices, index, data.places);
                return null;
              }),
            );
      if (!resample && !demo && matches.some((value) => !value)) {
        setNote(
          "Choose the matching location in each list, then compare routes again.",
        );
        return;
      }
      setProgress(
        demo
          ? scenario
            ? "Reading the recorded forecast…"
            : "Comparing simulated weather…"
          : "Comparing road routes and arrival-time forecasts…",
      );
      if (!csrfToken()) await api("/api/csrf/");
      const data = await api("/api/plan/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": csrfToken(),
        },
        body: JSON.stringify({
          ...(resample
            ? { departure: result.departure, routeSet: result.routeSet }
            : departure
              ? { departureLocal: departure }
              : { leaveInOneHour: true }),
          origin: matches[0],
          destination: matches[1],
          load: resample ? result.load : Number(load),
          spacing: resample ? resample.spacing : spacing,
          scenario,
          demo,
        }),
      });
      setCells([]);
      setResult({
        ...data,
        origin: resample
          ? result.origin
          : scenario === "closure"
            ? "Foothills, CO"
            : demo
              ? "Denver, CO"
              : matches[0].label,
        destination: resample
          ? result.destination
          : demo
            ? "Cheyenne, WY"
            : matches[1].label,
      });
      setSelected(data.recommended ?? data.leastBad ?? data.routes[0].id);
      setHour(0);
      if (!resample && window.matchMedia("(max-width: 800px)").matches) {
        requestAnimationFrame(() => {
          mapTitle.current?.focus({ preventScroll: true });
          mapTitle.current?.scrollIntoView({ block: "start" });
        });
      }
    } catch (error) {
      setNote(error.message);
    } finally {
      setBusy(false);
      requestInFlight.current = false;
    }
  }

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to trip planner
      </a>
      <header className="top">
        <div className="top-inner">
          <a className="brand" href="#main" aria-label="HaulWeather">
            <strong>Haul</strong>Weather
          </a>
          <nav aria-label="Main navigation">
            <a className="planner-nav" href="#main" aria-current="page">
              Route planner
            </a>
            <a
              href="#how-it-works"
              onClick={() => {
                if (rulesRef.current) rulesRef.current.open = true;
              }}
            >
              Risk guide
            </a>
          </nav>
        </div>
      </header>
      <main className="shell" id="main" tabIndex="-1">
        <section
          className="editorial-intro"
          aria-label="Weather aware route planning"
        >
          <p>WEATHER-AWARE ROUTE PLANNING</p>
          <h1>
            Take the road with <em>clearer skies.</em>
          </h1>
        </section>
        {note && (
          <div className="message" role="alert" tabIndex="-1" ref={errorRef}>
            <span>{note}</span>
            {result && (
              <span className="fine">
                The previous comparison is still shown below.
              </span>
            )}
          </div>
        )}
        <div className="layout">
          <TripForm
            {...{ query, pick, choices, departure, load, spacing, busy }}
            onQuery={changeQuery}
            onPick={(index, value) => patch(setPick, index, value)}
            onSwap={swapLocations}
            onDeparture={setDeparture}
            onLoad={setLoad}
            onSpacing={(v) => {
              setSpacing(v);
              if (result)
                submit(null, result.demo, result.scenario, { spacing: v });
            }}
            onSubmit={submit}
          />
          <section
            className="map-panel"
            aria-labelledby="map-title"
            aria-busy={busy}
          >
            <div className="map-heading">
              <h2 id="map-title" ref={mapTitle} tabIndex="-1">
                {result
                  ? `${result.origin} → ${result.destination}`
                  : "Route map"}
              </h2>
              {result && (
                <span className="forecast-source">
                  {result.demo
                    ? result.scenario
                      ? result.scenario === "closure"
                        ? "Closure replay · April 2024"
                        : "Storm replay · April 2024"
                      : "Simulated data"
                    : "Live forecast"}
                </span>
              )}
            </div>
            <div className="map-frame">
              <MapView
                {...{ result, selected, hour, heat, cells }}
                time={(value) => time(value, result.zone)}
                onSelect={setSelected}
              />
              {busy && (
                <div className="map-loading" role="status">
                  <span className="spinner" aria-hidden="true" />
                  <strong>
                    {waking ? "Still preparing your routes…" : progress}
                  </strong>
                </div>
              )}
              {result && (
                <div className="map-key">
                  {result.routes.map((route) => (
                    <button
                      type="button"
                      key={route.id}
                      aria-pressed={selected === route.id}
                      onClick={() => setSelected(route.id)}
                    >
                      Route {route.id}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <ForecastControls
              {...{ result, selected, hour, heat, cells, heatStatus }}
              onHour={setHour}
              onHeat={setHeat}
            />
          </section>
        </div>
        {result?.coverageNote && (
          <div className="message" role="status">
            <strong>Forecast window notice.</strong>
            <span>{result.coverageNote}</span>
          </div>
        )}
        {result && (
          <div className="results" aria-label="Latest completed comparison">
            <div
              className={`outcome ${result.recommended ? "yes" : "no"}`}
              role="status"
            >
              <div>
                <h2>
                  {result.recommended
                    ? `Route ${result.recommended} recommended`
                    : result.leastBad
                      ? "No safe route at this departure time"
                      : "Forecast coverage is incomplete."}
                </h2>
                <p>
                  {result.recommended
                    ? result.routes.find((r) => r.id === result.recommended)
                        ?.reason
                    : result.leastBad
                      ? "Route " +
                        result.leastBad +
                        " has the least No Travel exposure among fully covered options."
                      : "No recommendation is available until the arrival forecasts are complete."}
                </p>
              </div>
              <button
                type="button"
                className="secondary print-button"
                onClick={() => window.print()}
              >
                Print
              </button>
            </div>
            <div className="result-context">
              <span>
                Depart <strong>{time(result.departure, result.zone)}</strong>
              </span>
              <span>
                <strong>{result.load.toLocaleString()} lb</strong> load
              </span>
              <span>
                Every <strong>{result.spacing} mi</strong>
              </span>
            </div>
            <RouteComparison
              key={
                result.departure + result.origin + result.load + result.spacing
              }
              {...{ result, selected }}
              onSelect={setSelected}
            />
          </div>
        )}
        <MethodGuide rulesRef={rulesRef} />
        <footer>
          <p className="planning-note">
            Check truck restrictions and current road conditions before
            departure.
          </p>
          <span>
            Routes by{" "}
            <a
              href="https://project-osrm.org/"
              target="_blank"
              rel="noreferrer"
            >
              OSRM
            </a>{" "}
            /{" "}
            <a
              href="https://www.openstreetmap.org/copyright"
              target="_blank"
              rel="noreferrer"
            >
              OpenStreetMap
            </a>
            <span className="footer-divider">·</span>Weather by{" "}
            <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">
              Open-Meteo
            </a>
          </span>
        </footer>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")).render(
  <ErrorBoundary>
    <App />
  </ErrorBoundary>,
);
