import { apiFetch, type PaginatedResponse } from "./api";

export async function fetchAllPages<T>(path: string): Promise<T[]> {
  const rows: T[] = [];
  const sep = path.includes("?") ? "&" : "?";
  for (let page = 1; ; page++) {
    const data = await apiFetch<PaginatedResponse<T>>(`${path}${sep}page=${page}`);
    rows.push(...(data.results || []));
    if (!data.next) return rows;
  }
}
