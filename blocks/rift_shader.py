"""Animated portal membrane, visible from both sides of the ruined arch."""
from ursina import Shader

rift_shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 uv;
void main() { gl_Position=p3d_ModelViewProjectionMatrix*p3d_Vertex; uv=p3d_MultiTexCoord0; }
''', fragment='''
#version 140
uniform float phase;
in vec2 uv;
out vec4 fragColor;
void main() {
    vec2 p=uv-.5;
    float rings=sin(length(p)*48.0-phase*3.0+sin(uv.y*18.0+phase));
    vec3 tint=mix(vec3(.14,.015,.3), vec3(.77,.25,1.0),rings*.5+.5);
    float edge=1.0-smoothstep(.42,.5,max(abs(p.x),abs(p.y)));
    fragColor=vec4(tint,edge*.86);
}
''', default_input={'phase': 0.})
