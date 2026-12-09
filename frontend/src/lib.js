export const riskNames = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const riskColors = [
  "#28866a",
  "#b08715",
  "#d56828",
  "#c74449",
  "#803d78",
];
export const routeColors = ["#3465d9", "#8a5ab5", "#138c91"];
export const riskColor = (risk) =>
  risk == null ? "#778492" : riskColors[risk];
export const riskName = (risk) => (risk == null ? "Unknown" : riskNames[risk]);
const pad = (number) => String(number).padStart(2, "0");

export function localInput(date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export const time = (value, zone) =>
  new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: zone,
    timeZoneName: "short",
  }).format(new Date(value));
export const miles = (value) =>
  value.toLocaleString(undefined, { maximumFractionDigits: 1 });
export function duration(seconds) {
  const minutes = Math.round(seconds / 60);
  return `${Math.floor(minutes / 60)}h ${pad(minutes % 60)}m`;
}

export async function api(url, config = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...config,
      signal: config.signal ?? AbortSignal.timeout(110000),
    });
  } catch (error) {
    if (error.name === "TimeoutError")
      throw new Error(
        "The request took too long. Try again, or use the example trip.",
      );
    throw new Error(
      "Could not reach the server. Check your connection and try again.",
    );
  }
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error(
      "The server could not complete this request. Refresh the page and try again.",
    );
  }
  if (!response.ok)
    throw new Error(
      data.error || "Request failed. Refresh the page and try again.",
    );
  return data;
}

export const csrfToken = () =>
  document.cookie
    .split("; ")
    .find((value) => value.startsWith("csrftoken="))
    ?.split("=")[1] ?? "";

export function exportCheckpoints(result, route) {
  const rows = [
    [
      "Mode",
      "Route",
      "Departure (UTC)",
      "Load (lb)",
      "Mile",
      "ETA (UTC)",
      "Risk",
      "Wind (mph)",
      "Gusts (mph)",
      "Rain (in/hr)",
      "Snow (in/hr)",
      "Rule triggered",
    ],
    ...route.points.map((point) => [
      result.scenario
        ? "RECORDED REPLAY"
        : result.demo
          ? "SIMULATED"
          : "Live forecast",
      route.id,
      result.departure,
      result.load,
      point.mile.toFixed(1),
      point.eta,
      riskName(point.risk),
      point.weather?.wind ?? "",
      point.weather?.gust ?? "",
      point.weather?.rain ?? "",
      point.weather?.snow ?? "",
      point.why ?? "",
    ]),
  ];
  const csv = rows
    .map((row) =>
      row.map((value) => `"${String(value).replaceAll('"', '""')}"`).join(","),
    )
    .join("\r\n");
  const url = URL.createObjectURL(
    new Blob(["\uFEFF", csv], { type: "text/csv;charset=utf-8;" }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = `haulweather-${result.demo ? "example" : "trip"}-route-${route.id}.csv`;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
