// Doorman's icon: a 1980s answering machine as one 3D model, seen by one camera (every line has the same vanishing point).
//   node tools/icon.mjs FOLDER   ->  app.doorman.svg (nothing new) and app.doorman-new.svg (its light is on)
// Space: x to the right, h up, z towards you; the case is 240 wide and 170 deep, flat at the back, then sloping down.
import { writeFileSync } from "node:fs";
import { join } from "node:path";

const FOLD = 92, FRONT = 170, HIGH = 46, LOW = 17;                  // where the slope begins and ends, and the two heights
const CAMERA = { h: 404, z: 630, f: 460 };                          // upright picture: what stands up stays upright
const n = (v) => v.toFixed(1);
const see = ([x, h, z]) => {
  const k = CAMERA.f / (CAMERA.z - z);
  return [128 + x * k, (CAMERA.h - h) * k - 204];
};
const top = (z) => (z <= FOLD ? HIGH : HIGH + ((LOW - HIGH) * (z - FOLD)) / (FRONT - FOLD));
const on = (x, z, up = 0) => [x, top(z) + up, z];                    // a point of the case's upper side

const path = (points, look, closed = true) =>
  `<path d="M${points.map((p) => see(p).map(n).join(" ")).join("L")}${closed ? "z" : ""}" ${look}/>`;
const fill = (c, o = 1) => `fill="${c}"${o < 1 ? ` opacity="${o}"` : ""}`;
const line = (points, c, w, o = 1) =>
  path(points, `fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" opacity="${o}"`, false);

// outlines in the plane of a surface: [[x, z], ...]
const arc = (x, z, rx, rz, from, to, steps) =>
  Array.from({ length: steps + 1 }, (_, i) => {
    const a = from + ((to - from) * i) / steps;
    return [x + rx * Math.cos(a), z + rz * Math.sin(a)];
  });
const round = (x0, z0, x1, z1, r) => {
  const q = Math.PI / 2;
  return [...arc(x0 + r, z0 + r, r, r, 2 * q, 3 * q, 6), ...arc(x1 - r, z0 + r, r, r, 3 * q, 4 * q, 6),
    ...arc(x1 - r, z1 - r, r, r, 0, q, 6), ...arc(x0 + r, z1 - r, r, r, q, 2 * q, 6)];
};
const circle = (x, z, r) => arc(x, z, r, r, 0, 2 * Math.PI, 36);
const lay = (outline, look, up = 0) => path(outline.map(([x, z]) => on(x, z, up)), look);
// a long outline that crosses the fold needs points along its sides
const long = (x0, z0, x1, z1, r) => {
  const o = round(x0, z0, x1, z1, r), right = [], left = [];
  for (let z = z0 + r + 4; z < z1 - r; z += 4) { right.push([x1, z]); left.unshift([x0, z]); }
  return [...o.slice(0, 14), ...right, ...o.slice(14), ...left];
};

const shade = (id, stops, across = false) =>
  `<linearGradient id="${id}" x1="0" y1="0" x2="${across ? 1 : 0}" y2="${across ? 0 : 1}">${stops
    .map(([o, c]) => `<stop offset="${o}" stop-color="${c}"/>`).join("")}</linearGradient>`;
const spot = (id, stops) => `<radialGradient id="${id}">${stops
  .map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join("")}</radialGradient>`;
const defs = [
  shade("flat", [[0, "#f3ead5"], [1, "#e4d8bc"]]), shade("slope", [[0, "#eee3c9"], [1, "#d6c7a4"]]),
  shade("front", [[0, "#a8976f"], [1, "#857552"]]),
  shade("shell", [[0, "#4d5262"], [1, "#2f333e"]]), shade("label", [[0, "#fff6e0"], [1, "#f0dcae"]]),
  shade("key", [[0, "#d2d6dd"], [1, "#a6abb6"]]), shade("lip", [[0, "#8b909c"], [1, "#666b77"]]),
  shade("grip", [[0, "#fffaf0"], [1, "#d9ccab"]], true), shade("ear", [[0, "#fffaf0"], [1, "#e0d4b6"]]),
  spot("ground", [[0, "#000", 0.45], [1, "#000", 0]]), spot("glow", [[0, "#ff4a35", 0.42], [0.55, "#ff4a35", 0.26], [1, "#ff4a35", 0]]),
  spot("lit", [[0, "#ff7a63"], [0.55, "#ea3f2d"], [1, "#b3241a"]]), spot("dark", [[0, "#8a2a20"], [1, "#5a1610"]]),
].join("\n");

function box() {
  const w = 120, back = round(-w, 0, w, 60, 7).slice(0, 14);
  const foot = [see([-w, 0, FRONT]), see([w, 0, FRONT])];
  return [
    `<ellipse cx="128" cy="${n(foot[0][1] + 1)}" rx="127" ry="11" fill="url(#ground)"/>`,
    path([[-w, LOW, FRONT], [w, LOW, FRONT], [w, 4, FRONT], [w - 4, 0, FRONT], [4 - w, 0, FRONT], [-w, 4, FRONT]], fill("url(#front)")),
    lay([...back, [w, FOLD], [-w, FOLD]], fill("url(#flat)")),
    lay([[-w, FOLD], [w, FOLD], [w, FRONT], [-w, FRONT]], fill("url(#slope)")),
    line([on(-w + 1, FOLD), on(w - 1, FOLD)], "#fffdf6", 1.8), line([on(8 - w, 0.6), on(w - 8, 0.6)], "#fffdf6", 1.8),
    line([on(-w + 1, FRONT), on(w - 1, FRONT)], "#fff8e6", 1.4, 0.8),
  ];
}

/** A well with walls; the cassette, a block of its own, lies on its floor, in the shadow of the edge, under a smoked lid. */
function deck(x0, z0, x1, z1) {
  const floor = -16, face = -7, l = x0 + 6, r = x1 - 6, a = z0 + 8, b = z1 - 5, wide = r - l, m = (l + r) / 2;
  const at = (v) => a + (b - a) * v, wall = (p, q, c) => path([on(...p), on(...q), on(...q, floor), on(...p, floor)], fill(c));
  const mouth = round(x0, z0, x1, z1, 4), hole = path(mouth.map(([x, z]) => on(x, z)), "");
  const out = [lay(round(x0 - 3, z0 - 3, x1 + 3, z1 + 3, 6), fill("#a89770")), `<clipPath id="mouth">${hole}</clipPath>`,
    '<g clip-path="url(#mouth)">', lay(mouth, fill("#0d0e12")), wall([x0, z0], [x1, z0], "#3b3f4b"), wall([x0, z0], [x0, z1], "#23262f"),
    wall([x1, z0], [x1, z1], "#2b2f39"), lay([[x0, z0], [x1, z0], [x1, z1], [x0, z1]], fill("#111318"), floor),
    lay(round(l - 2, a - 3, r + 4, b + 3, 3), fill("#000", 0.6), floor)];
  for (let up = floor; up < face; up += 1) out.push(lay(round(l, a, r, b, 3), fill("#1c1f27"), up));
  out.push(lay(round(l, a, r, b, 3), fill("url(#shell)"), face), lay(round(l + 5, at(0.07), r - 5, at(0.74), 2.5), fill("url(#label)"), face),
    lay(round(l + 5, at(0.13), r - 5, at(0.25), 0.1), fill("#ee5a2a"), face),
    lay(round(l + wide * 0.19, at(0.33), r - wide * 0.19, at(0.67), 6), fill("#3a3e4b"), face),
    lay([[l + wide * 0.24, at(0.8)], [r - wide * 0.24, at(0.8)], [r - wide * 0.2, at(0.97)], [l + wide * 0.2, at(0.97)]],
      fill("#464b5a"), face));
  for (const x of [m - wide * 0.18, m + wide * 0.18]) {
    out.push(lay(circle(x, at(0.5), wide * 0.1), fill("#fff"), face), lay(circle(x, at(0.5), wide * 0.07), fill("#14161c"), face - 1));
    for (let i = 0; i < 6; i++) {
      const g = 0.3 + (i * Math.PI) / 3, p = (k) => on(x + wide * k * Math.cos(g), at(0.5) + wide * k * Math.sin(g), face);
      out.push(line([p(0.036), p(0.074)], "#fff", 1.9));
    }
  }
  const dark = (k, o) => lay([[x0, z0], [x1, z0], [x1, z0 + k], [x0 + k * 0.9, z0 + k], [x0 + k * 0.9, z1], [x0, z1]], fill("#000", o), face);
  return [...out, dark(17, 0.1), dark(13, 0.13), dark(9, 0.2), lay(mouth, fill("#8fa0c8", 0.1)),
    lay([[x0 + 24, z0], [x0 + 46, z0], [x0 + 30, z1], [x0 + 12, z1]], fill("#fff", 0.1)), "</g>",
    line([on(x0 + 4, z1), on(x1 - 4, z1)], "#fffaf0", 1.5), line([on(x0 + 4, z0), on(x1 - 4, z0)], "#5f5238", 1.4)];
}

function speaker(x0, x1) {
  return Array.from({ length: 8 }, (_, i) => 12 + i * 10).flatMap((z) =>
    [line([on(x0, z), on(x1, z)], "#9c8b66", 2.6), line([on(x0, z + 2.2), on(x1, z + 2.2)], "#fffaf0", 1.2)]);
}

const SIGNS = [
  [[[0, -7], [0, 7], [-10, 0]], [[10, -7], [10, 7], [0, 0]]], [[[-6, -8], [8, 0], [-6, 8]]],
  [[[-7, -7], [-2, -7], [-2, 7], [-7, 7]], [[2, -7], [7, -7], [7, 7], [2, 7]]], [[[-7, -7], [7, -7], [7, 7], [-7, 7]]]];

/** Four keys level with the case, bent over its front edge; their signs are pressed in, barely there. */
function keys(x0, x1) {
  const wide = (x1 - x0) / 4, end = FRONT + 2.5, out = [lay(round(x0 - 3, FOLD + 5, x1 + 2, FRONT, 3), fill("#7d7056")),
    path([[x0 - 1.5, LOW, FRONT], [x1 + 0.5, LOW, FRONT], [x1 + 0.5, 1, FRONT], [x0 - 1.5, 1, FRONT]], fill("#54492f"))];
  SIGNS.forEach((sign, i) => {
    const l = x0 + i * wide, r = l + wide - 2, edge = top(FRONT);
    out.push(path([[l, edge, end], [r, edge, end], [r, 4, end], [r - 2, 2, end], [l + 2, 2, end], [l, 4, end]], fill("url(#lip)")));
    out.push(path([...round(l, FOLD + 8, r, FRONT, 2).slice(0, 14).map(([x, z]) => on(x, z)), [r, edge, end], [l, edge, end]],
      fill("url(#key)")), line([[l + 1.5, edge, end], [r - 1.5, edge, end]], "#fff", 1.3, 0.6));
    for (const [dz, c, o] of [[1.2, "#fff", 0.55], [-1, "#5b606b", 0.45], [0, "#b5bac4", 1]])
      for (const part of sign) out.push(lay(part.map(([x, z]) => [(l + r) / 2 + x, 132 + dz + z * 1.15]), fill(c, o)));
  });
  return out;
}

/** A lens sunk into the slope; lit: a dull glow, no more. */
function light(x, z, lit) {
  return [lit ? lay(circle(x, z, 18), fill("url(#glow)")) : "", lay(circle(x, z + 1.6, 10.3), fill("#fff8e6", 0.9)),
    lay(circle(x, z, 10.2), fill("#8a7a58")), lay(circle(x, z + 0.5, 8.6), fill("#3a1510")),
    lay(circle(x, z + 1.4, 7.8), fill(`url(#${lit ? "lit" : "dark"})`)),
    lay(arc(x - 1.2, z - 2, 3.6, 2, 0, 2 * Math.PI, 18), fill("#fff", lit ? 0.45 : 0.2))];
}

/** The receiver is one stiff piece: it lies on the flat part with one end and on the slope with the other. */
function receiver(x) {
  const ends = [[10, 46], [116, 156]], rest = ends.map(([a, b]) => [(a + b) / 2, top((a + b) / 2)]);
  const base = (z) => rest[0][1] + ((rest[1][1] - rest[0][1]) * (z - rest[0][0])) / (rest[1][0] - rest[0][0]);
  const slice = (outline, up, look) => path(outline.map(([px, z]) => [px, base(z) + up, z]), look);
  const block = (outline, from, to, look) => {
    const out = [];
    for (let up = from; up < to; up += 1.2) out.push(slice(outline, up, fill(up < from + 3 ? "#85754f" : "#a39470")));
    return [...out, slice(outline, to, look)];
  };
  const pad = ([a, b]) => round(x - 20, a, x + 20, b, 11), shine = round(x - 14, 14, x + 13, 20, 3);
  return [lay(long(x - 25, 5, x + 25, 162, 12), fill("#cdbd95")), lay(long(x - 6, 14, x + 32, 160, 12), fill("#000", 0.16)),
    ...block(pad(ends[0]), 1, 20, fill("url(#ear)")), slice(shine, 20, fill("#fff", 0.75)),
    ...block(pad(ends[1]), 1, 20, fill("url(#ear)")), ...block(round(x - 12, 30, x + 12, 140, 5), 15, 27, fill("url(#grip)")),
    slice(round(x - 8, 36, x - 4, 132, 2), 27, fill("#fff", 0.7))];
}

/** The coiled cord: from the receiver over the front edge, down to the table and along it. */
function cord(x) {
  const way = [[x - 4, 22, 157], [x - 12, 20, 178], [x - 16, 2, 176], [x + 14, 2, 188], [x + 62, 2, 183]], points = [];
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k);
  const at = (k) => { let row = way; while (row.length > 1) row = row.slice(1).map((p, i) => mix(row[i], p, k)); return row[0]; };
  for (let i = 0; i <= 320; i++) {
    const [px, h, z] = at(i / 320), a = (i / 320) * Math.PI * 2 * 15;
    points.push([px + 3.8 * Math.cos(a), h + 3.6 + 3.6 * Math.sin(a), z]);
  }
  return [line(points, "#85754f", 3.8), line(points, "#efe3c6", 2)];
}

const draw = (lit) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
<!-- SPDX-License-Identifier: GPL-2.0-or-later. Made by tools/icon.mjs: change it there -->
<defs>
${defs}
</defs>
${[...box(), ...deck(-38, 9, 56, 82), ...speaker(69, 108), ...keys(-42, 82), ...light(101, 133, lit), ...cord(-82), ...receiver(-82)]
    .filter(Boolean).join("\n")}
</svg>
`;

const folder = process.argv[2] ?? ".";
writeFileSync(join(folder, "app.doorman.svg"), draw(false));
writeFileSync(join(folder, "app.doorman-new.svg"), draw(true));
