import { Button } from "@heroui/react/button";
import { Card } from "@heroui/react/card";
import { Input } from "@heroui/react/input";
import { Label } from "@heroui/react/label";
import { Typography } from "@heroui/react/typography";
import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";
import { organiserResource } from "../../state/organiser";

const Identities = () => {
  const resource = useRef(organiserResource()).current;
  const loading = useSignal(true);
  const error = useSignal("");
  const name = useSignal("");
  const pending = useSignal(false);
  const load = async () => {
    const result = await resource.loadIdentities();
    error.value = result.error ?? "";
    loading.value = false;
  };
  useEffect(() => {
    load();
  }, []);
  const submit = async (event: SubmitEvent) => {
    event.preventDefault();
    if (pending.value || !name.value.trim()) return;
    pending.value = true;
    const result = await resource.createIdentity(name.value);
    error.value = result.error ?? "";
    if (result.data) name.value = "";
    pending.value = false;
  };
  return (
    <>
      <Typography.Heading level={1} tabIndex={-1}>
        Responsible Organisers
      </Typography.Heading>
      <p>Manage named responsible identities associated with your account.</p>
      <Card className="max-w-xl p-4">
        <form onSubmit={submit} className="flex flex-col gap-3">
          <Label htmlFor="identity-name">Organiser name</Label>
          <Input
            id="identity-name"
            required
            value={name.value}
            onChange={(event) => {
              name.value = event.currentTarget.value;
            }}
          />
          <Button
            type="submit"
            isDisabled={pending.value || !name.value.trim()}
          >
            {pending.value ? "Creating…" : "Create Organiser"}
          </Button>
        </form>
      </Card>
      {error.value && (
        <p role="alert" className="text-danger">
          {error.value}
        </p>
      )}
      {loading.value ? (
        <p role="status">Loading Organisers…</p>
      ) : (
        <ul className="divide-y divide-border">
          {resource.identities.value.map((item) => (
            <li className="py-3" key={item.identifier}>
              {item.name}
            </li>
          ))}
        </ul>
      )}
      {!loading.value && !resource.identities.value.length && (
        <p>No responsible Organisers yet.</p>
      )}
      <Button variant="secondary" onPress={load}>
        Refresh
      </Button>
    </>
  );
};
export { Identities };
