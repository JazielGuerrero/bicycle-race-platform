import { Button } from "@heroui/react/button";
import { Card } from "@heroui/react/card";
import { Chip } from "@heroui/react/chip";
import { Skeleton } from "@heroui/react/skeleton";
import { Typography } from "@heroui/react/typography";
import { ACCOUNT } from "../../state/account";
import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";
import { useEditionRefresh } from "./refresh";
import {
  detailResource,
  downloadSetup,
  formatDate,
  lifecycleLabel,
} from "../../state/editions";

interface Props {
  identifier: string;
}

const EditionDetail = ({ identifier }: Props) => {
  const resource = useRef(detailResource(identifier)).current;
  const loading = useSignal(true);
  const error = useSignal("");
  const unavailable = useSignal(false);
  const downloading = useSignal(false);
  const downloadError = useSignal("");
  const load = async () => {
    loading.value = !resource.state.value;
    error.value = "";
    const result = await resource.load();
    unavailable.value =
      result.status === 404 || result.status === 403 || result.status === 422;
    error.value = result.error ?? "";
    loading.value = false;
  };
  useEffect(() => {
    load();
  }, []);
  useEditionRefresh(resource.state.value ? [resource.state.value] : [], load);
  useEffect(() => {
    if (!loading.value) {
      document.querySelector<HTMLElement>("main h1")?.focus();
      if (window.location.hash === "#results")
        document.getElementById("results")?.scrollIntoView();
    }
  }, [loading.value]);
  const download = async () => {
    const edition = resource.state.value;
    if (!edition) return;
    downloading.value = true;
    downloadError.value = "";
    const result = await downloadSetup(edition);
    if (result.data) {
      const url = URL.createObjectURL(result.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = edition.setup_document.filename.replace(/[\\/]/g, "_");
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } else downloadError.value = result.error;
    downloading.value = false;
  };
  return (
    <>
      <a href="/editions" className="flex min-h-11 items-center self-start">
        ← Editions
      </a>
      {loading.value ? (
        <div
          role="status"
          aria-label="Loading Edition"
          className="flex flex-col gap-4"
        >
          <Skeleton className="h-10 w-2/3 rounded-lg" />
          <Skeleton className="h-64 rounded-xl" />
        </div>
      ) : unavailable.value ? (
        <>
          <Typography.Heading level={1} tabIndex={-1}>
            Edition unavailable
          </Typography.Heading>
          <p>This Edition is unavailable.</p>
        </>
      ) : error.value ? (
        <div className="flex flex-col items-start gap-3">
          <Typography.Heading level={1} tabIndex={-1}>
            Edition unavailable
          </Typography.Heading>
          <p role="alert" className="text-danger">
            {error.value}
          </p>
          <Button onPress={load}>Retry</Button>
        </div>
      ) : (
        resource.state.value && (
          <>
            <div className="flex flex-col gap-2">
              <div className="flex flex-wrap items-center gap-3">
                <Typography.Heading
                  level={1}
                  tabIndex={-1}
                  className="min-w-0 wrap-anywhere"
                >
                  {resource.state.value.name}
                </Typography.Heading>
                <Chip
                  color={
                    resource.state.value.status === "cancelled"
                      ? "danger"
                      : resource.state.value.status === "completed"
                        ? "success"
                        : resource.state.value.status === "planned"
                          ? "accent"
                          : "default"
                  }
                  className="capitalize"
                >
                  {resource.state.value.status}
                </Chip>
              </div>
              <p className="wrap-anywhere">
                {resource.state.value.responsible_organiser?.name ??
                  "Organiser not set"}{" "}
                · {resource.state.value.edition_year ?? "Year not set"} ·
                One-day race
              </p>
            </div>
            {resource.state.value.owner_user_identifier ===
              ACCOUNT.state.user.value?.identifier &&
              ACCOUNT.state.user.value?.role === "organiser" && (
                <a href={"/organiser/editions/" + identifier}>Manage Edition</a>
              )}
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="min-w-0 gap-3 p-4 lg:col-start-3 lg:row-start-1 lg:self-start">
                <Typography.Heading level={2}>
                  {lifecycleLabel(resource.state.value.status)}
                </Typography.Heading>
                {resource.state.value.status === "cancelled" && (
                  <p className="text-danger">
                    This Edition has been cancelled.
                  </p>
                )}
                <dl className="grid gap-3">
                  <div>
                    <dt>Registration deadline (UTC)</dt>
                    <dd>
                      {formatDate(resource.state.value.registration_deadline)}
                    </dd>
                  </div>
                  <div>
                    <dt>Teams</dt>
                    <dd>
                      {resource.state.value.min_teams ?? "—"}–
                      {resource.state.value.max_teams ?? "—"}
                    </dd>
                  </div>
                  <div>
                    <dt>Riders per Team</dt>
                    <dd>
                      {resource.state.value.min_riders_per_team ?? "—"}–
                      {resource.state.value.max_riders_per_team ?? "—"}
                    </dd>
                  </div>
                </dl>
                {resource.state.value.status === "planned" &&
                  ACCOUNT.state.user.value?.role !== "organiser" && (
                    <a
                      className="flex min-h-11 items-center"
                      href={
                        ACCOUNT.state.user.value
                          ? "/editions/" + identifier + "/register"
                          : "/sign-in?return=" +
                            encodeURIComponent(
                              "/editions/" + identifier + "/register",
                            )
                      }
                    >
                      {ACCOUNT.state.user.value
                        ? "Register a Team"
                        : "Sign in to register"}
                    </a>
                  )}
              </Card>
              <Card className="min-w-0 gap-4 p-4 lg:col-span-2 lg:col-start-1 lg:row-start-1">
                <Typography.Heading level={2}>Schedule</Typography.Heading>
                <dl className="grid gap-2">
                  <div>
                    <dt>Start</dt>
                    <dd>
                      {formatDate(
                        resource.state.value.scheduled_start,
                        resource.state.value.time_zone,
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>End</dt>
                    <dd>
                      {formatDate(
                        resource.state.value.scheduled_end,
                        resource.state.value.time_zone,
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt>Local time zone</dt>
                    <dd>{resource.state.value.time_zone ?? "Not set"}</dd>
                  </div>
                </dl>
                <Typography.Heading level={2}>Route</Typography.Heading>
                <p className="whitespace-pre-wrap wrap-anywhere">
                  {resource.state.value.race.route_text ?? "Not set"}
                </p>
                <Typography.Heading level={2}>
                  Setup documentation
                </Typography.Heading>
                <p className="wrap-anywhere">
                  {resource.state.value.setup_document.filename} · PDF ·{" "}
                  {resource.state.value.setup_document.size_bytes.toLocaleString()}{" "}
                  bytes
                </p>
                <Button
                  className="min-h-11 self-start"
                  isDisabled={downloading.value}
                  onPress={download}
                >
                  {downloading.value ? "Downloading…" : "Download setup PDF"}
                </Button>
                {downloadError.value && (
                  <p role="alert" className="text-danger">
                    {downloadError.value} Try again.
                  </p>
                )}
              </Card>
            </div>
            <section id="results" className="flex flex-col gap-3">
              <Typography.Heading level={2}>Results</Typography.Heading>
              <p>
                {resource.state.value.status === "completed"
                  ? "Results published"
                  : resource.state.value.status === "cancelled"
                    ? "Results will not be published."
                    : "Results will be published when the Edition is completed."}
              </p>
            </section>
          </>
        )
      )}
    </>
  );
};
export { EditionDetail };
