import { API_BASE } from "../../config/api";
import { createState, doRequest, type Result } from "../shared";

export type EditionStatus =
  | "draft"
  | "planned"
  | "confirmed"
  | "completed"
  | "cancelled";

export interface Edition {
  identifier: string;
  name: string;
  owner_user_identifier?: string;
  type: "one_day";
  status: EditionStatus;
  edition_year?: number;
  responsible_organiser?: { identifier: string; name: string };
  scheduled_start?: string;
  scheduled_end?: string;
  time_zone?: string;
  registration_deadline?: string;
  min_teams?: number;
  max_teams?: number;
  min_riders_per_team?: number;
  max_riders_per_team?: number;
  race: { identifier: string; route_text?: string };
  setup_document: {
    identifier: string;
    filename: string;
    size_bytes: number;
    media_type: "application/pdf";
    href: string;
  };
}

const createEditionResource = <T>(path: string) => {
  const { state, updateState } = createState<T | null>(null);
  let pending: Promise<Result<T>> | undefined;
  const load = () => {
    if (!pending) {
      pending = doRequest<T>(API_BASE + path, { anonymous: true }).then(
        (result) => {
          updateState(() => result.data ?? null);
          pending = undefined;
          return result;
        },
      );
    }
    return pending;
  };
  return { state, load };
};

export const calendarResource = () =>
  createEditionResource<Edition[]>("/editions");
export const detailResource = (identifier: string) =>
  createEditionResource<Edition>("/editions/" + encodeURIComponent(identifier));

export const formatDate = (instant: string | undefined, zone = "UTC") =>
  instant
    ? new Intl.DateTimeFormat("en-GB", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        timeZoneName: zone === "UTC" ? "short" : "longOffset",
        timeZone: zone,
      }).format(new Date(instant))
    : "Not set";

export const lifecycleLabel = (status: EditionStatus) =>
  ({
    draft: "Draft",
    planned: "Registration open",
    confirmed: "Registration closed",
    completed: "Results published",
    cancelled: "Cancelled",
  })[status];

export const downloadSetup = async (
  edition: Edition,
): Promise<Result<Blob>> => {
  const path =
    API_BASE +
    "/editions/" +
    encodeURIComponent(edition.identifier) +
    "/setup-document";
  if (edition.setup_document.href !== path)
    return { error: "Setup document unavailable." };
  try {
    const response = await fetch(path, { credentials: "same-origin" });
    if (!response.ok) {
      const envelope = await response.json();
      return {
        error:
          typeof envelope.error === "string"
            ? envelope.error
            : "Download failed.",
        status: response.status,
      };
    }
    if (
      response.headers.get("content-type")?.split(";")[0] !== "application/pdf"
    )
      return { error: "Unexpected document format." };
    return { data: await response.blob() };
  } catch {
    return { error: "Unable to download the setup PDF. Please try again." };
  }
};
