export type Role = "organiser" | "team_lead";

export interface User {
  readonly identifier: string;
  readonly name: string;
  readonly role: Role;
}

export interface Credentials {
  email: string;
  password: string;
}

export interface Registration extends Credentials {
  name: string;
  role: Role;
}

export interface Session {
  user: User;
}
