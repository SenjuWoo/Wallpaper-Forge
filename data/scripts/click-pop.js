// wpforge: {"property": ["scale"], "cursor": true, "for": "a click makes the layer jump in size and settle back: a bell, a bubble, a character you can poke; also raises a counter other scripts can read", "options": {"punch": "extra size at the moment of the click, 0.3 = 30% (default 0.3)", "settle": "how fast it settles (default 6)", "counter": "name of the shared counter to raise on each click (default clicks)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'punch', label: 'Punch', value: 0.3, min: 0, max: 3, integer: false })
	.addSlider({ name: 'settle', label: 'Settle speed', value: 6, min: 0.1, max: 60, integer: false })
	.addText({ name: 'counter', label: 'Shared counter', value: 'clicks' })
	.finish();

let base;
let extra = 0;

export function init(value) {
	base = value.copy();
	return value;
}

export function cursorClick(event) {
	extra = scriptProperties.punch;
	shared[scriptProperties.counter] = (shared[scriptProperties.counter] || 0) + 1;
}

export function update(value) {
	extra -= extra * Math.min(1, scriptProperties.settle * engine.frametime);
	return new Vec3(base.x * (1 + extra), base.y * (1 + extra), base.z);
}
