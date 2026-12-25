/**
 * Procedural anatomical 3D denture geometry builder (MIT License — Denture 360).
 *
 * Builds both:
 *  - Complete upper & lower acrylic dentures with anatomically proportioned U-shaped dental
 *    arches, scalloped root festooning, palatal vault with rugae terminating flush with the
 *    tuberosity line, and sculpted incisors, canines, premolars, and 4-cusp molars.
 *  - Kennedy Class III Mod 1 Upper Removable Partial Denture (RPD) featuring:
 *      * Cast cobalt-chromium palatal strap major connector aligned flush to the arch curve
 *      * Bounded bilateral acrylic saddles replacing missing 1st & 2nd premolars
 *      * Remaining natural anterior + molar abutment teeth cleanly differentiated
 *      * Aker circumferential C-clasps & occlusal rests hugging abutments in local arch space
 */

import * as THREE from 'three';

export type ToothKind = 'incisor_c' | 'incisor_l' | 'canine' | 'premolar' | 'molar';

export interface ToothPlacement {
  index: number;
  side: -1 | 1;
  u: number;
  kind: ToothKind;
  position: THREE.Vector3;
  nx: number;
  nz: number;
  yaw: number;
  width: number;
  depth: number;
  height: number;
  isAbutment: boolean;
  isRpdProsthetic: boolean;
}

/**
 * Computes an anatomical parabolic U-shaped arch curve point.
 * u = 0 is anterior midline (+Z), u = ±1 is posterior retromolar/tuberosity end (-Z).
 */
export function archCurvePoint(
  u: number,
  isUpper: boolean,
): { x: number; z: number; nx: number; nz: number; tx: number; tz: number; yaw: number } {
  // Natural Class I overjet: upper arch is slightly broader and deeper than lower
  const halfWidth = isUpper ? 1.44 : 1.33;
  const depth = isUpper ? 2.08 : 1.94;
  const xAt = (t: number) => Math.sin(t * 1.32) * halfWidth * (1 + 0.08 * Math.abs(t));
  const zAt = (t: number) => Math.cos(t * 1.72) * depth - 0.56;

  const x = xAt(u);
  const z = zAt(u);

  const eps = 0.004;
  const u2 = Math.min(1.05, u + eps);
  const u1 = Math.max(-1.05, u - eps);
  const dx = xAt(u2) - xAt(u1);
  const dz = zAt(u2) - zAt(u1);
  const len = Math.hypot(dx, dz) || 1;
  const tx = dx / len;
  const tz = dz / len;
  // Outward buccal normal (at u=0, t=(+1,0) => n=(0,+1) pointing forward +Z)
  const nx = -tz;
  const nz = tx;
  const yaw = Math.atan2(nx, nz);
  return { x, z, nx, nz, tx, tz, yaw };
}

export function getArchToothPlacements(isUpper: boolean): ToothPlacement[] {
  const halfSpecs: Array<{
    u: number;
    kind: ToothKind;
    w: number;
    d: number;
    h: number;
    rpdProsthetic: boolean;
    abutment: boolean;
  }> = [
    { u: 0.082, kind: 'incisor_c', w: isUpper ? 0.28 : 0.21, d: isUpper ? 0.22 : 0.18, h: isUpper ? 0.40 : 0.33, rpdProsthetic: false, abutment: false },
    { u: 0.215, kind: 'incisor_l', w: isUpper ? 0.24 : 0.21, d: isUpper ? 0.20 : 0.18, h: isUpper ? 0.36 : 0.32, rpdProsthetic: false, abutment: false },
    { u: 0.342, kind: 'canine', w: isUpper ? 0.26 : 0.23, d: isUpper ? 0.24 : 0.22, h: isUpper ? 0.39 : 0.36, rpdProsthetic: false, abutment: true },
    { u: 0.472, kind: 'premolar', w: isUpper ? 0.25 : 0.24, d: isUpper ? 0.29 : 0.27, h: isUpper ? 0.34 : 0.32, rpdProsthetic: true, abutment: false },
    { u: 0.602, kind: 'premolar', w: isUpper ? 0.26 : 0.25, d: isUpper ? 0.30 : 0.28, h: isUpper ? 0.33 : 0.31, rpdProsthetic: true, abutment: false },
    { u: 0.752, kind: 'molar', w: isUpper ? 0.34 : 0.34, d: isUpper ? 0.36 : 0.34, h: isUpper ? 0.31 : 0.30, rpdProsthetic: false, abutment: true },
    { u: 0.916, kind: 'molar', w: isUpper ? 0.33 : 0.33, d: isUpper ? 0.35 : 0.33, h: isUpper ? 0.29 : 0.28, rpdProsthetic: false, abutment: false },
  ];

  const list: ToothPlacement[] = [];
  let idx = 0;
  for (const side of [-1, 1] as Array<-1 | 1>) {
    for (const s of halfSpecs) {
      const p = archCurvePoint(side * s.u, isUpper);
      // Gentle Curve of Spee (subtle dip in premolar zone)
      const speeY = (isUpper ? 1 : -1) * (0.025 * Math.sin(s.u * Math.PI));
      list.push({
        index: idx++,
        side,
        u: side * s.u,
        kind: s.kind,
        position: new THREE.Vector3(p.x, speeY, p.z),
        nx: p.nx,
        nz: p.nz,
        yaw: p.yaw,
        width: s.w,
        depth: s.d,
        height: s.h,
        isAbutment: s.abutment,
        isRpdProsthetic: s.rpdProsthetic,
      });
    }
  }
  return list;
}

/**
 * Generates an anatomically contoured single tooth crown geometry.
 * Cervical base sits at y = -0.06*height (seated cleanly inside acrylic gingiva),
 * incisal/occlusal surface extends upward to +height. Labial/buccal face is +Z.
 *
 * For UPPER teeth, mount inside `<group rotation={[0, yaw, 0]}><mesh rotation={[0, 0, Math.PI]}>`
 * so `Rz(π)` flips Y downward while preserving +Z labial direction and outward triangle winding!
 */
export function buildToothCrownGeometry(
  kind: ToothKind,
  width: number,
  depth: number,
  height: number,
): THREE.BufferGeometry {
  const geom = new THREE.SphereGeometry(0.5, 22, 18);
  const pos = geom.attributes.position;
  const v = new THREE.Vector3();

  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    const t = v.y + 0.5; // 0 = cervical gumline, 1 = occlusal/incisal rim
    let x = v.x * width;
    let z = v.z * depth;
    let y = t * height;

    // Gentle cervical narrowing where crown emerges from gingival margin
    const cervicalPinch = 0.74 + 0.30 * Math.sin(Math.min(1, t * 1.15) * Math.PI * 0.5);
    x *= cervicalPinch;
    z *= cervicalPinch;

    if (kind === 'incisor_c' || kind === 'incisor_l') {
      const flattenZ = 1 - 0.56 * Math.pow(t, 1.45);
      z *= flattenZ;
      if (z < 0 && t > 0.28) z += 0.03 * depth * t;
      if (t > 0.86) {
        y = height * (0.86 + (t - 0.86) * 0.5);
        x *= 1.04;
      }
      if (z > 0) z += Math.sin(t * Math.PI) * 0.035 * depth;
    } else if (kind === 'canine') {
      const flattenZ = 1 - 0.34 * Math.pow(t, 1.7);
      z *= flattenZ;
      if (t > 0.72) {
        const ridge = Math.max(0, 1 - Math.abs(v.x) * 2.1);
        y += ridge * height * 0.14 * (t - 0.72) * 3.5;
      }
      if (z > 0) z += Math.cos(v.x * 2.4) * 0.045 * depth;
    } else if (kind === 'premolar') {
      const sq = 1 + 0.12 * Math.sin(t * Math.PI);
      x *= sq;
      z *= sq;
      if (t > 0.68) {
        const groove = Math.exp(-Math.pow(v.z * 5.2, 2));
        const cuspPeak = Math.abs(v.z) * 0.24 * (1 - Math.abs(v.x) * 0.85);
        y = height * (0.76 + (t - 0.68) * 0.48 + cuspPeak - groove * 0.11);
      }
    } else {
      const sq = 1 + 0.18 * Math.pow(Math.abs(Math.sin(t * Math.PI)), 0.75);
      x *= sq;
      z *= sq;
      if (t > 0.65) {
        const crossGroove =
          Math.exp(-Math.pow(v.z * 5.4, 2)) * 0.10 +
          Math.exp(-Math.pow(v.x * 5.4, 2)) * 0.08;
        const cornerCusps = Math.pow(Math.abs(v.x * v.z) * 4.0, 0.7) * 0.16;
        y = height * (0.72 + (t - 0.65) * 0.42 + cornerCusps - crossGroove);
      }
    }

    if (t < 0.10) y -= 0.12 * height;
    pos.setXYZ(i, x, y, z);
  }
  geom.computeVertexNormals();
  return geom;
}

/**
 * Builds a thick sculpted horseshoe acrylic gum flange along arch range [uMin, uMax].
 */
export function buildGumBaseGeometry(
  isUpper: boolean,
  uMin = -0.99,
  uMax = 0.99,
  segments = 80,
  flangeHeight = 0.56,
  festoon = true,
): THREE.BufferGeometry {
  const ringPts = 28;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  for (let i = 0; i <= segments; i++) {
    const f = i / segments;
    const u = uMin + (uMax - uMin) * f;
    const p = archCurvePoint(u, isUpper);

    const endDist = Math.min(f, 1 - f);
    const endCap = Math.min(1, endDist * 8.0);
    const capCurve = Math.sin(endCap * Math.PI * 0.5);
    const thickness = (0.24 + 0.08 * Math.abs(u)) * (0.38 + 0.62 * capCurve);
    const hBase = flangeHeight * (0.50 + 0.50 * capCurve);
    const scallopWave = festoon ? Math.sin(Math.abs(u) * 26.0) * 0.032 : 0;

    for (let j = 0; j < ringPts; j++) {
      const a = (j / ringPts) * Math.PI * 2;
      const cosA = Math.cos(a);
      const sinA = Math.sin(a);
      const radial = cosA * thickness;
      const rootEminence =
        cosA > 0.25 && sinA > 0 ? Math.max(0, Math.sin(Math.abs(u) * 26.0)) * 0.024 * cosA : 0;

      const dirY = isUpper ? 1 : -1;
      const vNorm = sinA * 0.5 + 0.5;
      const localH = (vNorm * hBase + (cosA > 0 ? scallopWave * (1 - vNorm) : 0)) * dirY;
      const inward = cosA < 0 ? Math.pow(vNorm, 1.35) * (isUpper ? 0.14 : 0.05) : 0;

      const offsetN = radial + rootEminence - (cosA < 0 ? inward : 0);
      positions.push(p.x + p.nx * offsetN, localH - dirY * 0.04, p.z + p.nz * offsetN);
      uvs.push(f * 2.4, j / ringPts);
    }
  }

  for (let i = 0; i < segments; i++) {
    for (let j = 0; j < ringPts; j++) {
      const nextJ = (j + 1) % ringPts;
      const a = i * ringPts + j;
      const b = (i + 1) * ringPts + j;
      const c = (i + 1) * ringPts + nextJ;
      const d = i * ringPts + nextJ;
      indices.push(a, b, d);
      indices.push(b, c, d);
    }
  }

  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geom.setIndex(indices);
  geom.computeVertexNormals();
  return geom;
}

/**
 * Builds the domed maxillary acrylic palate anchored directly to `archCurvePoint(u, true)`
 * so the posterior border terminates flush at the tuberosity line with zero overhang.
 */
export function buildPalateGeometry(): THREE.BufferGeometry {
  const rows = 22;
  const cols = 30;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  for (let r = 0; r <= rows; r++) {
    // s = 0 anterior (near midline) .. 1 posterior (molar tuberosity)
    const s = r / rows;
    const uAbs = 0.05 + s * 0.90;
    const leftEdge = archCurvePoint(-uAbs, true);
    const rightEdge = archCurvePoint(uAbs, true);
    const lx = leftEdge.x - leftEdge.nx * 0.12;
    const lz = leftEdge.z - leftEdge.nz * 0.12;
    const rx = rightEdge.x - rightEdge.nx * 0.12;
    const rz = rightEdge.z - rightEdge.nz * 0.12;

    for (let c = 0; c <= cols; c++) {
      const t = c / cols; // 0 = left ridge -> 1 = right ridge
      const xn = t * 2 - 1; // -1..1
      const x = THREE.MathUtils.lerp(lx, rx, t);
      const z = THREE.MathUtils.lerp(lz, rz, t);
      const dome = Math.max(0, 1 - xn * xn) * (0.20 + 0.34 * Math.sin(s * Math.PI * 0.85));
      const rugae =
        s > 0.12 && s < 0.45
          ? Math.sin(s * 58 + Math.abs(xn) * 2.2) * 0.02 * (1 - Math.abs(xn))
          : 0;
      const y = 0.24 + dome + rugae;
      positions.push(x, y, z);
      uvs.push(t, s);
    }
  }

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const a = r * (cols + 1) + c;
      const b = a + cols + 1;
      indices.push(a, a + 1, b);
      indices.push(a + 1, b + 1, b);
    }
  }

  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geom.setIndex(indices);
  geom.computeVertexNormals();
  return geom;
}

/**
 * Builds the cast Cobalt-Chromium palatal strap major connector uniting the bilateral
 * Kennedy Class III saddles flush against the inner palatal vault (u = 0.42..0.72).
 */
export function buildRpdMajorConnectorGeometry(): THREE.BufferGeometry {
  const rows = 14;
  const cols = 28;
  const thickness = 0.055;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  const addSurface = (yOffset: number) => {
    const startIdx = positions.length / 3;
    for (let r = 0; r <= rows; r++) {
      const s = r / rows;
      const uAbs = 0.42 + s * 0.30; // sits right between left & right bounded saddles
      const leftEdge = archCurvePoint(-uAbs, true);
      const rightEdge = archCurvePoint(uAbs, true);
      const lx = leftEdge.x - leftEdge.nx * 0.14;
      const lz = leftEdge.z - leftEdge.nz * 0.14;
      const rx = rightEdge.x - rightEdge.nx * 0.14;
      const rz = rightEdge.z - rightEdge.nz * 0.14;

      for (let c = 0; c <= cols; c++) {
        const t = c / cols;
        const xn = t * 2 - 1;
        const x = THREE.MathUtils.lerp(lx, rx, t);
        const z = THREE.MathUtils.lerp(lz, rz, t);
        const dome = Math.max(0, 1 - xn * xn) * 0.44;
        const y = 0.24 + dome + yOffset;
        positions.push(x, y, z);
        uvs.push(t * 2, s);
      }
    }
    return startIdx;
  };

  const topStart = addSurface(thickness * 0.5);
  const botStart = addSurface(-thickness * 0.5);

  const stride = cols + 1;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const a = topStart + r * stride + c;
      const b = a + stride;
      indices.push(a, a + 1, b);
      indices.push(a + 1, b + 1, b);

      const ba = botStart + r * stride + c;
      const bb = ba + stride;
      indices.push(ba, bb, ba + 1);
      indices.push(ba + 1, bb, bb + 1);
    }
  }
  // Stitch anterior & posterior strap rims for solid cast appearance
  for (let c = 0; c < cols; c++) {
    const t0 = topStart + c;
    const b0 = botStart + c;
    indices.push(t0, b0, t0 + 1);
    indices.push(t0 + 1, b0, b0 + 1);

    const t1 = topStart + rows * stride + c;
    const b1 = botStart + rows * stride + c;
    indices.push(t1, t1 + 1, b1);
    indices.push(t1 + 1, b1 + 1, b1);
  }

  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geom.setIndex(indices);
  geom.computeVertexNormals();
  return geom;
}

/**
 * Builds an Aker circumferential C-clasp oriented strictly in the abutment tooth's
 * local arch frame so it wraps symmetrically around the buccal & lingual crown walls.
 */
export function buildAkerClaspGeometry(tooth: ToothPlacement): THREE.BufferGeometry {
  const rx = tooth.width * 0.58;
  const rz = tooth.depth * 0.58;
  const pts: THREE.Vector3[] = [];
  // Wrap from mesial/palatal side around buccal face (outer arch side)
  const cosYaw = Math.cos(tooth.yaw);
  const sinYaw = Math.sin(tooth.yaw);
  const start = tooth.side > 0 ? Math.PI * 0.65 : -Math.PI * 0.35;
  const sweep = Math.PI * 1.45;
  for (let i = 0; i <= 20; i++) {
    const t = i / 20;
    const ang = start + sweep * t;
    const lx = Math.cos(ang) * rx;
    const lz = Math.sin(ang) * rz;
    const wx = tooth.position.x + lx * cosYaw + lz * sinYaw;
    const wz = tooth.position.z - lx * sinYaw + lz * cosYaw;
    const wy = tooth.position.y - tooth.height * (0.34 + 0.16 * Math.sin(t * Math.PI));
    pts.push(new THREE.Vector3(wx, wy, wz));
  }
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 32, 0.032, 12, false);
}

/**
 * Builds a cast minor connector + occlusal rest arm connecting the saddle edge
 * onto the abutment tooth's occlusal/cingulum seat.
 */
export function buildOcclusalRestGeometry(tooth: ToothPlacement): THREE.BufferGeometry {
  const inwardX = -tooth.nx;
  const inwardZ = -tooth.nz;
  const dirAlong = tooth.kind === 'canine' ? -tooth.side * 0.18 : tooth.side * 0.22;
  const tx = tooth.nz;
  const tz = -tooth.nx;
  const start = new THREE.Vector3(
    tooth.position.x + inwardX * 0.34 + tx * dirAlong * 0.4,
    tooth.position.y + 0.22,
    tooth.position.z + inwardZ * 0.34 + tz * dirAlong * 0.4,
  );
  const mid = new THREE.Vector3(
    tooth.position.x + inwardX * 0.22,
    tooth.position.y - tooth.height * 0.15,
    tooth.position.z + inwardZ * 0.22,
  );
  const tip = new THREE.Vector3(
    tooth.position.x + inwardX * 0.02,
    tooth.position.y - tooth.height * 0.02,
    tooth.position.z + inwardZ * 0.02,
  );
  return new THREE.TubeGeometry(new THREE.CatmullRomCurve3([start, mid, tip]), 18, 0.028, 10, false);
}
