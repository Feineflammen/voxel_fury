"""A continuous horizon gradient without clouds baked into a sky texture."""
from ursina import Shader

sky_shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
uniform vec3 sky_camera;
in vec4 p3d_Vertex;
out vec3 sky_direction;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    sky_direction = (p3d_ModelMatrix * p3d_Vertex).xyz - sky_camera;
}
''', fragment='''
#version 140
uniform float sky_daylight;
uniform float sky_shadow;
uniform float airless;
uniform float weather_fog;
uniform vec3 weather_fog_color;
uniform float weather_cover;
uniform float weather_flash;
uniform float underwater_factor;
uniform float underwater_depth;
uniform float lava_factor;
in vec3 sky_direction;
out vec4 fragColor;
void main() {
    float height = clamp(normalize(sky_direction).y, 0.0, 1.0);
    float horizon = pow(1.0 - height, 3.0);
    vec3 day = mix(vec3(0.16, 0.43, 0.80), vec3(0.69, 0.82, 0.94), horizon);
    vec3 night = mix(vec3(0.008, 0.012, 0.035), vec3(0.035, 0.05, 0.10), horizon);
    vec3 sky = mix(night, day, sky_daylight);
    float twilight = 1.0 - abs(sky_daylight * 2.0 - 1.0);
    sky = mix(sky, vec3(0.94, 0.31, 0.12), horizon * twilight * 0.85);
    vec3 overcast = mix(vec3(.018, .025, .043), vec3(.28, .33, .39), sky_daylight);
    sky = mix(sky, overcast, weather_cover * .85);
    sky = mix(sky, weather_fog_color, clamp(weather_fog * 28.0, 0.0, .97));
    sky += vec3(weather_flash * .75);
    sky = mix(sky, vec3(0.09, 0.018, 0.16), sky_shadow);
    sky = mix(sky, vec3(.001, .002, .006), airless);
    vec3 ocean = mix(vec3(.025,.23,.34),vec3(.009,.055,.12),min(1.0,underwater_depth/35.0));
    sky = mix(sky,ocean,underwater_factor);
    fragColor = vec4(mix(sky,vec3(.88,.17,.012),lava_factor), 1.0);
}
''', default_input={'underwater_factor': 0., 'underwater_depth': 0., 'lava_factor': 0., 'airless': 0.})

moon_shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    uv = p3d_MultiTexCoord0;
}
''', fragment='''
#version 140
uniform vec4 p3d_ColorScale;
in vec2 uv;
out vec4 fragColor;
void main() {
    float craters = 1.0 - 0.28 * (1.0 - smoothstep(0.09, 0.12, distance(uv, vec2(.36,.62))));
    craters -= 0.20 * (1.0 - smoothstep(0.06, 0.09, distance(uv, vec2(.66,.4))));
    craters -= 0.17 * (1.0 - smoothstep(0.04, 0.06, distance(uv, vec2(.42,.3))));
    fragColor = vec4(vec3(craters), 1.0) * p3d_ColorScale;
}
''')
