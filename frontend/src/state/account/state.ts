import { createState, onUnauthorized, type Result } from "../shared";
import {
  backend_createSession,
  backend_createUser,
  backend_deleteSession,
  backend_getSession,
} from "./_backend";
import type { Credentials, Registration, User } from "./types";

const currentUser = createState<User | null>(null);
export const user = currentUser.state;

const clearSession = () => currentUser.updateState(() => null);
onUnauthorized(clearSession);

const normalizeCredentials = (credentials: Credentials) => ({
  email: credentials.email.trim().toLowerCase(),
  password: credentials.password,
});

const validateCredentials = (credentials: Credentials) => {
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(credentials.email))
    return "Enter a valid email address.";
  if (!credentials.password) return "Password is required.";
};

export const getSession = async (): Promise<Result<User>> => {
  const result = await backend_getSession();
  if (result.error !== undefined) {
    console.error("Session read failed", result.status);
    return result;
  }
  currentUser.updateState(() => result.data.user);
  return { data: result.data.user };
};

export const createUser = async (
  registration: Registration,
): Promise<Result<User>> => {
  const credentials = normalizeCredentials(registration);
  const name = registration.name.trim();
  const error = validateCredentials(credentials);
  if (!name) return { error: "Name is required." };
  if (error) return { error };
  if (registration.role !== "organiser" && registration.role !== "team_lead") {
    return { error: "Choose a role." };
  }
  const result = await backend_createUser({
    ...credentials,
    name,
    role: registration.role,
  });
  if (result.error !== undefined)
    console.error("Registration failed", result.status);
  return result;
};

export const createSession = async (
  input: Credentials,
): Promise<Result<User>> => {
  const credentials = normalizeCredentials(input);
  const error = validateCredentials(credentials);
  if (error) return { error };
  const result = await backend_createSession(credentials);
  if (result.error !== undefined) {
    console.error("Sign-in failed", result.status);
    return result;
  }
  currentUser.updateState(() => result.data.user);
  return { data: result.data.user };
};

export const deleteSession = async () => {
  const result = await backend_deleteSession();
  if (result.error !== undefined) {
    console.error("Sign-out failed", result.status);
    return result;
  }
  clearSession();
  return result;
};
