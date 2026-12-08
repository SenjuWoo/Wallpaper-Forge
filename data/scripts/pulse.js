// wpforge: {"property": ["alpha", "number"], "for": "a number that rises and falls on its own: a layer's opacity (glow overlays, breathing light, a blinking sign) or any effect value (strength, brightness, speed)", "options": {"low": "lowest value (default 0.4)", "high": "highest value (default 1)", "seconds": "time of one cycle (default 4)", "flicker": "0 = smooth sine, 1 = random flicker like a candle or a failing neon tube (default 0)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'low', label: 'Low', value: 0.4, min: -100, max: 100, integer: false })
	.addSlider({ name: 'high', label: 'High', value: 1, min: -100, max: 100, integer: false })
	.addSlider({ name: 'seconds', label: 'Seconds per cycle', value: 4, min: 0.05, max: 600, integer: false })
	.addSlider({ name: 'flicker', label: 'Flicker', value: 0, min: 0, max: 1, integer: false })
	.finish();

let t = 0;
let noise = 0.5;
let goal = 0.5;

export function update(value) {
	t += engine.frametime;
	const sec = Math.max(0.05, Number(scriptProperties.seconds) || 0);   // 0 or junk would divide into NaN
	const wave = 0.5 + 0.5 * Math.sin(t / sec * Math.PI * 2);
	if (Math.random() < engine.frametime * 12) {
		goal = Math.random();
	}
	noise += (goal - noise) * Math.min(1, engine.frametime * 18);
	const k = wave + (noise - wave) * scriptProperties.flicker;
	return scriptProperties.low + (scriptProperties.high - scriptProperties.low) * k;
}
