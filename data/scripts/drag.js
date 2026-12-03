// wpforge: {"property": ["origin"], "cursor": true, "for": "the user can pick the layer up and drop it somewhere else: stickers, widgets, toys", "options": {}}
'use strict';

let dragging = false;
let grab;

export function cursorDown(event) {
	dragging = true;
	grab = thisLayer.origin.subtract(event.worldPosition);
}

export function cursorUp(event) {
	dragging = false;
}

export function cursorMove(event) {
	if (dragging) {
		thisLayer.origin = event.worldPosition.add(grab);
	}
}
