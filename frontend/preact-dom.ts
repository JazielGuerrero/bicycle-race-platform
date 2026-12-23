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

// React Aria's virtual collection document lacks createElementNS and
// createTextNode, and its virtual elements lack remove(). Preact 11 uses
// these DOM methods when rendering and unmounting collection portals.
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
    const createVirtualNode = (name: string) => {
      const node = owner.createElement(name);
      if (typeof node.remove !== "function") {
        Object.defineProperty(node, "remove", {
          value: () => node.parentNode?.removeChild(node),
          configurable: true,
        });
      }
      return node;
    };
    Object.defineProperty(owner, "createElementNS", {
      value: (_namespace: string, name: string) => createVirtualNode(name),
      configurable: true,
    });
    if (typeof owner.createTextNode !== "function") {
      Object.defineProperty(owner, "createTextNode", {
        value: (data: string) =>
          // Keep text in the virtual tree for Preact's reconciliation, while
          // excluding it from React Aria's collection items and sibling keys.
          Object.assign(createVirtualNode("#text"), {
            nodeType: 3,
            data,
            isHidden: true,
          }),
        configurable: true,
      });
    }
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
