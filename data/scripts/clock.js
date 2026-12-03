// wpforge: {"property": ["text"], "for": "a text layer that shows the time", "options": {"use24h": "true/false (default true)", "seconds": "show seconds (default false)", "delimiter": "between the parts (default :)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addCheckbox({ name: 'use24h', label: '24 hour format', value: true })
	.addCheckbox({ name: 'seconds', label: 'Show seconds', value: false })
	.addText({ name: 'delimiter', label: 'Delimiter', value: ':' })
	.finish();

function two(n) {
	return ('00' + n).slice(-2);
}

export function update(value) {
	const now = new Date();
	let h = now.getHours();
	let tail = '';
	if (!scriptProperties.use24h) {
		tail = h >= 12 ? ' PM' : ' AM';
		h = h % 12 || 12;
	}
	let out = two(h) + scriptProperties.delimiter + two(now.getMinutes());
	if (scriptProperties.seconds) {
		out += scriptProperties.delimiter + two(now.getSeconds());
	}
	return out + tail;
}
