import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource-variable/newsreader/opsz.css";
import "@fontsource-variable/newsreader/opsz-italic.css";
import "@fontsource-variable/inter";
import "@fontsource/stix-two-text/400.css";
import "@fontsource/stix-two-text/400-italic.css";
import "katex/dist/katex.min.css";
import "./styles/hub.css";
import "./styles/module.css";
import "./styles/app.css";
import App from "./App";
import { applyDisplay, readPreset, readTheme } from "./module/Display";
import { isMock } from "./module/mock";

// Display preset and light/dark before the first paint (Study Hub hub:display; la-theme).
applyDisplay(readPreset(), readTheme());
if (isMock()) document.documentElement.dataset.mock = "1";

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
