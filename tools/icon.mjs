// Doorman's icon: a 1980s answering machine as one 3D model, seen by one camera (every line has the same vanishing point).
//   node tools/icon.mjs FOLDER   ->  app.doorman.svg (nothing new) and app.doorman-new.svg (its light is on)
// Space: x to the right, h up, z towards you; the case is 188 wide and 170 deep, flat at the back, then sloping down.
import { writeFileSync } from "node:fs";
import { join } from "node:path";

const WIDE = 94, FOLD = 138, FRONT = 170, HIGH = 30, LOW = 10;                  // where the slope begins and ends, and the two heights
const CAMERA = { h: 482, z: 660, f: 563 };                          // upright picture: what stands up stays upright
const n = (v) => v.toFixed(1);
const see = ([x, h, z]) => {
  const k = CAMERA.f / (CAMERA.z - z);
  return [128 + x * k, (CAMERA.h - h) * k - 335.6];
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
  shade("top", [[0, "#f6eeda"], [1, "#fffaf0"]]), shade("front2", [[0, "#c9ba93"], [1, "#8b7b56"]]),
  spot("ground", [[0, "#000", 0.45], [1, "#000", 0]]), spot("glow", [[0, "#ff4a35", 0.42], [0.55, "#ff4a35", 0.26], [1, "#ff4a35", 0]]),
  spot("lit", [[0, "#ff7a63"], [0.55, "#ea3f2d"], [1, "#b3241a"]]), spot("dark", [[0, "#8a2a20"], [1, "#5a1610"]]),
].join("\n");

function box() {
  const w = WIDE, back = round(-w, 0, w, 60, 7).slice(0, 14);
  const foot = [see([-w, 0, FRONT]), see([w, 0, FRONT])];
  return [
    `<ellipse cx="128" cy="${n(foot[0][1] + 1)}" rx="122" ry="11" fill="url(#ground)"/>`,
    path([[-w, LOW, FRONT], [w, LOW, FRONT], [w, 2, FRONT], [w - 2, 0, FRONT], [2 - w, 0, FRONT], [-w, 2, FRONT]], fill("url(#front)")),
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
  return Array.from({ length: 5 }, (_, i) => 78 + i * 10).flatMap((z) =>
    [line([on(x0, z), on(x1, z)], "#9c8b66", 2.6), line([on(x0, z + 2.2), on(x1, z + 2.2)], "#fffaf0", 1.2)]);
}

const SIGNS = [
  [[[0, -7], [0, 7], [-10, 0]], [[10, -7], [10, 7], [0, 0]]], [[[-6, -8], [8, 0], [-6, 8]]],
  [[[-7, -7], [-2, -7], [-2, 7], [-7, 7]], [[2, -7], [7, -7], [7, 7], [2, 7]]], [[[-7, -7], [7, -7], [7, 7], [-7, 7]]]];

/** Four keys level with the case, bent over its front edge; their signs are pressed in, barely there. */
function keys(x0, x1) {
  const wide = (x1 - x0) / 4, end = FRONT + 2.5, out = [lay(round(x0 - 3, FOLD + 3, x1 + 2, FRONT, 3), fill("#7d7056")),
    path([[x0 - 1.5, LOW, FRONT], [x1 + 0.5, LOW, FRONT], [x1 + 0.5, 1, FRONT], [x0 - 1.5, 1, FRONT]], fill("#54492f"))];
  SIGNS.forEach((sign, i) => {
    const l = x0 + i * wide, r = l + wide - 2, edge = top(FRONT);
    out.push(path([[l, edge, end], [r, edge, end], [r, 5, end], [r - 1.5, 3.5, end], [l + 1.5, 3.5, end], [l, 5, end]], fill("url(#lip)")));
    out.push(path([...round(l, FOLD + 5, r, FRONT, 2).slice(0, 14).map(([x, z]) => on(x, z)), [r, edge, end], [l, edge, end]],
      fill("url(#key)")), line([[l + 1.5, edge, end], [r - 1.5, edge, end]], "#fff", 1.3, 0.6));
    for (const [dz, c, o] of [[1.2, "#fff", 0.55], [-1, "#5b606b", 0.45], [0, "#b5bac4", 1]])
      for (const part of sign) out.push(lay(part.map(([x, z]) => [(l + r) / 2 + x, 155.5 + dz + z * 0.65]), fill(c, o)));
  });
  return out;
}

/** A lens sunk into the slope; lit: a dull glow, no more. */
function light(x, z, lit) {
  const lens = (dz, r) => arc(x, z + dz, r, r * 0.7, 0, 2 * Math.PI, 36);          // looks round on the slope
  return [lit ? lay(lens(0, 17), fill("url(#glow)")) : "", lay(lens(1.2, 10.3), fill("#fff8e6", 0.9)),
    lay(lens(0, 10.2), fill("#8a7a58")), lay(lens(0.3, 8.6), fill("#3a1510")),
    lay(lens(0.9, 7.8), fill(`url(#${lit ? "lit" : "dark"})`)),
    lay(arc(x - 1.2, z - 1.5, 3.6, 1.4, 0, 2 * Math.PI, 18), fill("#fff", lit ? 0.45 : 0.2))];
}

const SIDE = 67;                                                    // the middle of each cradle cup, left and right

/** Two round cups, one on each side of the tape, for the receiver's ends. */
function cups(z0, z1) {
  return [-SIDE, SIDE].flatMap((x) => {
    const cup = (d) => round(x - 24 + d, z0 + d, x + 24 - d, z1 - d, 21 - d);
    return [lay(round(x - 25.5, z0 - 1, x + 25.5, z1 + 2, 22), fill("#fffaf0")), lay(cup(0), fill("#a08f68")), lay(cup(2.5), fill("#6f6247")),
      lay(cup(6).map(([a, z]) => [a, z + 3]), fill("#85764f"))];
  });
}

/**
 * The receiver, an 80s one: one squared piece with a flat top and crisp edges, slimmer in the middle; its ends rest in the
 * cups. The light comes from above: the top is bright, its edge brightest, the front darker towards the bottom. No cord.
 */
function receiver(z0, z1) {
  const m = (z0 + z1) / 2, reach = SIDE + 21, high = 25, edge = 3.2, cut = 4;
  // half of its outline from above: [x, how far it reaches to the front, how low it is there]
  const half = [[0, 14, 11], [37, 14, 11], [46, 20, -4], [reach - cut, 20, -4], [reach, 20 - cut, -4]];
  const across = [...half.slice(1).reverse().map(([x, d, l]) => [-x, d, l]), ...half];
  const at = (d, h) => across.map(([x, deep]) => [x, HIGH + h, m + deep - d]);
  const low = across.map(([x, deep, l]) => [x, HIGH + l, m + deep]);
  const outline = (d, h) => [...at(d, h), ...across.map(([x, deep]) => [x, HIGH + h, m - deep + d]).reverse()];
  const side = (n) => {                                              // the slanted parts between grip and ends, in their own shade
    const a = at(0, high - edge);
    return path([a[n], a[n + 1], low[n + 1], low[n]], fill("#5d4f30", 0.3));
  };
  return [lay(round(-37, m + 6, 37, z1 + 13, 3), fill("#000", 0.2)),
    ...[-1, 1].map((s) => lay(round(s * SIDE - 23, m + 12, s * SIDE + 23, z1 + 9, 8), fill("#000", 0.3))),
    path([...at(0, high - edge), ...[...low].reverse()], fill("url(#front2)")),
    side(2), side(across.length - 4), line(low.slice(2, -2), "#6b5c3a", 1.6, 0.7), path([...at(edge, high), ...at(0, high - edge).reverse()], fill("#fffaf0")),
    path(outline(edge, high), `fill="url(#top)" stroke="#a89770" stroke-width="1"`), line(at(edge + 1.5, high).slice(1, -1), "#fff", 1, 0.8)];
}

/** A cordless phone's chrome antenna, pushed in and folded flat along the top of the receiver; its tip looks out. */
function antenna(z) {
  const h = HIGH + 27, rod = (x0, x1, up, look, w, o) => line([[x0, h + up, z], [x1, h + up, z]], look, w, o);
  return [rod(-68, 94, -2.4, "#5d4f30", 5, 0.35), rod(-74, -60, 0, "#2b2e36", 8), rod(-58, 40, 0, "#767c88", 5), rod(40, 92, 0, "#767c88", 3.8),
    rod(-58, 40, 0.9, "#eef1f6", 2.2), rod(40, 92, 0.7, "#eef1f6", 1.6), rod(95, 96, 0, "#4a4e59", 7), rod(-73, -62, 1.6, "#7d8290", 1.4)];
}

const draw = (lit) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
<!-- SPDX-License-Identifier: GPL-2.0-or-later. Made by tools/icon.mjs: change it there -->
<defs>
${defs}
</defs>
${[...box(), ...deck(-39, 46, 39, 122), ...speaker(-82, -52), ...speaker(52, 82), ...cups(4, 62), ...keys(-83, 44), ...light(69, 153, lit), ...receiver(6, 48), ...antenna(25)]
    .filter(Boolean).join("\n")}
</svg>
`;

const folder = process.argv[2] ?? ".";
writeFileSync(join(folder, "app.doorman.svg"), draw(false));
writeFileSync(join(folder, "app.doorman-new.svg"), draw(true));
