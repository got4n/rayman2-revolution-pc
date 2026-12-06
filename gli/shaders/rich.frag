#version 450
#extension GL_GOOGLE_include_directive : require

layout(location = 1) flat in vec4 v_flat;

layout(location = 0) out vec4 o_color;

layout(set = 1, binding = 0) uniform texture2D u_tex;
layout(set = 3, binding = 0) uniform sampler2D u_lightmap;

#include "state.glsl"

layout(location = 0) CENTROID in vec4 v_color;
layout(location = 2) CENTROID in vec3 v_stq;
layout(location = 3) CENTROID in float v_fog;
layout(location = 5) CENTROID in vec2 v_lst;

void main() {
    vec4 c = u.flat_color != 0 ? v_flat : v_color;
    if (u.textured != 0) {
        vec4 t = sample_texture(u_tex, v_stq.xy / v_stq.z);
        c = vec4(t.rgb * c.rgb, u.texture_alpha != 0 ? t.a * c.a : c.a);
    } else {
        c.rgb *= 128.0 / 255.0;
    }
#ifdef MSAA
    int covered = alpha_coverage(c.a);
    if (covered == 0) discard;
    gl_SampleMask[0] = covered;
#else
    if (u.alpha_mode == 1 && c.a < u.alpha_ref) discard;
    if (u.alpha_mode == 2 && c.a >= u.alpha_ref) discard;
#endif
    c.rgb = min(c.rgb, 1.0);
    vec3 light = texture(u_lightmap, v_lst / v_stq.z).rgb * (255.0 / 128.0);
    c.rgb = min(c.rgb * light, 1.0);
    if (u.fog != 0) c.rgb = mix(u.fog_color.rgb, c.rgb, v_fog);
    o_color = vec4(c.rgb, clamp(c.a, 0.0, 1.0));
}
