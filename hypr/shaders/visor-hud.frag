#version 300 es

precision highp float;
in vec2 v_texcoord;
layout(location = 0) out vec4 fragColor;
uniform sampler2D tex;
uniform float time;
uniform vec2 fullSize;

const float PI = 3.14159265;
const vec3 visorTeal = vec3(0.15, 0.776, 0.855);
const vec3 artifactIndigo = vec3(0.30, 0.25, 0.88);
const vec3 psionicViolet = vec3(0.45, 0.20, 0.95);
const vec3 psionicMid = vec3(0.32, 0.14, 0.72);
const vec3 deepBlue = vec3(0.08, 0.07, 0.30);

float hash(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float noise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(
        mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x),
        mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x),
        f.y
    );
}

float visorDist(vec2 uv) {
    vec2 c = (uv - 0.5) * 2.0;
    c.y *= 1.35;
    return length(c) * 0.5;
}

void main() {
    vec2 uv = v_texcoord;
    float t = time;
    float vDist = visorDist(uv);

    // ── Visor glass barrel distortion ──
    vec2 centered = uv - 0.5;
    float r2 = dot(centered, centered);
    vec2 distorted = uv + centered * r2 * 0.006;
    vec4 color = texture(tex, distorted);

    // ── Chromatic aberration (edge-only, violet-biased fringing) ──
    float aberrMask = smoothstep(0.25, 0.7, vDist);
    float aberr = aberrMask * vDist * 0.003;
    float chR = texture(tex, distorted + vec2(aberr * 0.8, aberr * 0.3)).r;
    float chB = texture(tex, distorted - vec2(aberr * 0.3, aberr * 1.1)).b;
    color.r = mix(color.r, chR, 0.35);
    color.b = mix(color.b, chB, 0.62);

    float luma = dot(color.rgb, vec3(0.299, 0.587, 0.114));

    // ── Blue-violet color grading (lightened for readability) ──
    vec3 blueGrade = mix(color.rgb, deepBlue * luma * 2.8, 0.045);
    color.rgb = mix(color.rgb, blueGrade, 0.25);

    // ── Psionic highlight lift — bright areas get a subtle purple bloom ──
    float highlightMask = smoothstep(0.45, 0.85, luma);
    color.rgb += psionicMid * highlightMask * 0.04;

    // ── Animated scan lines (subtler for readability) ──
    float scanSlow = sin((uv.y + t * 0.008) * 500.0 * PI) * 0.5 + 0.5;
    float scanFine = sin((uv.y + t * 0.025) * 1800.0 * PI) * 0.5 + 0.5;
    color.rgb *= 1.0 - 0.012 * scanSlow;
    color.rgb *= 1.0 - 0.005 * scanFine;

    // ── Traveling scan sweep (teal-violet pulse) ──
    float sweepPos = mod(t * 0.05, 1.2) - 0.1;
    float sweep = smoothstep(sweepPos - 0.002, sweepPos, uv.y)
                * smoothstep(sweepPos + 0.002, sweepPos, uv.y);
    float sweepPhase = sin(t * 0.4) * 0.5 + 0.5;
    vec3 sweepColor = mix(visorTeal, psionicMid, sweepPhase * 0.6);
    color.rgb += sweepColor * sweep * 0.06;

    // ── Visor frame vignette (softened for readability) ──
    float frameInner = smoothstep(0.40, 0.72, vDist);
    float frameOuter = smoothstep(0.58, 0.94, vDist);
    float frameHard = smoothstep(0.88, 1.0, vDist);
    color.rgb *= 1.0 - frameInner * 0.06;
    color.rgb *= 1.0 - frameOuter * 0.14;
    color.rgb *= 1.0 - frameHard * 0.30;

    // ── Psionic edge tint ──
    float edgeFactor = smoothstep(0.3, 0.85, vDist);
    float tintPhase = sin(t * 0.25) * 0.5 + 0.5;
    vec3 edgeColor = mix(artifactIndigo, psionicViolet, 0.35 + tintPhase * 0.3);
    color.rgb = mix(color.rgb, edgeColor * luma * 1.5, edgeFactor * 0.10);

    // ── Visor glass reflection (psionic shimmer) ──
    float reflectX = 0.5 + sin(t * 0.12) * 0.3;
    float reflectY = 0.85 + sin(t * 0.08) * 0.08;
    float reflDist = distance(uv, vec2(reflectX, reflectY));
    float reflection = smoothstep(0.15, 0.0, reflDist) * 0.028;
    float reflPhase = sin(t * 0.3) * 0.5 + 0.5;
    vec3 reflColor = mix(visorTeal, psionicMid, reflPhase * 0.5);
    color.rgb += reflColor * reflection;

    // ── Drifting data bits ──
    // Tiny grid-snapped fragments pushed far to the visor frame
    // edge. Gentle fade driven by smooth noise so they breathe
    // in and out instead of hard flashing.
    float bitFadeIn = smoothstep(0.58, 0.72, vDist);
    float bitFadeOut = smoothstep(0.92, 0.82, vDist);
    float bitMask = bitFadeIn * bitFadeOut;

    // Fine grid, three layers drifting different directions
    float bits1 = step(0.94, noise(floor(uv * 350.0 + vec2(t * 0.6, -t * 0.35)) * 0.5));
    float bits2 = step(0.945, noise(floor(uv * 300.0 + vec2(-t * 0.4, t * 0.5)) * 0.5));
    float bits3 = step(0.95, noise(floor(uv * 400.0 + vec2(t * 0.3, t * 0.25)) * 0.5));

    // Smooth breathing per layer — slow sine, no harsh flicker
    float breath1 = 0.3 + 0.7 * (sin(t * 0.8 + noise(uv * 10.0) * 6.0) * 0.5 + 0.5);
    float breath2 = 0.3 + 0.7 * (sin(t * 0.6 + noise(uv * 12.0 + 5.0) * 6.0) * 0.5 + 0.5);
    float breath3 = 0.3 + 0.7 * (sin(t * 1.0 + noise(uv * 8.0 + 10.0) * 6.0) * 0.5 + 0.5);

    vec3 bitCol = mix(visorTeal, mix(artifactIndigo, psionicViolet, bits2),
                      noise(uv * 20.0 + t * 0.2));

    float allBits = bits1 * breath1 + bits2 * breath2 + bits3 * breath3;
    color.rgb += bitCol * bitMask * clamp(allBits, 0.0, 1.0) * 0.03;

    // ── Corner data streams (multi-directional) ──
    // Upward, left edge
    float sUp = smoothstep(0.0015, 0.0, abs(uv.x - 0.022))
              * noise(vec2(uv.y * 25.0 - t * 5.0, 1.0))
              * step(0.1, uv.y) * step(uv.y, 0.9);
    // Downward, right edge
    float sDown = smoothstep(0.0015, 0.0, abs(uv.x - 0.978))
                * noise(vec2(uv.y * 25.0 + t * 4.0, 2.0))
                * step(0.1, uv.y) * step(uv.y, 0.9);
    // Rightward, top edge
    float sRight = smoothstep(0.0015, 0.0, abs(uv.y - 0.96))
                 * noise(vec2(uv.x * 30.0 - t * 3.5, 3.0))
                 * step(0.05, uv.x) * step(uv.x, 0.4);
    // Leftward, bottom edge
    float sLeft = smoothstep(0.0015, 0.0, abs(uv.y - 0.04))
                * noise(vec2(uv.x * 30.0 + t * 3.0, 4.0))
                * step(0.6, uv.x) * step(uv.x, 0.95);

    float edgeStreams = (sUp + sDown + sRight + sLeft) * 0.08;
    vec3 edgeStreamColor = mix(visorTeal, psionicViolet, noise(vec2(t * 0.4, uv.y * 5.0)));
    color.rgb = mix(color.rgb, edgeStreamColor, clamp(edgeStreams, 0.0, 0.08));

    // ── HUD edge bars (teal-violet alternating) ──
    float topBar = smoothstep(0.968, 0.972, uv.y) * smoothstep(1.0, 0.978, uv.y);
    float botBar = smoothstep(0.032, 0.028, uv.y) * smoothstep(0.0, 0.022, uv.y);
    float barPulse = 0.08 + 0.025 * sin(t * 1.2);
    float barPhase = sin(t * 0.5) * 0.5 + 0.5;
    vec3 barColor = mix(visorTeal, psionicMid, barPhase * 0.45);
    color.rgb = mix(color.rgb, barColor, (topBar + botBar) * barPulse);

    // ── Corner targeting brackets ──
    float m = 0.025;
    float len = 0.05;
    float th = 0.0012;
    float br = 0.0;
    br += step(m, uv.x) * step(uv.x, m + len) * step(abs(uv.y - (1.0 - m)) - th, 0.0);
    br += step(1.0 - m - len, uv.y) * step(uv.y, 1.0 - m) * step(abs(uv.x - m) - th, 0.0);
    br += step(1.0 - m - len, uv.x) * step(uv.x, 1.0 - m) * step(abs(uv.y - (1.0 - m)) - th, 0.0);
    br += step(1.0 - m - len, uv.y) * step(uv.y, 1.0 - m) * step(abs(uv.x - (1.0 - m)) - th, 0.0);
    br += step(m, uv.x) * step(uv.x, m + len) * step(abs(uv.y - m) - th, 0.0);
    br += step(m, uv.y) * step(uv.y, m + len) * step(abs(uv.x - m) - th, 0.0);
    br += step(1.0 - m - len, uv.x) * step(uv.x, 1.0 - m) * step(abs(uv.y - m) - th, 0.0);
    br += step(m, uv.y) * step(uv.y, m + len) * step(abs(uv.x - (1.0 - m)) - th, 0.0);

    float bPulse = 0.08 + 0.03 * sin(t * 1.8);
    vec3 bColor = mix(visorTeal, psionicViolet, 0.25 + 0.2 * sin(t * 0.6));
    color.rgb = mix(color.rgb, bColor, clamp(br, 0.0, 1.0) * bPulse);

    // ── Breath condensation (violet-tinged) ──
    float breathMask = smoothstep(0.08, 0.0, uv.y);
    float breathNoise = noise(vec2(uv.x * 8.0 + t * 0.3, t * 0.15));
    vec3 breathColor = mix(visorTeal, psionicMid, 0.3) * 0.3;
    color.rgb = mix(color.rgb, breathColor, breathMask * breathNoise * 0.06);

    fragColor = clamp(color, 0.0, 1.0);
}
