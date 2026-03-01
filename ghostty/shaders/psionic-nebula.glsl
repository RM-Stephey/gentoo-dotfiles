// Metroid Prime 4 — Psionic Nebula
// Volumetric nebula recolored for the visor HUD aesthetic.
// Purple/violet/teal energy clouds drifting through deep space,
// composited behind terminal text.
//
// Based on "Galaxy" (Shadertoy) — heavily adapted for Ghostty
// with Metroid Prime 4 psionic palette and text-safe compositing.

const vec3 visorTeal   = vec3(0.15, 0.78, 0.86);
const vec3 psionicVio  = vec3(0.45, 0.20, 0.95);
const vec3 psionicMid  = vec3(0.32, 0.14, 0.72);
const vec3 artifactInd = vec3(0.30, 0.25, 0.88);
const vec3 deepSpace   = vec3(0.04, 0.04, 0.08);

float field(in vec3 position) {
    float strength = 7.0 + 0.03 * log(1.0e-6 + fract(sin(iTime) * 373.11));
    float accumulated = 0.0;
    float previousMagnitude = 0.0;
    float totalWeight = 0.0;

    for (int i = 0; i < 6; ++i) {
        float magnitude = dot(position, position);
        position = abs(position) / magnitude + vec3(-0.5, -0.8 + 0.1 * sin(-iTime * 0.1 + 2.0), -1.1 + 0.3 * cos(iTime * 0.3));
        float weight = exp(-float(i) / 7.0);
        accumulated += weight * exp(-strength * pow(abs(magnitude - previousMagnitude), 2.3));
        totalWeight += weight;
        previousMagnitude = magnitude;
    }

    return max(0.0, 5.0 * accumulated / totalWeight - 0.7);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    const float baseSpeed       = 0.02;
    const int   maxIterations   = 16;
    const float formulaParam    = 0.79;
    const float volumeSteps     = 7.0;
    const float stepSize        = 0.24;
    const float zoomFactor      = 0.1;
    const float tilingFactor    = 0.85;
    const float baseBrightness  = 0.0008;
    const float distanceFading  = 0.56;
    const float colorSaturation = 0.9;
    const float transverseMotion = 0.2;
    const float cloudOpacity    = 0.48;
    const float zoomSpeed       = 0.0002;

    vec2 normalizedCoords = 2.0 * fragCoord.xy / vec2(512.0) - 1.0;
    vec2 scaledCoords = normalizedCoords * vec2(512.0) / 512.0;

    float timeElapsed = iTime;
    float speedAdj = -baseSpeed;
    float formulaAdj = formulaParam;

    speedAdj = zoomSpeed * cos(iTime * 0.02 + 3.1415926 / 4.0);

    vec2 uv = scaledCoords;

    float rotXZ = 0.9;
    float rotYZ = -0.6;
    float rotXY = 0.9 + iTime * 0.08;

    mat2 mXZ = mat2(cos(rotXZ), sin(rotXZ), -sin(rotXZ), cos(rotXZ));
    mat2 mYZ = mat2(cos(rotYZ), sin(rotYZ), -sin(rotYZ), cos(rotYZ));
    mat2 mXY = mat2(cos(rotXY), sin(rotXY), -sin(rotXY), cos(rotXY));

    vec2 center = vec2(0.5, 0.5);
    vec3 rayDir = vec3(uv * zoomFactor, 1.0);
    vec3 camPos = vec3(0.0, 0.0, 0.0);
    camPos.x -= 2.0 * (center.x - 0.5);
    camPos.y -= 2.0 * (center.y - 0.5);

    vec3 fwd = vec3(0.0, 0.0, 1.0);
    camPos.x += transverseMotion * cos(0.01 * iTime) + 0.001 * iTime;
    camPos.y += transverseMotion * sin(0.01 * iTime) + 0.001 * iTime;
    camPos.z += 0.003 * iTime;

    rayDir.xz *= mXZ;
    fwd.xz    *= mXZ;
    rayDir.yz *= mYZ;
    fwd.yz    *= mYZ;

    camPos.xy *= -1.0 * mXY;
    camPos.xz *= mXZ;
    camPos.yz *= mYZ;

    float zoomOff = (timeElapsed - 3311.0) * speedAdj;
    camPos += fwd * zoomOff;
    float sampleOff = mod(zoomOff, stepSize);
    float normSampleOff = sampleOff / stepSize;

    float sd  = 0.24;
    float sd2 = sd + stepSize / 2.0;
    vec3 accum = vec3(0.0);
    float fc = 0.0;
    vec3 bg = vec3(0.0);

    for (float si = 0.0; si < volumeSteps; ++si) {
        vec3 pp = camPos + (sd  + sampleOff) * rayDir;
        vec3 sp = camPos + (sd2 + sampleOff) * rayDir;

        pp = abs(vec3(tilingFactor) - mod(pp, vec3(tilingFactor * 2.0)));
        sp = abs(vec3(tilingFactor) - mod(sp, vec3(tilingFactor * 2.0)));

        fc = field(sp);

        float pa = 0.0, pd = 0.0;
        for (int i = 0; i < maxIterations; ++i) {
            pp = abs(pp) / dot(pp, pp) - formulaAdj;
            float dc = abs(length(pp) - pd);
            pa += i > 2 ? min(12.0, dc) : dc;
            pd = length(pp);
        }
        pa *= pa * pa;

        float fade = pow(distanceFading, max(0.0, float(si) - normSampleOff));
        accum += vec3(sd, sd * sd, sd * sd * sd * sd) * pa * baseBrightness * fade;

        // ── Psionic nebula cloud coloring ──
        // Original was blue-heavy; shift to purple/violet/teal
        float cloudViolet = 1.8 * fc * fc * fc;
        float cloudMid    = 1.4 * fc * fc;
        float cloudTeal   = fc;

        // Mix channels toward the psionic palette
        vec3 cloud = vec3(0.0);
        cloud += psionicVio * cloudViolet * 0.6;
        cloud += psionicMid * cloudMid    * 0.5;
        cloud += visorTeal  * cloudTeal   * 0.3;

        bg += mix(0.4, 1.0, cloudOpacity) * cloud * fade;

        sd  += stepSize;
        sd2 += stepSize;
    }

    accum = mix(vec3(length(accum)), accum, colorSaturation);

    vec3 foreground = accum * 0.01;
    bg *= cloudOpacity;

    // ── Psionic color grading on the particle field ──
    // Shift the foreground particles toward violet
    float particleLuma = dot(foreground, vec3(0.299, 0.587, 0.114));
    foreground = mix(foreground, psionicMid * particleLuma * 2.5, 0.35);

    // Slow phase shift between teal-dominant and violet-dominant clouds
    float phase = sin(iTime * 0.15) * 0.5 + 0.5;
    bg = mix(bg, bg * mix(visorTeal, psionicVio, phase) * 3.0, 0.15);

    // Combine nebula layers
    vec3 nebula = foreground + bg;

    // Clamp nebula brightness — keep it as a background, not competing with text
    nebula = min(nebula, vec3(0.18));
    nebula += deepSpace * 0.5;

    // ── Terminal text compositing ──
    vec2 termUV = fragCoord.xy / iResolution.xy;
    vec4 termColor = texture(iChannel0, termUV);
    float termLuma = dot(termColor.rgb, vec3(0.299, 0.587, 0.114));

    // Text protection mask — text always wins over nebula
    float textMask = smoothstep(0.01, 0.06, termLuma);
    vec3 final = mix(nebula, termColor.rgb, textMask);

    // Subtle psionic glow bleed into empty areas near the nebula
    float glowBleed = (1.0 - textMask) * 0.015;
    float nebulaIntensity = dot(nebula, vec3(0.333));
    final += psionicMid * glowBleed * nebulaIntensity;

    fragColor = vec4(final, termColor.a);
}
