import test from "node:test";
import assert from "node:assert/strict";
import {
  height,
  initialView,
  orbit,
  planView,
  projection,
  width,
  x,
  z,
} from "../src/components/lots/project.ts";

test("the overhead camera preserves rows and days while the oblique view shows stack height", () => {
  const plan = projection(planView);
  const angle = projection(initialView);
  const ticket = (camera: typeof plan, level: number) => camera.point(x(1), 0.055 + level * 0.112, z(0));
  assert.ok(Math.abs(ticket(plan, 0).y - ticket(plan, 9).y) < 0.02);
  assert.ok(ticket(angle, 0).y - ticket(angle, 9).y > 25);
  assert.ok(plan.point(x(1), 0, z(1)).y > plan.point(x(1), 0, z(0)).y);
  assert.ok(plan.point(x(1), 0, z(0)).x > plan.point(x(0), 0, z(0)).x);
});

test("every stack stays in view when orbiting to either limit", () => {
  for (const dx of [-120, 0, 120])
    for (const dy of [-120, 0, 120]) {
      const view = orbit(initialView, dx, dy);
      assert.ok(Math.abs(view.yaw) <= 32 && view.elevation >= 33 && view.elevation <= 78);
      const camera = projection(view);
      for (let lane = 0; lane < 3; lane++)
        for (let column = 0; column < 6; column++) {
          for (const edge of [-0.86, 0.86])
            for (const side of [-0.55, 0.55])
              for (const y of [0.055, 1.063]) {
                const p = camera.point(x(column) + edge, y, z(lane) + side);
                assert.ok(p.x > 0 && p.x < width && p.y > 0 && p.y < height);
              }
        }
    }
});
