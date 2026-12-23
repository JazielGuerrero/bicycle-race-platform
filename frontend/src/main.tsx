import { render } from "preact";
import { App } from "./pages/App";
import "./style.css";

const systemTheme = matchMedia("(prefers-color-scheme: dark)");
const applyTheme = () => {
  document.documentElement.dataset.theme = systemTheme.matches
    ? "dark"
    : "light";
};
applyTheme();
systemTheme.addEventListener("change", applyTheme);

render(<App />, document.getElementById("app")!);
