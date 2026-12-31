#version 330 core
// La lluvia en profundidad (fase E, paso E6; clima.Lluvia): 4 distancias, cada una una rejilla de gotas que cae a su
// velocidad, inclinada por el viento. Las lejanas, finas y tapadas por la loma, los árboles y la valla (solo donde se ve
// el cielo); las de en medio, también delante de lo lejano del suelo; las cercanas, gruesas y desenfocadas. Las que
// pasan cerca de la hoguera brillan con ella. En el suelo, salpicaduras (más pequeñas lejos) y, en los charcos, ondas.
// Luz sumada (alfa 0): nunca rayas oscuras.
out vec4 color;
uniform sampler2D fondo;   // a 1/2: (cielo visible, suelo: 0,05 + profundidad (0 si no es suelo), hondura del charco, 0)
uniform float t, fuerza, incl, k, brillo, destello, mojado;
uniform float detalle, suavidad;
uniform vec2 factor_gotas;  // cantidad, longitud
uniform vec3 col;          // el color de la lluvia (lavanda, con la luz de ahora)
uniform vec4 fuego;        // x, y, radio, fuerza
uniform vec2 tam;          // W, H
uniform vec3 vista;        // (x, y, zoom): el rectángulo de la escena que se pinta, y px de escena por píxel pintado

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

// una distancia: celdas de sx × sy px que caen a vel px/s; en cada una, una gota (con probabilidad dens)
float capa(vec2 px, float sx, float sy, float vel, float grosor, float largo, float dens, float semilla) {
    float ti = tan(incl);
    vec2 q = vec2(px.x - px.y * ti, px.y - t * vel);
    q.x += semilla * 97.0;
    vec2 cel = floor(q / vec2(sx, sy));
    float col_ = cel.x;
    q.y += h21(vec2(col_, semilla)) * sy;  // cada columna, desfasada
    cel = floor(q / vec2(sx, sy));
    if (h21(cel + semilla) > dens * factor_gotas.x) return 0.0;
    largo *= factor_gotas.y;
    vec2 f = q - cel * vec2(sx, sy);
    float cx = (0.15 + 0.7 * h21(cel + 7.1)) * sx;
    if (suavidad > 0.0) {
        // Interpolar la forma de cada gota sin duplicarla ni variar su velocidad.
        float corta = mix(0.33, 0.89, fuerza) * mix(0.55, 1.14, h21(cel + 6.4));
        largo *= mix(1.0, corta, suavidad);
        grosor *= mix(1.0, mix(0.78, 1.0, fuerza), suavidad);
    }
    float cy = h21(cel + 3.3) * (sy - largo);
    float dv = f.y - cy;
    if (dv < 0.0 || dv > largo) return 0.0;
    float dx = abs(f.x - cx);
    float u = dv / largo, brilloGota = h21(cel + 9.7);
    float larga = (0.25 + 0.75 * u) * (0.55 + 0.45 * brilloGota);
    float corta = (0.1 + 0.9 * u) * (1.0 - smoothstep(0.84, 1.0, u)) * (0.53 + 0.47 * brilloGota);
    return (1.0 - smoothstep(0.0, grosor, dx)) * mix(larga, corta, suavidad);
}

// salpicaduras (y ondas, en los charcos): en el suelo, en celdas de tamaño según la distancia, un instante cada una
float salpica(vec2 px, float prof, float charco) {
    float s = mix(5.0, 30.0, clamp(prof, 0.0, 1.0)) * k;
    vec2 cel = floor(px / vec2(s, s * 0.45));
    float periodo = charco > 0.0 ? 0.9 : 0.45;
    float fase = fract(t / periodo + h21(cel + 1.7));
    if (h21(cel + floor(t / periodo + h21(cel + 1.7)) * 0.37) > fuerza * (charco > 0.0 ? 0.9 : 0.35)) return 0.0;
    vec2 c = (cel + vec2(0.2 + 0.6 * h21(cel + 4.2), 0.3 + 0.4 * h21(cel + 5.3))) * vec2(s, s * 0.45);
    vec2 d = (px - c) / vec2(1.0, 0.3);  // aplastadas por la perspectiva
    float r = length(d);
    if (charco > 0.0) {  // una onda que se abre y se apaga
        if (detalle > 0.5) {
            float radio = sqrt(fase) * s * 0.46;
            float onda = 1.0 - smoothstep(0.0, 1.45 * k, abs(r - radio));
            return onda * (1.0 - fase) * 0.78;
        }
        float R = fase * s * 0.9;
        return smoothstep(1.2 * k, 0.0, abs(r - R)) * (1.0 - fase) * 0.9;
    }
    float R = fase * s * 0.35;  // una corona pequeña que salta y se apaga enseguida
    return smoothstep(1.0 * k, 0.0, abs(r - R)) * (1.0 - fase) * step(fase, 0.6) * 0.8;
}

// las finas miden menos que un píxel de un monitor que reduce la escena: dos muestras (como las juntaba GTK al reducirla)
float fina(vec2 px, float sx, float sy, float vel, float grosor, float largo, float dens, float semilla) {
    if (vista.z < 1.2) return capa(px, sx, sy, vel, grosor, largo, dens, semilla);
    vec2 m = vec2(0.5, 0.0);
    return 0.5 * (capa(px - m, sx, sy, vel, grosor, largo, dens, semilla) + capa(px + m, sx, sy, vel, grosor, largo, dens, semilla));
}

void main() {
    vec2 px = vista.xy + gl_FragCoord.xy * vista.z;
    vec4 f = texture(fondo, (px + 0.5) / tam);  // (lineal a 1/2)
    float cielo = f.r, suelo = f.g, ch = f.b;
    float prof = max(suelo - 0.05, 0.0);
    float d0 = 0.25 + 0.75 * fuerza;
    d0 = mix(d0, smoothstep(0.0, 0.32, fuerza) * (0.54 + 0.46 * fuerza), suavidad);
    float a = 0.0;
    // (R5: las lejanas, solo donde se ven)
    if (cielo > 0.0) a += 0.40 * cielo * fina(px, 6.0 * k, 70.0 * k, 420.0 * k, 0.55 * k, 16.0 * k, 0.55 * d0, 1.0);
    float medio = max(cielo, step(0.01, suelo) * (1.0 - smoothstep(0.15, 0.35, prof)));
    if (medio > 0.0) a += 0.55 * medio * fina(px, 11.0 * k, 120.0 * k, 700.0 * k, 0.8 * k, 32.0 * k, 0.5 * d0, 2.0);
    a += 0.65 * fina(px, 21.0 * k, 220.0 * k, 1150.0 * k, 1.3 * k, 62.0 * k, 0.42 * d0, 3.0);
    float cerca = mix(1.0, smoothstep(0.22, 0.8, fuerza), suavidad);
    a += mix(0.45, 0.32, suavidad) * capa(px, 48.0 * k, 480.0 * k, 1900.0 * k,
        mix(4.0, 3.25, suavidad) * k, mix(150.0, 115.0, suavidad) * k, 0.28 * d0 * cerca, 4.0);
    float sal = 0.0;
    if (suelo > 0.01) {
        float m = clamp((ch - (1.0 - 0.55 * mojado)) / 0.04, 0.0, 1.0);
        sal = salpica(px, prof, m > 0.5 ? 1.0 : 0.0) * (0.35 + 0.65 * prof);
    }
    vec3 luz = col * brillo + vec3(0.85, 0.88, 1.0) * destello;  // el rayo las enciende todas
    float df = length((px - fuego.xy) / vec2(1.0, 1.3)) / fuego.z;
    luz += vec3(1.0, 0.6, 0.3) * fuego.w * exp(-df * df);  // junto a la hoguera
    color = tramar(vec4(luz * (a + sal * 0.8), 0.0));
}
