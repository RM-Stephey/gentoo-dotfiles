// Metroid Prime 4 — Artifact Cube
// Adapted from "Just another cube" (CC0) for Ghostty terminal background.
// Raymarched superquadric with teal/indigo volumetric glow, composited
// behind terminal text.

mat2 R;
float d = 1., z, G = 9., M = 1e-3;

const vec3 visorTeal   = vec3(0.15, 0.78, 0.86);
const vec3 artifactInd = vec3(0.30, 0.25, 0.88);
const vec3 psionicVio  = vec3(0.45, 0.20, 0.95);
const vec3 psionicMid  = vec3(0.32, 0.14, 0.72);
const vec3 deepSpace   = vec3(0.04, 0.045, 0.09);

float D(vec3 p) {
    p.xy *= R;
    p.xz *= R;
    vec3 S = sin(123. * p);
    G = min(G,
        max(
            abs(length(p) - .6),
            d = pow(dot(p *= p * p * p, p), .125) - .5
                - pow(1. + S.x * S.y * S.z, 8.) / 1e5
        )
    );
    return d;
}

void mainImage(out vec4 o, vec2 fragCoord) {
    vec2 termUV = fragCoord.xy / iResolution.xy;

    // Reset globals each pixel
    d = 1.; z = 0.; G = 9.;

    vec3 p, O,
         r = iResolution,
         I = normalize(vec3(fragCoord - .5 * r.xy, r.y)),
         B = mix(visorTeal, psionicMid, 0.4) * M * 8.0;

    for (
        R = mat2(cos(.2 * iTime + vec4(0, 11, 33, 0)));
        z < 9. && d > M;
        z += D(p)
    )
        p = z * I, p.z -= 2.;

    O = vec3(0.0);

    if (z < 9.) {
        vec3 nr = vec3(0.0);
        for (int i = 0; i < 3; i++) {
            nr = vec3(0.0);
            nr[i] = M;
            O[i] = D(p + nr) - D(p - nr);
        }
        O = normalize(O);

        float fresnel = 1. + dot(O, I);
        vec3 fresnelColor = mix(visorTeal, psionicVio, fresnel * fresnel);
        vec3 refl = reflect(I, O);
        vec2 C2 = (p + refl * (5. - p.y) / abs(refl.y)).xz;

        float cd = sqrt(length(C2 * C2)) + 1.;
        vec3 fresnelB = mix(B, fresnelColor * M * 6.0, 0.35);
        O = fresnel * fresnel * (
            refl.y > 0.
                ? 5e2 * smoothstep(5., 4., cd) * cd * fresnelB
                : exp(-2. * length(C2)) * (fresnelB / M - 1.)
        )
        + pow(1. + O.y, 5.) * fresnelB;
    }

    float glowPhase = sin(iTime * 0.3) * 0.5 + 0.5;
    vec3 glowBase = mix(visorTeal, artifactInd, smoothstep(0.0, 2.0, G));
    vec3 glow = mix(glowBase, psionicVio, glowPhase * 0.45);
    vec3 cubeColor = sqrt(O + glow * M * 1.5 / max(G, M));

    cubeColor = min(cubeColor, vec3(0.3));
    cubeColor *= 0.06;
    cubeColor += deepSpace * 0.6;

    vec4 term = texture(iChannel0, termUV);
    float termLuma = dot(term.rgb, vec3(0.299, 0.587, 0.114));

    float textMask = smoothstep(0.01, 0.06, termLuma);
    vec3 final = mix(cubeColor, term.rgb, textMask);

    float glowBleed = (1.0 - textMask) * 0.02;
    final += glow * glowBleed / max(G, 0.45);

    o = vec4(final, term.a);
}
