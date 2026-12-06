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
    int samples;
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

#ifdef MSAA
// A partly covered pixel's attributes are taken inside the triangle, not past its edge.
#define CENTROID centroid
#else
#define CENTROID
#endif

#ifdef MSAA
// The alpha test on the samples (alpha to coverage): the cut-out's edge, one pixel wide, covers part of them, and what
// fails the test (alpha_mode 2) has exactly the others. The colour's alpha is left alone: the blend needs it.
int alpha_coverage(float a) {
    int all = (1 << u.samples) - 1;
    if (u.alpha_mode == 0) return all;
    float d = a - u.alpha_ref, w = fwidth(a);
    float part = d >= 0.0 ? 1.0 : 0.0;
    if (w > 1.0 / 512.0 && !(d >= 0.0 && a >= 1.0)) part = clamp(d / w + 0.5, 0.0, 1.0);
    int pass = (1 << int(part * float(u.samples) + 0.5)) - 1;
    return u.alpha_mode == 1 ? pass : all & ~pass;
}
#endif

vec4 sample_texture(texture2D tex, vec2 uv) {
    return texture(sampler2D(tex, u_sampler), uv);
}
