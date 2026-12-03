import { useQuery } from "@tanstack/react-query"

import { getTodayWorkspace } from "./api"

/** Today's hidden workspace, asked for only once the page is opened. */
export function useTodayWorkspace(enabled: boolean) {
  return useQuery({
    queryKey: ["today", "workspace"],
    queryFn: ({ signal }) => getTodayWorkspace(signal),
    enabled,
    // The id never changes once made.
    staleTime: Infinity,
  })
}
