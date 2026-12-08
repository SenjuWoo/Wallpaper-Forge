// wpforge: {"property": ["origin"], "for": "slow floating up and down (or sideways): lanterns, boats, floating islands, UI badges, a character that hovers", "options": {"distance": "pixels of travel each way (default 12)", "seconds": "time of one full cycle (default 6)", "angle": "direction in degrees, 90 = up/down, 0 = sideways (default 90)", "phase": "0..1 offset so several layers do not move in step"}}
'use strict';
import * as WEMath from 'WEMath';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'distance', label: 'Distance', value: 12, min: 0, max: 400, integer: false })
	.addSlider({ name: 'seconds', label: 'Seconds per cycle', value: 6, min: 0.2, max: 120, integer: false })
	.addSlider({ name: 'angle', label: 'Direction', value: 90, min: 0, max: 360, integer: false })
	.addSlider({ name: 'phase', label: 'Phase', value: 0, min: 0, max: 1, integer: false })
	.finish();

let home;
let t = 0;

export function init(value) {
	home = value.copy();
	return value;
}

export function update(value) {
	t += engine.frametime;                       // own clock: engine.runtime rolls over
	const a = scriptProperties.angle * WEMath.deg2rad   // a constant, not a function;
	const sec = Math.max(0.05, Number(scriptProperties.seconds) || 0);   // 0 or junk would divide into NaN
	const s = Math.sin((t / sec + scriptProperties.phase) * Math.PI * 2) * scriptProperties.distance;
	return new Vec3(home.x + Math.cos(a) * s, home.y + Math.sin(a) * s, home.z);
}
