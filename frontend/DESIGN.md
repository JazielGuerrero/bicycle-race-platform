# WorkDock UI

HeroUI v3 is the application’s general-purpose component library. Use components directly from `@heroui/react/<component>` entry points; avoid custom primitive wrappers.

## Theme

- Import Tailwind CSS v4 before `@heroui/styles` in `src/style.css`.
- Use the default HeroUI theme, with the requested compact radius scale and distinct field backgrounds; keep its palette, typeface, and focus styles.

- The root `data-theme` follows the system light/dark preference, including changes while the app is open. Keep overlay portals under the same document theme.
- Use HeroUI semantic colors: `background`, `foreground`, `surface`, `surface-secondary`, `muted`, `border`, `accent`, `success`, `warning`, and `danger`.
- Charts use these same CSS variables so they adapt to the active theme.

## Components

- Use HeroUI Typography for text and headings, and Label for form labels. Preserve semantic heading levels and label associations.

- Compose HeroUI Select, Dropdown, Modal, Tabs, Card, Table, ProgressBar, Checkbox, Avatar, and Toast using their documented anatomy.
- Let the library own control appearance, keyboard interaction, focus indicators, and overlay behavior. Use Tailwind for application layout and responsive sizing.

- Keep UI state in Preact Signals in the owning feature/page. Keep domain logic and backend calls independent of UI.

- Retain custom components only for application-specific behavior or unsupported functionality, such as interactive d3 charts and the assistant conversation runtime. Compose their ordinary controls from HeroUI.
- Preserve existing navigation, form validation, loading/error states, and action behavior.
