export async function api<T>(
  path: string,
  token = "",
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch("/api/v1/" + path, {
    method,
    headers: {
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(body ? { "Content-Type": "application/json" } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
    signal: AbortSignal.timeout(15000),
  });
  if (response.status === 204) return undefined as T;
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload)
    throw new Error(payload?.error?.message ?? "Local API unavailable");
  return payload;
}
export type Asset = {
  id: number;
  symbol: string;
  name: string;
  source: string;
  currency: string;
  kind: string;
  exchange_id: number;
};
export type Collection<T> = { items: T[]; next_offset: number | null };
