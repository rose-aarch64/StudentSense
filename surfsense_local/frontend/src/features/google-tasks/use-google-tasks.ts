import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { openSignInPage } from "@/features/plugins/sign-in/use-plugin-sign-in"

import {
  disconnectGoogle,
  readConnection,
  saveClient,
  setAutoPush,
  startSignIn,
  syncNow,
  type ClientInput,
} from "./api"

export const googleConnectionKey = ["google-tasks", "connection"] as const

/** The connection; `pollMs` reloads it while a sign-in finishes in the browser. */
export function useGoogleConnection(pollMs: number | false) {
  return useQuery({
    queryKey: googleConnectionKey,
    queryFn: ({ signal }) => readConnection(signal),
    refetchInterval: pollMs,
  })
}

// Every mutation function is wrapped: Query passes its own context as a second
// argument, which a bare API function would take for its AbortSignal.

export function useSaveClient() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (input: ClientInput) => saveClient(input),
    onSuccess: (status) => client.setQueryData(googleConnectionKey, status),
  })
}

export function useSignIn(onOpened: () => void) {
  return useMutation({
    mutationFn: () => startSignIn(),
    onSuccess: (url) => {
      openSignInPage(url)
      onOpened()
    },
  })
}

export function useSyncNow() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => syncNow(),
    // A pass records when it last worked, or why it did not.
    onSuccess: () =>
      client.invalidateQueries({ queryKey: googleConnectionKey }),
  })
}

export function useSetAutoPush() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (enabled: boolean) => setAutoPush(enabled),
    onSuccess: (status) => client.setQueryData(googleConnectionKey, status),
  })
}

export function useDisconnect() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => disconnectGoogle(),
    onSuccess: () =>
      client.invalidateQueries({ queryKey: googleConnectionKey }),
  })
}
