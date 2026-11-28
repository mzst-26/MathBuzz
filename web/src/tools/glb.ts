// A small GLB (binary glTF 2.0) reader for the models Blender templates export: meshes made of triangles, node
// transforms and plain PBR colours. No textures, no animation, no Draco. Builds three.js objects from the slim
// vendored build (it has Float32BufferAttribute but no BufferAttribute, Box3 or GLTFLoader).

/* eslint-disable @typescript-eslint/no-explicit-any */
type Three = any;

const MAGIC = 0x46546c67;
const JSON_CHUNK = 0x4e4f534a;
const BIN_CHUNK = 0x004e4942;
// The largest model we accept, a guard against a broken or hostile file
export const MAX_GLB_BYTES = 60 * 1024 * 1024;

const COMPONENTS: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

type TypedArrayMaker = {
  new (length: number): Float32Array | Uint32Array | Uint16Array | Uint8Array | Int16Array | Int8Array;
  BYTES_PER_ELEMENT: number;
};

const ARRAYS: Record<number, TypedArrayMaker> = {
  5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array,
};

export interface GltfJson {
  asset?: { version?: string };
  scene?: number;
  scenes?: { nodes?: number[] }[];
  nodes?: GltfNode[];
  meshes?: { primitives: GltfPrimitive[] }[];
  materials?: GltfMaterial[];
  accessors?: GltfAccessor[];
  bufferViews?: { buffer: number; byteOffset?: number; byteLength: number; byteStride?: number }[];
}
export interface GltfNode {
  mesh?: number;
  children?: number[];
  matrix?: number[];
  translation?: number[];
  rotation?: number[];
  scale?: number[];
  name?: string;
}
export interface GltfPrimitive {
  attributes: Record<string, number>;
  indices?: number;
  material?: number;
  mode?: number;
}
export interface GltfMaterial {
  pbrMetallicRoughness?: { baseColorFactor?: number[]; metallicFactor?: number; roughnessFactor?: number };
  alphaMode?: string;
  doubleSided?: boolean;
}
export interface GltfAccessor {
  bufferView?: number;
  byteOffset?: number;
  componentType: number;
  count: number;
  type: string;
}

export interface ParsedGlb {
  json: GltfJson;
  bin: Uint8Array;
}

// Split a GLB file into its JSON part and its binary part; throws a plain error message when it is not a GLB
export function parseGlb(buffer: ArrayBuffer): ParsedGlb {
  if (buffer.byteLength < 20 || buffer.byteLength > MAX_GLB_BYTES) {
    throw new Error("The model file has the wrong size.");
  }
  const view = new DataView(buffer);
  if (view.getUint32(0, true) !== MAGIC || view.getUint32(4, true) !== 2) {
    throw new Error("The model is not a glTF 2.0 binary file.");
  }
  let offset = 12;
  let json: GltfJson | null = null;
  let bin = new Uint8Array(0);
  while (offset + 8 <= buffer.byteLength) {
    const length = view.getUint32(offset, true);
    const type = view.getUint32(offset + 4, true);
    const start = offset + 8;
    if (start + length > buffer.byteLength) {
      throw new Error("The model file is cut short.");
    }
    if (type === JSON_CHUNK) {
      const text = new TextDecoder().decode(new Uint8Array(buffer, start, length));
      json = JSON.parse(text) as GltfJson;
    } else if (type === BIN_CHUNK) {
      bin = new Uint8Array(buffer, start, length);
    }
    offset = start + length;
  }
  if (!json) {
    throw new Error("The model file has no scene description.");
  }
  return { json, bin };
}

export interface AccessorData {
  array: Float32Array | Uint32Array | Uint16Array | Uint8Array | Int16Array | Int8Array;
  itemSize: number;
}

// The values of one accessor as a typed array, interleaved data is copied out item by item
export function readAccessor(parsed: ParsedGlb, index: number): AccessorData {
  const accessor = parsed.json.accessors?.[index];
  if (!accessor || accessor.bufferView === undefined) {
    throw new Error(`The model refers to a missing accessor ${index}.`);
  }
  const bufferView = parsed.json.bufferViews?.[accessor.bufferView];
  const Maker = ARRAYS[accessor.componentType];
  const itemSize = COMPONENTS[accessor.type];
  if (!bufferView || !Maker || !itemSize) {
    throw new Error("The model uses a data layout this viewer does not read.");
  }
  const bytesPerItem = Maker.BYTES_PER_ELEMENT * itemSize;
  const stride = bufferView.byteStride ?? bytesPerItem;
  const start = (bufferView.byteOffset ?? 0) + (accessor.byteOffset ?? 0);
  const needed = start + stride * (accessor.count - 1) + bytesPerItem;
  if (accessor.count > 0 && needed > parsed.bin.byteLength) {
    throw new Error("The model data is shorter than it says.");
  }
  const out = new Maker(accessor.count * itemSize);
  const bytes = new Uint8Array(out.buffer);
  for (let i = 0; i < accessor.count; i++) {
    const from = start + i * stride;
    bytes.set(parsed.bin.subarray(from, from + bytesPerItem), i * bytesPerItem);
  }
  return { array: out, itemSize };
}

// Colours stored as normalised integers become floats from 0 to 1
function asUnitFloats(data: AccessorData): Float32Array {
  if (data.array instanceof Float32Array) {
    return data.array;
  }
  let top = 1;
  if (data.array instanceof Uint8Array) {
    top = 255;
  } else if (data.array instanceof Uint16Array) {
    top = 65535;
  }
  const out = new Float32Array(data.array.length);
  for (let i = 0; i < data.array.length; i++) {
    out[i] = data.array[i] / top;
  }
  return out;
}

function makeMaterial(T: Three, material: GltfMaterial | undefined, vertexColours: boolean): any {
  const pbr = material?.pbrMetallicRoughness ?? {};
  const factor = pbr.baseColorFactor ?? [0.8, 0.8, 0.8, 1];
  const options: Record<string, unknown> = {
    color: new T.Color().setRGB(factor[0], factor[1], factor[2]),
    metalness: pbr.metallicFactor ?? 0,
    roughness: pbr.roughnessFactor ?? 0.6,
    vertexColors: vertexColours,
  };
  if (material?.alphaMode === "BLEND" || factor[3] < 1) {
    options.transparent = true;
    options.opacity = factor[3];
  }
  if (material?.doubleSided) {
    options.side = T.DoubleSide;
  }
  return new T.MeshStandardMaterial(options);
}

function makeMesh(T: Three, parsed: ParsedGlb, meshIndex: number): any {
  const group = new T.Group();
  const mesh = parsed.json.meshes?.[meshIndex];
  for (const primitive of mesh?.primitives ?? []) {
    // Only triangle lists are drawn; the templates never export lines or points
    if ((primitive.mode ?? 4) !== 4 || primitive.attributes.POSITION === undefined) {
      continue;
    }
    const geometry = new T.BufferGeometry();
    const position = readAccessor(parsed, primitive.attributes.POSITION);
    geometry.setAttribute("position", new T.Float32BufferAttribute(position.array, position.itemSize));
    if (primitive.attributes.NORMAL !== undefined) {
      const normal = readAccessor(parsed, primitive.attributes.NORMAL);
      geometry.setAttribute("normal", new T.Float32BufferAttribute(normal.array, normal.itemSize));
    }
    const hasColours = primitive.attributes.COLOR_0 !== undefined;
    if (hasColours) {
      const colour = readAccessor(parsed, primitive.attributes.COLOR_0);
      geometry.setAttribute("color", new T.Float32BufferAttribute(asUnitFloats(colour), colour.itemSize));
    }
    if (primitive.indices !== undefined) {
      const indices = readAccessor(parsed, primitive.indices);
      // A plain array lets three pick 16 or 32 bit indices itself
      geometry.setIndex(Array.from(indices.array));
    }
    if (primitive.attributes.NORMAL === undefined) {
      geometry.computeVertexNormals();
    }
    const material = makeMaterial(T, parsed.json.materials?.[primitive.material ?? -1], hasColours);
    group.add(new T.Mesh(geometry, material));
  }
  return group;
}

function applyTransform(T: Three, object: any, node: GltfNode): void {
  if (node.matrix && node.matrix.length === 16) {
    const matrix = new T.Matrix4().fromArray(node.matrix);
    matrix.decompose(object.position, object.quaternion, object.scale);
    return;
  }
  if (node.translation) {
    object.position.fromArray(node.translation);
  }
  if (node.rotation) {
    object.quaternion.fromArray(node.rotation);
  }
  if (node.scale) {
    object.scale.fromArray(node.scale);
  }
}

function buildNode(T: Three, parsed: ParsedGlb, index: number, depth: number): any {
  const node = parsed.json.nodes?.[index];
  const object = new T.Group();
  if (!node || depth > 32) {
    return object;
  }
  object.name = node.name ?? "";
  applyTransform(T, object, node);
  if (node.mesh !== undefined) {
    object.add(makeMesh(T, parsed, node.mesh));
  }
  for (const child of node.children ?? []) {
    object.add(buildNode(T, parsed, child, depth + 1));
  }
  return object;
}

// The three.js group of the default scene of a parsed GLB
export function buildScene(T: Three, parsed: ParsedGlb): any {
  const root = new T.Group();
  const sceneIndex = parsed.json.scene ?? 0;
  const roots = parsed.json.scenes?.[sceneIndex]?.nodes ?? [];
  for (const index of roots) {
    root.add(buildNode(T, parsed, index, 0));
  }
  return root;
}

export interface Bounds {
  centre: [number, number, number];
  radius: number;
}

// The centre and radius of everything in a group, from its vertices in world space
export function boundsOf(T: Three, root: any): Bounds {
  root.updateMatrixWorld(true);
  const low = [Infinity, Infinity, Infinity];
  const high = [-Infinity, -Infinity, -Infinity];
  const point = new T.Vector3();
  root.traverse((object: any) => {
    const position = object.isMesh ? object.geometry.getAttribute("position") : null;
    if (!position) {
      return;
    }
    for (let i = 0; i < position.count; i++) {
      point.fromBufferAttribute(position, i).applyMatrix4(object.matrixWorld);
      low[0] = Math.min(low[0], point.x);
      low[1] = Math.min(low[1], point.y);
      low[2] = Math.min(low[2], point.z);
      high[0] = Math.max(high[0], point.x);
      high[1] = Math.max(high[1], point.y);
      high[2] = Math.max(high[2], point.z);
    }
  });
  if (low[0] === Infinity) {
    return { centre: [0, 0, 0], radius: 1 };
  }
  const centre: [number, number, number] = [(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, (low[2] + high[2]) / 2];
  const dx = high[0] - low[0];
  const dy = high[1] - low[1];
  const dz = high[2] - low[2];
  return { centre, radius: Math.max(0.001, Math.sqrt(dx * dx + dy * dy + dz * dz) / 2) };
}
