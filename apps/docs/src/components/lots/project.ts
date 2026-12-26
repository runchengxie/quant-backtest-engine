import { OrthographicCamera, Vector3 } from "three";

export type View = { yaw: number; elevation: number };
export const initialView = { yaw: -17, elevation: 42 };
export const planView = { yaw: 0, elevation: 89.99 };
export const width = 960;
export const height = 542;
export const x = (column: number) => (column === 0 ? -5.19 : -2.65 + 2.1 * (column - 1));
export const z = (lane: number) => (lane - 1) * 2.6;
const radians = Math.PI / 180;

export function orbit(view: View, dx: number, dy: number): View {
  return {
    yaw: Math.max(-32, Math.min(32, view.yaw - dx)),
    elevation: dy === 0 ? view.elevation : Math.max(33, Math.min(78, view.elevation + dy)),
  };
}

// Three.js supplies a real 3D camera. Project the printed faces into SVG so
// strokes and type stay sharp at page zoom, in print and without WebGL.
export function projection(view: View) {
  const camera = new OrthographicCamera(-1, 1, 1, -1, 0.01, 100);
  camera.position.setFromSphericalCoords(32, (90 - view.elevation) * radians, view.yaw * radians);
  camera.lookAt(0, 0, 0);
  camera.updateMatrixWorld();
  const unit = (x: number, y: number, z: number) => new Vector3(x, y, z).project(camera);
  const corners = [-7.38, 6.95].flatMap((x) => [-4.1, 3.9].flatMap((z) => [unit(x, 0, z), unit(x, 1.23, z)]));
  const xs = corners.map((v) => v.x);
  const ys = corners.map((v) => v.y);
  const centerX = (Math.min(...xs) + Math.max(...xs)) / 2;
  const centerY = (Math.min(...ys) + Math.max(...ys)) / 2;
  const scale = Math.min(
    (width - 32) / (Math.max(...xs) - Math.min(...xs)),
    (height - 12) / (Math.max(...ys) - Math.min(...ys)),
  );
  function point(x: number, y: number, z: number) {
    const p = unit(x, y, z);
    return { x: width / 2 + (p.x - centerX) * scale, y: height / 2 + (centerY - p.y) * scale };
  }
  // A ticket is one hundred drawing units wide. Its local axes rotate in
  // space, not in the screen plane, as the camera moves over the table.
  function plane(x: number, y: number, z: number, angle = 0, size = 1.72) {
    const c = (Math.cos(angle) * size) / 100,
      s = (Math.sin(angle) * size) / 100;
    const o = point(x, y, z),
      right = point(x + c, y, z + s),
      front = point(x - s, y, z + c);
    return (
      "matrix(" +
      [right.x - o.x, right.y - o.y, front.x - o.x, front.y - o.y, o.x, o.y]
        .map((v) => v.toFixed(4))
        .join(" ") +
      ")"
    );
  }
  return { point, plane };
}
