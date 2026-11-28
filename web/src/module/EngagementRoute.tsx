// The Engagement Centre of a module (/m/:id/engagement): what the learner understood, struggles with and asked,
// with privacy controls. The page itself is engagement/EngagementCentre.
import { EngagementCentre } from "../engagement/EngagementCentre";
import { useShell } from "./context";

export function EngagementRoute() {
  const { moduleId } = useShell();
  return (
    <main id="main" className="la-panelpage">
      <div className="page-head"><div className="wrap">
        <h1>Engagement</h1>
        <p className="lead">What this module knows about how you learn. Correct or delete anything.</p>
      </div></div>
      <section className="sec" id="engagement" data-title="Engagement"><div className="wrap">
        <EngagementCentre spaceId={moduleId} />
      </div></section>
    </main>
  );
}
