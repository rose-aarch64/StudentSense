import { Skeleton } from "@/components/ui/skeleton"
import { SettingsSection } from "@/features/settings/settings-section"
import { intl } from "@/i18n/intl"

import { ClientForm } from "./client-form"
import { ConnectedPanel } from "./connected-panel"
import { useGoogleConnection } from "./use-google-tasks"

/** Settings › Google Tasks: copy the to-do list into a Google Tasks list. */
export function GoogleTasksSettings() {
  const connection = useGoogleConnection(false).data

  return (
    <SettingsSection
      title={intl.formatMessage({
        id: "google_tasks_settings_title",
        defaultMessage: "Google Tasks",
      })}
      description={intl.formatMessage({
        id: "google_tasks_settings_body",
        defaultMessage:
          "Copies your to-do list to a Google Tasks list named SurfSense, so the Tasks widget on your phone can show it. Tasks you add or tick off in Google Tasks come back here too. Other changes you make in Google Tasks are not copied back.",
      })}
    >
      {connection === undefined ? (
        <Skeleton className="h-24 w-full" />
      ) : connection.connected ? (
        <ConnectedPanel status={connection} />
      ) : (
        <ClientForm redirectUri={connection.redirect_uri} />
      )}
    </SettingsSection>
  )
}
