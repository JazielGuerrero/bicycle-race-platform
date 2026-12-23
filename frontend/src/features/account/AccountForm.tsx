import { Button } from "@heroui/react/button";
import { Input } from "@heroui/react/input";
import { Label } from "@heroui/react/label";
import { Description } from "@heroui/react/description";
import { Radio } from "@heroui/react/radio";
import { RadioGroup } from "@heroui/react/radio-group";
import { Typography } from "@heroui/react/typography";
import { useSignal } from "@preact/signals";
import { useLocation } from "preact-iso";
import { useRef } from "preact/hooks";
import { ACCOUNT } from "../../state/account";
import type { Role, User } from "../../state/account/types";

interface Props {
  register: boolean;
  initialEmail: string;
  created: boolean;
  onRegistered: (email: string) => void;
  onSignedIn: (user: User) => void;
}

const AccountForm = ({
  register,
  initialEmail,
  created,
  onRegistered,
  onSignedIn,
}: Props) => {
  const location = useLocation();
  const name = useSignal("");
  const email = useSignal(initialEmail);
  const password = useSignal("");
  const role = useSignal<Role | null>(null);
  const pending = useSignal(false);
  const error = useSignal("");
  const errorRef = useRef<HTMLParagraphElement>(null);
  const returnQuery = location.query.return
    ? "?return=" + encodeURIComponent(location.query.return)
    : "";

  const submit = async (event: SubmitEvent) => {
    event.preventDefault();
    if (pending.value) return;
    error.value = "";
    pending.value = true;
    const credentials = { email: email.value, password: password.value };
    const result = register
      ? await ACCOUNT.createUser({
          ...credentials,
          name: name.value,
          role: role.value as Role,
        })
      : await ACCOUNT.createSession(credentials);
    pending.value = false;
    if (result.error !== undefined) {
      error.value =
        result.status === 429
          ? "Too many sign-in attempts. Try again shortly."
          : !register && result.status === 401
            ? "Invalid email or password."
            : result.error;
      requestAnimationFrame(() => errorRef.current?.focus());
      return;
    }
    password.value = "";
    if (register) {
      onRegistered(credentials.email.trim().toLowerCase());
    } else {
      onSignedIn(result.data);
    }
  };

  return (
    <section className="mx-auto flex w-full max-w-md flex-col gap-6 rounded-xl border border-border bg-surface p-4 sm:p-8">
      <Typography.Heading
        level={1}
        className="text-2xl font-semibold"
        tabIndex={-1}
      >
        {register ? "Create account" : "Sign in"}
      </Typography.Heading>
      {!register && location.query.return && (
        <p role="status">Sign in to continue. Your session may have expired.</p>
      )}
      {!register && created && (
        <p role="status" className="text-success">
          Account created. Sign in to continue.
        </p>
      )}
      <form className="flex flex-col gap-4" onSubmit={submit}>
        {register && (
          <div className="flex flex-col gap-1">
            <Label htmlFor="account-name">Name</Label>
            <Input
              id="account-name"
              name="name"
              autoComplete="name"
              required
              value={name.value}
              onChange={(event) => {
                name.value = event.currentTarget.value;
              }}
            />
          </div>
        )}
        <div className="flex flex-col gap-1">
          <Label htmlFor="account-email">Email</Label>
          <Input
            id="account-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email.value}
            onChange={(event) => {
              email.value = event.currentTarget.value;
            }}
          />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="account-password">Password</Label>
          <Input
            id="account-password"
            name="password"
            type="password"
            required
            autoComplete={register ? "new-password" : "current-password"}
            value={password.value}
            onChange={(event) => {
              password.value = event.currentTarget.value;
            }}
          />
        </div>
        {register && (
          <RadioGroup
            name="role"
            value={role.value}
            isRequired
            onChange={(value) => {
              role.value = value as Role;
            }}
          >
            <Label>Role</Label>
            <Radio value="organiser">
              <Radio.Control>
                <Radio.Indicator />
              </Radio.Control>
              <Radio.Content>
                <Label>Organiser</Label>
                <Description>Manage race Editions.</Description>
              </Radio.Content>
            </Radio>
            <Radio value="team_lead">
              <Radio.Control>
                <Radio.Indicator />
              </Radio.Control>
              <Radio.Content>
                <Label>Team Lead</Label>
                <Description>Manage Teams, Riders and entries.</Description>
              </Radio.Content>
            </Radio>
          </RadioGroup>
        )}
        {error.value && (
          <p ref={errorRef} tabIndex={-1} role="alert" className="text-danger">
            {error.value}
          </p>
        )}
        <Button
          type="submit"
          fullWidth
          className="min-h-11"
          isDisabled={pending.value}
        >
          {pending.value
            ? "Please wait…"
            : register
              ? "Create account"
              : "Sign in"}
        </Button>
      </form>
      <div className="flex flex-col gap-2">
        {register ? (
          <p>
            Already registered? <a href={"/sign-in" + returnQuery}>Sign in</a>
          </p>
        ) : (
          <a href={"/sign-up" + returnQuery}>Create account</a>
        )}
        <a href="/editions">Back to Editions</a>
      </div>
      {!register && (
        <details className="border-t border-border pt-4">
          <summary className="cursor-pointer">Demo account help</summary>
          <p className="mt-2 text-sm text-muted">
            Organiser: jane@example.test
            <br />
            Team Lead: john@example.test
            <br />
            Team Lead: alex@example.test
            <br />
            Password: BicycleDemo2027!
          </p>
        </details>
      )}
    </section>
  );
};

export { AccountForm };
