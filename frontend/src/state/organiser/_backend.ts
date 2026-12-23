import { API_BASE } from "../../config/api";
import { doRequest } from "../shared";
import type { Edition } from "../editions";
import type { Identity, Setup } from "./index";
const BASE = API_BASE;
const path = (id: string) => BASE + "/editions/" + encodeURIComponent(id);

/** Retrieve the current Organiser's Editions. */
export const backend_loadEditions = () =>
  doRequest<Edition[]>(BASE + "/me/editions");
/** Retrieve owned responsible identities. */
export const backend_loadIdentities = () =>
  doRequest<Identity[]>(BASE + "/me/organisers");
/** Retrieve the public projection to determine publication visibility. */
export const backend_loadPublic = () =>
  doRequest<Edition[]>(BASE + "/editions");
/** Create a responsible identity under the current account. */
export const backend_createIdentity = (name: string) =>
  doRequest<Identity>(BASE + "/organisers", { method: "POST", body: { name } });
/** Create a private draft with its required setup PDF. */
export const backend_createEdition = (body: FormData) =>
  doRequest<Edition>(BASE + "/editions", { method: "POST", body });
/** Retrieve current Edition setup and lifecycle. */
export const backend_loadEdition = (id: string) => doRequest<Edition>(path(id));
/** Submit a draft setup patch or a separate lifecycle transition. */
export const backend_patch = (
  id: string,
  body: Partial<Setup> | { status: "planned" | "cancelled" },
) => doRequest<Edition>(path(id), { method: "PATCH", body });
/** Replace the setup PDF on a draft. */
export const backend_replace = (id: string, body: FormData) =>
  doRequest<Edition["setup_document"]>(path(id) + "/setup-document", {
    method: "PUT",
    body,
  });
