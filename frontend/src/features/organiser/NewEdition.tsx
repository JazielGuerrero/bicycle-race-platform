import { Button } from "@heroui/react/button";
import { Card } from "@heroui/react/card";
import { Input } from "@heroui/react/input";
import { Label } from "@heroui/react/label";
import { Typography } from "@heroui/react/typography";
import { useSignal } from "@preact/signals";
import { useRef } from "preact/hooks";
import { useLocation } from "preact-iso";
import { organiserResource, pdfError } from "../../state/organiser";

const NewEdition = () => {
  const resource = useRef(organiserResource()).current;
  const location = useLocation();
  const name = useSignal("");
  const file = useSignal<File | null>(null);
  const pending = useSignal(false);
  const error = useSignal("");
  const submit = async (event: SubmitEvent) => {
    event.preventDefault();
    if (pending.value) return;
    error.value =
      pdfError(file.value) ||
      (!name.value.trim() ? "Enter an Edition name." : "");
    if (error.value || !file.value) return;
    pending.value = true;
    const result = await resource.createEdition(name.value, file.value);
    pending.value = false;
    if (result.data)
      location.route("/organiser/editions/" + result.data.identifier);
    else error.value = result.error;
  };
  return (
    <>
      <a href="/organiser/editions">← My Editions</a>
      <Typography.Heading level={1} tabIndex={-1}>
        New draft
      </Typography.Heading>
      <Card className="min-w-0 max-w-xl p-5">
        <form onSubmit={submit} className="flex flex-col gap-4">
          <p>Your draft is private until published.</p>
          <Label htmlFor="edition-name">Edition name</Label>
          <Input
            id="edition-name"
            required
            value={name.value}
            onChange={(event) => {
              name.value = event.currentTarget.value;
            }}
            disabled={pending.value}
          />
          <Label htmlFor="setup-file">Setup PDF</Label>
          <input
            className="max-w-full"
            id="setup-file"
            type="file"
            accept=".pdf,application/pdf"
            required
            disabled={pending.value}
            onChange={(event) => {
              file.value = event.currentTarget.files?.[0] ?? null;
            }}
          />
          <p className="text-sm text-muted">
            PDF, up to 10 MiB (10,485,760 bytes)
          </p>
          {file.value && (
            <p>
              {file.value.name} · {file.value.size} bytes
            </p>
          )}
          {error.value && (
            <p role="alert" className="text-danger">
              {error.value}
            </p>
          )}
          <Button type="submit" isDisabled={pending.value}>
            {pending.value ? "Uploading…" : "Create draft"}
          </Button>
        </form>
      </Card>
    </>
  );
};

export { NewEdition };
