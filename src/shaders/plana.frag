#version 330 core
// La luz de todo el cielo sobre el paisaje, sin sombras (la estrella gigante, la supernova): como textura_luz (cielo_vivo)
// con luz_cielo, a resolución completa. Luz sumada (alfa 0).
out vec4 color;
uniform sampler2D luz;
uniform float hay_x, xb, ancho;
uniform vec3 tinte;
void main() {
    vec3 l = bloque(luz, ivec2(gl_FragCoord.xy)).rgb;
    if (hay_x > 0.5) {
        float u = (gl_FragCoord.x - xb) / ancho;
        l *= 0.4 + exp(-u * u);
    }
    color = tramar(vec4(l * tinte, 0.0));
}
