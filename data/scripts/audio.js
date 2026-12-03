// wpforge: {"property": ["alpha", "scale", "number"], "for": "the value follows the music playing on the PC: a glow that beats with the bass, a layer that swells, an effect that gets stronger with sound (silent PC = the low value)", "options": {"band": "0 = deepest bass ... 15 = highest treble (default 1)", "low": "value in silence (default 0.3; for scale: 1)", "high": "value at full volume (default 1; for scale: 1.2)", "smooth": "higher = snappier, lower = lazier (default 10)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addSlider({ name: 'band', label: 'Frequency band', value: 1, min: 0, max: 15, integer: true })
	.addSlider({ name: 'low', label: 'Value in silence', value: 0.3, min: -100, max: 100, integer: false })
	.addSlider({ name: 'high', label: 'Value at full volume', value: 1, min: -100, max: 100, integer: false })
	.addSlider({ name: 'smooth', label: 'Response', value: 10, min: 0.5, max: 60, integer: false })
	.finish();

const audio = engine.registerAudioBuffers(engine.AUDIO_RESOLUTION_16);
let level = 0;
let base;

export function init(value) {
	base = (typeof value === 'number') ? null : value.copy();   // a vector (scale) is multiplied, a number is replaced
	return value;
}

export function update(value) {
	const raw = Math.min(1, audio.average[Math.max(0, Math.min(15, scriptProperties.band))]);
	level += (raw - level) * Math.min(1, scriptProperties.smooth * engine.frametime);
	const v = scriptProperties.low + (scriptProperties.high - scriptProperties.low) * level;
	return base ? base.multiply(v) : v;
}
