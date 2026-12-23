# AGENTS.md

## Overview

This repository is a web application organized around four layers:

- `src/state/` — domain logic, application state, and backend integration.
- `src/features/` — UI and behavior for specific use cases.
- `src/pages/` — route-level composition and navigation.
- `src/components/` — reusable, presentation-focused UI primitives.

Keep domain logic independent of UI concerns, keep UI state local to the feature/page that owns it, and prefer cohesive modules over excessive file fragmentation.

## Project Structure

```text
src/
├─ config/
│  └─ api.ts
├─ state/
│  ├─ authz/
│  ├─ account/
│  └─ ...
├─ pages/
│  ├─ sign_in/
│  ├─ home/
│  └─ ...
├─ features/
│  ├─ quickstart/
│  │  └─ components/
│  ├─ your_work/
│  └─ ...
└─ components/
   ├─ headers/
   ├─ footers/
   └─ ...
```

### `src/config/`

Contains static, declarative configuration such as:

- Theme definitions.
- Backend API URL constants.
- Environment-level settings.

Do not put application logic in configuration files.

### `src/state/`

Contains business/domain logic and application state. It may use browser APIs such as `localStorage`, URL APIs, or crypto, but must remain decoupled from UI concerns.

State modules must be:

- Unit testable without UI.
- Easy to test by mocking backend calls and external dependencies.
- Organized by domain/use case.
- Encapsulated so consumers cannot mutate internal state directly.
- The source of truth for business rules and data transformations.

### `src/pages/`

Contains top-level route components. A page:

- Represents a direct URL entry point.
- Composes one or more features.
- Contains minimal logic.
- Focuses on layout and composition.

Pages decide how features are composed, including whether a component is rendered inside a modal/dialog.

### `src/features/`

Contains self-contained UI implementations for specific use cases. A feature:

- Integrates with one or more state modules.
- Owns its UI components, local UI state, and event handlers.
- Represents a logical slice of functionality.
- Keeps components used only by that feature in its own `components/` directory (see Core Coding Principle 14).

### `src/components/`

Contains foundational reusable UI components and styling primitives, including generic controls, layout primitives, headers/footers, and design-system utilities.

Components must be stateless, reusable, and presentation-focused.

Components here are shared across features. A component that is directly and only used by a single feature belongs in that feature's `components/` directory instead (see Core Coding Principle 14).

## Technology

### Preact

Use Preact 11 and its React 19 compatibility APIs.

Use Preact as the UI framework. Keep the framework layer thin and prefer stable browser capabilities over unnecessary framework abstractions.

### Preact Signals

Signals are the standard mechanism for reactive state.

**Use `useEffect` for component lifecycle work**, including requests on mount and cleanup on unmount. Use `useSignalEffect` when an effect should rerun as the signals it reads change. State management hooks such as `useState` and `useReducer` are prohibited. Use Signals for component state.

Do not apply React-style optimization patterns by default. Signals provide reactive updates without requiring component memoization, function memoization, dependency arrays, or memoized selectors.

Use:

- `useSignal` for local UI state.
- `useComputed` for derived reactive UI state.

Read signals at the point of use. This applies to local signals from `useSignal`, computed signals from `useComputed`, and shared signals from `src/state/`.

- For conditions, lists, and props that require a plain value, read `.value` where the value is needed. For example, use `disabled={isDisabled.value}`. Never assign a signal's `.value` to a local variable in the component's render scope. Read the same signal's `.value` at each point of use, even when the component uses it multiple times.
- Native JSX text children can receive the signal itself, as in `<span>{label}</span>`, so Preact Signals can update the text node directly. Read `.value` for text passed through third-party components or their render callbacks, which can process children as React elements. Reading `.value` during render subscribes the component.
- Use `useComputed` for reusable derived values. Capture a local snapshot inside a callback when an operation needs a consistent value across multiple steps.

### HeroUI / Tailwind CSS

Use HeroUI v3 as the exclusive general-purpose component library. Import components directly from their `@heroui/react/<component>` entry points and use the default `@heroui/styles` theme after Tailwind CSS v4. Do not add wrappers for controls or recreate HeroUI primitives.

Use HeroUI Typography and Label directly. Use HeroUI semantic colors (`background`, `foreground`, `surface`, `muted`, `border`, `accent`, `success`, `warning`, `danger`) instead of application-specific theme tokens or palette overrides. The document's `data-theme` follows the system light/dark preference.

Keep Preact 11 and Signals. HeroUI's internal React hooks run through Preact compatibility; application state continues to use Signals. Preserve specialized components for charts and application behavior that HeroUI does not provide.

### Axios

Use Axios for backend HTTP requests when request cancellation, interceptors, or robust error-handling patterns are needed. `fetch` is allowed when appropriate, but Axios is preferred for these cases.

### TypeScript

Use TypeScript throughout the project. Prefer strong typing, inference, clear data structures, and compiler checks to improve correctness and maintainability.

## Skills

The `skills/` directory contains agent skills. Each skill folder has a `SKILL.md` that defines when and how to use it; load the relevant skill whenever its subject comes up and follow its usage definition.

| Skill                  | Use when the work involves                                                                            |
| ---------------------- | ----------------------------------------------------------------------------------------------------- |
| `better-accessibility` | Accessibility compliance and best practices: focus, keyboard, ARIA, forms and screen readers.         |
| `better-layout`        | Grouping, alignment, reading order, progressive disclosure and other details that make a good layout. |
| `better-writing`       | Improving product copy in the project.                                                                |
| `better-typography`    | Type scale, spacing, sizing, variable fonts, OpenType features, wrapping and truncation.              |
| `better-colors`        | Building or reviewing a color system: palettes, semantic tokens, formats and contrast.                |
| `better-ui`            | UI polish: border radius, optical alignment, surface depth, icons, hit areas and motion.              |
| `better-interface`     | A cross-discipline interface review that combines all `better-*` skills into one ranked report.       |
| `vite`                 | Vite configuration, the plugin API, SSR, or version-specific migrations.                              |
| `vitest`               | Writing tests, mocking, configuring coverage or working with test filtering and fixtures.             |

Project precedence: follow `AGENTS.md`, `DESIGN.md`, and existing shared components before generic skill recipes. Skills provide topic guidance; they do not redefine this repository's tokens, typography variants, component APIs, or dependency policy.

## Dependencies Policy

Third-party dependencies are **not allowed by default**.

A new dependency must:

1. Be explicitly justified.
2. Be reviewed.
3. Be added to the project's whitelist.

Prefer implementing small functionality internally when it can be done reliably and safely. Avoid unnecessary package additions to reduce supply-chain risk, build overhead, and maintenance burden.

### Whitelist

- `prettier`, `eslint`, `typescript-eslint` — development-only tools for the required local formatting and TypeScript lint gates introduced with the frontend foundation; no runtime dependency changes.

- `@lobehub/editor` — explicitly requested for PD-112 to replace the chat textarea with Lobe ChatInput and Editor; uses the existing Preact compatibility aliases.

- `remark-gfm` — WOR-240 Markdown table parsing for the existing `react-markdown` Chat renderer; avoids a custom Markdown parser and retains HTML filtering.

- `@types/node` — development types for existing Node APIs in build configuration and Parquet fixture tests; declared directly after removing the history database dependency that supplied them transitively.

- `hyparquet` — explicitly requested for WOR-237 for reading conversation history Parquet files.

- `react-syntax-highlighter` and `@types/react-syntax-highlighter` — explicitly requested for WOR-237 tool-output highlighting and library-provided line numbers; compatible with the existing Preact aliases.

- `lucide-react` — requested by WOR-229 for the repository, tracks, and space sidebar icons; runs through the existing Preact compatibility aliases.

- `@internationalized/date` — HeroUI date-range picker date values and ISO date parsing; required for track start/due date selection.

- `@heroui/react`, `@heroui/styles` — required by WOR-228 as the exclusive general-purpose UI library and default theme, including accessible notifications. Library internals use Preact compatibility; application state uses Signals.

- `react-markdown` — requested by product to render task Requirements and agent chat text as Markdown; uses the existing Preact compatibility aliases and HeroUI typography renderers.

- `preact`, `@preact/signals`, `preact-iso` — the UI runtime and router.
- `tailwindcss`, `@tailwindcss/vite` — styling system.
- `d3` — requested by product for the interactive code churn time-series chart on the repository view (`src/features/repository/components/ChurnChart.tsx`), which needs d3's zoom/pan behavior, dynamic time aggregation and tooltip plumbing; imported as scoped ESM named exports so the bundler tree-shakes unused d3 modules.

## Testing

Component test cases are prohibited. Test domain logic, state actions, and backend integration independently of UI components.

## Continuous Integration

Pull request checks run automatically after every push.

**Never wait for, poll, or block on pull request checks.** Waiting on CI — polling check runs or workflow conclusions, sleeping until checks finish, or gating any next step on their result — is **totally prohibited**: it stalls and breaks the automation system.

Instead: run the full local gate sequence (`prettier` check, `lint:check`, `tsc --noEmit`, `vitest run`, build), push, and continue with the next step immediately. The checks complete on their own; do not wait for them.

## Core Coding Principles

### 1. Components own their inside; parents own the outside

UI components must not apply external margins to their root element.

- Components own internal spacing such as padding.
- Parents own external spacing.
- Nested component borders should touch/stack cleanly unless the parent explicitly adds spacing.

Do not use root margins to make a component fit a particular context.

### 2. Prefer cohesive files over one-function-per-file

Do not create a separate file for every small function.

A file may be large (including 500–1,000 lines) when it represents a cohesive piece of business logic. Group related operations into meaningful modules.

Prefer:

```text
state/account/index.ts
```

containing related account operations over separate files such as:

```text
createAccount.ts
updateAccount.ts
deleteAccount.ts
getAccount.ts
```

A file should represent a concept, not an artificially small unit.

### 3. Use `const` + arrow functions

Every function in the codebase must use `const` + arrow syntax.

Do not prefix function calls with `void`.

Good:

```ts
export const myAction = async () => {
  // ...
};
```

Do not use:

```ts
export async function myAction() {
  // ...
}
```

This applies to exported functions and private helpers.

### 4. UI components use separate named exports

Define UI components first and export them afterward:

```tsx
const MyComponent = () => {
  // ...
};

export { MyComponent };
```

Do not use inline exports for UI components:

```tsx
export const MyComponent = () => {
  // ...
};
```

This rule applies specifically to UI components. State/business-logic functions may use inline exports such as `export const myFn = ...`.

### 5. Stateless components use implicit returns

A stateless UI component should use an implicit JSX return:

```tsx
const MyComponent = ({ name }: Props) => <p>{name}</p>;
```

Do not use a block body with an explicit `return` for a stateless component.

Use a block body when the component contains state or meaningful control/behavior logic.

### 6. UI component filenames are PascalCase

A UI component filename must be PascalCase and exactly match the component it exports.

Example:

```text
src/components/FooComponent.tsx
```

```tsx
const FooComponent = () => {
  // ...
};

export { FooComponent };
```

### 7. Expected failures use Result/Either-style values

Application and state functions must not throw exceptions to signal expected domain/runtime failures.

Represent success/failure using a Result/Either-style return value, for example:

```ts
export interface Result<T> {
  data?: T;
  error: string;
}
```

Expected failures such as invalid input, missing users, and backend failures belong in the result value.

#### Exception: assertions for programming errors

`throw` is allowed only for assertions that identify incorrect API usage or implementation errors that should never occur when the API is used correctly:

```ts
export const myAction = (someValue) => {
  if (!someValue) {
    throw new Error(
      "implementation error, expected someValue to be set, got undefined",
    );
  }

  // ...
};
```

Do not use `throw` for normal domain/runtime failures.

### 8. Backend-only actions may return the backend result

If an action only triggers a backend operation and does not modify frontend state, it may return the backend operation's success/error result directly.

Use this when:

- There is no local frontend state to update.
- The backend remains the source of truth.
- The UI only needs to know whether the operation succeeded or failed.

### 9. UI-specific state stays in the feature/page

UI state belongs directly inside the feature or page component that owns it.

Use `useSignal` and `useComputed`:

```tsx
const MyFeature = () => {
  const isOpen = useSignal(false);
  const filteredItems = useComputed(() => {
    // ...
  });

  // ...
};
```

Do not extract component-specific UI state into `src/state/` or small external state files.

Examples of UI state include:

- Modal open/closed state.
- Form fields.
- Selected IDs.
- Filters.
- Spinners/loading state.
- Temporary input values.

Large cohesive feature files are acceptable; do not modularize solely to reduce line count.

### 10. Form fields are never domain state

Form field signals such as `name`, `email`, and `selectedId` are UI concerns.

They must live in:

- The owning feature/page component via `useSignal`, or
- A UI-level shared module when genuinely shared.

They must not live in `src/state/`.

### 11. Components own their loading state

A UI component that performs an async request/task is responsible for its own loading state using `useSignal`.

The application state layer must not own UI-operation loading flags.

This keeps:

- Data and business logic in state.
- Loading indicators, disabled controls, and other presentation behavior in the component.

Use `useComputed` when deriving reactive UI values from application state.

### 12. Components must not wrap themselves in modals

Design-system and feature components must not embed themselves in `Modal`, `Dialog`, or similar containers unless the component's core purpose is to be a modal/dialog.

Good:

```tsx
const Page = () => (
  <Dialog>
    <UserForm />
  </Dialog>
);
```

Bad:

```tsx
const UserForm = () => <Dialog>{/* ... */}</Dialog>;
```

Pages or higher-level feature orchestrators decide whether a component is displayed in a modal. This keeps components reusable both inside and outside dialogs.

### 13. Component props use a named `Props` interface

Define a component's props as a named interface and destructure the props in the signature. Do not declare prop shapes inline in the parameter list.

Good:

```tsx
interface Props {
  name: string;
}

const MyComponent = ({ name }: Props) => <p>{name}</p>;
```

Bad:

```tsx
const MyComponent = (props: { name: string }) => <p>{props.name}</p>;
```

When a single file contains several components that accept props, give each interface a distinct descriptive name (for example `CrumbListProps`), keeping the same destructured style.

### 14. Feature-private components live in the feature's `components/` directory

A feature may define its entry component at the feature root (for example `src/features/repository/RepositoryPanels.tsx`). Components that are directly and only used by that feature must be defined in the feature's `components/` directory:

```text
src/features/repository/
├─ RepositoryPanels.tsx   # feature entry; composes the feature's components
└─ components/
   ├─ StatCards.tsx       # used only by the repository feature
   └─ TicketOverview.tsx  # used only by the repository feature
```

A component used by two or more features belongs in `src/components/` instead.

This keeps `src/components/` reserved for genuinely shared primitives while feature-specific components stay close to the feature that owns them.

### 15. Use `if` statements for state-based component returns

When a component returns different JSX based on its state, use `if` statements with explicit returns instead of a ternary expression.

```tsx
const MyComponent = ({ isEmpty }: Props) => {
  if (isEmpty) return <EmptyState />;

  return <ItemList />;
};
```

### 16. Write static CSS classes directly in JSX

Do not define a constant solely to hold a static CSS class string and pass that constant to a JSX `class` prop. Put the classes directly on the element, including when the same class string is used by multiple elements. Keep dynamic class values and component `class` props when the styling depends on data or caller input.

### 17. Use identifiers for component keys

Use an object's unique identifier as its component key. Use string interpolation when composing keys from route or object identifiers, for example combining a Track identifier and Ticket identity. Do not use `JSON.stringify()` to generate keys.

## State Architecture

### Directory structure

Every state module under `src/state` must have its own directory named after its domain/use case:

```text
src/state/account/
├─ index.ts        # mandatory
├─ state.ts        # mandatory; name may vary
├─ _backend.ts     # optional
├─ types.ts        # optional
└─ other-state.ts  # optional for large domains
```

### `index.ts`

`index.ts` is the public interface of the state module.

It must export a **single immutable object**, named in `UPPER_CASE`, containing:

- `state` — exported readonly signals for the use case.
- Actions — functions that modify or interact with state.

Example:

```ts
import { foo, bar, baz, createFoo, updateFoo, mergeBarAndFoo } from "./state";

export const USE_CASE = {
  state: {
    foo,
    bar,
    baz,
  },
  createFoo,
  updateFoo,
  mergeBarAndFoo,
} as const;
```

Consumers should use this public object rather than reaching into internal implementation details.

### `state.ts`

`state.ts` contains the actual state logic.

Rules:

1. Create state with `createState()`.
2. Export only readonly views of signals.
3. Update internal state through actions.
4. Split into multiple state files only when the domain becomes large enough to warrant it.

Example:

```ts
import { createState } from "shared";
import { backend_CreateFoo } from "./_backend";
import type { Foo } from "./types";

const _fooState = createState<Foo>({
  // default value
});

export const foo = _fooState.state;

export const createFoo = async (args: {}) => {
  // Validate input when applicable.
  const transformedArgs = someTransformation(args);
  const result = await backend_CreateFoo(
    transformedArgs.val1,
    transformedArgs.val2,
  );

  if (result.error) {
    // Handle/log error as appropriate.
  }

  return result.data;
};
```

`createState()` provides encapsulated writable state while exposing a readonly state view.

### `_backend.ts`

Use `_backend.ts` for backend integration for a state use case.

Rules:

- Prefix every backend function with `backend_`.
- Route all backend calls through `doRequest()`.
- Keep backend functions thin.
- Do not use `async`/`await` unless it is needed to construct request parameters.
- Return the raw API response shape.
- Do not extract or transform response data in `_backend.ts`; do that in `state.ts`.
- Do not handle authentication concerns in backend functions.
- Define the domain base URL as a file-level `const BASE`.
- Add meaningful JSDoc describing the endpoint and behavior that is not obvious from the signature.
- Do not add explicit return type annotations when TypeScript can infer them from `doRequest`'s generic.

Example:

```ts
import { doRequest } from "../shared";
import type { Foo, Bar } from "./types";

const BASE = "/api/v1/foo";

/** `GET /api/v1/foo/bars` — external 3rd-party catalog, no pagination */
export const backend_getBars = () => doRequest<{ bars: Bar[] }>(`${BASE}/bars`);

/** `POST /api/v1/foo/create` — persists a new resource */
export const backend_createFoo = (dto: Foo) =>
  doRequest(`${BASE}/create`, {
    method: "POST",
    body: dto,
  });
```

### `types.ts`

Use `types.ts` only when the state module requires new domain-specific interfaces or types.

Keep types local to the domain they describe.

## Backend and Action Error Handling

Do not add request revision, version, generation counters, or pending-promise deduplication to backend actions. Keep requests simple; callers own loading and error state.

Every action that calls a backend function must:

1. Call the backend function.
2. Check the returned result for an error.
3. Log backend errors with `console.error`.
4. Return the error result unchanged when an error occurs.
5. Return the successful data when the request succeeds.

Example:

```ts
export const createFoo = async (dto: CreateFooDto): Promise<Response<Foo>> => {
  if (!dto.name?.trim()) return { error: "Name is required" };
  if (!dto.email?.trim()) return { error: "Email is required" };

  const res = await backend_createFoo(dto);

  if (res.error) {
    console.error(res.error);
    return res;
  }

  return { data: res.data! };
};
```

When transforming backend data:

```ts
export const getBars = async (): Promise<Response<Bar[]>> => {
  const res = await backend_getBars();

  if (res.error) {
    console.error(res.error);
    return res;
  }

  return { data: res.data!.bars ?? [] };
};
```

The non-null assertion on `res.data` is acceptable after the error guard when the result type cannot otherwise be narrowed by TypeScript.

## Validation

Keep validation inline in the action when only one action uses it:

```ts
export const createFoo = async (dto: CreateFooDto) => {
  if (!dto.name?.trim()) return { error: "Name is required" };
  // More inline checks...
  return backend_createFoo(dto);
};
```

If the same validation is shared by two or more actions:

- Define it as a `const` arrow function at the top of `state.ts`.
- Reuse it from the actions.
- Do not extract it into a separate file unless the broader architecture explicitly requires it.

## Action Naming and Ordering

Exported actions should use an operation prefix where applicable, and actions in `state.ts` should be grouped by prefix in this order:

| Prefix    | Purpose          | Example               |
| --------- | ---------------- | --------------------- |
| `get*`    | Read/fetch       | `getBars()`           |
| `create*` | Create           | `createFoo(dto)`      |
| `update*` | Update           | `updateBaz(id, data)` |
| `upsert*` | Create or update | `upsertFoo(data)`     |
| `delete*` | Delete           | `deleteBar(id)`       |

Actions without one of these prefixes (for example `checkout`) come after the prefixed groups.

## Source Code Language

All source code identifiers, JSDoc comments, and inline comments must be written in English.

User-facing strings may use the target market language. This includes validation messages and labels.

## `createState`

The shared `createState` helper follows this model:

```ts
import type { ReadonlySignal } from "@preact/signals-core";
import { computed, signal } from "@preact/signals-core";

export type State<T> = ReadonlySignal<T>;

export type UpdateState<T> = (newState: (oldState: T) => T) => void;

export const createState = <T>(defaultValue: T) => {
  const state = signal(defaultValue);
  const stateReadonly = computed(() => state.value);

  const updateState: UpdateState<T> = (newState) =>
    (state.value = newState(state.value));

  return {
    updateState,
    state: stateReadonly,
  };
};
```

The important contract is:

- Writable state stays encapsulated.
- Consumers receive readonly state.
- Mutations happen through actions/update functions.
- State exposure and mutation remain separate.

## `doRequest`

Backend requests should use the shared `doRequest` abstraction, which centralizes HTTP behavior and converts expected failures into result values.

Its contract is conceptually:

```ts
export const doRequest = async <T>(
  url: string,
  options?: {
    method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
    body?: unknown;
    params?: Record<string, string>;
  },
): Promise<Response<T>> => {
  // Axios request.
  // Convert expected errors to { error: string }.
};
```

Do not bypass `doRequest()` for state-module backend operations.

## Features and Pages

Features and pages may vary in complexity; there is no mandatory one-size-fits-all implementation structure.

Follow these boundaries:

- **State:** domain logic, application data, backend integration, reactive domain state.
- **Feature:** UI plus behavior for a specific use case.
- **Page:** route-level composition and layout.
- **Component:** reusable presentation primitive.

Keep UI-specific state in the feature/page, keep business rules in state modules, and let pages/orchestrators control high-level composition such as dialogs.

## Quick Review Checklist

Before submitting code, verify:

- [ ] New dependencies are justified, reviewed, and whitelisted.
- [ ] No unnecessary one-function-per-file fragmentation was introduced.
- [ ] Functions use `const` + arrow syntax.
- [ ] UI components use separate named exports.
- [ ] Stateless components use implicit JSX returns.
- [ ] State-based component returns use `if` statements instead of ternaries.
- [ ] UI component filenames are PascalCase and match their component names.
- [ ] UI primitives use HeroUI directly with its default theme and semantic colors.
- [ ] No UI component root applies an external margin.
- [ ] UI-specific state uses Signals locally in the owning feature/page.
- [ ] Form fields are not placed in `src/state/`.
- [ ] Async UI operations manage their own loading state.
- [ ] Components do not wrap themselves in modals/dialogs unless they are modal components.
- [ ] Expected failures are returned as Result/Either-style values rather than thrown.
- [ ] `throw` is used only for programming-error assertions.
- [ ] State is created with `createState()` and only readonly state is exposed.
- [ ] State-module backend calls go through `doRequest()`.
- [ ] Backend functions are thin, prefixed with `backend_`, and do not transform response data.
- [ ] Backend functions contain useful endpoint JSDoc.
- [ ] Backend base URLs are file-level `const BASE` values.
- [ ] Backend errors are checked, logged, and returned by actions.
- [ ] Validation is inline unless genuinely shared by multiple actions.
- [ ] Actions follow the required naming/order conventions.
- [ ] Source identifiers, comments, and JSDoc are in English.
- [ ] Static CSS class strings are written directly in JSX `class` props, not stored in constants.

## Initial scaffold dependency decisions

The requested Preact/Signals/HeroUI/Tailwind stack is declared in package.json. The scaffold also permits @preact/preset-vite (Preact JSX/compatibility build integration), vite (frontend build), typescript (static checking), vitest (state-only runner), and @types/node (build configuration types). These are development dependencies. No test cases outside src/state are allowed. New product dependencies still follow the dependency-review policy above.
