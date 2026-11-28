// Learn Anything: the teaching-environment creator. Routes (docs/MODULE_SYSTEM.md §1):
// /  ·  /m/:id  ·  /m/:id/u/:unitId  ·  /m/:id/map  ·  /m/:id/learning  ·  /m/:id/g/:goalId  ·  /m/:id/materials  ·  /m/:id/tools  ·  /m/:id/engagement  ·  /import  (old /s/:id → /m/:id)
import { useEffect, useRef } from "react";
import { MapRoute } from "./module/ConceptMap";
import { DashboardRoute } from "./module/Dashboard";
import { GoalRoute } from "./module/GoalPage";
import { MathBuzzApp } from "./mathbuzz/MathBuzzApp";
import { Home } from "./module/Home";
import { LearningRoute } from "./module/Learning";
import { MaterialsRoute } from "./module/Materials";
import { ToolsRoute } from "./module/ToolsRoute";
import { EngagementRoute } from "./module/EngagementRoute";
import { ImportPage, sharingApi } from "./sharing";
import { InstallsPage } from "./install";
import { AppTop } from "./module/AppTop";
import { ModuleShell } from "./module/ModuleShell";
import { navigate, parseRoute, paths, scrollToHash, useLinkInterception, useLocation } from "./module/router";
import { UnitRoute } from "./module/UnitRoute";

export default function App() {
  const loc = useLocation();
  useLinkInterception();
  const route = parseRoute(loc.pathname);
  const lastPath = useRef("");

  useEffect(() => { if (route.name === "redirect") navigate(route.to + location.search + location.hash, { replace: true }); }, [route]);
  // new page: top (or the anchor); same page with a new hash: the anchor
  useEffect(() => {
    if (loc.hash) scrollToHash(loc.hash);
    else if (lastPath.current !== loc.pathname) window.scrollTo(0, 0);
    lastPath.current = loc.pathname;
  }, [loc]);

  switch (route.name) {
    case "home": return <Home />;
    case "mathbuzz": return <MathBuzzApp page="start" />;
    case "diagnostic": return <MathBuzzApp page="diagnostic" />;
    case "mbpath": return <MathBuzzApp page="path" />;
    case "learn": return <MathBuzzApp page="learn" skillId={route.skillId} test={route.test} />;
    case "import": return (
      <>
        <AppTop here="import" />
        <main id="main" className="la-apppage"><div className="page-head"><div className="wrap"><h1>Import a course</h1>
          <ImportPage api={sharingApi} onOpen={(spaceId) => navigate(paths.dashboard(spaceId))} />
          </div></div></main>
      </>
    );
    case "installs": return (
      <>
        <AppTop here="installs" />
        <main id="main" className="la-apppage"><div className="page-head"><div className="wrap">
          <h1>Installs</h1>
          <InstallsPage />
          </div></div></main>
      </>
    );
    case "redirect": return null;
    case "notfound": return (
      <>
        <AppTop here="Not found" />
        <main id="main"><div className="page-head"><div className="wrap"><h1>Page not found</h1><p className="lead">There's nothing at {route.path}.</p><p><a href="/modules">Back to your modules</a></p></div></div></main>
      </>
    );
    default: {
      const page = route.name === "dashboard" ? <DashboardRoute />
        : route.name === "unit" ? <UnitRoute key={route.unitId} unitId={route.unitId} />
        : route.name === "map" ? <MapRoute />
        : route.name === "learning" ? <LearningRoute />
        : route.name === "goal" ? <GoalRoute goalId={route.goalId} />
        : route.name === "tools" ? <ToolsRoute />
        : route.name === "engagement" ? <EngagementRoute />
        : <MaterialsRoute />;
      return <ModuleShell route={route}>{page}</ModuleShell>;
    }
  }
}
