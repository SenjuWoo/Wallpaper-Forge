// wpforge: {"property": ["origin"], "for": "the layer shifts a little toward (or away from) the mouse around its own place: hand-made parallax for one layer, eyes or a head that follow the cursor, a title that reacts", "options": {"amount": "pixels of shift when the cursor is at the canvas edge; negative leans away (default 20)", "smooth": "follow speed (default 3)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'amount', label: 'Shift in pixels', value: 20, min: -500, max: 500, integer: false })
	.addSlider({ name: 'smooth', label: 'Follow speed', value: 3, min: 0.1, max: 30, integer: false })
	.finish();

let home;

export function init(value) {
	home = value.copy();
	return value;
}

export function update(value) {
	const size = engine.canvasSize;
	const c = input.cursorWorldPosition;
	const nx = Math.max(-1, Math.min(1, (c.x - size.x / 2) / (size.x / 2)));
	const ny = Math.max(-1, Math.min(1, (c.y - size.y / 2) / (size.y / 2)));
	const k = Math.min(1, scriptProperties.smooth * engine.frametime);
	value.x += (home.x + nx * scriptProperties.amount - value.x) * k;
	value.y += (home.y + ny * scriptProperties.amount - value.y) * k;
	return value;
}
