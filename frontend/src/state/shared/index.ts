import { computed, signal } from "@preact/signals";

export type Result<T> =
  | { data: T; error?: never; status?: number }
  | { error: string; data?: never; status?: number };

export const createState = <T>(initial: T) => {
  const writable = signal(initial);
  return {
    state: computed(() => writable.value),
    updateState: (update: (previous: T) => T) => {
      writable.value = update(writable.value);
    },
  };
};

const unauthorizedListeners = new Set<() => void>();

export const onUnauthorized = (listener: () => void) => {
  unauthorizedListeners.add(listener);
  return () => unauthorizedListeners.delete(listener);
};

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  params?: Record<string, string>;
  anonymous?: boolean;
};

export const doRequest = async <T>(
  url: string,
  options: RequestOptions = {},
): Promise<Result<T>> => {
  try {
    const query = options.params
      ? "?" + new URLSearchParams(options.params)
      : "";
    const response = await fetch(url + query, {
      method: options.method ?? "GET",
      credentials: "same-origin",
      headers:
        options.body === undefined || options.body instanceof FormData
          ? undefined
          : {
              "Content-Type":
                options.method === "PATCH"
                  ? "application/merge-patch+json"
                  : "application/json",
            },
      body:
        options.body instanceof FormData
          ? options.body
          : options.body === undefined
            ? undefined
            : JSON.stringify(options.body),
    });
    if (response.status === 401 && !options.anonymous) {
      unauthorizedListeners.forEach((listener) => listener());
    }
    if (response.status === 204) return { data: undefined as T, status: 204 };
    const envelope = await response.json();
    if (envelope && envelope.status === response.status) {
      if (response.ok && "data" in envelope && !("error" in envelope)) {
        return { data: envelope.data as T, status: response.status };
      }
      if (
        !response.ok &&
        typeof envelope.error === "string" &&
        !("data" in envelope)
      ) {
        return { error: envelope.error, status: response.status };
      }
    }
    return {
      error: "Unexpected server response. Please try again.",
      status: response.status,
    };
  } catch {
    return { error: "Unable to reach the service. Please try again." };
  }
};
