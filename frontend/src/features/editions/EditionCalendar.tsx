import { Button } from "@heroui/react/button";
import { Card } from "@heroui/react/card";
import { Chip } from "@heroui/react/chip";
import { Label } from "@heroui/react/label";
import { ListBox } from "@heroui/react/list-box";
import { Select } from "@heroui/react/select";
import { Skeleton } from "@heroui/react/skeleton";
import { Typography } from "@heroui/react/typography";
import { useSignal, useComputed } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";
import { useEditionRefresh } from "./refresh";
import {
  calendarResource,
  formatDate,
  lifecycleLabel,
  type EditionStatus,
} from "../../state/editions";

const EditionCalendar = () => {
  const resource = useRef(calendarResource()).current;
  const loading = useSignal(true);
  const error = useSignal("");
  const filter = useSignal<EditionStatus | "all">("all");
  const visible = useComputed(
    () =>
      resource.state.value?.filter(
        (edition) => filter.value === "all" || edition.status === filter.value,
      ) ?? [],
  );
  const load = async () => {
    loading.value = !resource.state.value;
    error.value = "";
    const result = await resource.load();
    error.value = result.error ?? "";
    loading.value = false;
  };
  useEffect(() => {
    load();
  }, []);
  useEditionRefresh(resource.state.value ?? [], load);
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Typography.Heading level={1} tabIndex={-1}>
          Editions
        </Typography.Heading>
        <div className="flex items-center gap-2">
          <Select
            className="flex flex-row items-center gap-2"
            value={filter.value}
            onChange={(value) => {
              filter.value = (value ?? "all") as EditionStatus | "all";
            }}
          >
            <Label>Status</Label>
            <Select.Trigger className="min-h-11">
              <Select.Value />
              <Select.Indicator />
            </Select.Trigger>
            <Select.Popover>
              <ListBox>
                <ListBox.Item id="all">All statuses</ListBox.Item>
                <ListBox.Item id="planned">Planned</ListBox.Item>
                <ListBox.Item id="confirmed">Confirmed</ListBox.Item>
                <ListBox.Item id="completed">Completed</ListBox.Item>
                <ListBox.Item id="cancelled">Cancelled</ListBox.Item>
              </ListBox>
            </Select.Popover>
          </Select>
        </div>
      </div>
      {loading.value ? (
        <div
          role="status"
          aria-label="Loading Editions"
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3"
        >
          {[1, 2, 3].map((item) => (
            <Skeleton key={item} className="h-56 rounded-xl" />
          ))}
        </div>
      ) : error.value ? (
        <div className="flex flex-col items-start gap-3">
          <p role="alert" className="text-danger">
            {error.value}
          </p>
          <Button onPress={load}>Retry</Button>
        </div>
      ) : !resource.state.value?.length ? (
        <p>No published Editions yet</p>
      ) : !visible.value.length ? (
        <div className="flex flex-col items-start gap-3">
          <p>No Editions match this status.</p>
          <Button
            onPress={() => {
              filter.value = "all";
            }}
          >
            Clear filter
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {visible.value.map((edition) => (
            <Card key={edition.identifier} className="min-w-0 gap-3 p-4">
              <Typography.Heading level={2} className="wrap-anywhere">
                <a
                  className="flex min-h-11 items-center"
                  href={"/editions/" + edition.identifier}
                >
                  {edition.name}
                </a>
              </Typography.Heading>
              <Chip
                color={
                  edition.status === "cancelled"
                    ? "danger"
                    : edition.status === "completed"
                      ? "success"
                      : edition.status === "planned"
                        ? "accent"
                        : "default"
                }
                className="capitalize"
              >
                {edition.status}
              </Chip>
              <p>{edition.edition_year} · One-day race</p>
              <p className="wrap-anywhere">
                {edition.responsible_organiser?.name}
              </p>
              <p>
                {formatDate(edition.scheduled_start, edition.time_zone)}
                <br />
                {edition.time_zone}
              </p>
              <p>
                {lifecycleLabel(edition.status)}
                <br />
                Deadline: {formatDate(edition.registration_deadline)}
              </p>
              {edition.status === "completed" && (
                <a
                  className="flex min-h-11 items-center"
                  href={"/editions/" + edition.identifier + "#results"}
                >
                  View results
                </a>
              )}
            </Card>
          ))}
        </div>
      )}
    </>
  );
};

export { EditionCalendar };
