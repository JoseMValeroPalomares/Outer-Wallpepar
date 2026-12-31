#version 330 core
// Niebla y calima (clima.Niebla), a 1/6 como numpy. Con «suave», el ruido se desliza continuo y sin el salto de cuando
// da la vuelta: dos lecturas desfasadas media vuelta, cada una con peso 0 justo cuando salta.
out vec4 color;
uniform sampler2D ruido;   // (alto, ancho + margen): el ruido de la niebla (R16F, lineal)
uniform sampler2D campo;   // (perfil_alt, suelo, d_fuego, altura sobre la loma) por celda
uniform float detalle;
uniform float densa, calima, fuego, margen, suave;
uniform float desliz;      // numpy: celdas enteras; suave: la fase en celdas, ya en [0, margen)
uniform vec3 base;         // color · (0,6 + 0,5 · luz)
float leer(float d, ivec2 q) {
    vec2 n = vec2(textureSize(ruido, 0));
    return texture(ruido, vec2((float(q.x) + d + 0.5) / n.x, (float(q.y) + 0.5) / n.y)).r;
}
void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);
    vec4 f = texelFetch(campo, q, 0);
    float r;
    if (suave > 0.5 || detalle > 0.5) {
        float d1 = desliz, d2 = mod(desliz + 0.5 * margen, margen);
        float w1 = 1.0 - abs(2.0 * d1 / margen - 1.0);
        r = leer(d1, q) * w1 + leer(d2, q) * (1.0 - w1);
    } else {
        r = texelFetch(ruido, ivec2(q.x + int(desliz), q.y), 0).r;
    }
    float al = pow(densa, 0.8) * (0.62 + 0.3 * f.r) * (0.85 + 0.15 * r) * (1.0 - 0.1 * f.g) + calima * 0.55 * pow(f.r, 1.6);
    if (detalle > 0.5) {
        float lejos = 0.09 + 0.91 * smoothstep(-0.85, 0.58, f.a);
        float z = (f.a - 0.74 - 0.53 * r) / 1.18;
        float banco = exp(-z * z);
        float agua = pow(densa, 0.8) * (0.32 + 0.23 * f.r + banco * (0.09 + 0.63 * r));
        float polvo = calima * pow(f.r, 1.6) * (0.32 + 0.24 * banco);
        al = (agua + polvo) * lejos;
    }
    al = clamp(al, 0.0, 0.93);
    vec3 rgb = base;
    if (fuego > 0.02) rgb += exp(-f.b * f.b) * (0.35 * fuego) * vec3(1.0, 0.55, 0.25);
    color = tramar(vec4(rgb * al, al));
}
