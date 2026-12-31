#version 330 core
// El prado vivo (L5; prado.py), encima de la luz del suelo, a 1/2: las sombras de las nubes que cruzan la loma y la montaña, y la
// hierba, que se tumba a rachas con el viento. Sale luz (sin alfa) donde aclara y negro con alfa donde oscurece.
out vec4 color;
uniform sampler2D suelo, relieve, lejos, ambiente;  // los mapas de LuzDia, a tamaño real
uniform vec3 hierba, dirc, sueloc, noche;  // como en luz.frag
uniform vec4 forma, dorado;
uniform float alb_lum, caida, k, esc;
uniform vec2 tam;      // el tamaño de los mapas
uniform vec4 sombra;   // cuánta nube (0…1), cuánto oscurece, y su camino (x, y en px)
uniform vec4 onda;     // cuánto se mece (0…1), su camino (x en px), hacia dónde (−1 … 1), el temblor (rad)
const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float ruido(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), u.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), u.x), u.y);
}
float fbm(vec2 p) { return 0.55 * ruido(p) + 0.28 * ruido(p * 2.03 + 7.1) + 0.17 * ruido(p * 4.1 + 3.7); }

// cuánta sombra de nube hay ahí: manchas grandes de borde blando, tantas como nubes
float nube(vec2 p) {
    float n = fbm(p), th = mix(0.72, 0.30, sombra.x);
    return smoothstep(th - 0.07, th + 0.10, n);
}
float hierba_en(vec2 p) {  // la textura de la hierba en un punto (entre dos píxeles)
    ivec2 lim = ivec2(tam) - 1, i = ivec2(floor(p));
    float f = fract(p.x);
    return mix(dot(bloque(suelo, clamp(i, ivec2(0), lim)).rgb, LUMA),
               dot(bloque(suelo, clamp(i + ivec2(1, 0), ivec2(0), lim)).rgb, LUMA), f) / alb_lum;
}

void main() {
    vec2 px = gl_FragCoord.xy * esc;
    ivec2 p = ivec2(px);
    float tex = hierba_en(px);
    vec4 rel = bloque(relieve, p), lj = bloque(lejos, p);
    float cosas = smoothstep(0.02, 0.10, dot(bloque(ambiente, p).rgb, LUMA));
    float cerca = clamp(tex * 4.0, 0.0, 1.0), lejano = clamp(lj.r, 0.0, 1.0);
    if (cerca + lejano + cosas <= 0.0) { color = vec4(0.0); return; }
    float prof = rel.a, s = 0.38 + 0.62 * prof;          // lo que se ve cada cosa: pequeña en la cresta, grande abajo
    vec2 plano = vec2(px.x / pow(s, 0.35), 620.0 * k * log(0.12 + prof));  // en la loma, visto de lado
    vec3 luz = vec3(0.0);
    float osc = 0.0;

    // las sombras de las nubes
    if (sombra.y > 0.003) {
        float n = nube((plano - sombra.zw) / (vec2(1050.0, 430.0) * k));
        float nl = lejano > 0.0 ? nube((px * vec2(1.0, 1.25) + vec2(0.35 * px.y, 0.0) - sombra.zw * 0.22) / (420.0 * k) + 31.7) : 0.0;
        osc = sombra.y * (max(cerca, cosas) * n + lejano * (1.0 - lj.g / max(lj.r, 1e-3)) * 0.75 * nl * (1.0 - cerca));
        luz += sueloc * hierba * tex * osc * 0.25;       // en la sombra queda la luz azul del cielo
        // y donde da el Sol, entre nube y nube, más que con el cielo gris por igual
        luz += hierba * tex * dirc * (0.9 * sombra.x * sombra.y) * (1.0 - n) * cerca * mix(forma.z, 1.0, pow(1.0 - prof, caida));
    }

    // la hierba: rachas que la recorren; donde pasan, se tumba (enseña el lado claro) y las briznas se corren
    if (onda.x > 0.01 && cerca > 0.0) {
        vec2 q = vec2(plano.x - onda.y, plano.y) / k;
        float r = fbm(vec2(q.x / 430.0, q.y / 260.0 + 0.15 * q.x / 430.0));
        float cinta = 0.5 + 0.5 * sin(q.x / 62.0 + 5.0 * ruido(q / vec2(210.0, 120.0)) + q.y / 90.0);
        float racha = smoothstep(0.40, 0.72, r);
        float o = racha * (0.35 + 0.65 * cinta);
        float tiembla = sin(onda.w + px.x * 0.021 / k + 9.0 * ruido(px / (46.0 * k)));
        float corre = onda.z * onda.x * k * (1.0 + 5.0 * s) * (o + 0.22 * tiembla);
        float dif = hierba_en(px - vec2(corre, 0.0)) - tex;
        vec3 L = (mix(hierba, dorado.rgb, dorado.a * (1.0 - prof) * (1.0 - prof)) * dirc * (1.0 - osc) + hierba * sueloc)
                 * mix(forma.z, 1.0, pow(1.0 - prof, caida)) + noche * mix(0.35, 1.0, pow(1.0 - prof, caida));
        float brillo = onda.x * tex * (1.25 * o - 0.40 * racha - 0.10);
        luz += L * rel.b * max(brillo + dif, 0.0) * cerca;
        osc += (1.0 - osc) * clamp(-(brillo + dif) / max(tex, 0.15), 0.0, 0.7) * cerca * 0.9;
    }
    color = tramar(vec4(max(luz, 0.0), clamp(osc, 0.0, 0.8)));
}
