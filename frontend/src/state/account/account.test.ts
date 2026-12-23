import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ACCOUNT } from "./index";
import { doRequest } from "../shared";

const user = { identifier: "123", name: "Jane Doe", role: "organiser" };
const fetchMock = vi.fn<typeof fetch>();
const response = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), { status });

beforeEach(async () => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockResolvedValueOnce(response(204));
  await ACCOUNT.deleteSession();
  fetchMock.mockClear();
});

afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

describe("account actions", () => {
  it("registers a normalized account without creating a session", async () => {
    fetchMock.mockResolvedValueOnce(response(201, { data: user, status: 201 }));
    expect(
      await ACCOUNT.createUser({
        name: " Jane Doe ",
        email: " JANE@example.test ",
        password: " exact ",
        role: "organiser",
      }),
    ).toMatchObject({ data: user });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/users",
      expect.objectContaining({
        method: "POST",
        credentials: "same-origin",
        body: JSON.stringify({
          email: "jane@example.test",
          password: " exact ",
          name: "Jane Doe",
          role: "organiser",
        }),
      }),
    );
    expect(ACCOUNT.state.user.value).toBeNull();
  });

  it("validates account input before making requests", async () => {
    expect(
      await ACCOUNT.createUser({
        name: " ",
        email: "a@example.test",
        password: "x",
        role: "team_lead",
      }),
    ).toEqual({ error: "Name is required." });
    expect(
      await ACCOUNT.createSession({ email: "invalid", password: "x" }),
    ).toEqual({ error: "Enter a valid email address." });
    expect(
      await ACCOUNT.createSession({ email: "a@example.test", password: "" }),
    ).toEqual({ error: "Password is required." });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sets the session on sign-in, restores current data, and clears on sign-out", async () => {
    fetchMock.mockResolvedValueOnce(
      response(201, { data: { user }, status: 201 }),
    );
    expect(
      await ACCOUNT.createSession({
        email: "jane@example.test",
        password: "x",
      }),
    ).toEqual({ data: user });
    expect(ACCOUNT.state.user.value).toEqual(user);
    const lead = { ...user, role: "team_lead" };
    fetchMock.mockResolvedValueOnce(
      response(200, { data: { user: lead }, status: 200 }),
    );
    expect(await ACCOUNT.getSession()).toEqual({ data: lead });
    expect(ACCOUNT.state.user.value).toEqual(lead);
    fetchMock.mockResolvedValueOnce(response(204));
    expect(await ACCOUNT.deleteSession()).toMatchObject({ status: 204 });
    expect(ACCOUNT.state.user.value).toBeNull();
  });

  it("invalidates the session on an unauthorized protected request", async () => {
    fetchMock.mockResolvedValueOnce(
      response(200, { data: { user }, status: 200 }),
    );
    await ACCOUNT.getSession();
    fetchMock.mockResolvedValueOnce(
      response(401, { error: "Unauthorized", status: 401 }),
    );
    expect(await doRequest("/api/v1/me/teams")).toEqual({
      error: "Unauthorized",
      status: 401,
    });
    expect(ACCOUNT.state.user.value).toBeNull();
  });

  it("preserves the session on failed sign-out", async () => {
    fetchMock.mockResolvedValueOnce(
      response(200, { data: { user }, status: 200 }),
    );
    await ACCOUNT.getSession();
    fetchMock.mockRejectedValueOnce(new TypeError("network"));
    expect(await ACCOUNT.deleteSession()).toMatchObject({
      error: expect.any(String),
    });
    expect(ACCOUNT.state.user.value).toEqual(user);
  });

  it.each([401, 422, 429])(
    "returns sign-in failure status %s",
    async (status) => {
      fetchMock.mockResolvedValueOnce(
        response(status, { error: "Rejected", status }),
      );
      expect(
        await ACCOUNT.createSession({
          email: "jane@example.test",
          password: "x",
        }),
      ).toEqual({ error: "Rejected", status });
      expect(ACCOUNT.state.user.value).toBeNull();
    },
  );

  it("returns duplicate registration and malformed envelope failures", async () => {
    fetchMock.mockResolvedValueOnce(
      response(409, { error: "Duplicate email", status: 409 }),
    );
    expect(
      await ACCOUNT.createUser({
        name: "Jane",
        email: "jane@example.test",
        password: "x",
        role: "organiser",
      }),
    ).toEqual({ error: "Duplicate email", status: 409 });
    fetchMock.mockResolvedValueOnce(
      response(200, { data: { user }, status: 201 }),
    );
    expect(await ACCOUNT.getSession()).toMatchObject({
      error: expect.any(String),
      status: 200,
    });
  });
});
