import { API_BASE } from "../../config/api";
import { doRequest } from "../shared";
import type { Credentials, Registration, Session, User } from "./types";

const BASE = API_BASE;

/** Register an account without opening a session. */
export const backend_createUser = (body: Registration) =>
  doRequest<User>(BASE + "/users", { method: "POST", body, anonymous: true });

/** Establish the browser-managed session and return its user. */
export const backend_createSession = (body: Credentials) =>
  doRequest<Session>(BASE + "/sessions", {
    method: "POST",
    body,
    anonymous: true,
  });

/** Resolve the current session using the browser cookie. */
export const backend_getSession = () =>
  doRequest<Session>(BASE + "/sessions/current");

/** Expire the browser session cookie. */
export const backend_deleteSession = () =>
  doRequest<void>(BASE + "/sessions/current", {
    method: "DELETE",
    anonymous: true,
  });
