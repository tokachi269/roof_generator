// SPDX-License-Identifier: GPL-3.0-or-later
// Puts wire's poles, fittings and cables on given routes and writes their shapes.
//
//     vite-node --root <wire>/web --config wires.config.mts export_wires.mts wire_web_core.wasm routes.json wires.json
//
// routes.json: {"version": 1, "routes": [{"seed": 1, "side": -1, "points": [[x, y, z], ...]}]}
// A pole stands at every point. A point where an earlier route has a pole shares that pole.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { WireBridge } from "wire/bridge/wire";
import { DEFAULT_BUNDLE_RULES } from "wire/profile/defaultBundlePreset";
import { buildDefaultModelBootstrap, loadModelAssets, ModelAssetCache } from "wire/render/modelAssets";
import { materializeWirePattern, WirePatternAssetCache } from "wire/render/wirePatternAssets";

type Point = [number, number, number];
interface Route { seed: number; side: number; points: Point[] }

const [wasm, input, output] = process.argv.slice(-3);
const pictures = new Map<THREE.Texture, { name: string; picture: ArrayBuffer }>();
// Pictures are copied as they are, never decoded.
Object.assign(globalThis, { self: globalThis, createImageBitmap: async () => ({ width: 1, height: 1, close() {} }) });
const assets = path.join(process.env.WIRE_SOURCE!, "web", "src", "assets");
const load = async (url: string): Promise<THREE.Group> => {
  const bytes = readFileSync(path.join(assets, path.basename(url).replace(/\?.*$/, "")));
  const { scene, parser } = await new GLTFLoader().parseAsync(
    bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer, "");
  const found: Array<Promise<void>> = [];
  scene.traverse((node) => {
    const map = node instanceof THREE.Mesh ? (node.material as THREE.MeshStandardMaterial).map : null;
    const source = map ? parser.json.textures[parser.associations.get(map)!.textures!].source : undefined;
    if (!map || source === undefined) return;
    found.push(parser.getDependency("bufferView", parser.json.images[source].bufferView).then((picture: ArrayBuffer) => {
      const kind = parser.json.images[source].mimeType === "image/png" ? "png" : "jpg";
      pictures.set(map, { name: `${path.basename(url, ".glb").replace(/\?.*$/, "")}_${source}.${kind}`, picture });
    }));
  });
  await Promise.all(found);
  return scene;
};
const models = new ModelAssetCache(load);
const patterns = new WirePatternAssetCache("wire_patterns.glb", load);
const problems = await patterns.loadAll();
if (problems.length > 0) throw new Error(problems.join("; "));
const bridge = await WireBridge.create({ wasmBinary: readFileSync(wasm) });
const configured = bridge.configureModelAssemblies(buildDefaultModelBootstrap(await loadModelAssets(models)));
if (!configured.ok) throw new Error(configured.error);

const { version, routes } = JSON.parse(readFileSync(input, "utf8")) as { version: number; routes: Route[] };
if (version !== 1) throw new Error(`unknown version ${version}`);
const poles = new Map<string, string>();
const place = (x: number, y: number): string => `${x.toFixed(2)} ${y.toFixed(2)}`;
for (const [index, { seed, side, points }] of routes.entries()) {
  const shared = points.flatMap(([x, y], pointIndex) => {
    const nodeId = poles.get(place(x, y));
    return nodeId === undefined ? [] : [{ pointIndex, supportKind: 0, nodeId }];
  });
  const result = bridge.generateBundleVariation(
    new Float64Array(points.flat()), DEFAULT_BUNDLE_RULES.map((rule) => ({ ...rule })), seed, side, 0, 1, 0, 5, shared
  );
  if (!result.ok) throw new Error(`route ${index}: ${result.error}`);
  for (const node of bridge.scene().supportNodes) poles.set(place(node.x, node.y), node.id);
}

const round = (value: number, digits = 4): number => Number(value.toFixed(digits));
const scene = bridge.scene();
const used = [...new Set(scene.models.map((model) => model.modelKey))].sort();
interface Shape { material: string; color: number[]; picture?: string; uv?: number[][]; vertices: number[][]; faces: number[][] }
const shapes: Record<string, Shape[]> = {};
// Concrete, steel and the like are left to the renderer; signs keep their picture.
const folder = output.replace(/\.json$/, "");
mkdirSync(folder, { recursive: true });
for (const key of used) {
  const { source } = await models.loadModel(key);
  source.updateMatrixWorld(true);
  shapes[key] = [];
  source.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) return;
    const geometry = node.geometry as THREE.BufferGeometry;
    const position = geometry.getAttribute("position");
    const vertices = Array.from({ length: position.count }, (_, i) =>
      new THREE.Vector3().fromBufferAttribute(position, i).applyMatrix4(node.matrixWorld).toArray().map((v) => round(v)));
    const index = geometry.index === null ? vertices.map((_, i) => i) : Array.from(geometry.index.array);
    const several = Array.isArray(node.material);
    const materials = (several ? node.material : [node.material]) as THREE.MeshStandardMaterial[];
    const groups = several ? geometry.groups : [{ start: 0, count: index.length, materialIndex: 0 }];
    for (const { start, count, materialIndex } of groups) {
      const material = materials[materialIndex ?? 0];
      const faces = Array.from({ length: count / 3 }, (_, i) => index.slice(start + 3 * i, start + 3 * i + 3));
      const shape: Shape = { material: material.name, color: material.color.toArray().map((v) => round(v)), vertices, faces };
      const picture = material.map ? pictures.get(material.map) : undefined;
      if (picture !== undefined && !material.name.startsWith("mat_")) {
        writeFileSync(path.join(folder, picture.name), new Uint8Array(picture.picture));
        const uv = geometry.getAttribute("uv");
        shape.picture = picture.name;
        shape.uv = Array.from({ length: uv.count }, (_, i) => [round(uv.getX(i)), round(1 - uv.getY(i))]);
      }
      shapes[key].push(shape);
    }
  });
}
writeFileSync(output, JSON.stringify({
  version: 1,
  cables: scene.parts.map(({ info, samples }) => {
    const drawn = materializeWirePattern(info, samples, patterns, 0.002);
    return {
      // Whole spans between poles have the kind of line they belong to; the rest are fittings.
      kind: info.kind === 0 && info.supplementalKind === 0 ? info.bundleTemplateId : 0,
      radius: info.wireRadius, color: info.colorRgba,
      points: Array.from({ length: drawn.length / 3 }, (_, i) => [0, 1, 2].map((k) => round(drawn[3 * i + k])))
    };
  }),
  shapes,
  placed: scene.models.map((m) => [
    m.modelKey, m.positionX, m.positionY, m.positionZ, m.rotationX, m.rotationY, m.rotationZ, m.scaleX, m.scaleY, m.scaleZ
  ].map((v) => (typeof v === "number" ? round(v, 5) : v)))
}));
