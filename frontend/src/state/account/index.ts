import {
  createSession,
  createUser,
  deleteSession,
  getSession,
  user,
} from "./state";

export const ACCOUNT = {
  state: { user },
  getSession,
  createUser,
  createSession,
  deleteSession,
} as const;
