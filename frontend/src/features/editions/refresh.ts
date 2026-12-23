import { useEffect } from "preact/hooks";
import type { Edition } from "../../state/editions";

export const useEditionRefresh = (
  editions: readonly Edition[],
  refresh: () => Promise<void>,
) => {
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === "visible") refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    const now = Date.now();
    const nextBoundary = Math.min(
      ...editions
        .filter(
          (edition) =>
            edition.status === "planned" || edition.status === "confirmed",
        )
        .flatMap((edition) => [
          edition.registration_deadline,
          edition.scheduled_start,
        ])
        .map((instant) => (instant ? Date.parse(instant) : NaN))
        .filter((instant) => instant > now),
    );
    const timer = Number.isFinite(nextBoundary)
      ? window.setTimeout(
          refresh,
          Math.min(nextBoundary - now + 100, 2_147_483_647),
        )
      : undefined;
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      window.clearTimeout(timer);
    };
  }, [editions]);
};
