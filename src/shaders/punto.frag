#version 330 core
// (J1) La luz de un evento sobre el suelo, a 1/2 como numpy (cielofisico.LuzDia.luz_punto): cómo responde cada punto a una
// luz desde arriba, más cuanto más cerca de su columna, con sombras hacia fuera, charcos y nieve. Luz sumada (alfa 0).
out vec4 color;
uniform sampler2D luz;      // (rgb) lo que devuelve el suelo
uniform sampler2D detalle;  // (sombra a la izquierda, a la derecha, hondura de los charcos, hierba)
uniform sampler2D nieve;    // lo cubierto de nieve
uniform float hay_nieve, hay_detalle, hay_x, xb, ancho, corte, mojado;
uniform vec3 nieve_luz, tinte;  // tinte: el color de la luz entre el máximo (lo que se reparte con la opacidad)
void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);
    vec3 l = texelFetch(luz, q, 0).rgb;
    vec4 d = texelFetch(detalle, q, 0);
    float cub = hay_nieve > 0.5 ? texelFetch(nieve, q, 0).r : 0.0, cerca = 1.0;
    l += (nieve_luz - l) * cub;
    if (hay_x > 0.5) {
        float x = (float(q.x) + 0.5) * 2.0, u = (x - xb) / ancho;
        cerca = 0.3 + 1.3 * exp(-u * u);
        l *= cerca;
        if (hay_detalle > 0.5) l *= mix(d.r, d.g, smoothstep(xb - corte, xb + corte, x));
    }
    if (hay_detalle > 0.5 && mojado > 0.02)  // un espejo del cielo encendido
        l += clamp((d.b - (1.0 - 0.55 * mojado)) / 0.04, 0.0, 1.0) * d.a * 0.35 * cerca * (1.0 - cub);
    color = tramar(vec4(l * tinte, 0.0));
}
