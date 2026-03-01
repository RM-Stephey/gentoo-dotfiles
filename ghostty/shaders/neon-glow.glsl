// Neon Glow Shader for Ghostty
// Matches Hyprland neon color scheme
// Creates a soft glow effect around bright text

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    
    // Sample the original terminal content
    vec4 original = texture(iChannel0, uv);
    
    // Glow parameters
    float glowRadius = 2.0;  // Adjust for more/less glow spread
    float glowIntensity = 0.4;  // Adjust for stronger/weaker glow
    
    // Neon colors from your Hyprland config
    vec3 neonPink = vec3(1.0, 0.0, 1.0);      // #ff00ff
    vec3 neonCyan = vec3(0.0, 0.847, 1.0);    // #00d8ff
    vec3 neonPurple = vec3(0.761, 0.063, 1.0); // #c210ff
    
    // Calculate luminance to detect bright areas
    float luma = dot(original.rgb, vec3(0.299, 0.587, 0.114));
    
    // Sample surrounding pixels for blur/glow effect
    vec4 glow = vec4(0.0);
    float samples = 0.0;
    
    for (float x = -glowRadius; x <= glowRadius; x += 1.0) {
        for (float y = -glowRadius; y <= glowRadius; y += 1.0) {
            vec2 offset = vec2(x, y) / iResolution.xy;
            vec4 sample = texture(iChannel0, uv + offset);
            float sampleLuma = dot(sample.rgb, vec3(0.299, 0.587, 0.114));
            
            // Only glow bright pixels
            if (sampleLuma > 0.3) {
                float dist = length(vec2(x, y));
                float weight = 1.0 - (dist / (glowRadius * 1.5));
                weight = max(0.0, weight);
                glow += sample * weight;
                samples += weight;
            }
        }
    }
    
    if (samples > 0.0) {
        glow /= samples;
    }
    
    // Color the glow based on the original pixel color
    vec3 glowColor = glow.rgb;
    
    // Detect dominant color and enhance with neon
    float r = original.r;
    float g = original.g;
    float b = original.b;
    
    // Pink/Magenta text gets pink glow
    if (r > 0.7 && b > 0.5 && g < 0.5) {
        glowColor = mix(glowColor, neonPink, 0.5);
    }
    // Cyan text gets cyan glow
    else if (b > 0.7 && g > 0.5 && r < 0.5) {
        glowColor = mix(glowColor, neonCyan, 0.5);
    }
    // Purple text gets purple glow
    else if (r > 0.5 && b > 0.7 && g < 0.4) {
        glowColor = mix(glowColor, neonPurple, 0.5);
    }
    
    // Combine original with glow
    vec3 finalColor = original.rgb + glowColor * glowIntensity * glow.a;
    
    // Add subtle vignette for depth
    float vignette = 1.0 - length((uv - 0.5) * 0.8);
    vignette = smoothstep(0.0, 1.0, vignette);
    
    fragColor = vec4(finalColor * (0.9 + vignette * 0.1), original.a);
}

