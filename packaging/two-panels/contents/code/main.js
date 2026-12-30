// SPDX-License-Identifier: GPL-2.0-or-later
// Doorman over both screens of a phone. A Wayland program cannot place itself, and Plasma Mobile fills one screen with every window.
// Another program takes one of the screens: Doorman goes to one page on the other, until it is opened again or is alone.
const PANEL = /^(DSI|eDP)/;
const known = [];
const check = new QTimer();
check.interval = 500;
check.singleShot = true;
let shared = false;                    // another program has one of the screens
let busy = false;

function doorman(w) { return w.normalWindow && w.resourceClass === "app.doorman"; }

function area(output) { return workspace.clientArea(KWin.MaximizeArea, output, workspace.currentDesktop); }

// both panels lit, side by side, no monitor: [left, right]; otherwise nothing
function panels() {
    const s = workspace.screens.slice().sort((a, b) => a.geometry.x - b.geometry.x);
    if (s.length !== 2 || !s.every(o => PANEL.test(o.name))) return null;
    const [l, r] = s.map(o => o.geometry);
    return Math.abs(l.x + l.width - r.x) < 2 && l.y === r.y && l.height === r.height ? s : null;
}

function others() { return workspace.windowList().filter(w => w.normalWindow && !doorman(w) && !w.minimized && !w.skipTaskbar); }

// Over both screens it is maximized in its height only. Fully maximized, KWin lays it over one screen again whenever the on-screen keyboard
// moves, the two sizes chase each other and fingers miss. Doorman asks for the full width itself then (doormanlib/layout.py).
function state(w, wide) {
    if (busy) return;
    busy = true;
    w.setMaximize(true, !wide);
    busy = false;
}

function place(w) {
    const two = panels();
    if (!two && !busy && w.maximizeMode === 1) w.setMaximize(false, false);         // a monitor came
    if (busy || !two || w.fullScreen || w.minimized || w.move || w.resize) return;
    state(w, !shared);
    const [l, r] = two.map(area), now = w.frameGeometry;
    let x = l.x, width = r.x + r.width - l.x;
    if (shared) {
        const top = others().pop(), mine = top && top.output === two[0] ? r : l;
        x = mine.x; width = mine.width;
    }
    // the height is KWin's: the on-screen keyboard makes the window lower
    const keyboard = now.height < l.height - 1 && now.y <= l.y + 1 && w.active;
    const want = { x: x, y: l.y, width: width, height: keyboard ? now.height : l.height };
    if (["x", "y", "width", "height"].every(k => Math.abs(now[k] - want[k]) < 0.5)) return;
    busy = true;
    w.noBorder = true;
    w.frameGeometry = want;
    busy = false;
}

// The keyboard comes and goes faster than a window follows: KWin's last word can be one step behind. Then the window stays low without a
// keyboard, or the box being written in lies under the keys. So when all is quiet: low with the keyboard, as KWin had it, and else full
let low = 0;
const quiet = new QTimer();
quiet.interval = 150;
quiet.singleShot = true;
quiet.timeout.connect(() => {
    if (!panels()) return;
    callDBus("org.kde.KWin", "/VirtualKeyboard", "org.freedesktop.DBus.Properties", "Get", "org.kde.kwin.VirtualKeyboard", "visible", up => {
        const two = panels();
        if (two) known.forEach(w => {
            const now = w.frameGeometry, full = area(two[0]), isLow = now.height < full.height - 1;
            const height = !up ? full.height : !isLow && low && w.active && w.maximizeMode === 1 ? low : now.height;
            if (w.minimized || w.fullScreen || Math.abs(height - now.height) < 0.5) return;
            w.frameGeometry = { x: now.x, y: full.y, width: now.width, height: height };
        });
    });
});
function moved(w) {
    const two = panels(), height = w.frameGeometry.height;
    if (two && height < area(two[0]).height - 1 && workspace.windowList().some(k => k.inputMethod)) low = height;
    quiet.start();
}
check.timeout.connect(wake);

// When a screen comes, KWin 6.3.6 now and then forgets to tell the window that it may draw again. Doorman has heard its new size and waits
// for that, as wide as before, until something redraws it (seen 1 time in 4 in the pretend Duo, 2026-12-30). A blink nobody sees does.
let tries = 0;
function wake() {
    const two = panels();
    const asleep = !two || shared ? [] : known.filter(w => w.maximizeMode === 3 && !w.fullScreen && !w.minimized && !w.move && !w.resize);
    if (!asleep.length || tries >= 5) return;
    tries++;
    asleep.forEach(w => { const o = w.opacity; w.opacity = o * 0.99; w.opacity = o; place(w); });
    check.start();
}

function placeAll() { known.forEach(place); }

// Plasma Mobile's script maximizes the window fully in the same moment, before or after us: the last word is ours
const again = new QTimer();
again.interval = 0;
again.singleShot = true;
again.timeout.connect(placeAll);

function take(w) {
    if (w.inputMethod) quiet.start();
    if (!doorman(w)) return;
    if (known.indexOf(w) < 0) {
        known.push(w);
        w.frameGeometryChanged.connect(() => { moved(w); place(w); check.start(); });
        w.maximizedChanged.connect(() => { place(w); again.start(); });
        w.minimizedChanged.connect(() => { if (!w.minimized) shared = false; place(w); });
    }
    shared = false;
    place(w);
}

workspace.windowAdded.connect(take);
workspace.windowRemoved.connect(w => {
    if (w.inputMethod) quiet.start();
    const i = known.indexOf(w);
    if (i >= 0) known.splice(i, 1);
    if (!others().length) shared = false;
    placeAll();
});
workspace.windowActivated.connect(w => {
    if (!w || !w.normalWindow) return;
    if (!doorman(w)) shared = true;
    else if (!others().length) shared = false;
    placeAll();
    again.start();
});
// a screen came or went: its place, and what Plasma's own script does about it, follow a moment later
const later = new QTimer();
later.interval = 400;
later.singleShot = true;
later.timeout.connect(() => { tries = 0; placeAll(); check.start(); });
workspace.screensChanged.connect(() => later.start());
workspace.virtualScreenGeometryChanged.connect(() => later.start());
workspace.windowList().forEach(take);
