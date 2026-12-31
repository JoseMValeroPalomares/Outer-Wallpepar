#version 330 core
// El polvo del Sáhara (L4; clima.Polvo): un velo ocre delante del cielo y de lo lejano, detrás de los árboles y del campamento.
// Más espeso junto al horizonte, con bancos que pasan despacio; el Sol, un disco pálido con un halo ancho.
out vec4 color;
uniform sampler2D visible;  // cuánto cielo se ve en cada píxel (visible_fondo)
uniform sampler2D perfil;   // la línea de la loma
uniform sampler2D ruido;
uniform float densa, desliz, Hr, k, esc;
uniform vec3 base, sol;     // sol: x, y, cuánto (0: no está)
uniform vec2 tam;
void main() {
    vec2 px = gl_FragCoord.xy * esc;
    ivec2 v = ivec2(px - 0.5);  // (a 1/2: el centro cae entre cuatro píxeles)
    float vis = 0.25 * (bloque(visible, v).r + bloque(visible, v + ivec2(1, 0)).r + bloque(visible, v + ivec2(0, 1)).r + bloque(visible, v + ivec2(1, 1)).r);
    float loma = texelFetch(perfil, ivec2(clamp(px.x, 0.0, tam.x - 1.0), 0), 0).r;
    float sobre = max(loma - px.y, 0.0), bajo = max(px.y - loma, 0.0);
    float r = texture(ruido, vec2(px.x / (2600.0 * k) + desliz, px.y / (1500.0 * k))).r * 0.6
            + texture(ruido, vec2(px.x / (4700.0 * k) + desliz * 0.6 + 0.37, px.y / (2300.0 * k) + 0.2)).r * 0.4;
    float cielo = (0.80 + 0.13 * exp(-sobre / (0.33 * Hr))) * (0.95 + 0.07 * r);
    float tierra = sobre > 0.0 ? 0.52 : 0.17 + 0.22 * exp(-bajo / (70.0 * k));
    float al = clamp(densa * mix(tierra, cielo, vis), 0.0, 0.94);
    float d = length(px - sol.xy) / k;
    vec3 rgb = base * (0.95 + 0.09 * r) * (1.0 + sol.z * vis * (0.32 * exp(-d * d / 90000.0) + 0.25 * exp(-d / 60.0)));
    al *= 1.0 - 0.45 * sol.z * vis * (1.0 - smoothstep(16.0, 26.0, d));  // el disco se adivina
    color = tramar(vec4(rgb * al, al));
}
