// SPDX-License-Identifier: GPL-3.0-or-later
// Draws streets with the operations of wire's editor and saves them as the editor does.
// Only for test towns; a town drawn by hand comes from the editor itself.
//
//     node draw_streets.mjs wire_web_core.wasm streets.json roads.txt
//
// streets.json: [{"section": "local-street", "from": [x, y], "to": [x, y], "bend": [[x, y], [x, y]]}]
// A street that crosses or touches an earlier one joins it. "bend" holds its two handles.
import { readFileSync, writeFileSync } from "node:fs";
import createWireModule from "wire/wasm-generated/wire_web_core.js";
import { ROAD_TEMPLATE_PRESETS, seedRoadSections } from "wire/road_templates";

type Point = [number, number];
interface Street { section: string; from: Point; to: Point; bend?: [Point, Point] }

const [wasm, input, output] = process.argv.slice(2);
const wire = await createWireModule({ wasmBinary: readFileSync(wasm) });
const roads = new wire.RoadState();
const ids = new Map<string, number>();
const seeded = seedRoadSections((section) => {
  const result = roads.addRoadLayoutTemplate(section);
  ids.set(ROAD_TEMPLATE_PRESETS.find((item) => item.section === section)!.key, result.roadLayoutTemplateId);
  return result;
});
if (!seeded.ok) throw new Error(seeded.error);
for (const { section, from, to, bend } of JSON.parse(readFileSync(input, "utf8")) as Street[]) {
  const third = (t: number, k: 0 | 1): number => from[k] + (to[k] - from[k]) * t;
  const [a, b] = bend ?? [[third(1 / 3, 0), third(1 / 3, 1)], [third(2 / 3, 0), third(2 / 3, 1)]];
  const result = roads.addSegment({
    kind: bend ? "bezier" : "line",
    startX: from[0], startY: from[1], endX: to[0], endY: to[1],
    handleAX: a[0], handleAY: a[1], handleBX: b[0], handleBY: b[1],
    startNodeId: 0, startSegmentId: 0, startSegmentDistanceM: 0,
    extensionCorridorId: 0, connectToFirstNode: false,
    roadLayoutTemplateId: ids.get(section),
    junctionCornerRadiusM: ROAD_TEMPLATE_PRESETS.find((item) => item.key === section)!.junctionCornerRadiusM
  });
  if (!result.ok) throw new Error(`street from ${from} to ${to}: ${result.error}`);
}
writeFileSync(output, roads.saveState());
