#version 330 core
// Las nubes antiguas (las de antes de f4d99b2, elegidas en K2 bis) a resolución completa: las mismas formas (los campos
// de la CPU, a 1/Q) y la misma luz que nubes.frag, pero leídas con un filtro bicúbico (sin escalones ni borrón de
// estirar 1/3), y el borde de cada nube deshilachado con ruido fino que va con ella (en el plano de las nubes, en
// perspectiva). El mismo ruido, suave, da algo de textura a su luz (sin aspecto de algodón liso).
// Volumen y profundidad: la luz de cada punto, por lo que la atraviesa hacia el Sol (un recorrido corto por el campo,
// con pasos que crecen: el borde que mira al Sol, encendido; el otro lado y lo grueso, en sombra), y la bruma del aire
// (las lejanas y las altas, más pálidas y con menos contraste: unas delante de otras).
out vec4 color;
uniform sampler2D capa0, capa1, capa2;  // altas, medias, bajas: (densidad, grosor, b1, b2) en la rejilla de los campos
uniform vec3 cobs;                      // la cobertura de cada capa (como en _campos: para la calima del horizonte)
uniform vec3 hay;                       // qué capas hay
uniform vec3 gris;                      // 1 − 0,3 · cobertura² de cada capa (un manto entero es más gris)
uniform sampler2D filas;                // por fila de los campos: (dist, alt, cot, 0), con filtro lineal
uniform vec2 lim;                       // el último píxel de cielo (columna y fila)
uniform sampler2D vis;                  // cuánto cielo hay en cada píxel (a resolución completa)
uniform float desliz;                   // (Xoff − Xoff de los campos) / Q
uniform vec3 ou, ov;                    // el plano de cada capa: su desplazamiento (módulo el periodo del ruido)
uniform vec3 escala_det0, escala_det1, escala_det2;  // el detalle de cada capa: escala en U, en V y fuerza
uniform vec4 pesos;                     // anochecer, hora azul, atardecer, día
uniform float B, noche, Wesc, cine;
uniform vec2 solp;                      // (xs, ys): el Sol en la pantalla (aunque esté bajo el horizonte)
uniform vec2 usol;                      // hacia el Sol (unitario, en celdas de los campos)
uniform vec4 luna;                      // (lx, ly, fase, hay)
uniform vec2 uluna;                     // hacia la Luna (unitario)
uniform vec3 L_d, S_d, L_a, S_a, L_h, S_h, L_n, S_n;
uniform vec3 vista;                     // (x, y, zoom): el trozo de la escena que se pinta y px de escena por píxel
uniform vec3 aire;                      // el color del aire junto al horizonte
const float QF = float(Q);
const float VEL[3] = float[3](0.55, 0.8, 1.0);
const float OPAC[3] = float[3](0.5, 0.86, 0.96);
const int OCT = 5;
const float LEJOS[3] = float[3](1.6, 1.3, 1.0);  // cuánto más lejos está cada capa (la bruma)
const float BLANDO[3] = float[3](0.0, 0.12, 0.0); // el borde de las medias, más blando (más altas, más lejos)

vec4 tex(int k, vec2 uv) {
    if (k == 0) return texture(capa0, uv);
    if (k == 1) return texture(capa1, uv);
    return texture(capa2, uv);
}

// bicúbico (B-spline, 4 lecturas con filtro lineal): p en celdas (el centro de la celda i, en i + 0,5)
vec4 cel(int k, vec2 p, vec2 n) {
    vec2 q = p - 0.5, i = floor(q), f = q - i;
    vec2 f2 = f * f, f3 = f2 * f;
    vec2 w0 = (1.0 - 3.0 * f + 3.0 * f2 - f3) / 6.0, w1 = (4.0 - 6.0 * f2 + 3.0 * f3) / 6.0;
    vec2 w2 = (1.0 + 3.0 * f + 3.0 * f2 - 3.0 * f3) / 6.0, w3 = f3 / 6.0;
    vec2 g0 = w0 + w1, g1 = w2 + w3;
    vec2 h0 = (i - 0.5 + w1 / g0) / n, h1 = (i + 1.5 + w3 / g1) / n;
    return g0.y * (g0.x * tex(k, h0) + g1.x * tex(k, vec2(h1.x, h0.y)))
         + g1.y * (g0.x * tex(k, vec2(h0.x, h1.y)) + g1.x * tex(k, h1));
}

vec3 escala_det(int k) {
    if (k == 0) return escala_det0;
    if (k == 1) return escala_det1;
    return escala_det2;
}

// ruido de valor periódico (periodo P celdas: el plano se desplaza módulo 256 celdas de la escala, sin saltos)
float h01(ivec2 i, int P) {
    uvec2 v = uvec2(((i % P) + P) % P);
    v = v * 1664525u + 1013904223u;
    v.x += v.y * 1664525u;
    v.y += v.x * 1664525u;
    v ^= v >> 16u;
    v.x += v.y * 1664525u;
    v.y += v.x * 1664525u;
    v ^= v >> 16u;
    return float((v.x ^ v.y) & 0xffffu) / 65535.0;
}

float ruido(vec2 p, int P) {
    vec2 i = floor(p), f = p - i;
    ivec2 ii = ivec2(i);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = h01(ii, P), b = h01(ii + ivec2(1, 0), P), c = h01(ii + ivec2(0, 1), P), d = h01(ii + ivec2(1, 1), P);
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y) * 2.0 - 1.0;
}

// montones: |ruido| a varias escalas (lóbulos redondos separados por pliegues: la coliflor del borde de un cúmulo)
float montones(vec2 p, float paso) {
    float t = 0.0, amp = 0.5, fr = 1.0;
    int P = 256;
    for (int o = 0; o < 4; o++) {
        float w = clamp((0.45 - fr * paso) / 0.2, 0.0, 1.0);
        t += amp * w * (1.0 - 2.0 * abs(ruido(p * fr + vec2(float(o) * 5.17, float(o) * 3.91), P)));
        amp *= 0.5;
        fr *= 2.0;
        P *= 2;
    }
    return t;
}

// fBm: (todo, lo grueso). Las octavas más finas que un píxel se apagan (sin centelleo cerca del horizonte).
vec2 fbm(vec2 p, float paso) {
    float t = 0.0, amp = 0.5, grueso = 0.0, fr = 1.0;
    int P = 256;
    for (int o = 0; o < OCT; o++) {
        float w = clamp((0.45 - fr * paso) / 0.2, 0.0, 1.0);
        t += amp * w * ruido(p * fr + vec2(float(o) * 17.31, float(o) * 9.73), P);
        if (o == 1) grueso = t;
        amp *= 0.5;
        fr *= 2.0;
        P *= 2;
    }
    return vec2(t, grueso);
}

vec3 fil(vec3 L, vec3 S, float m) { return S + (L - S) * m; }

// la luz de nubes.frag (nubes_reales._colorear), en el píxel (x, y) de la pantalla
vec4 nube(int k, vec4 c, float a, float hacia, float hl, float rug, float trans, float x, float y, float alt) {
    float T = c.g, b_ = c.a;
    float rel = clamp(0.45 * (b_ - hacia) + 1.1 * (trans - 0.22) + rug, -1.0, 1.0);
    float borde = clamp(rel * 1.6, 0.0, 1.0);
    float ilum = clamp(0.92 + 0.45 * rel - 0.3 * T, 0.0, 1.0);
    float lado = exp(-pow((x - solp.x) / (0.5 * Wesc), 2.0));
    float hz = exp(-alt / 12.0);
    float i_a = clamp(0.35 + 1.2 * rel + 0.5 * lado + 0.35 * hz - 0.25 * T, 0.0, 1.0);
    if (SIERRA) i_a = clamp(0.29 + 0.62 * rel + 0.36 * lado + 0.33 * hz - 0.21 * T, 0.0, 1.0);
    float i_h = clamp(0.1 + 1.5 * rel * lado + 0.6 * hz * lado, 0.0, 1.0);
    float i_n = clamp((2.0 * clamp(rel, 0.0, 1.0) + 0.6) * lado * hz * (1.0 - noche), 0.0, 1.0);
    float gr = gris[k];
    vec3 col = pesos.w * fil(L_d * gr, S_d * gr, clamp(ilum + 0.4 * borde, 0.0, 1.0)) + pesos.z * fil(L_a, S_a, i_a)
             + pesos.y * fil(L_h, S_h, i_h) + pesos.x * fil(L_n, S_n, i_n);
    if (luna.w > 0.5 && noche > 0.02)  // bordes plateados hacia la Luna
        col += clamp((b_ - hl) * 3.5, 0.0, 1.0) * a * (0.16 * luna.z * noche) * vec3(0.62, 0.66, 0.74);
    col *= 1.0 - 0.22 * T;
    if (pesos.w > 0.0 || pesos.z > 0.0) {  // el Sol intuido tras las nubes
        float ds = length(vec2((x - solp.x) / Wesc, (y - solp.y) / Wesc));
        col += exp(-pow(ds / 0.12, 2.0)) * (1.2 * B * (pesos.w + 0.6 * pesos.z)) * vec3(1.0, 0.95, 0.85) * (1.0 - 0.5 * a);
    }
    // la bruma: hacia el color del aire con la distancia (lo bajo en el cielo y las capas altas)
    float bruma = clamp(LEJOS[k] * (0.1 + 0.62 * exp(-alt / 9.0)) - 0.1, 0.0, 0.8);
    col = mix(col, aire * 1.1 + 0.06 * B * vec3(1.0), bruma * (1.0 - noche * 0.7));
    float al = a * OPAC[k] * (1.0 - 0.25 * bruma);
    if (VIVA) {
        float claro = 1.0 - smoothstep(0.45, 0.94, cobs[k]);
        float luz = smoothstep(-0.38, 0.88, rel + 0.42 * (1.0 - T));
        vec3 sombra = vec3(0.56, 0.40, 0.61) * min(0.97, 2.6 * B);
        vec3 oro = mix(vec3(0.93, 0.52, 0.44), vec3(1.0, 0.79, 0.55), lado * hz);
        vec3 ocaso = mix(sombra, oro, luz) * (0.82 + 0.18 * lado);
        col = mix(col, ocaso, pesos.z * claro * 0.74);
        col += (0.08 * pesos.w + 0.15 * pesos.z) * claro * luz * (1.0 - a) * vec3(1.0, 0.84, 0.68);
        al *= 1.0 - claro * (0.32 - 0.20 * T + 0.18 * hz);
        col = mix(col, aire, claro * (0.07 + 0.24 * hz));
        if (cine > 0.5) {
            // Una franja de luz donde el Sol atraviesa poca nube. La base sigue
            // en sombra mientras que los bordes finos se encienden al trasluz.
            float filo = smoothstep(0.27, 0.88, trans) * (1.0 - 0.65 * T);
            float sol = claro * (0.32 + 0.68 * lado);
            vec3 calida = vec3(1.0, 0.67, 0.35);
            float alto = smoothstep(0.55, 1.0, pesos.w);
            float reflejo = mix(0.19, 0.065, alto);
            col += sol * filo * (pesos.z * 0.45 * calida + pesos.w * reflejo * vec3(1.0, 0.93, 0.80));
            col *= 1.0 - (0.12 * pesos.z + 0.065 * pesos.w) * (1.0 - filo) * T;
            al *= 1.0 + (pesos.z + pesos.w - 0.55 * alto) * claro * (k == 0 ? 0.14 : 0.22 * (1.0 - T));
        }
    } else if (SIERRA) {
        float claro = 1.0 - smoothstep(0.45, 0.92, cobs[k]);
        al *= 1.0 - claro * (0.23 - 0.12 * T);
        col = mix(col, aire, claro * (0.14 + 0.18 * hz));
    }
    return vec4(col * al, al);
}

void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);
    vec2 X = vista.xy + gl_FragCoord.xy * vista.z;  // en la escena (px)
    vec2 n = vec2(textureSize(capa0, 0));
    float fr = X.y / QF;  // fila de los campos (en celdas: el centro de la fila j, en j + 0,5)
    vec4 fl = texture(filas, vec2(fr / float(textureSize(filas, 0).x), 0.5));
    float dist = fl.x, alt = fl.y, cot = fl.z;
    float s = desliz / dist;
    float dV = abs(dFdy(cot)) * 420.0;  // (antes de cualquier rama: las derivadas, en flujo uniforme)
    float v;
    if (vista.z == 1.0) v = bloque(vis, ivec2(X)).r;
    else {  // un monitor que reduce la escena: la máscara, con filtro lineal (el borde de los árboles y la loma, suave)
        ivec2 l = ivec2(lim), i = ivec2(floor(X - 0.5));
        vec2 f = X - 0.5 - vec2(i);
        v = mix(mix(bloque(vis, clamp(i, ivec2(0), l)).r, bloque(vis, clamp(i + ivec2(1, 0), ivec2(0), l)).r, f.x),
                mix(bloque(vis, clamp(i + ivec2(0, 1), ivec2(0), l)).r, bloque(vis, clamp(i + ivec2(1, 1), ivec2(0), l)).r, f.x), f.y);
    }
    if (v <= 0.0) {
        color = vec4(0.0);
        return;
    }
    vec4 acc = vec4(0.0);
    for (int k = 0; k < 3; k++) {
        if (hay[k] < 0.5) continue;
        vec2 p = vec2((X.x + float(MARGEN)) / QF - s * VEL[k], fr);  // en los campos (deslizado con el viento)
        vec4 c = cel(k, p, n);
        float d = c.r;  // la densidad: 0 en el borde, 1 un ancho de borde dentro
        if (d < -2.2) continue;
        vec3 e = escala_det(k);
        // sin nube seguro, antes de calcular el ruido: el detalle suma como mucho 0,9375 (montones) y 0,96875 (fbm) por su
        // peso, y por debajo de −0,05 el borde es 0; los cirros no pasan de su densidad
        float cerca = smoothstep(0.8, 5.0, alt);
        cerca = 1.0 - (1.0 - cerca) * (1.0 - cobs[k] * cobs[k]);
        if (cerca <= 0.0 || (k == 0 ? d <= 0.0 : d + e.z * 1.234 < -0.051)) continue;
        // arriba o abajo de la nube (en la pantalla): cuánta nube hay debajo frente a encima. Arriba, la coliflor y la
        // luz; abajo, la base: más lisa, más plana y más gris
        float arr = tex(k, (p + vec2(0.0, -3.0)) / n).b, abj = tex(k, (p + vec2(0.0, 3.0)) / n).b;
        float cima = clamp((abj - arr) * 2.5, -1.0, 1.0);
        // (L5) lo mismo a lo grande: el volumen de la nube entera, no solo el de su borde
        float h1 = 6.0 / pow(dist, 0.5), bulto = 0.0;
        if (CUERPO > 0.0 && k != 0) {  // a tres distancias: un degradado de la cima a la base, no un borde
            for (int i = 1; i <= 3; i++) {
                float hh = h1 * float(i);
                bulto += tex(k, (p + vec2(0.0, hh)) / n).a - tex(k, (p - vec2(0.0, hh)) / n).a;
            }
            bulto = CUERPO * clamp(bulto * 0.42, -1.0, 1.0);
        }
        float base = clamp(-cima, 0.0, 1.0), sube = clamp(cima, 0.0, 1.0);
        if (k != 0 && d + e.z * ((0.35 + 0.5 * sube) * 0.938 + 0.45 * 0.969 * (1.0 - 0.5 * base)) < -0.051) continue;
        // el plano de las nubes (como en nubes_reales._campos): U, V en px a la altura del cénit
        float dh = pow(dist, 0.3);  // (el grano casi sin encoger a lo ancho: a los lados no se inclina)
        float U = (p.x * QF - float(MARGEN) - 0.5 * Wesc) * dh - ou[k];
        float V = cot * 420.0 - ov[k];
        vec2 pr = vec2(U / e.x, V / e.y);
        float paso = max(abs(dh / e.x) * vista.z, dV / e.y);  // lo que avanza el ruido por píxel
        // Dos escalas de turbulencia deforman el contorno y la luz a la vez.
        // Coordenadas periódicas para no dar saltos al recorrer una tesela.
        if (VIVA) {
            float curva = ruido(pr * 0.5, 128);
            pr += vec2(0.29, 0.21) * curva;
            pr.y += 0.11 * ruido(pr, 256);
        }
        vec2 r = fbm(pr, paso);
        // el borde, trazado aquí (no estirado): la densidad + lóbulos redondos y algo de hilacha, con un borde estrecho
        // (nítido por arriba, más blando en la base de los cúmulos y en las capas altas)
        float a;
        if (k == 0) {  // los cirros: hebras más o menos densas (sin cortar)
            a = pow(smoothstep(0.0, 1.0, d), 1.4) * clamp(1.0 + e.z * r.x, 0.0, 1.4) * 0.85;
        } else {
            float m = montones(pr * 0.6 + vec2(2.3, 7.1), paso * 0.6);
            // (L5) lejos de la nube el detalle ya no saca pedazos sueltos
            float junto = 1.0 - CUERPO * (1.0 - smoothstep(-0.95, -0.15, d));
            float dd = d + junto * e.z * ((0.35 + 0.5 * sube) * m + 0.45 * r.x * (1.0 - 0.5 * base));
            float ancho = 0.3 + BLANDO[k] * 3.0 + 0.3 * base;
            if (cine > 0.5) {
                // Lóbulos en lo alto y una base continua, con muy pocas motas sueltas.
                float lomo = d + (0.36 + 0.51 * sube) * m + (0.49 - 0.22 * base) * r.x;
                a = smoothstep(-0.15, ancho + 0.17, lomo) * smoothstep(-0.58, 0.10, d);
            } else if (VIVA) {
                float filamento = ruido(pr * vec2(2.0, 6.0), 256);
                float fibras = filamento * (1.0 - smoothstep(0.045, 0.15, paso));
                float detalle = r.x - r.y;
                float borde = d + (0.33 + 0.26 * sube) * m + 0.72 * r.x + 1.45 * detalle + 0.39 * fibras;
                float cuerpo = smoothstep(-0.88, 0.12, d);
                a = mix(smoothstep(-0.48, 0.72, borde), smoothstep(-0.20, ancho + 0.17, borde), 0.5) * cuerpo;
                a *= clamp(0.88 + 0.14 * d + 0.25 * r.x + 0.18 * fibras, 0.0, 1.0);
            } else if (SIERRA) {
                // Hebras translúcidas con el mismo desplazamiento que la nube.
                float fibra = ruido(pr * vec2(3.0, 4.0), 256);
                dd += 1.15 * (r.x - r.y) + 0.28 * r.y + 0.30 * fibra * (1.0 - smoothstep(0.06, 0.18, paso));
                a = smoothstep(-0.05, ancho + 0.20, dd);
            } else a = pow(smoothstep(-0.05, ancho, dd), 1.25);
        }
        a *= cerca;
        if (a <= 0.002) continue;
        float rug = 0.18 * r.y + 0.08 * (r.x - r.y) + 0.28 * cima + 0.20 * bulto + CUERPO * (k == 0 ? 0.0 : 0.22 * r.y);  // grumos claros y oscuros; la cima, más clara
        if (VIVA) rug = 0.29 * cima + 0.14 * bulto + 0.53 * r.x + 0.44 * (r.x - r.y);
        if (cine > 0.5) rug = 0.23 * cima + 0.30 * bulto + 0.31 * r.x + 0.14 * (r.x - r.y);
        float sd = k == 0 ? 2.0 : 3.0;
        float hacia = cel(k, p + usol * sd, n).b;
        float hl = luna.w > 0.5 && noche > 0.02 ? cel(k, p + uluna * 3.0, n).a : 0.0;
        // lo que atraviesa la luz hacia el Sol (5 pasos que crecen: ~30 celdas), con el grano del borde
        float od = 0.0, st = 1.4;
        vec2 pm = p;
        for (int i = 0; i < 5; i++) {
            pm += usol * st;
            od += tex(k, pm / n).b * st;
            st *= 1.7;
        }
        float trans = exp(-(od * 0.08 + 0.3 * c.g - 0.6 * rug));
        vec4 col = nube(k, c, a, hacia, hl, rug, trans, X.x, X.y, alt);
        if (bulto < 0.0) col.rgb *= mix(vec3(1.0), vec3(0.80, 0.83, 0.89), -bulto * (1.0 - noche));  // la base, gris azulada
        acc = acc * (1.0 - col.a) + col;
    }
    color = tramar(acc * v);
}
