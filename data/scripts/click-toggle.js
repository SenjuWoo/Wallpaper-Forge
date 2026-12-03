// wpforge: {"property": ["visible"], "cursor": true, "for": "a click on this layer shows or hides another layer: a switch for lights, rain, a second outfit, a hidden picture (this layer stays visible; make it a small button or an invisible hotspot)", "options": {"target": "name of the layer to switch (see wpforge layers)", "flag": "optional name of a shared on/off flag other scripts can read"}}
'use strict';

export var scriptProperties = createScriptProperties()
	.addText({ name: 'target', label: 'Layer to switch', value: '' })
	.addText({ name: 'flag', label: 'Shared flag', value: '' })
	.finish();

export function cursorClick(event) {
	const layer = thisScene.getLayer(scriptProperties.target);
	if (layer) {
		layer.visible = !layer.visible;
		if (scriptProperties.flag) {
			shared[scriptProperties.flag] = layer.visible;
		}
	}
}
