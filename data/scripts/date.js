// wpforge: {"property": ["text"], "for": "a text layer that shows the date", "options": {"weekday": "show the day name (default true)", "long": "month as a word (default true)"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addCheckbox({ name: 'weekday', label: 'Show weekday', value: true })
	.addCheckbox({ name: 'long', label: 'Month as a word', value: true })
	.finish();

const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

export function update(value) {
	const now = new Date();
	const date = scriptProperties.long
		? now.getDate() + ' ' + MONTHS[now.getMonth()] + ' ' + now.getFullYear()
		: now.getFullYear() + '-' + ('00' + (now.getMonth() + 1)).slice(-2) + '-' + ('00' + now.getDate()).slice(-2);
	return (scriptProperties.weekday ? DAYS[now.getDay()] + ', ' : '') + date;
}
