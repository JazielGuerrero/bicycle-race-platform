import { TextArea } from "@heroui/react/textarea";
import { Button } from "@heroui/react/button";
import { Card } from "@heroui/react/card";
import { Calendar } from "@heroui/react/calendar";
import { DateField } from "@heroui/react/date-field";
import { DatePicker } from "@heroui/react/date-picker";
import { Input } from "@heroui/react/input";
import { Label } from "@heroui/react/label";
import { ListBox } from "@heroui/react/list-box";
import { Select } from "@heroui/react/select";
import { parseDateTime } from "@internationalized/date";
import { Modal } from "@heroui/react/modal";
import { Typography } from "@heroui/react/typography";
import { useComputed, useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";
import { ACCOUNT } from "../../state/account";
import { downloadSetup, formatDate, type Edition } from "../../state/editions";
import {
  organiserResource,
  localTime,
  scheduleError,
  scheduleOptions,
  pdfError,
  publicationIssues,
  type Setup,
  changedSetup,
} from "../../state/organiser";
import { useEditionRefresh } from "../editions/refresh";

interface Props {
  identifier: string;
}
const limits = [
  "edition_year",
  "min_teams",
  "max_teams",
  "min_riders_per_team",
  "max_riders_per_team",
] as const;
const labels = {
  edition_year: "Year",
  min_teams: "Minimum Teams",
  max_teams: "Maximum Teams",
  min_riders_per_team: "Minimum Riders per Team",
  max_riders_per_team: "Maximum Riders per Team",
};
const zones = ["UTC", ...Intl.supportedValuesOf("timeZone")];

const ManageEdition = ({ identifier }: Props) => {
  const resource = useRef(organiserResource()).current;
  const loading = useSignal(true);
  const ready = useSignal(false);
  const pending = useSignal(false);
  const error = useSignal("");
  const notice = useSignal("");
  const name = useSignal("");
  const identity = useSignal("");
  const zone = useSignal("");
  const saved = useSignal<Edition | null>(null);
  const start = useSignal("");
  const end = useSignal("");
  const startOffset = useSignal("");
  const endOffset = useSignal("");
  const route = useSignal("");
  const numbers = useSignal<Record<(typeof limits)[number], string>>({
    edition_year: "",
    min_teams: "",
    max_teams: "",
    min_riders_per_team: "",
    max_riders_per_team: "",
  });
  const file = useSignal<File | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const errorSummary = useRef<HTMLParagraphElement>(null);
  const dirty = useSignal(false);
  const confirmation = useSignal<"planned" | "cancelled" | "identity" | null>(
    null,
  );
  const identityName = useSignal("");
  const clock = useSignal(Date.now());
  const startDate = useComputed(() =>
    start.value ? parseDateTime(start.value) : null,
  );
  const endDate = useComputed(() =>
    end.value ? parseDateTime(end.value) : null,
  );
  const startOptions = useComputed(() =>
    scheduleOptions(start.value, zone.value || "UTC"),
  );
  const endOptions = useComputed(() =>
    scheduleOptions(end.value, zone.value || "UTC"),
  );
  const issues = useComputed(() =>
    resource.edition.value
      ? publicationIssues(resource.edition.value, clock.value)
      : [],
  );
  const owned = useComputed(
    () =>
      resource.edition.value?.owner_user_identifier ===
      ACCOUNT.state.user.value?.identifier,
  );
  const reset = (edition: Edition) => {
    saved.value = edition;
    name.value = edition.name;
    identity.value = edition.responsible_organiser?.identifier ?? "";
    zone.value = edition.time_zone ?? "";
    start.value = edition.scheduled_start
      ? localTime(edition.scheduled_start, zone.value || "UTC")
      : "";
    end.value = edition.scheduled_end
      ? localTime(edition.scheduled_end, zone.value || "UTC")
      : "";
    startOffset.value =
      startOptions.value.find(
        (value) =>
          Date.parse(value) === Date.parse(edition.scheduled_start ?? ""),
      ) ?? "";
    endOffset.value =
      endOptions.value.find(
        (value) =>
          Date.parse(value) === Date.parse(edition.scheduled_end ?? ""),
      ) ?? "";
    route.value = edition.race.route_text ?? "";
    numbers.value = Object.fromEntries(
      limits.map((key) => [key, String(edition[key] ?? "")]),
    ) as typeof numbers.value;
    dirty.value = false;
  };
  const load = async () => {
    const [result, identities, publicResult] = await Promise.all([
      resource.loadEdition(identifier),
      resource.loadIdentities(),
      resource.loadPublic(),
    ]);
    clock.value = Date.now();
    ready.value = !!(result.data && identities.data && publicResult.data);
    if (result.data && (!dirty.value || result.data.status !== "draft"))
      reset(result.data);
    if (result.error || identities.error || publicResult.error)
      error.value =
        result.error ?? identities.error ?? publicResult.error ?? "";
    loading.value = false;
  };
  useEffect(() => {
    load();
  }, []);
  useEditionRefresh(
    resource.edition.value ? [resource.edition.value] : [],
    load,
  );
  useEffect(() => {
    const timer = setInterval(() => {
      clock.value = Date.now();
    }, 1000);
    const leave = (event: BeforeUnloadEvent) => {
      if (dirty.value) event.preventDefault();
    };
    const click = (event: MouseEvent) => {
      if (
        dirty.value &&
        (event.target as HTMLElement).closest("a[href]") &&
        !window.confirm("Discard unsaved changes?")
      ) {
        event.preventDefault();
        event.stopPropagation();
      }
    };
    window.addEventListener("beforeunload", leave);
    document.addEventListener("click", click, true);
    return () => {
      clearInterval(timer);
      window.removeEventListener("beforeunload", leave);
      document.removeEventListener("click", click, true);
    };
  }, []);
  useEffect(() => {
    if (error.value && !confirmation.value) errorSummary.current?.focus();
  }, [error.value]);
  const save = async (event: SubmitEvent) => {
    event.preventDefault();
    if (pending.value || !ready.value) return;
    error.value = "";
    notice.value = "";
    const startValue =
      startOptions.value.length === 1
        ? startOptions.value[0]
        : startOffset.value;
    const endValue =
      endOptions.value.length === 1 ? endOptions.value[0] : endOffset.value;
    if ((start.value && !startValue) || (end.value && !endValue)) {
      error.value =
        "Choose valid local times, including an offset for ambiguous times.";
      return;
    }
    error.value = scheduleError(startValue, endValue, zone.value || "UTC");
    if (error.value) return;
    const body: Setup = {
      name: name.value.trim(),
      responsible_organiser_identifier: identity.value || null,
      time_zone: zone.value || null,
      scheduled_start: startValue || null,
      scheduled_end: endValue || null,
      route_text: route.value.trim() || null,
      edition_year: null,
      min_teams: null,
      max_teams: null,
      min_riders_per_team: null,
      max_riders_per_team: null,
    };
    for (const key of limits) {
      body[key] = numbers.value[key] ? Number(numbers.value[key]) : null;
      if (
        body[key] !== null &&
        (!Number.isSafeInteger(body[key]) || body[key] <= 0)
      ) {
        error.value = labels[key] + " must be a positive integer.";
        return;
      }
    }
    if (
      !body.name ||
      (body.min_teams && body.max_teams && body.min_teams > body.max_teams) ||
      (body.min_riders_per_team &&
        body.max_riders_per_team &&
        body.min_riders_per_team > body.max_riders_per_team)
    ) {
      error.value =
        "Enter a name and ensure minimum limits do not exceed maximum limits.";
      return;
    }
    pending.value = true;
    const result = await resource.patch(
      identifier,
      changedSetup(body, saved.value),
    );
    if (result.data) {
      reset(result.data);
      notice.value = "Draft saved.";
    } else error.value = result.error;
    await load();
    pending.value = false;
  };
  const replace = async () => {
    notice.value = "";
    error.value = pdfError(file.value);
    if (error.value || !file.value || pending.value) return;
    pending.value = true;
    const result = await resource.replace(identifier, file.value);
    if (result.data) {
      file.value = null;
      if (picker.current) picker.current.value = "";
      notice.value = "Setup PDF replaced.";
    } else error.value = result.error;
    await load();
    pending.value = false;
  };
  const download = async () => {
    const edition = resource.edition.value;
    if (!edition || pending.value) return;
    pending.value = true;
    const result = await downloadSetup(edition);
    if (result.data) {
      const url = URL.createObjectURL(result.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = edition.setup_document.filename.replace(/[\\/]/g, "_");
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } else error.value = result.error;
    pending.value = false;
  };
  const confirm = async () => {
    const action = confirmation.value;
    if (!action || pending.value || !ready.value) return;
    if (
      action === "planned" &&
      (dirty.value ||
        issues.value.length ||
        resource.edition.value?.status !== "draft")
    ) {
      confirmation.value = null;
      error.value = "Review the current publication checklist.";
      return;
    }
    error.value = "";
    pending.value = true;
    if (action === "identity") {
      const result = await resource.createIdentity(identityName.value);
      if (result.data) {
        identity.value = result.data.identifier;
        dirty.value = true;
        identityName.value = "";
        confirmation.value = null;
      } else error.value = result.error;
    } else {
      const result = await resource.patch(identifier, { status: action });
      if (result.data) {
        dirty.value = false;
        confirmation.value = null;
        notice.value =
          action === "planned" ? "Edition published." : "Edition cancelled.";
      } else error.value = result.error;
      await load();
      if (
        resource.edition.value?.status === "cancelled" ||
        resource.edition.value?.status === "completed" ||
        (action === "planned" && resource.edition.value?.status !== "draft")
      )
        confirmation.value = null;
    }
    pending.value = false;
  };
  if (loading.value) return <p role="status">Loading Edition…</p>;
  if (!resource.edition.value || !owned.value)
    return (
      <>
        <Typography.Heading level={1}>Edition unavailable</Typography.Heading>
        <p role="alert">{error.value || "This Edition is unavailable."}</p>
        <a href="/organiser/editions">My Editions</a>
        <Button onPress={load}>Retry</Button>
      </>
    );
  return (
    <>
      <a href="/organiser/editions">← My Editions</a>
      <Typography.Heading level={1} tabIndex={-1} className="wrap-anywhere">
        {resource.edition.value.name}
      </Typography.Heading>
      <p>
        {resource.edition.value.status} ·{" "}
        {resource.publicIds.value.includes(identifier) ? "Public" : "Private"}
      </p>
      {resource.publicIds.value.includes(identifier) && (
        <a href={"/editions/" + identifier}>Public Edition</a>
      )}
      {error.value && (
        <p
          ref={errorSummary}
          tabIndex={-1}
          role="alert"
          className="text-danger"
        >
          {error.value}
        </p>
      )}
      {notice.value && (
        <p role="status" className="text-success">
          {notice.value}
        </p>
      )}
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
        <Card className="min-w-0 gap-4 p-4 lg:col-span-2">
          <Typography.Heading level={2}>Edition setup</Typography.Heading>
          {resource.edition.value.status === "draft" ? (
            <form onSubmit={save} className="flex flex-col gap-4">
              <fieldset
                disabled={pending.value}
                className="flex min-w-0 flex-col gap-3"
              >
                <Label htmlFor="name">Edition name</Label>
                <Input
                  id="name"
                  required
                  value={name.value}
                  onChange={(e) => {
                    name.value = e.currentTarget.value;
                    dirty.value = true;
                  }}
                />
                <Select
                  value={identity.value || "unset"}
                  isDisabled={pending.value}
                  onChange={(value) => {
                    identity.value =
                      value === "unset" ? "" : String(value ?? "");
                    dirty.value = true;
                  }}
                >
                  <Label>Responsible Organiser</Label>
                  <Select.Trigger>
                    <Select.Value />
                    <Select.Indicator />
                  </Select.Trigger>
                  <Select.Popover>
                    <ListBox>
                      <ListBox.Item id="unset">Not set</ListBox.Item>
                      {resource.identities.value.map((item) => (
                        <ListBox.Item
                          key={item.identifier}
                          id={item.identifier}
                        >
                          {item.name}
                        </ListBox.Item>
                      ))}
                    </ListBox>
                  </Select.Popover>
                </Select>
                <Button
                  variant="secondary"
                  isDisabled={pending.value}
                  onPress={() => {
                    confirmation.value = "identity";
                  }}
                >
                  Create responsible Organiser
                </Button>
                <Typography.Heading level={3}>Schedule</Typography.Heading>
                <p className="text-muted text-sm">
                  Choose the same date and enter different times (24-hour
                  HH:mm:ss), with the end time later than the start.
                </p>
                <Select
                  value={zone.value || "unset"}
                  isDisabled={pending.value}
                  onChange={(value) => {
                    zone.value = value === "unset" ? "" : String(value ?? "");
                    startOffset.value = "";
                    endOffset.value = "";
                    dirty.value = true;
                  }}
                >
                  <Label>Time zone</Label>
                  <Select.Trigger>
                    <Select.Value />
                    <Select.Indicator />
                  </Select.Trigger>
                  <Select.Popover>
                    <ListBox>
                      <ListBox.Item id="unset">Not set</ListBox.Item>
                      {zone.value && !zones.includes(zone.value) && (
                        <ListBox.Item id={zone.value}>
                          {zone.value}
                        </ListBox.Item>
                      )}
                      {zones.map((item) => (
                        <ListBox.Item key={item} id={item}>
                          {item}
                        </ListBox.Item>
                      ))}
                    </ListBox>
                  </Select.Popover>
                </Select>
                {!zone.value && (
                  <p className="text-muted text-sm">
                    Times use UTC until a time zone is chosen.
                  </p>
                )}
                <DatePicker
                  value={startDate.value}
                  granularity="second"
                  hourCycle={24}
                  isDisabled={pending.value}
                  onChange={(value) => {
                    start.value = value?.toString() ?? "";
                    startOffset.value = "";
                    dirty.value = true;
                  }}
                >
                  <Label>Scheduled start (local)</Label>
                  <DateField.Group fullWidth>
                    <DateField.Input>
                      {(segment) => <DateField.Segment segment={segment} />}
                    </DateField.Input>
                    <DateField.Suffix>
                      <DatePicker.Trigger>
                        <DatePicker.TriggerIndicator />
                      </DatePicker.Trigger>
                    </DateField.Suffix>
                  </DateField.Group>
                  <DatePicker.Popover>
                    <Calendar aria-label="Scheduled start date">
                      <Calendar.Header>
                        <Calendar.Heading />
                        <Calendar.NavButton slot="previous" />
                        <Calendar.NavButton slot="next" />
                      </Calendar.Header>
                      <Calendar.Grid>
                        <Calendar.GridHeader>
                          {(day) => (
                            <Calendar.HeaderCell>{day}</Calendar.HeaderCell>
                          )}
                        </Calendar.GridHeader>
                        <Calendar.GridBody>
                          {(date) => <Calendar.Cell date={date} />}
                        </Calendar.GridBody>
                      </Calendar.Grid>
                    </Calendar>
                  </DatePicker.Popover>
                </DatePicker>
                {startOptions.value.length > 1 && (
                  <Select
                    aria-label="Start offset"
                    value={startOffset.value || "unset"}
                    isDisabled={pending.value}
                    onChange={(value) => {
                      startOffset.value =
                        value === "unset" ? "" : String(value ?? "");
                      dirty.value = true;
                    }}
                  >
                    <Select.Trigger>
                      <Select.Value />
                      <Select.Indicator />
                    </Select.Trigger>
                    <Select.Popover>
                      <ListBox>
                        <ListBox.Item id="unset">Choose offset</ListBox.Item>
                        {startOptions.value.map((item) => (
                          <ListBox.Item key={item} id={item}>
                            {item.slice(-6)}
                          </ListBox.Item>
                        ))}
                      </ListBox>
                    </Select.Popover>
                  </Select>
                )}
                {start.value && !startOptions.value.length && (
                  <p className="text-danger">
                    Start is not a valid local time.
                  </p>
                )}
                <DatePicker
                  value={endDate.value}
                  granularity="second"
                  hourCycle={24}
                  isDisabled={pending.value}
                  onChange={(value) => {
                    end.value = value?.toString() ?? "";
                    endOffset.value = "";
                    dirty.value = true;
                  }}
                >
                  <Label>Scheduled end (local)</Label>
                  <DateField.Group fullWidth>
                    <DateField.Input>
                      {(segment) => <DateField.Segment segment={segment} />}
                    </DateField.Input>
                    <DateField.Suffix>
                      <DatePicker.Trigger>
                        <DatePicker.TriggerIndicator />
                      </DatePicker.Trigger>
                    </DateField.Suffix>
                  </DateField.Group>
                  <DatePicker.Popover>
                    <Calendar aria-label="Scheduled end date">
                      <Calendar.Header>
                        <Calendar.Heading />
                        <Calendar.NavButton slot="previous" />
                        <Calendar.NavButton slot="next" />
                      </Calendar.Header>
                      <Calendar.Grid>
                        <Calendar.GridHeader>
                          {(day) => (
                            <Calendar.HeaderCell>{day}</Calendar.HeaderCell>
                          )}
                        </Calendar.GridHeader>
                        <Calendar.GridBody>
                          {(date) => <Calendar.Cell date={date} />}
                        </Calendar.GridBody>
                      </Calendar.Grid>
                    </Calendar>
                  </DatePicker.Popover>
                </DatePicker>
                {endOptions.value.length > 1 && (
                  <Select
                    aria-label="End offset"
                    value={endOffset.value || "unset"}
                    isDisabled={pending.value}
                    onChange={(value) => {
                      endOffset.value =
                        value === "unset" ? "" : String(value ?? "");
                      dirty.value = true;
                    }}
                  >
                    <Select.Trigger>
                      <Select.Value />
                      <Select.Indicator />
                    </Select.Trigger>
                    <Select.Popover>
                      <ListBox>
                        <ListBox.Item id="unset">Choose offset</ListBox.Item>
                        {endOptions.value.map((item) => (
                          <ListBox.Item key={item} id={item}>
                            {item.slice(-6)}
                          </ListBox.Item>
                        ))}
                      </ListBox>
                    </Select.Popover>
                  </Select>
                )}
                {end.value && !endOptions.value.length && (
                  <p className="text-danger">End is not a valid local time.</p>
                )}
                <Label htmlFor="route">Route</Label>
                <TextArea
                  id="route"
                  rows={4}
                  value={route.value}
                  onInput={(e) => {
                    route.value = e.currentTarget.value;
                    dirty.value = true;
                  }}
                />
                <Typography.Heading level={3}>
                  Year and participation limits
                </Typography.Heading>
                <div className="grid gap-3 sm:grid-cols-2">
                  {limits.map((key) => (
                    <div key={key} className="flex flex-col gap-1">
                      <Label htmlFor={key}>{labels[key]}</Label>
                      <Input
                        id={key}
                        type="number"
                        min="1"
                        step="1"
                        value={numbers.value[key]}
                        onChange={(e) => {
                          numbers.value = {
                            ...numbers.value,
                            [key]: e.currentTarget.value,
                          };
                          dirty.value = true;
                        }}
                      />
                    </div>
                  ))}
                </div>
              </fieldset>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="submit"
                  isDisabled={pending.value || !ready.value}
                >
                  {pending.value ? "Please wait…" : "Save draft"}
                </Button>
                <Button
                  variant="secondary"
                  isDisabled={pending.value || !dirty.value}
                  onPress={() => {
                    if (resource.edition.value) reset(resource.edition.value);
                  }}
                >
                  Discard changes
                </Button>
              </div>
            </form>
          ) : (
            <>
              <p>Setup is locked.</p>
              <dl className="grid gap-2">
                {[
                  ["Year", resource.edition.value.edition_year],
                  [
                    "Responsible Organiser",
                    resource.edition.value.responsible_organiser?.name,
                  ],
                  [
                    "Start",
                    formatDate(
                      resource.edition.value.scheduled_start,
                      resource.edition.value.time_zone,
                    ),
                  ],
                  [
                    "End",
                    formatDate(
                      resource.edition.value.scheduled_end,
                      resource.edition.value.time_zone,
                    ),
                  ],
                  ["Time zone", resource.edition.value.time_zone],
                  ["Route", resource.edition.value.race.route_text],
                  ...limits
                    .slice(1)
                    .map((key) => [labels[key], resource.edition.value?.[key]]),
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd className="whitespace-pre-wrap wrap-anywhere">
                      {value ?? "Not set"}
                    </dd>
                  </div>
                ))}
              </dl>
            </>
          )}
          <Typography.Heading level={2}>Setup PDF</Typography.Heading>
          <p>
            {resource.edition.value.setup_document.filename} ·{" "}
            {resource.edition.value.setup_document.size_bytes} bytes
          </p>
          <Button
            variant="secondary"
            isDisabled={pending.value}
            onPress={download}
          >
            Download setup PDF
          </Button>
          {resource.edition.value.status === "draft" && (
            <>
              <Label htmlFor="replacement">Replace setup PDF</Label>
              <input
                ref={picker}
                className="max-w-full"
                id="replacement"
                type="file"
                accept=".pdf,application/pdf"
                disabled={pending.value}
                onChange={(e) => {
                  file.value = e.currentTarget.files?.[0] ?? null;
                }}
              />
              <p className="text-sm text-muted">
                PDF, up to 10 MiB (10,485,760 bytes)
              </p>
              {file.value && (
                <p className="wrap-anywhere">
                  {file.value.name} · {file.value.size} bytes
                </p>
              )}
              <Button
                isDisabled={pending.value || !ready.value || !file.value}
                onPress={replace}
              >
                {pending.value ? "Please wait…" : "Replace PDF"}
              </Button>
            </>
          )}
        </Card>
        <Card className="min-w-0 gap-3 p-4">
          <Typography.Heading level={2}>Lifecycle</Typography.Heading>
          <p>
            Registration deadline (UTC) ·{" "}
            {formatDate(resource.edition.value.registration_deadline)}
          </p>
          {resource.edition.value.status === "draft" && (
            <>
              <p>
                Latest publication (UTC) ·{" "}
                {resource.edition.value.registration_deadline
                  ? formatDate(
                      new Date(
                        Date.parse(
                          resource.edition.value.registration_deadline,
                        ) -
                          7 * 86400000,
                      ).toISOString(),
                    )
                  : "Not set"}
              </p>
              <Typography.Heading level={3}>
                Publication checklist
              </Typography.Heading>
              {issues.value.length ? (
                <ul className="list-disc pl-5">
                  {issues.value.map((issue) => (
                    <li key={issue}>{issue}</li>
                  ))}
                </ul>
              ) : (
                <p>Setup complete.</p>
              )}
              {dirty.value && <p>Save draft changes before publishing.</p>}
              <Button
                isDisabled={
                  pending.value ||
                  !ready.value ||
                  dirty.value ||
                  !!issues.value.length
                }
                onPress={() => {
                  confirmation.value = "planned";
                }}
              >
                Publish Edition
              </Button>
            </>
          )}
          {["draft", "planned", "confirmed"].includes(
            resource.edition.value.status,
          ) ? (
            <Button
              variant="danger"
              isDisabled={pending.value || !ready.value}
              onPress={() => {
                confirmation.value = "cancelled";
              }}
            >
              Cancel Edition
            </Button>
          ) : (
            <p>This Edition is final and read-only.</p>
          )}
          <Button
            variant="secondary"
            isDisabled={pending.value}
            onPress={() => {
              error.value = "";
              load();
            }}
          >
            Refresh
          </Button>
        </Card>
      </div>
      {confirmation.value && (
        <Modal>
          <Modal.Backdrop
            isOpen={!!confirmation.value}
            isDismissable={!pending.value}
            isKeyboardDismissDisabled={pending.value}
            onOpenChange={(open) => {
              if (!open && !pending.value) confirmation.value = null;
            }}
          >
            <Modal.Container>
              <Modal.Dialog>
                <Modal.Header>
                  <Modal.Heading>
                    {confirmation.value === "identity"
                      ? "Create responsible Organiser"
                      : confirmation.value === "planned"
                        ? "Publish " + resource.edition.value.name + "?"
                        : "Cancel " + resource.edition.value.name + "?"}
                  </Modal.Heading>
                </Modal.Header>
                <Modal.Body>
                  {confirmation.value === "identity" ? (
                    <>
                      <Label htmlFor="new-identity">Organiser name</Label>
                      <Input
                        id="new-identity"
                        value={identityName.value}
                        onChange={(e) => {
                          identityName.value = e.currentTarget.value;
                        }}
                      />
                    </>
                  ) : confirmation.value === "planned" ? (
                    <p>
                      It becomes public, registration opens, and setup and setup
                      PDF become permanent.
                    </p>
                  ) : (
                    <p>
                      This is permanent. Registration and results preparation
                      will close.{" "}
                      {resource.publicIds.value.includes(identifier)
                        ? "The Edition remains public."
                        : "The Edition stays private."}{" "}
                      Unpublished results remain private.
                    </p>
                  )}
                  {error.value && (
                    <p role="alert" className="text-danger">
                      {error.value}
                    </p>
                  )}
                </Modal.Body>
                <Modal.Footer>
                  <Button
                    autoFocus
                    variant="secondary"
                    isDisabled={pending.value}
                    onPress={() => {
                      confirmation.value = null;
                    }}
                  >
                    Cancel
                  </Button>
                  <Button
                    variant={
                      confirmation.value === "cancelled" ? "danger" : "primary"
                    }
                    isDisabled={
                      pending.value ||
                      (confirmation.value === "identity" &&
                        !identityName.value.trim())
                    }
                    onPress={confirm}
                  >
                    {pending.value
                      ? "Please wait…"
                      : confirmation.value === "identity"
                        ? "Create Organiser"
                        : confirmation.value === "planned"
                          ? "Publish Edition"
                          : "Cancel Edition"}
                  </Button>
                </Modal.Footer>
              </Modal.Dialog>
            </Modal.Container>
          </Modal.Backdrop>
        </Modal>
      )}
    </>
  );
};
export { ManageEdition };
