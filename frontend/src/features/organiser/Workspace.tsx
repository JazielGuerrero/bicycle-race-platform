import { Button } from "@heroui/react/button";
import { Card } from "@heroui/react/card";
import { Typography } from "@heroui/react/typography";
import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";
import { organiserResource } from "../../state/organiser";
import { formatDate } from "../../state/editions";
import { useEditionRefresh } from "../editions/refresh";

const Workspace = () => {
  const resource = useRef(organiserResource()).current;
  const loading = useSignal(true);
  const error = useSignal("");
  const load = async () => {
    const results = await Promise.all([
      resource.loadEditions(),
      resource.loadPublic(),
    ]);
    error.value = results.find((result) => result.error)?.error ?? "";
    loading.value = false;
  };
  useEffect(() => {
    load();
  }, []);
  useEditionRefresh(resource.editions.value, load);
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Typography.Heading level={1} tabIndex={-1}>
          My Editions
        </Typography.Heading>
        <a href="/organiser/editions/new">New draft</a>
      </div>
      {loading.value ? (
        <p role="status">Loading Editions…</p>
      ) : error.value ? (
        <>
          <p role="alert">{error.value}</p>
          <Button onPress={load}>Retry</Button>
        </>
      ) : resource.editions.value.length === 0 ? (
        <p>No Editions yet. Create a private draft to get started.</p>
      ) : (
        resource.editions.value.map((edition) => (
          <Card key={edition.identifier} className="min-w-0 gap-2 p-4">
            <Typography.Heading level={2} className="wrap-anywhere">
              {edition.name} {edition.edition_year ?? ""}
            </Typography.Heading>
            <p>
              {edition.status} ·{" "}
              {edition.scheduled_start
                ? formatDate(edition.scheduled_start, edition.time_zone)
                : "Schedule not set"}
            </p>
            <div className="flex flex-wrap gap-4">
              <a href={"/organiser/editions/" + edition.identifier}>
                Manage {edition.name}
              </a>
              {resource.publicIds.value.includes(edition.identifier) && (
                <a href={"/editions/" + edition.identifier}>Public Edition</a>
              )}
            </div>
          </Card>
        ))
      )}
    </>
  );
};

export { Workspace };
