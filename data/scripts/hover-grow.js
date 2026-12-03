// wpforge: {"property": ["scale"], "cursor": true, "for": "the layer swells while the mouse is over it: buttons, collectibles, anything that should feel touchable", "options": {"factor": "size under the cursor, 1.15 = 15% larger (default 1.15)", "speed": "how fast it grows and shrinks (default 8)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'factor', label: 'Size under the cursor', value: 1.15, min: 0.1, max: 5, integer: false })
	.addSlider({ name: 'speed', label: 'Speed', value: 8, min: 0.1, max: 60, integer: false })
	.finish();

let base;
let over = false;
let f = 1;

export function init(value) {
	base = value.copy();
	return value;
}

export function cursorEnter(event) {
	over = true;
}

export function cursorLeave(event) {
	over = false;
}

export function update(value) {
	const goal = over ? scriptProperties.factor : 1;
	f += (goal - f) * Math.min(1, scriptProperties.speed * engine.frametime);
	return new Vec3(base.x * f, base.y * f, base.z);
}
