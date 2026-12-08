// Runs one library SceneScript outside the engine with stubbed engine objects, so tests can feed it hostile options.
// node script_harness.js <file.js> <options json> <start: number|vec3> <frames> [<options json after half>]
// Prints {"values": [...]} with every value update() returned (vectors as [x, y, z]).
'use strict';
const fs = require('fs');
const vm = require('vm');

const [file, optsJson, start, framesArg, laterJson] = process.argv.slice(2);
let src = fs.readFileSync(file, 'utf8').split('\n').slice(1).join('\n');
src = src.replace(/^import .*$/mg, '').replace(/\bexport\s+(var|let|const|function)\b/g, '$1');

class Vec2 {
	constructor(x = 0, y = 0) { this.x = x; this.y = y; }
	copy() { return new Vec2(this.x, this.y); }
	length() { return Math.hypot(this.x, this.y); }
}
class Vec3 {
	constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
	copy() { return new Vec3(this.x, this.y, this.z); }
	multiply(k) { return typeof k === 'number' ? new Vec3(this.x * k, this.y * k, this.z * k) : new Vec3(this.x * k.x, this.y * k.y, this.z * k.z); }
}
function createScriptProperties() {
	const vars = {};
	const b = {};
	for (const kind of ['addSlider', 'addCheckbox', 'addText', 'addCombo', 'addColor']) {
		b[kind] = (o) => { vars[o.name] = kind === 'addCombo' ? o.options[0].value : o.value; return b; };
	}
	b.finish = () => vars;
	return b;
}
const audio = { average: new Float32Array(16).fill(0.5) };
const ctx = {
	Vec2, Vec3, createScriptProperties, Math, Number, console, shared: {},
	WEMath: { deg2rad: Math.PI / 180, rad2deg: 180 / Math.PI },
	engine: { frametime: 1 / 60, runtime: 0, canvasSize: new Vec2(100000, 100000), AUDIO_RESOLUTION_16: 16,
		registerAudioBuffers: () => audio, timeOfDay: 0.5 },
	thisLayer: { origin: new Vec3(50000, 50000, 0) },
};
vm.createContext(ctx);
vm.runInContext(src + '\n;this.__sp = scriptProperties; this.__init = typeof init === "function" ? init : null; this.__update = update;', ctx);
Object.assign(ctx.__sp, JSON.parse(optsJson));
let value = start === 'vec3' ? new Vec3(50000, 50000, 0) : 1;
if (ctx.__init) { value = ctx.__init(value); }
const frames = Number(framesArg);
const out = [];
for (let i = 0; i < frames; i++) {
	if (laterJson && i === Math.floor(frames / 2)) { Object.assign(ctx.__sp, JSON.parse(laterJson)); }
	ctx.engine.runtime += ctx.engine.frametime;
	value = ctx.__update(value);
	out.push(typeof value === 'number' ? value : [value.x, value.y, value.z]);
	if (typeof value !== 'number') { value = value.copy(); }
}
process.stdout.write(JSON.stringify({ values: out }));
