import * as backend from "./_backend";
import { createState } from "../shared";
import type { Edition } from "../editions";

export interface Identity {
  identifier: string;
  name: string;
}
export interface Setup {
  name: string;
  edition_year: number | null;
  responsible_organiser_identifier: string | null;
  scheduled_start: string | null;
  scheduled_end: string | null;
  time_zone: string | null;
  route_text: string | null;
  min_teams: number | null;
  max_teams: number | null;
  min_riders_per_team: number | null;
  max_riders_per_team: number | null;
}
export const organiserResource = () => {
  const editions = createState<Edition[]>([]);
  const identities = createState<Identity[]>([]);
  const edition = createState<Edition | null>(null);
  const publicIds = createState<string[]>([]);
  const loadEditions = async () => {
    const result = await backend.backend_loadEditions();
    if (result.data) editions.updateState(() => result.data);
    return result;
  };
  const loadIdentities = async () => {
    const result = await backend.backend_loadIdentities();
    if (result.data) identities.updateState(() => result.data);
    return result;
  };
  const loadPublic = async () => {
    const result = await backend.backend_loadPublic();
    if (result.data)
      publicIds.updateState(() => result.data.map((item) => item.identifier));
    return result;
  };
  const createIdentity = async (name: string) => {
    const result = await backend.backend_createIdentity(name.trim());
    if (result.data) await loadIdentities();
    return result;
  };
  const createEdition = (name: string, file: File) => {
    const body = new FormData();
    body.append("name", name.trim());
    body.append("setup_document", file);
    return backend.backend_createEdition(body);
  };
  const loadEdition = async (id: string) => {
    const result = await backend.backend_loadEdition(id);
    if (
      result.data ||
      result.status === 403 ||
      result.status === 404 ||
      result.status === 401
    )
      edition.updateState(() => result.data ?? null);
    return result;
  };
  const patch = async (
    id: string,
    body: Partial<Setup> | { status: "planned" | "cancelled" },
  ) => {
    const result = await backend.backend_patch(id, body);
    if (result.data) edition.updateState(() => result.data);
    return result;
  };
  const replace = (id: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return backend.backend_replace(id, body);
  };
  return {
    editions: editions.state,
    identities: identities.state,
    edition: edition.state,
    publicIds: publicIds.state,
    loadEditions,
    loadIdentities,
    loadPublic,
    createIdentity,
    createEdition,
    loadEdition,
    patch,
    replace,
  };
};

export const pdfError = (file: File | null) =>
  !file || !file.size
    ? "Choose a nonempty PDF."
    : file.size > 10485760
      ? "PDF exceeds 10 MiB."
      : !file.name.toLowerCase().endsWith(".pdf")
        ? "Choose a PDF file."
        : "";

export const localTime = (instant: string, zone: string) => {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(instant));
  const part = (type: string) => parts.find((p) => p.type === type)?.value;
  return `${part("year")}-${part("month")}-${part("day")}T${part("hour")}:${part("minute")}:${part("second")}`;
};

// Test candidate offsets around the local date against the IANA zone.
export const scheduleOptions = (local: string, zone: string) => {
  if (!local || !zone) return [];
  const normalized = local.length === 16 ? local + ":00" : local;
  const wall = Date.parse(normalized + "Z");
  if (!Number.isFinite(wall)) return [];
  const offsets = new Set<number>();
  for (const hours of [-48, -24, 0, 24, 48]) {
    const sample = wall + hours * 3600000;
    offsets.add(
      (Date.parse(localTime(new Date(sample).toISOString(), zone) + "Z") -
        sample) /
        60000,
    );
  }
  return [...offsets]
    .filter(
      (offset) =>
        localTime(new Date(wall - offset * 60000).toISOString(), zone) ===
        normalized,
    )
    .map((offset) => {
      const absolute = Math.abs(offset);
      return (
        normalized +
        (offset < 0 ? "-" : "+") +
        String(Math.floor(absolute / 60)).padStart(2, "0") +
        ":" +
        String(absolute % 60).padStart(2, "0")
      );
    });
};

export const scheduleError = (start: string, end: string, zone: string) => {
  if (!start || !end) return "";
  if (Date.parse(end) === Date.parse(start)) {
    const time = localTime(start, zone).slice(11);
    return `Both times are ${time}. Enter a later end time on the same date.`;
  }
  if (Date.parse(end) <= Date.parse(start))
    return "Scheduled end must be later than scheduled start.";
  if (localTime(start, zone).slice(0, 10) !== localTime(end, zone).slice(0, 10))
    return "Scheduled start and end must fall on the same local calendar date.";
  return "";
};

export const publicationIssues = (edition: Edition, now = Date.now()) => {
  const missing = [
    [edition.edition_year, "Year"],
    [edition.responsible_organiser, "Responsible Organiser"],
    [
      edition.scheduled_start && edition.scheduled_end && edition.time_zone,
      "Schedule and time zone",
    ],
    [edition.race.route_text, "Route"],
    [edition.min_teams && edition.max_teams, "Team limits"],
    [
      edition.min_riders_per_team && edition.max_riders_per_team,
      "Rider limits",
    ],
    [edition.setup_document, "Setup PDF"],
  ]
    .filter(([value]) => !value)
    .map(([, label]) => String(label) + " missing");
  if (
    edition.registration_deadline &&
    now > Date.parse(edition.registration_deadline) - 7 * 86400000
  )
    missing.push("Publication cutoff has passed.");
  return missing;
};

/** Compare intended setup against the editor's last saved snapshot. */
export const changedSetup = (
  setup: Setup,
  saved: Edition | null,
): Partial<Setup> => {
  if (!saved) return setup;
  const baseline: Setup = {
    name: saved.name,
    edition_year: saved.edition_year ?? null,
    responsible_organiser_identifier:
      saved.responsible_organiser?.identifier ?? null,
    scheduled_start: saved.scheduled_start ?? null,
    scheduled_end: saved.scheduled_end ?? null,
    time_zone: saved.time_zone ?? null,
    route_text: saved.race.route_text ?? null,
    min_teams: saved.min_teams ?? null,
    max_teams: saved.max_teams ?? null,
    min_riders_per_team: saved.min_riders_per_team ?? null,
    max_riders_per_team: saved.max_riders_per_team ?? null,
  };
  return Object.fromEntries(
    Object.entries(setup).filter(([key, value]) => {
      const previous = baseline[key as keyof Setup];
      if (
        (key === "scheduled_start" || key === "scheduled_end") &&
        typeof value === "string" &&
        typeof previous === "string"
      ) {
        return (
          Date.parse(value) !== Date.parse(previous) ||
          setup.time_zone !== baseline.time_zone
        );
      }
      return value !== previous;
    }),
  );
};
