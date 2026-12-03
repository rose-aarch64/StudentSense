import { ApiError } from "@/lib/api"
import { intl } from "@/i18n/intl"

/** What went wrong talking to Google, in the user's words. */
export function googleErrorText(error: unknown): string {
  return googleCodeText(error instanceof ApiError ? error.code : null)
}

/** The same words for an error code the backend recorded, such as a failed copy. */
export function googleCodeText(code: string | null): string {
  switch (code) {
    case "google_token_refused":
      return intl.formatMessage({
        id: "google_tasks_failure_token_refused_error",
        defaultMessage:
          "Google no longer accepts the sign-in. If your OAuth app is in Testing, Google signs you out every 7 days: publish the app, then sign in again.",
      })
    case "google_api_disabled":
      return intl.formatMessage({
        id: "google_tasks_failure_api_disabled_error",
        defaultMessage:
          "The Google Tasks API is not turned on for your Google Cloud project. Turn it on there, then try again.",
      })
    case "google_token_unreadable":
      return intl.formatMessage({
        id: "google_tasks_failure_token_unreadable_error",
        defaultMessage:
          "The saved sign-in cannot be read on this computer. Disconnect and sign in again.",
      })
    case "google_unreachable":
      return intl.formatMessage({
        id: "google_tasks_failure_unreachable_error",
        defaultMessage: "Google could not be reached.",
      })
    case "google_rate_limited":
      return intl.formatMessage({
        id: "google_tasks_failure_rate_limited_error",
        defaultMessage:
          "Google asked SurfSense to slow down. It will try again later.",
      })
    case "egress_disabled":
      return intl.formatMessage({
        id: "google_tasks_failure_egress_disabled_error",
        defaultMessage: "Google is switched off in Settings › Network.",
      })
    case "google_client_missing":
      return intl.formatMessage({
        id: "google_tasks_failure_client_missing_error",
        defaultMessage: "Save your OAuth client first.",
      })
    case "google_tasks_busy":
      return intl.formatMessage({
        id: "google_tasks_failure_busy_error",
        defaultMessage: "A copy is already running. Try again in a moment.",
      })
    default:
      return intl.formatMessage({
        id: "google_tasks_failure_generic_error",
        defaultMessage: "Something went wrong talking to Google.",
      })
  }
}
