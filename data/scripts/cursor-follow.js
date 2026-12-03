// wpforge: {"property": ["origin"], "for": "the layer glides after the mouse: a light, a spirit, a pet, a spotlight, a custom cursor", "options": {"smooth": "0.5 = lazy, 20 = glued to the cursor (default 4)", "offsetx": "pixels right of the cursor", "offsety": "pixels above the cursor"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'smooth', label: 'Follow speed', value: 4, min: 0.1, max: 30, integer: false })
	.addSlider({ name: 'offsetx', label: 'Offset X', value: 0, min: -2000, max: 2000, integer: false })
	.addSlider({ name: 'offsety', label: 'Offset Y', value: 0, min: -2000, max: 2000, integer: false })
	.finish();

export function update(value) {
	const c = input.cursorWorldPosition;
	const k = Math.min(1, scriptProperties.smooth * engine.frametime);
	value.x += (c.x + scriptProperties.offsetx - value.x) * k;
	value.y += (c.y + scriptProperties.offsety - value.y) * k;
	return value;
}
