export const ROLE_LINKS = {
  organiser: [
    { href: "/organiser/editions", label: "My Editions" },
    { href: "/organiser/identities", label: "Organisers" },
  ],
  team_lead: [
    { href: "/lead/entries", label: "My entries" },
    { href: "/lead/teams", label: "Teams" },
    { href: "/lead/riders", label: "Riders" },
  ],
} as const;
