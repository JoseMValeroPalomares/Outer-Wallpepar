#version 330 core
// Las nubes reales (nubes_reales._colorear y _componer): cada capa (altas, medias, bajas, de atrás adelante) con su
// alfa, su grosor y dos desenfoques (de la CPU, cada ~8 min), iluminada aquí con la luz de ahora y deslizada con el
// viento (cada fila a su velocidad). Se pinta a 1/Q, como numpy; GTK la escala.
out vec4 color;
uniform sampler2D capa0, capa1, capa2;  // altas, medias, bajas: (alfa, grosor, b1, b2) en la rejilla de los campos
uniform vec3 hay;                       // qué capas hay
uniform vec3 gris;                      // 1 − 0,3 · cobertura² de cada capa (un manto entero es más gris)
uniform sampler2D filas;                // por fila: (dist, alt, 0, 0)
uniform sampler2D vis;                  // cuánto cielo hay en cada celda de salida (mínimo en la celda)
uniform float desliz;                   // (Xoff − Xoff de los campos) / Q
uniform float suave;                    // 1: deslizar con fracciones de celda (continuo); 0: como numpy (celdas enteras)
uniform vec4 pesos;                     // anochecer, hora azul, atardecer, día
uniform float B, noche, Wesc, ymax, x0, cine;
uniform vec2 solp;                      // (xs, ys): el Sol en la pantalla (aunque esté bajo el horizonte)
uniform ivec2 roll3, roll2;             // np.roll hacia el Sol (dy, dx) con s = 3 y s = 2
uniform vec4 luna;                      // (lx, ly, fase, hay)
uniform ivec2 roll_luna;
uniform vec3 L_d, S_d, L_a, S_a, L_h, S_h, L_n, S_n;
const float QF = float(Q);
const float VEL[3] = float[3](0.55, 0.8, 1.0);
const float OPAC[3] = float[3](0.5, 0.86, 0.96);

vec4 cel(int k, ivec2 p) {
    if (k == 0) return texelFetch(capa0, p, 0);
    if (k == 1) return texelFetch(capa1, p, 0);
    return texelFetch(capa2, p, 0);
}

ivec2 rodar(ivec2 p, ivec2 r, ivec2 n) {  // np.roll(a, (dy, dx))[y, x] = a[(y − dy) mod h, (x − dx) mod w]
    return ivec2((p.x - r.y + n.x * 8) % n.x, (p.y - r.x + n.y * 8) % n.y);
}

vec3 fil(vec3 L, vec3 S, float m) { return S + (L - S) * m; }

vec4 nube(int k, int ix, int row, float alt) {  // rgba premultiplicado de la capa k en la celda (ix, row) de sus campos
    ivec2 n = textureSize(capa0, 0);
    ivec2 p = ivec2(clamp(ix, 0, n.x - 1), row);
    vec4 c = cel(k, p);
    float a = c.r, T = c.g, b_ = c.a;
    if (a <= 0.0) return vec4(0.0);
    float hacia = cel(k, rodar(p, k == 0 ? roll2 : roll3, n)).b;
    float rel = clamp((b_ - hacia) * 0.9, -1.0, 1.0);
    float borde = clamp(rel * 1.6, 0.0, 1.0);
    float ilum = clamp(0.92 + 0.45 * rel - 0.3 * T, 0.0, 1.0);
    float x = (float(p.x) + 0.5) * QF - float(MARGEN), y = (float(row) + 0.5) * QF;
    float lado = exp(-pow((x - solp.x) / (0.5 * Wesc), 2.0));
    float hz = exp(-alt / 12.0);
    float i_a = clamp(0.35 + 1.2 * rel + 0.5 * lado + 0.35 * hz - 0.25 * T, 0.0, 1.0);
    float i_h = clamp(0.1 + 1.5 * rel * lado + 0.6 * hz * lado, 0.0, 1.0);
    float i_n = clamp((2.0 * clamp(rel, 0.0, 1.0) + 0.6) * lado * hz * (1.0 - noche), 0.0, 1.0);
    float gr = gris[k];
    vec3 col = pesos.w * fil(L_d * gr, S_d * gr, clamp(ilum + 0.4 * borde, 0.0, 1.0)) + pesos.z * fil(L_a, S_a, i_a)
             + pesos.y * fil(L_h, S_h, i_h) + pesos.x * fil(L_n, S_n, i_n);
    if (luna.w > 0.5 && noche > 0.02) {  // bordes plateados hacia la Luna
        float hl = cel(k, rodar(p, roll_luna, n)).a;
        col += clamp((b_ - hl) * 3.5, 0.0, 1.0) * a * (0.16 * luna.z * noche) * vec3(0.62, 0.66, 0.74);
    }
    col *= 1.0 - 0.22 * T;
    if (pesos.w > 0.0 || pesos.z > 0.0) {  // el Sol intuido tras las nubes
        float ds = length(vec2((x - solp.x) / Wesc, (y - solp.y) / Wesc));
        col += exp(-pow(ds / 0.12, 2.0)) * (1.2 * B * (pesos.w + 0.6 * pesos.z)) * vec3(1.0, 0.95, 0.85) * (1.0 - 0.5 * a);
    }
    if (cine > 0.5) {
        float filo = borde * (1.0 - 0.65 * T) * (0.32 + 0.68 * lado) * gr;
        col += filo * (pesos.z * vec3(0.45, 0.30, 0.16) + pesos.w * vec3(0.19, 0.18, 0.15));
    }
    float al = a * OPAC[k];
    return vec4(col * al, al);
}

void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);  // celda de salida (columna en pantalla / Q, fila)
    vec4 fr = texelFetch(filas, ivec2(q.y, 0), 0);
    float s = desliz / fr.x, alt = fr.y;
    vec4 acc = vec4(0.0);
    for (int k = 0; k < 3; k++) {
        if (hay[k] < 0.5) continue;
        float d = s * VEL[k];
        vec4 c;
        if (suave > 0.5) {  // entre dos celdas: el deslizamiento continuo
            float f = float(q.x) + x0 - d;
            int i0 = int(floor(f));
            c = mix(nube(k, i0, q.y, alt), nube(k, i0 + 1, q.y, alt), f - float(i0));
        } else {
            c = nube(k, q.x + int(x0) - int(roundEven(d)), q.y, alt);
        }
        acc = acc * (1.0 - c.a) + c;
    }
    color = tramar(acc * texelFetch(vis, q, 0).r);
}
