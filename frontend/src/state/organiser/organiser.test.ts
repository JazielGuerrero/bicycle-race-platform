import { describe, expect, it, vi } from "vitest";
import {
  organiserResource,
  publicationIssues,
  scheduleError,
  scheduleOptions,
} from "./index";
import type { Edition } from "../editions";

describe("Edition setup", () => {
  it("rejects nonexistent local times and exposes both fall-back offsets", () => {
    expect(scheduleOptions("2027-03-28T02:30", "Europe/Paris")).toEqual([]);
    expect(scheduleOptions("2027-10-31T02:30", "Europe/Paris").sort()).toEqual([
      "2027-10-31T02:30:00+01:00",
      "2027-10-31T02:30:00+02:00",
    ]);
    expect(scheduleOptions("2027-07-20T09:00", "Europe/Paris")).toEqual([
      "2027-07-20T09:00:00+02:00",
    ]);
  });
  it("validates the elapsed time and local date independently", () => {
    const zone = "America/Santo_Domingo";
    const start = "2027-07-20T22:00:00Z";
    expect(scheduleError(start, "2027-07-21T02:00:00Z", zone)).toBe("");
    expect(scheduleError(start, "2027-07-21T04:00:00Z", zone)).toBe(
      "Scheduled start and end must fall on the same local calendar date.",
    );
    expect(scheduleError(start, start, zone)).toBe(
      "Both times are 18:00:00. Enter a later end time on the same date.",
    );
    expect(scheduleError(start, "2027-07-20T21:00:00Z", zone)).toBe(
      "Scheduled end must be later than scheduled start.",
    );
    expect(scheduleError(start, "", zone)).toBe("");
  });
  it("permits publication at exactly seven days before the deadline", () => {
    const edition = {
      edition_year: 2027,
      responsible_organiser: { identifier: "o", name: "Organiser" },
      scheduled_start: "2027-07-20T07:00:00Z",
      scheduled_end: "2027-07-20T16:00:00Z",
      time_zone: "Europe/Paris",
      registration_deadline: "2027-07-06T00:00:00Z",
      race: { identifier: "r", route_text: "Sky Square" },
      min_teams: 1,
      max_teams: 2,
      min_riders_per_team: 1,
      max_riders_per_team: 2,
      setup_document: { identifier: "d" },
    } as Edition;
    const cutoff = Date.parse("2027-06-29T00:00:00Z");
    expect(publicationIssues(edition, cutoff)).toEqual([]);
    expect(publicationIssues(edition, cutoff + 1)).toContain(
      "Publication cutoff has passed.",
    );
  });
  it("uses exact multipart part names and a separate merge-patch transition", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(
        new Response(
          JSON.stringify({ status: 200, data: { identifier: "e" } }),
          { status: 200 },
        ),
      );
    try {
      const resource = organiserResource();
      const pdf = new File(["%PDF-1.4"], "setup.pdf", {
        type: "application/pdf",
      });
      await resource.createEdition(" Tour ", pdf);
      const create = fetchMock.mock.calls[0][1];
      expect(create?.headers).toBeUndefined();
      expect((create?.body as FormData).get("name")).toBe("Tour");
      expect((create?.body as FormData).get("setup_document")).toEqual(pdf);
      fetchMock.mockResolvedValue(
        new Response(
          JSON.stringify({ status: 200, data: { identifier: "e" } }),
          { status: 200 },
        ),
      );
      await resource.replace("e", pdf);
      expect(
        (fetchMock.mock.calls[1][1]?.body as FormData).get("file"),
      ).toEqual(pdf);
      fetchMock.mockResolvedValue(
        new Response(
          JSON.stringify({ status: 200, data: { identifier: "e" } }),
          { status: 200 },
        ),
      );
      await resource.patch("e", { status: "planned" });
      expect(fetchMock.mock.calls[2][1]?.body).toBe('{"status":"planned"}');
      expect(fetchMock.mock.calls[2][1]?.headers).toEqual({
        "Content-Type": "application/merge-patch+json",
      });
    } finally {
      fetchMock.mockRestore();
    }
  });
});
