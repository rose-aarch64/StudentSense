# Privacy policy

Last updated: 3 December 2026

StudentSense is a personal project, a fork of the open-source [SurfSense](https://github.com/MODSetter/SurfSense) desktop app. It is run by the GitHub user `rose-aarch64`. This policy covers this project's app and its optional Google Tasks feature.

Questions or requests: open an issue at <https://github.com/rose-aarch64/StudentSense/issues>.

## The short version

- The app runs on your own computer or server. It has no account and no server of mine.
- Your data stays on your machine. I do not receive it, store it or read it.
- The optional Google Tasks feature sends your to-do tasks to your own Google account and reads back what you add or tick there, and only when you turn it on.

## What the app keeps on your machine

Your documents, chats, to-do list and settings live in the app's data folder on the computer or server that runs it. The local database is not encrypted at rest. API keys and the Google sign-in described below are stored encrypted with a secret that belongs to your install, and a Docker install's sign-in password is stored as a salted hash. Keep the computer and its data folder safe as you would any personal files.

## What leaves your machine

Nothing leaves until you allow where it goes. Settings › Network lists every destination, and each one starts off. The app can check for updates and can send anonymous usage statistics, and both are off until you turn them on.

## The Google Tasks feature

This feature is optional and off until you set it up. It copies your to-do list into a Google Tasks list named SurfSense in your own Google account, so a Tasks widget on your phone can show it.

**How you sign in.** You create your own OAuth client in your own Google Cloud project and enter its client ID and secret in Settings › Google Tasks. You then sign in to Google in your browser and approve one permission: `https://www.googleapis.com/auth/tasks`, which lets the app see, create, edit and delete your Google tasks.

**What is stored on your machine.** The client ID, the client secret (encrypted), the refresh token Google gives back (encrypted), the id of the SurfSense list in Google, and a record that links each to-do to the Google task it became.

**What is sent to Google.** For each to-do: its title, due date, notes (its subject, its priority if it is not the default, and its description) and whether it is done. To find its own list, the app also reads the names of your Google task lists. It keeps only the id of the SurfSense list. The requests go only to `accounts.google.com`, `oauth2.googleapis.com` and `tasks.googleapis.com`.

**What is read back from Google.** The app reads the tasks in the SurfSense list: each task's title, due date, notes and whether it is done. It uses them to turn a task you add in Google Tasks into a to-do, and to mark a to-do done or not done when you tick or untick it there. It does not change an existing to-do's title, date or notes from Google. What it reads is kept only on your machine.

**What is not done with it.** Information from your Google account is used only to keep your to-do list and your Google Tasks list in step. It is not sent to me or to anyone else, not used for advertising, not used to train models, and not read by any person.

StudentSense's use and transfer of information received from Google APIs to any other app will adhere to the [Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy), including the Limited Use requirements.

**Stopping and deleting.**

- Settings › Google Tasks › **Disconnect** deletes the stored client, secret, sign-in and links from your machine. It leaves the SurfSense list and its tasks in Google, so delete that list in Google Tasks if you want them gone.
- You can also withdraw access at any time from your Google Account's third-party access page, <https://myaccount.google.com/permissions>.

## Other features

Features such as remote AI models, Canvas, reading web pages and plugins send data only to the hosts you allow in Settings › Network, and what each one sends is described in the [SurfSense privacy documentation](https://www.surfsense.com/docs/v2/privacy). Their data goes to those services, not to me.

## Changes

If this policy changes, the date above changes with it, and the history is in this file's commits in the repository.
