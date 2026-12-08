// OLED Deep Field - Wallpaper Forge template.
// A slow flight through a deep starfield: eight depth layers of stars drift toward the viewer around a wandering vanishing
// point, swell and stretch into faint warp streaks as they pass, and fade before they reach the edge; now and then a
// meteor crosses the sky. OLED rules: background is exactly 0 (glows are cut by a threshold), dither only lit pixels,
// every star moves, average picture level stays far below the gate. All motion is periodic in PERIOD seconds: layer
// depth, meteor slots and star seeds wrap with integer counts per period, so the loop has no seam.

#include "common.h"

varying vec4 v_TexCoord;

uniform sampler2D g_Texture0; // {"hidden":true}
uniform float g_Time;

uniform float g_Aspect; // {"material":"aspect","label":"Aspect","default":1.777778,"range":[0.25,4]}
uniform float g_Speed; // {"material":"speed","label":"Speed","default":1,"range":[0,4]}
uniform float g_Intensity; // {"material":"intensity","label":"Brightness","default":1,"range":[0,2]}
uniform float g_Density; // {"material":"density","label":"Stars","default":0.55,"range":[0,1]}
uniform float g_StarSize; // {"material":"starsize","label":"Star size","default":1,"range":[0.4,2.5]}
uniform float g_Warp; // {"material":"warp","label":"Warp streaks","default":0.35,"range":[0,1]}
uniform float g_Twinkle; // {"material":"twinkle","label":"Twinkle","default":0.6,"range":[0,1]}
uniform float g_Meteors; // {"material":"meteors","label":"Meteors","default":0.5,"range":[0,1]}
uniform float g_Sway; // {"material":"sway","label":"Sway","default":0.5,"range":[0,1]}
uniform vec3 g_ColorA; // {"material":"colora","label":"Cool stars","type":"color","default":"0.55 0.75 1"}
uniform vec3 g_ColorB; // {"material":"colorb","label":"Warm stars","type":"color","default":"1 0.72 0.45"}
uniform vec3 g_ColorC; // {"material":"colorc","label":"Meteors","type":"color","default":"0.6 1 0.85"}

#define TAU 6.28318530718
#define PERIOD 960.0
#define CUTOFF 0.012
#define LAYERS 8.0
// depth passes per period: each layer travels from far to near 32 times per PERIOD (30 s per pass at speed 1)
#define PASSES 32.0
// meteor windows per slot per period
#define WINDOWS 40.0

// Dave Hoskins' sine-free hash: stable on every GPU and in HLSL.
float hash12(vec2 p) {
	vec3 p3 = frac(vec3(p.x, p.y, p.x) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return frac((p3.x + p3.y) * p3.z);
}

// whole number n wrapped into [0, m): keeps seeds continuous across the period wrap (no mod(): HLSL fmod differs)
float wrapIndex(float n, float m) {
	return n - m * floor(n / m);
}

vec2 rotate2(vec2 v, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * v.x - s * v.y, s * v.x + c * v.y);
}

// one depth layer: `depth` runs 0 (far, faint, dense) to 1 (near, large, sparse); `seed` changes only while the layer
// is faded out, so stars never pop
vec3 starLayer(vec2 p, float depth, float seed, float ph) {
	float scale = exp2(mix(5.2, 1.0, depth));        // cells per picture height: 37 far away, 2 close by
	vec2 q = p * scale;
	vec2 id = floor(q);
	vec2 local = frac(q) - 0.5;
	float h = hash12(id + seed * 17.31);
	float on = step(1.0 - g_Density * 0.8, h);
	vec2 off = (vec2(hash12(id + seed * 5.17 + 3.1), hash12(id + seed * 9.73 + 7.7)) - 0.5) * 0.7;
	// offset from the star in screen units (1.0 = picture height), split along and across the line to the centre
	vec2 d = (local - off) / scale;
	vec2 starPos = (id + 0.5 + off) / scale;
	vec2 radial = starPos / max(length(starPos), 0.0001);
	float along = dot(d, radial);
	float across = dot(d, vec2(-radial.y, radial.x));
	float stretch = 1.0 + g_Warp * depth * depth * 9.0;
	float distPx = length(vec2(along / stretch, across)) * 1440.0;
	float h2 = hash12(id + seed * 3.33 + 11.9);
	// a star never gets narrower than about one pixel: thinner cores fall between pixels and under the black cut-off
	float radius = mix(0.9, 2.8, depth * depth) * g_StarSize * (0.7 + 0.6 * h2);
	float core = exp(-(distPx * distPx) / (radius * radius));
	float glow = exp(-distPx / (radius * 2.0)) * 0.3;
	float twinkle = 1.0 - g_Twinkle * 0.6 * (0.5 + 0.5 * sin(floor(30.0 + h2 * 90.0) * ph + h * TAU));
	float fade = smoothstep(0.0, 0.18, depth) * (1.0 - smoothstep(0.85, 1.0, depth));
	float mag = (0.55 + 1.3 * h2 * h2) * mix(0.7, 1.5, depth);
	float temp = hash12(id + seed * 7.07 + 1.9);
	vec3 tint = mix(CAST3(1.0), mix(g_ColorA, g_ColorB, step(0.5, temp)), 0.25 + abs(temp - 0.5));
	return tint * (on * fade * mag * twinkle * (core + glow));
}

// a meteor slot: a short streak in some of its windows; start, direction and colour come from the window index
vec3 meteor(vec2 p, float cyc, float slot) {
	float u = cyc * WINDOWS + slot * 0.371;
	float n = wrapIndex(floor(u), WINDOWS);
	float s = frac(u) / 0.07;                         // the streak lives in the first 7% of its window
	float active = step(s, 1.0) * step(hash12(vec2(n, slot * 13.7)), g_Meteors * 0.7);
	s = saturate(s);
	vec2 start = (vec2(hash12(vec2(n, slot + 2.3)), hash12(vec2(n, slot + 5.9))) - 0.5) * vec2(g_Aspect * 0.9, 0.8);
	float ang = hash12(vec2(n, slot + 8.1)) * TAU;
	vec2 dir = vec2(cos(ang), sin(ang));
	vec2 head = start + dir * (0.55 * s);
	float tailLen = 0.16;
	vec2 rel = p - head;
	float t = clamp(dot(rel, -dir) / tailLen, 0.0, 1.0);   // 0 at the head, 1 at the end of the tail
	float distPx = length(rel + dir * (t * tailLen)) * 1440.0;
	float width = mix(1.3, 0.5, t);
	float body = exp(-(distPx * distPx) / (width * width)) * (1.0 - t) * (1.0 - t);
	float headGlow = exp(-length(rel) * 1440.0 / 3.0) * 0.6;
	float life = sin(s * 3.14159265);
	return g_ColorC * (active * life * (body * 1.6 + headGlow));
}

void main() {
	vec2 uv = v_TexCoord.xy;
	vec2 p = (uv - 0.5) * vec2(g_Aspect, 1.0);
	float cyc = frac(g_Time * g_Speed / PERIOD);
	float ph = cyc * TAU;

	// the vanishing point wanders on a closed curve and the view rolls gently back and forth
	vec2 centre = g_Sway * vec2(0.07 * sin(ph * 2.0), 0.045 * sin(ph * 3.0 + 1.3));
	vec2 v = rotate2(p - centre, g_Sway * 0.18 * sin(ph + 0.7));

	vec3 col = CAST3(0.0);
	for (int i = 0; i < 8; i++) {
		float fi = float(i);
		float t = cyc * PASSES + fi / LAYERS;
		float seed = wrapIndex(floor(t), PASSES) + fi * 0.123;
		col += starLayer(v, frac(t), seed, ph);
	}
	for (int m = 0; m < 3; m++) {
		col += meteor(p, cyc, float(m));
	}

	col *= g_Intensity;
	col = col / (1.0 + col * 0.5);
	col = max(col - CAST3(CUTOFF), CAST3(0.0)) / (1.0 - CUTOFF);

	// dither lit pixels only: removes banding in the glows, leaves black at exactly 0
	float lit = step(0.002, max(col.r, max(col.g, col.b)));
	col += (hash12(uv * 2560.0 + cyc * 97.0) - 0.5) * (1.5 / 255.0) * lit;

	gl_FragColor = vec4(saturate(col), 1.0);
}
