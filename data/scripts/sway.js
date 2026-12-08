// wpforge: {"property": ["angles"], "for": "gentle rocking around the layer's centre: hanging signs, lanterns, a pendulum, a boat (cut the object out as its own layer first)", "options": {"degrees": "swing each way (default 3)", "seconds": "time of one swing (default 5)", "phase": "0..1 offset"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'degrees', label: 'Degrees', value: 3, min: 0, max: 180, integer: false })
	.addSlider({ name: 'seconds', label: 'Seconds per swing', value: 5, min: 0.2, max: 120, integer: false })
	.addSlider({ name: 'phase', label: 'Phase', value: 0, min: 0, max: 1, integer: false })
	.finish();

let home;
let t = 0;

export function init(value) {
	home = value.copy();
	return value;
}

export function update(value) {
	t += engine.frametime;
	const sec = Math.max(0.05, Number(scriptProperties.seconds) || 0);   // 0 or junk would divide into NaN
	const d = Math.sin((t / sec + scriptProperties.phase) * Math.PI * 2) * scriptProperties.degrees;
	return new Vec3(home.x, home.y, home.z + d);
}
