#define SAMPLERS 40

// The game's frame (gli/render.h's GS_WIDTH and GS_HEIGHT): build.py gives the version's, 512x512 for the PAL one.
#ifndef GS_WIDTH
#define GS_WIDTH 640.0
#define GS_HEIGHT 448.0
#endif

// The sampler is a descriptor set of its own, bound for each draw (render_vk.c's sampler_sets). It was an array of
// immutable samplers indexed with u.sampler_index, and on an AMD Radeon the shadows repeated over the whole floor as
// if the clamp of the sampler picked in the array were not applied (issue #3).
layout(set = 0, binding = 0) uniform sampler u_sampler;

layout(set = 2, binding = 2, std140) uniform Draw {
    vec4 view;
    vec4 fog_color;
    int textured;
    int texture_alpha;
    int flat_color;
    int fog;
    int alpha_mode;
    float alpha_ref;
    int sampler_index;
    int pad0;
    vec4 projection;
    vec4 projection2;
} u;

vec4 clip_position(vec3 p) {
    if (u.projection2.x == 0.0)
        return vec4((p.xy + u.view.zw) / u.view.xy * 2.0 - 1.0, clamp(p.z, 0.0, 65535.0) / 65535.0, 1.0);
    vec2 screen_z = vec2(GS_WIDTH, GS_HEIGHT) * 0.5 * (p.z - p.xy / u.projection.xy);
    vec2 xy = (screen_z + u.view.zw * p.z) / u.view.xy * 2.0 - p.z;
    return vec4(xy, (u.projection.z + u.projection.w * p.z) / 65535.0, p.z);
}

float near_distance(vec3 p) { return u.projection2.x == 0.0 ? 1.0 : p.z - u.projection2.y; }

vec4 sample_texture(texture2D tex, vec2 uv) {
    return texture(sampler2D(tex, u_sampler), uv);
}
