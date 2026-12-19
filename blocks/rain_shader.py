"""Moving precipitation is clipped against the world's roof texture."""
from ursina import Shader

rain_shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform vec3 rain_origin;
uniform vec3 rain_right;
uniform float rain_clock;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 rain_position;
out float seed;
void main() {
    vec3 p = p3d_Vertex.xyz;
    // Move each complete segment together so wrapping cannot make long streaks.
    float segment = mod(p.y + p3d_MultiTexCoord0.y - rain_clock * 19.0, 24.0) - 5.0;
    p.y = segment - p3d_MultiTexCoord0.y;
    p.x += segment * .13;
    p += rain_right * p3d_MultiTexCoord0.x;
    rain_position = rain_origin + p;
    seed = p3d_Color.r;
    gl_Position = p3d_ModelViewProjectionMatrix * vec4(rain_position, 1.0);
}
''', fragment='''
#version 140
uniform sampler2D roof_map;
uniform vec2 roof_origin;
uniform float roof_size;
uniform float rain_amount;
uniform float rain_light;
uniform vec3 rain_origin;
in vec3 rain_position;
in float seed;
out vec4 fragColor;
void main() {
    float roof = texture(roof_map, (rain_position.xz - roof_origin) / roof_size).r * 576.0 - 64.0;
    if (rain_position.y < roof || seed > rain_amount) discard;
    float fade = 1.0 - smoothstep(12.0, 25.0, length(rain_position.xz - rain_origin.xz));
    fragColor = vec4(vec3(.56, .72, .91) * rain_light, .65 * fade * rain_amount);
}
''')
