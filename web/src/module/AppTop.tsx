// The top bar of the app-level pages (home, installs, import, not found): the wordmark, where you are, the two app
// destinations and Display. Module pages use the ModuleShell bar instead.
import { DisplayMenu } from "./Display";
import { ReadAloudBar, ReadAloudSettingsHost } from "../readaloud";
import { paths } from "./router";

export function AppTop({ here }: { here?: "installs" | "import" | string }) {
  const crumb = here === "installs" ? "Installs" : here === "import" ? "Import a course" : here;
  return (
    <>
    <header className="hub-top la-apptop">
      <a className="brand" href="/">MathBuzz</a>
      <div className="crumbs">{crumb ? <span>{crumb}</span> : null}</div>
      <nav className="la-topgroup la-applinks" aria-label="Learn Anything">
        <a href={paths.home()} aria-current={!here ? "page" : undefined}>Modules</a>
        <a href={paths.import()} aria-current={here === "import" ? "page" : undefined}>Import</a>
        <a href={paths.installs()} aria-current={here === "installs" ? "page" : undefined}>Installs</a>
      </nav>
      <div className="la-topgroup"><DisplayMenu /><ReadAloudSettingsHost /></div>
    </header>
    <ReadAloudBar className="ra-float" title="Now reading" />
    </>
  );
}
