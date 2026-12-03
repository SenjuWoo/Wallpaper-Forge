// Wallpaper Forge starter: the smallest procedural effect that proves the pipeline (animated colour bands on black).
// Edit freely; keep WE's dialect (frac, saturate, mix, CAST3) and constant loop bounds.

#include "common.h"

varying vec4 v_TexCoord;

uniform sampler2D g_Texture0; // {"hidden":true}
uniform float g_Time;

uniform float g_Aspect; // {"material":"aspect","label":"Aspect","default":1.777778,"range":[0.25,4]}
uniform float g_Speed; // {"material":"speed","label":"Speed","default":0.5,"range":[0,3]}
uniform vec3 g_ColorA; // {"material":"colora","label":"Colour A","type":"color","default":"0 0.8 1"}
uniform vec3 g_ColorB; // {"material":"colorb","label":"Colour B","type":"color","default":"1 0.2 0.8"}

void main() {
	vec2 p = (v_TexCoord.xy - 0.5) * vec2(g_Aspect, 1.0);
	float t = g_Time * g_Speed;
	float wave = sin(p.x * 3.0 + t) * 0.15;
	float d = abs(p.y - wave);
	float glow = saturate(0.012 / max(d, 0.0005) - 0.08);
	vec3 col = mix(g_ColorA, g_ColorB, 0.5 + 0.5 * sin(p.x * 2.0 - t));
	gl_FragColor = vec4(col * glow, 1.0);
}
