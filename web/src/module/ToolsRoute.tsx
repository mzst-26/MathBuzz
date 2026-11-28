// The Tools page of a module (/m/:id/tools): which local tools are installed, what each adds to this module, how to
// install the missing ones and whether tool code runs in the OS sandbox. The panel itself is tools/ToolsPanel.
import { ToolsPanel } from "../tools/ToolsPanel";

export function ToolsRoute() {
  return (
    <main id="main" className="la-panelpage">
      <div className="page-head"><div className="wrap">
        <h1>Tools</h1>
        <p className="lead">Free local programs for diagrams, 3D models, runnable code and flashcards. All optional.</p>
      </div></div>
      <section className="sec" id="tools" data-title="Tools"><div className="wrap">
        <ToolsPanel />
      </div></section>
    </main>
  );
}
