// Synthwave Bloom Shader for Ghostty
// More aggressive bloom effect matching Synthwave '84 aesthetic
// Creates that classic neon sign glow look

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec4 original = texture(iChannel0, uv);
    
    // Bloom parameters - adjust these!
    const float bloomRadius = 4.0;
    const float bloomIntensity = 0.6;
    const float bloomThreshold = 0.4;  // Only bloom pixels brighter than this
    
    // Synthwave color palette
    const vec3 hotPink = vec3(0.976, 0.165, 0.678);    // #f92aad
    const vec3 electricCyan = vec3(0.0, 0.831, 0.694); // #00d4b1
    const vec3 neonYellow = vec3(1.0, 0.992, 0.569);   // #fffd91
    const vec3 deepPurple = vec3(0.427, 0.467, 0.702); // #6d77b3
    
    // Multi-pass bloom for that dreamy glow
    vec4 bloom = vec4(0.0);
    float totalWeight = 0.0;
    
    // Gaussian-like sampling
    for (float x = -bloomRadius; x <= bloomRadius; x += 1.0) {
        for (float y = -bloomRadius; y <= bloomRadius; y += 1.0) {
            vec2 offset = vec2(x, y) / iResolution.xy;
            vec4 sample = texture(iChannel0, uv + offset);
            
            // Calculate brightness
            float brightness = max(max(sample.r, sample.g), sample.b);
            
            // Only include bright pixels in bloom
            if (brightness > bloomThreshold) {
                float dist = length(vec2(x, y));
                // Gaussian falloff
                float weight = exp(-(dist * dist) / (2.0 * bloomRadius));
                
                // Boost the color saturation for more neon feel
                vec3 saturated = sample.rgb;
                float gray = dot(saturated, vec3(0.299, 0.587, 0.114));
                saturated = mix(vec3(gray), saturated, 1.5);  // Increase saturation
                
                bloom.rgb += saturated * weight * (brightness - bloomThreshold);
                totalWeight += weight;
            }
        }
    }
    
    if (totalWeight > 0.0) {
        bloom.rgb /= totalWeight;
    }
    
    // Color-specific glow enhancement
    vec3 glowTint = vec3(1.0);
    float r = original.r, g = original.g, b = original.b;
    
    // Pink/Magenta → hot pink glow
    if (r > 0.6 && b > 0.4 && g < 0.5) {
        glowTint = hotPink;
    }
    // Cyan/Teal → electric cyan glow  
    else if ((g > 0.6 || b > 0.6) && r < 0.4) {
        glowTint = electricCyan;
    }
    // Yellow → neon yellow glow
    else if (r > 0.7 && g > 0.7 && b < 0.5) {
        glowTint = neonYellow;
    }
    // Purple/Blue → deep purple glow
    else if (b > 0.5 && r > 0.3 && g < 0.5) {
        glowTint = deepPurple;
    }
    
    // Apply tinted bloom
    vec3 tintedBloom = bloom.rgb * glowTint;
    
    // Additive blending for that neon glow
    vec3 finalColor = original.rgb + tintedBloom * bloomIntensity;
    
    // Slight chromatic aberration for extra synthwave feel
    float aberration = 0.001;
    float rShift = texture(iChannel0, uv + vec2(aberration, 0.0)).r;
    float bShift = texture(iChannel0, uv - vec2(aberration, 0.0)).b;
    finalColor.r = mix(finalColor.r, rShift, 0.1);
    finalColor.b = mix(finalColor.b, bShift, 0.1);
    
    // Subtle scanlines for retro feel (optional - comment out if too much)
    float scanline = sin(fragCoord.y * 1.5) * 0.02 + 1.0;
    finalColor *= scanline;
    
    // HDR-like tone mapping to prevent blowout
    finalColor = finalColor / (finalColor + vec3(1.0));
    finalColor = pow(finalColor, vec3(0.95));  // Slight gamma for punch
    
    fragColor = vec4(finalColor, original.a);
}

