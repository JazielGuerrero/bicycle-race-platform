import { Button } from "@heroui/react/button";
import { Skeleton } from "@heroui/react/skeleton";
import { Typography } from "@heroui/react/typography";
import { useSignal } from "@preact/signals";
import { LocationProvider, useLocation } from "preact-iso";
import { useEffect } from "preact/hooks";
import { CalendarPage } from "./editions/CalendarPage";
import { EditionPage } from "./editions/EditionPage";
import { OrganiserPage } from "./organiser/OrganiserPage";
import { Header } from "../components/Header";
import { AccountForm } from "../features/account/AccountForm";
import { ACCOUNT } from "../state/account";
import { protectedRoute, returnDestination, roleHome } from "./routes";

const Shell = () => {
  const location = useLocation();
  const checking = useSignal(true);
  const sessionError = useSignal("");
  const menu = useSignal(false);
  const signingOut = useSignal(false);
  const signOutError = useSignal("");
  const registeredEmail = useSignal("");

  const restore = async () => {
    checking.value = true;
    sessionError.value = "";
    const result = await ACCOUNT.getSession();
    if (result.error !== undefined && result.status !== 401)
      sessionError.value = result.error;
    checking.value = false;
  };

  useEffect(() => {
    restore();
  }, []);
  useEffect(() => {
    menu.value = false;
    const frame = requestAnimationFrame(() =>
      document.querySelector<HTMLElement>("main h1")?.focus(),
    );
    return () => cancelAnimationFrame(frame);
  }, [location.path, checking.value]);

  useEffect(() => {
    if (signingOut.value) {
      if (location.path === "/editions" && !ACCOUNT.state.user.value)
        signingOut.value = false;
      return;
    }
    if (checking.value || sessionError.value) return;
    if (protectedRoute(location.path) && !ACCOUNT.state.user.value) {
      location.route(
        "/sign-in?return=" + encodeURIComponent(location.path),
        true,
      );
    }
    if (
      ACCOUNT.state.user.value &&
      ["/sign-in", "/sign-up"].includes(location.path)
    ) {
      location.route(
        returnDestination(location.query.return, ACCOUNT.state.user.value.role),
        true,
      );
    }
  }, [
    location.path,
    checking.value,
    sessionError.value,
    ACCOUNT.state.user.value,
    signingOut.value,
  ]);

  const signOut = async () => {
    signingOut.value = true;
    signOutError.value = "";
    const result = await ACCOUNT.deleteSession();
    if (result.error !== undefined) {
      signingOut.value = false;
      signOutError.value = result.error;
      return;
    }
    registeredEmail.value = "";
    location.route("/editions", true);
  };

  const route = protectedRoute(location.path);
  const publicCalendar = location.path === "/" || location.path === "/editions";
  const editionId = /^\/editions\/([^/]+)$/.exec(location.path)?.[1];
  const publicPage = publicCalendar || !!editionId;
  return (
    <>
      <a
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-3"
        href="#main"
      >
        Skip to main
      </a>
      <Header
        user={
          checking.value || sessionError.value ? null : ACCOUNT.state.user.value
        }
        path={location.path}
        menuOpen={menu.value}
        onToggle={() => {
          menu.value = !menu.value;
        }}
        onSignOut={signOut}
        signingOut={signingOut.value}
      />
      <main
        id="main"
        className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 lg:px-8"
      >
        {signOutError.value && (
          <p role="alert" className="text-danger">
            {signOutError.value} Try signing out again.
          </p>
        )}
        {sessionError.value && publicPage && (
          <div className="flex flex-col items-start gap-3">
            <p role="alert">{sessionError.value}</p>
            <Button onPress={restore}>Retry session</Button>
          </div>
        )}
        {checking.value ? (
          <div
            role="status"
            aria-label="Checking session"
            className="flex flex-col gap-4"
          >
            <Skeleton className="h-8 w-48 rounded-lg" />
            <Skeleton className="h-32 w-full rounded-xl" />
          </div>
        ) : sessionError.value && !publicPage ? (
          <div className="flex flex-col items-start gap-3">
            <Typography.Heading level={1} tabIndex={-1}>
              Session unavailable
            </Typography.Heading>
            <p role="alert">{sessionError.value}</p>
            <Button onPress={restore}>Retry</Button>
            <a href="/editions">Editions</a>
          </div>
        ) : route ? (
          ACCOUNT.state.user.value ? (
            ACCOUNT.state.user.value.role === route.role ? (
              route.role === "organiser" ? (
                <OrganiserPage path={location.path} />
              ) : (
                <Typography.Heading level={1} tabIndex={-1}>
                  {route.title}
                </Typography.Heading>
              )
            ) : (
              <>
                <Typography.Heading level={1} tabIndex={-1}>
                  Forbidden
                </Typography.Heading>
                <p>Your account does not have access to this page.</p>
                <a href={roleHome(ACCOUNT.state.user.value.role)}>
                  Back to your home
                </a>
              </>
            )
          ) : (
            <p role="status">Sign in to continue.</p>
          )
        ) : ["/sign-in", "/sign-up"].includes(location.path) ? (
          !ACCOUNT.state.user.value && (
            <AccountForm
              key={location.path}
              register={location.path === "/sign-up"}
              initialEmail={registeredEmail.value}
              created={!!registeredEmail.value}
              onRegistered={(email) => {
                registeredEmail.value = email;
                const query = location.query.return
                  ? "?return=" + encodeURIComponent(location.query.return)
                  : "";
                location.route("/sign-in" + query);
              }}
              onSignedIn={(user) => {
                registeredEmail.value = "";
                location.route(
                  returnDestination(location.query.return, user.role),
                  true,
                );
              }}
            />
          )
        ) : publicCalendar ? (
          <CalendarPage />
        ) : editionId ? (
          <EditionPage identifier={editionId} />
        ) : (
          <>
            <Typography.Heading level={1} tabIndex={-1}>
              {/^\/editions\/[^/]+$/.test(location.path)
                ? "Edition unavailable"
                : "Page unavailable"}
            </Typography.Heading>
            <a href="/editions">Back to Editions</a>
          </>
        )}
      </main>
    </>
  );
};

const App = () => (
  <LocationProvider>
    <Shell />
  </LocationProvider>
);

export { App };
