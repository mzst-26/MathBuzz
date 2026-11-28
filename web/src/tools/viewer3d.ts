// A small 3D viewer for GLB models: drag to turn, wheel or +/- to zoom, arrow keys to turn. It renders only when
// something changes, so an idle model costs nothing. Returns a function that frees the WebGL context.
import { boundsOf } from "./glb";

/* eslint-disable @typescript-eslint/no-explicit-any */
type Three = any;

export interface Orbit {
  theta: number;
  phi: number;
  distance: number;
}

const MIN_PHI = 0.1;
const MAX_PHI = Math.PI - 0.1;

// Turn an orbit by a pixel drag; phi stays away from the poles so the camera never flips
export function dragOrbit(orbit: Orbit, dx: number, dy: number): Orbit {
  const phi = Math.min(MAX_PHI, Math.max(MIN_PHI, orbit.phi - dy * 0.01));
  return { theta: orbit.theta - dx * 0.01, phi, distance: orbit.distance };
}

// Zoom an orbit; a positive step moves away, the distance stays between the limits
export function zoomOrbit(orbit: Orbit, step: number, nearest: number, farthest: number): Orbit {
  const distance = Math.min(farthest, Math.max(nearest, orbit.distance * Math.exp(step * 0.0015)));
  return { theta: orbit.theta, phi: orbit.phi, distance };
}

// The camera position of an orbit around a centre (y is up in glTF)
export function orbitPosition(orbit: Orbit, centre: [number, number, number]): [number, number, number] {
  const sinPhi = Math.sin(orbit.phi);
  return [
    centre[0] + orbit.distance * sinPhi * Math.sin(orbit.theta),
    centre[1] + orbit.distance * Math.cos(orbit.phi),
    centre[2] + orbit.distance * sinPhi * Math.cos(orbit.theta),
  ];
}

// Mount the model into the host element and return the clean-up function
export function mountViewer(T: Three, host: HTMLElement, model: any): () => void {
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  const canvas = renderer.domElement as HTMLCanvasElement;
  canvas.className = "la-art-canvas";
  canvas.tabIndex = 0;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "3D model. Drag or use the arrow keys to turn it, + and - to zoom.");
  host.appendChild(canvas);

  const scene = new T.Scene();
  scene.add(new T.AmbientLight(0xffffff, 1.1));
  const key = new T.DirectionalLight(0xffffff, 2.2);
  key.position.set(4, 8, 6);
  scene.add(key);
  const fill = new T.DirectionalLight(0xffffff, 0.8);
  fill.position.set(-6, 2, -4);
  scene.add(fill);
  scene.add(model);

  const bounds = boundsOf(T, model);
  const camera = new T.PerspectiveCamera(40, 1, bounds.radius / 100, bounds.radius * 100);
  let orbit: Orbit = { theta: 0.6, phi: 1.1, distance: bounds.radius * 3 };
  const nearest = bounds.radius * 1.2;
  const farthest = bounds.radius * 10;
  let queued = false;

  const draw = () => {
    queued = false;
    const position = orbitPosition(orbit, bounds.centre);
    camera.position.set(position[0], position[1], position[2]);
    camera.lookAt(bounds.centre[0], bounds.centre[1], bounds.centre[2]);
    renderer.render(scene, camera);
  };
  const redraw = () => {
    if (!queued) {
      queued = true;
      requestAnimationFrame(draw);
    }
  };
  const resize = () => {
    const width = Math.max(1, host.clientWidth);
    const height = Math.max(1, Math.round(width * 0.6));
    renderer.setSize(width, height);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    redraw();
  };

  let dragging = false;
  let lastX = 0;
  let lastY = 0;
  const onDown = (event: PointerEvent) => {
    dragging = true;
    lastX = event.clientX;
    lastY = event.clientY;
    canvas.setPointerCapture(event.pointerId);
  };
  const onMove = (event: PointerEvent) => {
    if (!dragging) {
      return;
    }
    orbit = dragOrbit(orbit, event.clientX - lastX, event.clientY - lastY);
    lastX = event.clientX;
    lastY = event.clientY;
    redraw();
  };
  const onUp = () => {
    dragging = false;
  };
  const onWheel = (event: WheelEvent) => {
    event.preventDefault();
    orbit = zoomOrbit(orbit, event.deltaY, nearest, farthest);
    redraw();
  };
  const onKey = (event: KeyboardEvent) => {
    const moves: Record<string, [number, number]> = {
      ArrowLeft: [-20, 0], ArrowRight: [20, 0], ArrowUp: [0, -20], ArrowDown: [0, 20],
    };
    if (moves[event.key]) {
      orbit = dragOrbit(orbit, moves[event.key][0], moves[event.key][1]);
    } else if (event.key === "+" || event.key === "=") {
      orbit = zoomOrbit(orbit, -200, nearest, farthest);
    } else if (event.key === "-") {
      orbit = zoomOrbit(orbit, 200, nearest, farthest);
    } else {
      return;
    }
    event.preventDefault();
    redraw();
  };

  canvas.addEventListener("pointerdown", onDown);
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerup", onUp);
  canvas.addEventListener("pointercancel", onUp);
  canvas.addEventListener("wheel", onWheel, { passive: false });
  canvas.addEventListener("keydown", onKey);
  const observer = new ResizeObserver(resize);
  observer.observe(host);
  resize();

  return () => {
    observer.disconnect();
    canvas.remove();
    renderer.dispose();
    renderer.forceContextLoss();
  };
}
