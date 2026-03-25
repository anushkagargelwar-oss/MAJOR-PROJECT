export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export async function apiGet<T>(path: string): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!r.ok) throw new Error(await r.text());
  return (await r.json()) as T;
}

export async function apiPostForm<T>(
  path: string,
  form: FormData
): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    body: form
  });
  if (!r.ok) throw new Error(await r.text());
  return (await r.json()) as T;
}

export async function apiPostJson<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!r.ok) throw new Error(await r.text());
  return (await r.json()) as T;
}

