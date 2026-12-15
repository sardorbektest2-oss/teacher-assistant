// Backend API klienti: xatolarni özbekça xabar bilan qaytaradi

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function detailText(data, status) {
  if (data && typeof data.detail === "string") return data.detail;
  if (status === 422) return "Kiritilgan ma'lumot notöğri.";
  return `Server xatosi (${status}).`;
}

/**
 * JSON sörov yuboradi.
 * @param {string} path `/api/...` manzil.
 * @param {{method?: string, body?: unknown}} [options]
 * @returns {Promise<any>} Javob JSON'i (204 bölsa null).
 */
export async function api(path, { method = "GET", body } = {}) {
  let response;
  try {
    response = await fetch(path, {
      method,
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Server bilan aloqa yöq. Ilova işlayaptimi?", 0);
  }
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(detailText(data, response.status), response.status);
  return data;
}

/** Query string yasaydi (böş qiymatlar taşlanadi). */
export function query(params) {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}
