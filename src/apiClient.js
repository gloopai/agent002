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
    throw new Error(`API ${path} failed with ${response.status}`);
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
