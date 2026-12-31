#version 330 core
// El granizo (L4; clima.Granizo): piedras que caen deprisa, casi rectas, con una estela corta; al dar en el suelo rebotan
// dos veces, cada vez menos. Y las que se van quedando: puntos blancos sueltos en la hierba, más juntos cuanto más ha caído.
out vec4 color;
uniform sampler2D fondo;   // a 1/2: (cielo visible, suelo, charco, 0), como la lluvia
uniform float t, fuerza, viento, k, brillo;
uniform vec4 fuego;        // x, y, radio, fuerza
uniform vec2 tam;
uniform vec3 vista;        // (x, y, zoom): el rectángulo de la escena que se pinta, y px de escena por píxel pintado

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

float piedra(vec2 d, float r, float aa) { return 1.0 - smoothstep(r - aa, r + aa, length(d)); }

// una capa: celdas de (sx, sy); en cada una, con probabilidad dens, una piedra de radio r que cae a vel px/s y su estela
float cae(vec2 px, float sx, float sy, float r, float vel, float dens, float semilla) {
    float incl = clamp(viento * 0.018, -0.35, 0.35);
    vec2 q = vec2(px.x - px.y * incl, px.y);
    float col = floor(q.x / sx);
    q.y -= t * vel * (0.85 + 0.3 * h21(vec2(col, semilla)));
    vec2 cel = vec2(col, floor(q.y / sy));
    if (h21(cel + semilla) > dens) return 0.0;
    vec2 c = (cel + vec2(0.2 + 0.6 * h21(cel + 2.3), 0.35 + 0.5 * h21(cel + 5.1))) * vec2(sx, sy);
    float rr = r * (0.7 + 0.6 * h21(cel + 3.7));
    vec2 d = q - c;
    float largo = vel * 0.016;
    float estela = d.y < 0.0 ? (1.0 - smoothstep(0.0, largo, -d.y)) * (1.0 - smoothstep(rr * 0.4, rr, abs(d.x))) * 0.4 : 0.0;
    return max(piedra(d, rr, 0.6 * vista.z), estela);
}

// las que dan en el suelo: en cada celda, una que cae, rebota dos veces y se para; luego, otra en otro sitio
float rebota(vec2 px, float s, float esc, float semilla) {
    float a = 0.0;
    vec2 cel0 = floor(px / s);
    for (int j = 0; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec2 cel = cel0 + vec2(float(i), float(j));
        float T = 0.9 + 0.7 * h21(cel + semilla), fase = t / T + h21(cel + 7.7);
        vec2 v = cel + floor(mod(fase, 512.0)) * vec2(3.17, 1.31) + semilla;
        if (h21(v) > 0.25 + 0.65 * fuerza) continue;
        float u = fract(fase) * T;            // s desde que toca
        float salto = 0.8 * s * (0.5 + 0.5 * h21(v + 1.9)), alto, dx = (h21(v + 4.4) - 0.5) * 30.0 * k * esc;
        if (u < 0.30) alto = salto * 4.0 * (u / 0.30) * (1.0 - u / 0.30);
        else if (u < 0.48) alto = 0.28 * salto * 4.0 * ((u - 0.30) / 0.18) * (1.0 - (u - 0.30) / 0.18);
        else alto = 0.0;
        vec2 c = (cel + vec2(h21(v + 2.2), h21(v + 3.3))) * s + vec2(dx * min(u, 0.55), -alto);
        a = max(a, piedra(px - c, 1.7 * k * esc * (0.7 + 0.5 * h21(v + 6.1)), 0.6 * vista.z) * (1.0 - smoothstep(0.6, 0.85, u)));
    }
    return a;
}

void main() {
    vec2 px = vista.xy + gl_FragCoord.xy * vista.z;
    vec4 f = texture(fondo, (px + 0.5) / tam);
    float cielo = f.r, suelo = f.g, prof = max(suelo - 0.05, 0.0);
    float a = 0.0;
    if (cielo > 0.0) a = max(a, 0.45 * cielo * cae(px, 11.0 * k, 90.0 * k, 0.8 * k, 620.0 * k, 0.75 * fuerza, 1.0));
    a = max(a, 0.75 * cae(px, 26.0 * k, 170.0 * k, 1.5 * k, 880.0 * k, 0.65 * fuerza, 2.0));
    a = max(a, 0.9 * cae(px, 90.0 * k, 420.0 * k, 2.9 * k, 1250.0 * k, 0.5 * fuerza, 3.0));
    if (suelo > 0.01) {
        float esc = 0.55 + 0.75 * smoothstep(0.0, 0.9, prof);
        a = max(a, 0.95 * (prof < 0.35 ? rebota(px, 15.0 * k, esc, 5.0) : rebota(px, 26.0 * k, esc, 6.0)));
    }
    vec3 luz = vec3(0.93, 0.96, 1.0) * brillo;
    float df = length((px - fuego.xy) / vec2(1.0, 1.3)) / fuego.z;
    luz += vec3(1.0, 0.6, 0.3) * fuego.w * exp(-df * df);
    color = tramar(vec4(luz * a, a * 0.95));
}
