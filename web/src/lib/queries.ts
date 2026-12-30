import { QueryClient, keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useSession } from "@/stores/session";
import { ApiError, api } from "./api";
import type { City, Me, Options } from "./types";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      // Retrying helps with a network blip, not with a refusal.
      retry: (count, error) =>
        count < 2 && (!(error instanceof ApiError) || error.status === 0 || error.status >= 500),
    },
  },
});

/** The logged-in person as the backend sees them, including role and first page. */
export function useMe() {
  const userId = useSession((state) => state.userId);
  return useQuery({
    queryKey: ["me", userId],
    queryFn: ({ signal }) => api<Me>("/me", { signal }),
    enabled: Boolean(userId),
  });
}

const SAVED_CITIES = "cineverse-cities";

function savedCities(): City[] | undefined {
  try {
    return JSON.parse(localStorage.getItem(SAVED_CITIES) ?? "") as City[];
  } catch {
    return undefined;
  }
}

export function useCities() {
  return useQuery({
    queryKey: ["cities"],
    queryFn: async ({ signal }) => {
      const cities = await api<City[]>("/cities", { signal });
      localStorage.setItem(SAVED_CITIES, JSON.stringify(cities));
      return cities;
    },
    // Last visit's list, so the page can start loading its movies while this one is fetched.
    placeholderData: savedCities,
    staleTime: 60 * 60_000,
  });
}

/** The fixed lists for forms, such as genres and languages. */
export function useOptions() {
  return useQuery({
    queryKey: ["options"],
    queryFn: ({ signal }) => api<Options>("/options", { signal }),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

/** Reads one of the vendor's own pages of data. */
export function useVendorData<T>(path: string, enabled = true) {
  const userId = useSession((state) => state.userId);
  return useQuery({
    queryKey: ["vendor", userId, path],
    queryFn: ({ signal }) => api<T>(`/vendor${path}`, { signal }),
    enabled,
  });
}

interface Change {
  path: string;
  method: "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
}

/** Saves a vendor change, then refreshes everything the vendor can see. */
export function useVendorChange<T = void>(onDone?: (result: T) => void) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ path, ...options }: Change) => api<T>(`/vendor${path}`, options),
    onSuccess: async (result) => {
      await client.invalidateQueries({ queryKey: ["vendor"] });
      onDone?.(result);
    },
  });
}

/** Reads administrator pages. The old list stays on screen while a new page or filter loads. */
export function useAdminData<T>(path: string, keep = false) {
  return useQuery({
    queryKey: ["admin", path],
    queryFn: ({ signal }) => api<T>(`/admin${path}`, { signal }),
    placeholderData: keep ? keepPreviousData : undefined,
  });
}

/** Reads public data. Empty values are left out of the address. */
export function useBrowse<T>(path: string, params: Record<string, string | number | null | undefined> = {}, enabled = true) {
  const filled = Object.entries(params).filter(([, value]) => value !== "" && value != null);
  const query = new URLSearchParams(filled.map(([name, value]) => [name, String(value)])).toString();
  return useQuery({
    queryKey: ["browse", path, query],
    queryFn: ({ signal }) => api<T>(query ? `${path}?${query}` : path, { signal }),
    enabled,
    // Keeps the old results on screen while a filter or date changes, but not when the page does.
    placeholderData: (previous, last) => (last?.queryKey[1] === path ? keepPreviousData(previous) : undefined),
  });
}
