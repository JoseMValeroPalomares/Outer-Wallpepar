#version 330 core
// La onda dorada del aniversario (guinos.Onda), a 1/4 como numpy: un anillo alrededor de la hoguera, solo donde se ve
// el cielo. Luz sumada (alfa 0).
out vec4 color;
uniform sampler2D vis;     // a 1/4: cuánto cielo se ve
uniform vec2 foco;         // la hoguera, en px de la escena
uniform float r, ancho, fuerza;
void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);
    float u = (length((vec2(q) * 4.0 - foco) * vec2(1.0, 1.15)) - r) / ancho;
    float a = exp(-u * u) * fuerza * texelFetch(vis, q, 0).r;
    color = tramar(vec4(a * 0.09 * vec3(1.0, 0.82, 0.45), 0.0));
}
