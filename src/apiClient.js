const rawBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim() ?? "";
const apiBaseUrl = rawBaseUrl.replace(/\/$/, "");

export function hasApiBase() {
  return Boolean(apiBaseUrl);
}

async function request(path, options = {}) {
  if (!apiBaseUrl) return null;

  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = "";
    let code = "";
    try {
      const payload = await response.json();
      code = payload?.error?.code || payload?.code || "";
      detail = payload?.error?.message || payload?.message || JSON.stringify(payload);
    } catch {
      detail = await response.text();
    }
    const error = new Error(`API ${path} failed with ${response.status}${detail ? `: ${detail}` : ""}`);
    error.status = response.status;
    error.code = code;
    error.detail = detail;
    throw error;
  }

  const payload = await response.json();
  return payload?.data ?? payload;
}

export async function getApi(path) {
  return request(path);
}

export async function postApi(path, body) {
  return request(path, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export async function patchApi(path, body) {
  return request(path, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}
