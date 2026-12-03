// OLED Aurora Silk - Wallpaper Forge template.
// Flowing ribbons of fine light filaments with travelling sparks over a sparse twinkling starfield, on true black.
// OLED rules: background is exactly 0 (glows are cut to zero by a threshold), dither only lit pixels, every lit element
// moves, average picture level stays low. All motion is periodic in PERIOD seconds (integer multiples of one phase), so
// the time wrap is seamless and the shader never feeds huge numbers to sin().

#include "common.h"

varying vec4 v_TexCoord;

uniform sampler2D g_Texture0; // {"hidden":true}
uniform float g_Time;

uniform float g_Aspect; // {"material":"aspect","label":"Aspect","default":1.777778,"range":[0.25,4]}
uniform float g_Speed; // {"material":"speed","label":"Speed","default":1,"range":[0,4]}
uniform float g_Intensity; // {"material":"intensity","label":"Intensity","default":1,"range":[0,2]}
uniform float g_Ribbons; // {"material":"ribbons","label":"Ribbons","default":3,"range":[1,4]}
uniform float g_Strands; // {"material":"strands","label":"Strands per ribbon","default":6,"range":[1,8]}
uniform float g_Thickness; // {"material":"thickness","label":"Thickness","default":1,"range":[0.3,3]}
uniform float g_Stars; // {"material":"stars","label":"Stars","default":0.5,"range":[0,1]}
uniform float g_Sparkle; // {"material":"sparkle","label":"Sparks","default":0.6,"range":[0,1]}
uniform float g_Drift; // {"material":"drift","label":"Drift","default":1,"range":[0,1]}
uniform vec3 g_ColorA; // {"material":"colora","label":"Colour A","type":"color","default":"0 1 0.72"}
uniform vec3 g_ColorB; // {"material":"colorb","label":"Colour B","type":"color","default":"0.45 0.2 1"}
uniform vec3 g_ColorC; // {"material":"colorc","label":"Colour C","type":"color","default":"1 0.18 0.55"}

#define TAU 6.28318530718
#define PERIOD 900.0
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

// one parallax layer of sparse stars; `shift` moves the grid by whole cells per period (seamless wrap)
vec3 starLayer(vec2 p, float cells, float shift, float seed, float ph, float density) {
	vec2 q = p * cells;
	q.x += shift;
	vec2 id = floor(q);
	vec2 f = frac(q) - 0.5;
	float h = hash12(id + seed);
	float on = step(1.0 - density, h);
	vec2 off = vec2(hash12(id + seed + 7.13), hash12(id + seed + 3.71)) - 0.5;
	float dpx = length(f - off * 0.7) * (1440.0 / cells);
	float h2 = hash12(id + seed + 11.9);
	float twinkle = 0.5 + 0.5 * sin(floor(40.0 + h2 * 80.0) * ph + h * TAU);
	float mag = 0.3 + 1.0 * h2 * h2 * h2;
	float core = saturate(1.5 - dpx * 0.6);
	float glow = exp(-dpx * 0.7) * 0.4;
	vec3 tint = mix(CAST3(1.0), palette(h * 3.0), 0.35);
	return tint * (on * mag * (core + glow) * (0.25 + 0.75 * twinkle * twinkle));
}

vec3 ribbons(vec2 p, float ph) {
	vec3 acc = CAST3(0.0);
	float w = 0.0013 * g_Thickness;
	float hw = 0.0085 * g_Thickness;
	for (int i = 0; i < 4; i++) {
		float fi = float(i);
		float ribbonOn = step(fi + 0.5, g_Ribbons);
		float s = fi * 1.618 + 0.37;
		float x = p.x;
		float base = (fi - (g_Ribbons - 1.0) * 0.5) * 0.17 + g_Drift * 0.09 * sin(ph * 2.0 + s * 2.0);
		float a1 = x * 1.3 + ph * 23.0 + s * 3.1;
		float a2 = x * 2.7 - ph * 37.0 + s * 1.7;
		float a3 = x * 5.3 + ph * 59.0 + s * 4.3;
		float y0 = base + 0.11 * sin(a1) + 0.055 * sin(a2) + 0.022 * sin(a3);
		float dy = 0.143 * cos(a1) + 0.1485 * cos(a2) + 0.1166 * cos(a3);
		float norm = 1.0 / sqrt(1.0 + dy * dy);
		float fan = 0.006 + 0.02 * (0.5 + 0.5 * sin(x * 1.9 - ph * 17.0 + s * 5.0));
		float env = smoothstep(0.05, 0.6, 0.5 + 0.5 * sin(x * 0.85 + ph * 5.0 + s * 2.3));
		env *= 0.45 + 0.55 * (0.5 + 0.5 * sin(ph * 3.0 + s * 4.0));
		float d0 = abs(p.y - y0) * norm;
		vec3 tone = palette(x * 0.22 + fi * 0.27 + ph / TAU);
		vec3 haze = tone * exp(-d0 * d0 / 0.0025) * 0.07;
		// aurora curtain: faint rays rising from the ribbon, flickering along x
		float side = p.y - y0;
		float rays = pow(saturate(0.5 + 0.5 * sin(x * 70.0 + 3.0 * sin(x * 6.0 + ph * 29.0 + s) + ph * 41.0)), 3.0);
		float curtain = step(0.0, -side) * exp(side / 0.11) * (0.35 + 0.65 * rays) * 0.085;
		vec3 ribbon = haze + tone * curtain;
		for (int j = 0; j < 8; j++) {
			float fj = float(j);
			float strandOn = step(fj + 0.5, g_Strands);
			float k = fj - (g_Strands - 1.0) * 0.5;
			float d = abs(p.y - (y0 + k * fan)) * norm;
			float core = exp(-d * d / (w * w));
			float halo = exp(-d / hw) * 0.3;
			float spark = pow(saturate(0.5 + 0.5 * sin(x * 7.0 - ph * (97.0 + 13.0 * fj) + fj * 2.1 + s * 3.0)), 28.0) * g_Sparkle;
			float strandI = 0.55 + 0.45 * sin(fj * 1.7 + ph * 11.0 + s);
			vec3 col = palette(x * 0.22 + fi * 0.27 + fj * 0.018 + ph / TAU);
			ribbon += strandOn * strandI * (core * (0.85 + 2.6 * spark) + halo) * col;
		}
		acc += ribbonOn * env * ribbon;
	}
	return acc;
}

void main() {
	vec2 uv = v_TexCoord.xy;
	vec2 p = (uv - 0.5) * vec2(g_Aspect, 1.0);
	float cyc = frac(g_Time * g_Speed / PERIOD);
	float ph = cyc * TAU;

	vec3 col = ribbons(p, ph);
	float dens = 0.16 * g_Stars;
	col += starLayer(p, 46.0, cyc * 12.0, 1.7, ph, dens) * 0.55;
	col += starLayer(p, 24.0, cyc * 9.0, 9.3, ph, dens * 0.8);

	// soft edges keep the corners darkest (and the panel edges cool)
	vec2 v = uv - 0.5;
	col *= 1.0 - smoothstep(0.25, 0.95, length(v * vec2(1.0, 1.15)));

	col *= g_Intensity;
	col = col / (1.0 + col * 0.45);
	col = max(col - CAST3(CUTOFF), CAST3(0.0)) / (1.0 - CUTOFF);

	// dither lit pixels only: removes banding in the glows, leaves black at exactly 0
	float lit = step(0.002, max(col.r, max(col.g, col.b)));
	col += (hash12(uv * 2560.0 + cyc * 97.0) - 0.5) * (1.5 / 255.0) * lit;

	gl_FragColor = vec4(saturate(col), 1.0);
}
