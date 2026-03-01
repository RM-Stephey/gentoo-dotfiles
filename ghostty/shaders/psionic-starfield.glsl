// Metroid Prime 4 — Psionic Starfield
// Lightweight parallax starfield with purple/teal colored stars.
// Samus drifting through deep space — psionic energy in the void.
//
// Based on community starfield shader, recolored for visor HUD aesthetic
// with text-safe compositing.

const bool transparent = false;

// Terminal text luminance threshold to be considered background
const float threshold = 0.06;

// Grid divisions and layer count
const float repeats = 30.0;
const float layers = 18.0;

// Metroid Prime 4 psionic palette
const vec3 visorTeal   = vec3(0.15, 0.78, 0.86);
const vec3 psionicVio  = vec3(0.486, 0.228, 0.929);
const vec3 psionicMid  = vec3(0.32, 0.14, 0.72);
const vec3 artifactInd = vec3(0.30, 0.25, 0.88);
const vec3 lavender    = vec3(0.655, 0.545, 0.98);
const vec3 deepSpace   = vec3(0.03, 0.03, 0.07);

float luminance(vec3 color) {
    return dot(color, vec3(0.2126, 0.7152, 0.0722));
}

float N21(vec2 p) {
    p = fract(p * vec2(233.34, 851.73));
    p += dot(p, p + 23.45);
    return fract(p.x * p.y);
}

vec2 N22(vec2 p) {
    float n = N21(p);
    return vec2(n, N21(p + n));
}

mat2 scale(vec2 s) {
    return mat2(s.x, 0.0, 0.0, s.y);
}

// Color a star based on its random seed — blend across the psionic palette
vec3 starColor(float seed) {
    float t = fract(seed * 7.319);

    // Five-stop gradient: teal → indigo → violet → lavender → teal (wraps)
    vec3 c;
    if (t < 0.25) {
        c = mix(visorTeal, artifactInd, t / 0.25);
    } else if (t < 0.5) {
        c = mix(artifactInd, psionicVio, (t - 0.25) / 0.25);
    } else if (t < 0.75) {
        c = mix(psionicVio, lavender, (t - 0.5) / 0.25);
    } else {
        c = mix(lavender, visorTeal, (t - 0.75) / 0.25);
    }

    // Some stars are brighter/whiter — add a white highlight for large ones
    float brightness = smoothstep(0.85, 1.0, fract(seed * 3.47));
    c = mix(c, vec3(0.85, 0.88, 0.95), brightness * 0.5);

    return c;
}

vec3 stars(vec2 uv, float offset) {
    float timeScale = -(iTime * 0.08 + offset) / layers;
    float trans = fract(timeScale);
    float newRnd = floor(timeScale);
    vec3 col = vec3(0.0);

    // Translate then scale for parallax zoom from center
    uv -= vec2(0.5);
    uv = scale(vec2(trans)) * uv;
    uv += vec2(0.5);

    // Square aspect ratio
    uv.x *= iResolution.x / iResolution.y;

    // Grid
    uv *= repeats;

    vec2 ipos = floor(uv);
    uv = fract(uv);

    // Random position and size per cell
    vec2 rndXY = N22(newRnd + ipos * (offset + 1.0)) * 0.9 + 0.05;
    float rndSize = N21(ipos) * 80.0 + 180.0;

    vec2 j = (rndXY - uv) * rndSize;
    float sparkle = 1.0 / dot(j, j);

    // Color this star from the psionic palette
    float seed = N21(ipos + newRnd * 0.1);
    vec3 sc = starColor(seed);

    // Subtle twinkle — slow sine, not jarring
    float twinkle = 0.7 + 0.3 * sin(iTime * 0.6 * fract(seed * 13.7) + seed * 6.28);

    col += sc * sparkle * twinkle;

    // Fade as layer zooms past
    col *= smoothstep(1.0, 0.8, trans);
    return col;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;

    vec3 col = vec3(0.0);

    // Accumulate parallax star layers
    for (float i = 0.0; i < layers; i++) {
        col += stars(uv, i);
    }

    // Tone-map — prevent blowout while keeping bright stars punchy
    col = col / (col + vec3(1.0));

    // Add deep space base so empty areas aren't pure black
    col += deepSpace;

    // Clamp max brightness — background shouldn't compete with text
    col = min(col, vec3(0.16));

    // Sample terminal content
    vec4 termColor = texture(iChannel0, uv);
    float termLuma = luminance(termColor.rgb);

    if (transparent) {
        col += termColor.rgb;
    }

    // Text protection — text always wins
    float textMask = smoothstep(threshold * 0.5, threshold, termLuma);
    vec3 final = mix(col, termColor.rgb, textMask);

    // Subtle psionic glow bleed into dark areas near bright nebula patches
    float glowBleed = (1.0 - textMask) * 0.008;
    final += psionicMid * glowBleed * dot(col, vec3(0.333));

    fragColor = vec4(final, termColor.a);
}
