import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  calendarResource,
  detailResource,
  downloadSetup,
  formatDate,
  type Edition,
} from "./index";

const edition: Edition = {
  identifier: "a",
  name: "Tour Sky",
  type: "one_day",
  status: "cancelled",
  race: { identifier: "race" },
  setup_document: {
    identifier: "pdf",
    filename: "setup.pdf",
    size_bytes: 100,
    media_type: "application/pdf",
    href: "/api/v1/editions/a/setup-document",
  },
};
const fetchMock = vi.fn<typeof fetch>();
const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status });

beforeEach(() => vi.stubGlobal("fetch", fetchMock));
afterEach(() => {
  vi.unstubAllGlobals();
  fetchMock.mockReset();
});

it("retains the server's public list and order, including cancelled Editions", async () => {
  const editions = [
    edition,
    { ...edition, identifier: "b", status: "planned" },
  ];
  fetchMock.mockResolvedValueOnce(json(200, { data: editions, status: 200 }));
  const resource = calendarResource();
  await resource.load();
  expect(resource.state.value).toEqual(editions);
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/v1/editions",
    expect.objectContaining({ method: "GET" }),
  );
});

it("clears a previous detail when the API denies access", async () => {
  fetchMock
    .mockResolvedValueOnce(json(200, { data: edition, status: 200 }))
    .mockResolvedValueOnce(
      json(404, { error: "Edition not found", status: 404 }),
    );
  const resource = detailResource(edition.identifier);
  await resource.load();
  expect(resource.state.value).toEqual(edition);
  expect(await resource.load()).toEqual({
    error: "Edition not found",
    status: 404,
  });
  expect(resource.state.value).toBeNull();
});

it("downloads PDF data and rejects inaccessible files", async () => {
  fetchMock
    .mockResolvedValueOnce(
      new Response("%PDF", { headers: { "Content-Type": "application/pdf" } }),
    )
    .mockResolvedValueOnce(
      json(404, { error: "Document unavailable", status: 404 }),
    );
  const result = await downloadSetup(edition);
  expect(await result.data?.text()).toBe("%PDF");
  expect(await downloadSetup(edition)).toEqual({
    error: "Document unavailable",
    status: 404,
  });
  expect(fetchMock).toHaveBeenCalledWith(edition.setup_document.href, {
    credentials: "same-origin",
  });
});

it("formats local schedules using the named time zone and deadlines in UTC", () => {
  const instant = "2027-07-20T07:00:00Z";
  expect(formatDate(instant, "Europe/Paris")).toContain("09:00 GMT+02:00");
  expect(formatDate(instant)).toContain("07:00 UTC");
});
