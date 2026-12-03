// wpforge: {"property": ["alpha"], "for": "the layer fades in at night and out by day, by the PC clock: lit windows, stars, lanterns, a moon, a darker colour overlay (stack day and night versions of a picture this way)", "options": {"dusk": "hour the fade-in starts (default 18)", "dawn": "hour the fade-out starts (default 6)", "fade": "hours a fade takes (default 1.5)", "invert": "true = visible by day instead", "strength": "opacity when fully shown (default 1)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'dusk', label: 'Dusk hour', value: 18, min: 0, max: 24, integer: false })
	.addSlider({ name: 'dawn', label: 'Dawn hour', value: 6, min: 0, max: 24, integer: false })
	.addSlider({ name: 'fade', label: 'Fade hours', value: 1.5, min: 0.05, max: 6, integer: false })
	.addCheckbox({ name: 'invert', label: 'Visible by day', value: false })
	.addSlider({ name: 'strength', label: 'Opacity', value: 1, min: 0, max: 1, integer: false })
	.finish();

function ramp(hour, start, length) {
	const d = ((hour - start) % 24 + 24) % 24;       // hours since the start, wrapping midnight
	return Math.max(0, Math.min(1, d / length));
}

export function update(value) {
	const hour = engine.timeOfDay * 24;
	const up = ramp(hour, scriptProperties.dusk, scriptProperties.fade);
	const down = ramp(hour, scriptProperties.dawn, scriptProperties.fade);
	const sinceDusk = ((hour - scriptProperties.dusk) % 24 + 24) % 24;
	const sinceDawn = ((hour - scriptProperties.dawn) % 24 + 24) % 24;
	let night = sinceDusk < sinceDawn ? up : 1 - down;   // whichever switch happened last decides
	if (scriptProperties.invert) {
		night = 1 - night;
	}
	return night * scriptProperties.strength;
}
