// wpforge: {"property": ["angles"], "for": "steady rotation: gears, fans, windmills, halos, magic circles, planets", "options": {"speed": "degrees per second, negative turns the other way (default 20)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'speed', label: 'Degrees per second', value: 20, min: -720, max: 720, integer: false })
	.finish();

export function update(value) {
	value.z = (value.z + scriptProperties.speed * engine.frametime) % 360;
	return value;
}
