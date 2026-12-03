// The column both PowerPoint viewers draw their slides in. It is capped to a
// readable width in the panel, and uncapped once the panel is full screen, where
// the slide renderer refits to the container's width by itself.
export const SLIDE_COLUMN = "mx-auto max-w-4xl py-6 [:fullscreen_&]:max-w-none"
