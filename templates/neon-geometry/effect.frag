// Neon Geometry - Wallpaper Forge template.
// Nested regular polygons drawn as thin neon tubes turn slowly against each other on true black: each outline breathes,
// carries a travelling pulse of light around its perimeter and shifts hue along its length, and the whole figure drifts
// on a closed path so no lit pixel stays put. OLED rules: background is exactly 0 (glows are cut by a threshold),
// dither only lit pixels, low average picture level. All motion is periodic in PERIOD seconds (integer multiples of one
// phase), so the time wrap is seamless.

#include "common.h"

varying vec4 v_TexCoord;

uniform sampler2D g_Texture0; // {"hidden":true}
uniform float g_Time;

uniform float g_Aspect; // {"material":"aspect","label":"Aspect","default":1.777778,"range":[0.25,4]}
uniform float g_Speed; // {"material":"speed","label":"Speed","default":1,"range":[0,4]}
uniform float g_Intensity; // {"material":"intensity","label":"Brightness","default":1,"range":[0,2]}
uniform float g_Shapes; // {"material":"shapes","label":"Shapes","default":5,"range":[1,7]}
uniform float g_Sides; // {"material":"sides","label":"Sides of the first shape","default":3,"range":[3,8]}
uniform float g_SideStep; // {"material":"sidestep","label":"Extra sides per shape","default":1,"range":[0,2]}
uniform float g_Size; // {"material":"size","label":"Size","default":1,"range":[0.4,1.6]}
uniform float g_Thickness; // {"material":"thickness","label":"Thickness","default":1,"range":[0.4,3]}
uniform float g_Pulse; // {"material":"pulse","label":"Pulses","default":0.7,"range":[0,1]}
uniform float g_Drift; // {"material":"drift","label":"Drift","default":0.6,"range":[0,1]}
uniform vec3 g_ColorA; // {"material":"colora","label":"Colour A","type":"color","default":"1 0.1 0.65"}
uniform vec3 g_ColorB; // {"material":"colorb","label":"Colour B","type":"color","default":"0.1 0.85 1"}
uniform vec3 g_ColorC; // {"material":"colorc","label":"Colour C","type":"color","default":"0.6 0.3 1"}

#define TAU 6.28318530718
#define PERIOD 720.0
#define CUTOFF 0.014

// Dave Hoskins' sine-free hash: stable on every GPU and in HLSL.
float hash12(vec2 p) {
	vec3 p3 = frac(vec3(p.x, p.y, p.x) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return frac((p3.x + p3.y) * p3.z);
}

// cyclic three-colour palette, s wraps every 1.0
vec3 palette(float s) {
	float u = frac(s) * 3.0;
	vec3 c = mix(g_ColorA, g_ColorB, smoothstep(0.0, 1.0, u));
	c = mix(c, g_ColorC, smoothstep(1.0, 2.0, u));
	return mix(c, g_ColorA, smoothstep(2.0, 3.0, u));
}

vec2 rotate2(vec2 v, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * v.x - s * v.y, s * v.x + c * v.y);
}

// signed distance from q to the outline of a regular n-gon with apothem r (corner pointing up), and the position
// around the outline in turns (0..1)
vec2 polygon(vec2 q, float n, float r) {
	float a = atan2(q.x, q.y);
	float sector = TAU / n;
	float k = floor(a / sector + 0.5);
	float d = cos(k * sector - a) * length(q) - r;
	return vec2(d, frac(a / TAU + 1.0));
}

void main() {
	vec2 uv = v_TexCoord.xy;
	vec2 p = (uv - 0.5) * vec2(g_Aspect, 1.0);
	float cyc = frac(g_Time * g_Speed / PERIOD);
	float ph = cyc * TAU;

	// the figure drifts on a closed curve (never parks a lit line on the same pixels)
	vec2 centre = g_Drift * vec2(0.09 * sin(ph * 2.0 + 0.4), 0.05 * sin(ph * 3.0));
	vec2 q0 = p - centre;

	vec3 col = CAST3(0.0);
	float w = 1.1 * g_Thickness;                       // tube core width in pixels (picture height 1440)
	float hw = 9.0 * g_Thickness;                      // halo falloff in pixels
	for (int i = 0; i < 7; i++) {
		float fi = float(i);
		float on = step(fi + 0.5, g_Shapes);
		float n = floor(g_Sides + 0.5) + floor(g_SideStep + 0.5) * fi;
		float dir = 1.0 - 2.0 * frac(fi * 0.5) * 2.0;     // +1, -1, +1, ...
		float spin = dir * (fi + 1.0) * ph + fi * 0.61;  // integer turns per period: seamless
		float breathe = 1.0 + 0.045 * sin(ph * (5.0 + fi) + fi * 1.7);
		float r = g_Size * (0.07 + 0.055 * fi) * breathe;
		vec2 shape = polygon(rotate2(q0, spin), n, r);
		float dpx = abs(shape.x) * 1440.0;
		float core = exp(-(dpx * dpx) / (w * w));
		float halo = exp(-dpx / hw) * 0.45;
		// a pulse of light runs round the outline (integer laps per period), against the turn of the shape
		float lap = frac(shape.y - dir * cyc * (7.0 + 2.0 * fi));
		float pulse = pow(saturate(1.0 - abs(lap - 0.5) * 2.0), 9.0) * g_Pulse;
		vec3 tone = palette(shape.y + fi * 0.19 + cyc * 3.0);
		// the tube: tinted core, hotter (whiter) where the pulse passes, a coloured halo around it
		vec3 tube = tone * (core * (1.1 + 3.0 * pulse) + halo * (0.7 + 1.5 * pulse)) + CAST3(core * core * pulse * 0.9);
		col += on * tube;
	}

	col *= g_Intensity;
	col = col / (1.0 + col * 0.45);
	col = max(col - CAST3(CUTOFF), CAST3(0.0)) / (1.0 - CUTOFF);

	// dither lit pixels only: removes banding in the glows, leaves black at exactly 0
	float lit = step(0.002, max(col.r, max(col.g, col.b)));
	col += (hash12(uv * 2560.0 + cyc * 97.0) - 0.5) * (1.5 / 255.0) * lit;

	gl_FragColor = vec4(saturate(col), 1.0);
}
