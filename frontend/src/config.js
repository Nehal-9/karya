const configuredApi = window.__KARYA_API_BASE__ || window.location.origin;

if (!configuredApi) {
  throw new Error("Karya API configuration is missing.");
}

let API_BASE_URL;
try {
  const parsedApi = new URL(configuredApi);
  if (!["http:", "https:"].includes(parsedApi.protocol)) throw new Error("unsupported protocol");
  API_BASE_URL = parsedApi.toString().replace(/\/$/, "");
} catch {
  throw new Error("Karya API configuration must be a valid http(s) URL.");
}

export { API_BASE_URL };
