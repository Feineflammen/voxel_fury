"""Textured voxel lighting, roof occlusion and a camera-mounted flashlight."""
from ursina import Shader

world_shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec2 p3d_MultiTexCoord0;
out vec3 world_position;
out vec2 uv;
out vec4 vertex_color;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    world_position = (p3d_ModelMatrix * p3d_Vertex).xyz;
    uv = p3d_MultiTexCoord0;
    vertex_color = p3d_Color;
}
''', fragment='''
#version 140
uniform sampler2D p3d_Texture0;
uniform sampler2D roof_map;
uniform sampler3D local_light_map;
uniform vec3 local_light_origin;
uniform float local_light_size;
uniform vec2 roof_origin;
uniform float roof_size;
uniform vec4 p3d_ColorScale;
uniform vec3 daylight_color;
uniform vec3 lamp_position;
uniform vec3 lamp_direction;
uniform float lamp_enabled;
uniform vec4 vehicle_lamp_positions[8];
uniform vec4 vehicle_lamp_directions[8];
uniform float weather_fog;
uniform vec3 weather_fog_color;
uniform float weather_flash;
uniform float render_radius;
uniform vec3 horizon_color;
uniform float underwater_factor;
uniform float underwater_depth;
uniform sampler3D water_volume;
uniform vec3 water_volume_origin;
uniform float water_volume_active;
uniform float lava_factor;
uniform float material_glow;
uniform float lava_material;
uniform float phase;
in vec3 world_position;
in vec2 uv;
in vec4 vertex_color;
out vec4 fragColor;
void main() {
    vec4 surface = texture(p3d_Texture0, uv) * vertex_color * p3d_ColorScale;
    vec3 normal = normalize(cross(dFdx(world_position), dFdy(world_position)));
    vec3 sample_position = world_position + faceforward(normal, -normal, normal) * 0.02;
    vec2 roofs = texture(roof_map, (sample_position.xz - roof_origin) / roof_size).rg * 576.0 - 64.0;
    float roof = roofs.r;
    float sky = 1.0 - smoothstep(0.15, 5.0, roof - world_position.y);
    sky = max(sky, .52 * (1.0 - smoothstep(.15, 5.0, roofs.g - world_position.y)));
    vec3 shelter = mix(daylight_color * .38, vec3(.035, .039, .055),
                       smoothstep(3.0, 14.0, roof - world_position.y));
    vec3 light = mix(shelter, daylight_color, sky);
    light += vec3(weather_flash * sky * .95);
    vec3 local_uv = (sample_position-local_light_origin)/max(1.,local_light_size);
    light += texture(local_light_map, local_uv).rgb * 1.65;
    float shade = 0.78 + 0.22 * abs(normal.y);
    vec3 ray = world_position - lamp_position;
    float distance_to_lamp = length(ray);
    float cone = smoothstep(0.86, 0.96, dot(ray / max(distance_to_lamp, 0.001), lamp_direction));
    float falloff = pow(max(0.0, 1.0 - distance_to_lamp / 24.0), 1.5);
    light += vec3(1.25, 1.16, 0.94) * cone * falloff * lamp_enabled;
    for (int i = 0; i < 8; i++) {
        vec3 beam = world_position - vehicle_lamp_positions[i].xyz;
        float reach = vehicle_lamp_positions[i].w;
        float distance = length(beam);
        float spread = smoothstep(.89, .97, dot(beam/max(distance, .001), vehicle_lamp_directions[i].xyz));
        float attenuation = pow(max(0., 1. - distance/max(1., reach)), 1.5);
        light += vec3(1.50, 1.40, 1.12)*spread*attenuation*vehicle_lamp_directions[i].w;
    }
    vec3 lit = surface.rgb * light * shade;
    lit = mix(lit, surface.rgb * (1.05 + .15*sin(phase*2.0+world_position.x*2.0)), material_glow);
    lit += lava_material * vec3(.22, .055, .005) * (1.0 + sin(phase*2.0+world_position.z*3.0));
    float fog = 1.0 - exp(-weather_fog * distance_to_lamp);
    vec3 fog_color = weather_fog_color * mix(.12, 1.0, sky);
    vec3 result = mix(lit, fog_color, fog);
    float horizon_fade = render_radius > 0.0 ? smoothstep(render_radius * .65,
                         render_radius * .98, length(ray.xz)) : 0.0;
    result = mix(result, horizon_color, horizon_fade);
    // Integrate only water on the sight line. This works with a dry camera,
    // including player-made pools, without putting blue fog over dry caves.
    float wet_path = 0.0;
    float segment_length = distance_to_lamp;
    vec3 direction = ray / max(distance_to_lamp, .001);
    if (water_volume_active > .5 && underwater_factor < 1.0) {
    for (int i = 0; i < 24; i++) {
        vec3 p = world_position - direction * segment_length * (float(i)+.5)/24.0;
        vec3 volume_uv = (p-water_volume_origin)/64.0;
        float inside = step(0.0, min(min(volume_uv.x, volume_uv.y), volume_uv.z))
                     * step(max(max(volume_uv.x, volume_uv.y), volume_uv.z), 1.0);
        wet_path += texture(water_volume, volume_uv).r * inside * segment_length/24.0;
    }
    }
    result = mix(result, vec3(.025,.23,.34), (1.0-exp(-wet_path*.10))*(1.0-underwater_factor));
    float water_fog = (1.0-exp(-distance_to_lamp*(.10+min(underwater_depth,72.0)*.003))) * underwater_factor;
    vec3 ocean = mix(vec3(.025,.23,.34), vec3(.009,.055,.12), min(1.0,underwater_depth/35.0));
    result = mix(result, result*vec3(.48,.82,1.12), underwater_factor*.65);
    result = mix(result, ocean, water_fog);
    float lava_fog = (1.0-exp(-distance_to_lamp*.85))*lava_factor;
    result = mix(result, result*vec3(1.3,.42,.08), lava_factor*.7);
    fragColor = vec4(mix(result, vec3(.88,.17,.012), lava_fog), surface.a);
}
''', default_input={'material_glow': 0., 'lava_material': 0., 'lava_factor': 0.})
