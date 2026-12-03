// wpforge: {"property": ["text"], "for": "a text layer that shows a shared counter (the score of click-target, the clicks of click-pop) and can keep it between sessions", "options": {"counter": "name of the shared counter (default score)", "label": "text before the number (default 'Score: ')", "remember": "true = keep the number when the wallpaper restarts (default false)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addText({ name: 'counter', label: 'Shared counter', value: 'score' })
	.addText({ name: 'label', label: 'Label', value: 'Score: ' })
	.addCheckbox({ name: 'remember', label: 'Remember between sessions', value: false })
	.finish();

let shown = -1;

export function init(value) {
	if (scriptProperties.remember) {
		const saved = localStorage.get('wpforge_' + scriptProperties.counter);
		if (typeof saved === 'number') {
			shared[scriptProperties.counter] = saved;
		}
	}
	return value;
}

export function update(value) {
	const n = shared[scriptProperties.counter] || 0;
	if (n !== shown) {                                   // write to storage only when the number changes
		shown = n;
		if (scriptProperties.remember) {
			localStorage.set('wpforge_' + scriptProperties.counter, n);
		}
	}
	return scriptProperties.label + n;
}
