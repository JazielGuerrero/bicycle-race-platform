import compat, { createPortal as preactCreatePortal } from "preact/compat";
import { options, type ComponentChildren } from "preact";

export {
  findDOMNode,
  flushSync,
  hydrate,
  render,
  unmountComponentAtNode,
  unstable_batchedUpdates,
  version,
} from "preact/compat";

// React Aria builds collections in a virtual document that implements
// createElement but omits createElementNS, which Preact 11 uses for portals.
export const createPortal = (
  children: ComponentChildren,
  container: Element | DocumentFragment,
) => {
  const owner = container.ownerDocument;
  if (
    owner &&
    typeof owner.createElementNS !== "function" &&
    typeof owner.createElement === "function"
  ) {
    Object.defineProperty(owner, "createElementNS", {
      value: (_namespace: string, name: string) => owner.createElement(name),
      configurable: true,
    });
  }
  return preactCreatePortal(children, container);
};

export default { ...compat, createPortal };

// React Aria spreads React's keyboard events into plain objects. Native
// keyboard properties live on the prototype in Preact's compatibility events.
const compatEvent = options.event;
options.event = (event) => {
  const result = compatEvent ? compatEvent(event) : event;
  if (result instanceof KeyboardEvent) {
    for (const property of [
      "key",
      "code",
      "keyCode",
      "charCode",
      "which",
      "location",
      "repeat",
      "altKey",
      "ctrlKey",
      "metaKey",
      "shiftKey",
      "isComposing",
      "target",
      "currentTarget",
      "type",
      "defaultPrevented",
      "timeStamp",
    ]) {
      let prototype = Object.getPrototypeOf(result);
      while (prototype) {
        const descriptor = Object.getOwnPropertyDescriptor(prototype, property);
        if (descriptor?.get) {
          Object.defineProperty(result, property, {
            ...descriptor,
            enumerable: true,
          });
          break;
        }
        prototype = Object.getPrototypeOf(prototype);
      }
    }
  }
  return result;
};
