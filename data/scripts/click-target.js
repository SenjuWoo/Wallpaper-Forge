// wpforge: {"property": ["origin"], "cursor": true, "for": "a tiny game: the layer waits somewhere, a click scores a point and it jumps to a new random place; pair with the `counter` text script to show the score", "options": {"margin": "keep this many pixels away from the canvas edge (default 150)", "counter": "name of the shared counter (default score)", "wander": "pixels per second of slow drift while it waits, 0 = still (default 0)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'margin', label: 'Edge margin', value: 150, min: 0, max: 1000, integer: false })
	.addText({ name: 'counter', label: 'Shared counter', value: 'score' })
	.addSlider({ name: 'wander', label: 'Drift speed', value: 0, min: 0, max: 500, integer: false })
	.finish();

let dir = new Vec2(0.857493, 0.514496);   // unit length, so `wander` is pixels per second

function randomSpot(z) {
	const size = engine.canvasSize;
	const m = scriptProperties.margin;
	return new Vec3(m + Math.random() * (size.x - 2 * m), m + Math.random() * (size.y - 2 * m), z);
}

export function cursorClick(event) {
	shared[scriptProperties.counter] = (shared[scriptProperties.counter] || 0) + 1;
	thisLayer.origin = randomSpot(thisLayer.origin.z);
	const a = Math.random() * Math.PI * 2;
	dir = new Vec2(Math.cos(a), Math.sin(a));
}

export function update(value) {
	if (scriptProperties.wander <= 0) {
		return value;
	}
	const size = engine.canvasSize;
	const m = scriptProperties.margin;
	value.x += dir.x * scriptProperties.wander * engine.frametime;
	value.y += dir.y * scriptProperties.wander * engine.frametime;
	if (value.x < m || value.x > size.x - m) { dir.x = -dir.x; value.x = Math.max(m, Math.min(size.x - m, value.x)); }
	if (value.y < m || value.y > size.y - m) { dir.y = -dir.y; value.y = Math.max(m, Math.min(size.y - m, value.y)); }
	return value;
}
