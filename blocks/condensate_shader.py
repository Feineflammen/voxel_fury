"""Coherent interference bands shared by the whole condensate cloud."""
from ursina import Shader

condensate_shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
out vec3 world_position;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    world_position = (p3d_ModelMatrix * p3d_Vertex).xyz;
}
''', fragment='''
#version 140
uniform vec4 p3d_ColorScale;
uniform float phase;
uniform float weather_fog;
uniform vec3 weather_fog_color;
uniform vec3 lamp_position;
in vec3 world_position;
out vec4 fragColor;
void main() {
    float wave_a = sin(dot(world_position.xz, vec2(1.3, 0.7)) - phase * 1.4);
    float wave_b = sin(dot(world_position.xz, vec2(-0.7, 1.3)) - phase * 1.4);
    float density = 0.5 + 0.25 * (wave_a + wave_b);
    vec3 tint = mix(vec3(0.22, 0.05, 0.42), vec3(0.70, 0.40, 1.0), density);
    vec4 surface = vec4(tint, 0.40 + density * 0.30) * p3d_ColorScale;
    float fog = 1.0 - exp(-weather_fog * length(world_position - lamp_position));
    fragColor = vec4(mix(surface.rgb, weather_fog_color, fog), surface.a);
}
''', default_input={'phase': 0.0})
