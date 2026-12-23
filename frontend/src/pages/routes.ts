import type { Role } from "../state/account/types";
import { ROLE_LINKS } from "../config/routes";

export const roleHome = (role: Role) => ROLE_LINKS[role][0].href;

const protectedRoutes = [
  {
    pattern: /^\/organiser\/editions(?:\/(?:new|[^/]+))?$/,
    role: "organiser",
    title: "My Editions",
  },
  {
    pattern: /^\/organiser\/identities$/,
    role: "organiser",
    title: "Organisers",
  },
  {
    pattern: /^\/lead\/entries(?:\/[^/]+)?$/,
    role: "team_lead",
    title: "My entries",
  },
  { pattern: /^\/lead\/teams(?:\/[^/]+)?$/, role: "team_lead", title: "Teams" },
  {
    pattern: /^\/lead\/riders(?:\/[^/]+)?$/,
    role: "team_lead",
    title: "Riders",
  },
  {
    pattern: /^\/editions\/[^/]+\/register$/,
    role: "team_lead",
    title: "Register a Team",
  },
] as const;

export const protectedRoute = (path: string) =>
  protectedRoutes.find((route) => route.pattern.test(path));

export const returnDestination = (target: string | undefined, role: Role) => {
  if (target && protectedRoute(target)?.role === role) return target;
  return roleHome(role);
};
