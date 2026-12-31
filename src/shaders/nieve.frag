#version 330 core
// La nieve que cae (fase E, paso E7; clima.Copos): 4 capas; las lejanas, pequeñas (1–3 px), lentas y tapadas por la
// loma (solo contra el cielo); las cercanas, grandes (8–18 px), desenfocadas y rápidas, alguna como una estrellita de
// 6 puntas. Cada copo con su vaivén; el viento real los lleva y de vez en cuando una racha los arremolina. Junto a la
// hoguera se encienden.
out vec4 color;
uniform sampler2D fondo;   // a 1/2: (cielo visible, suelo, charco, 0), como la lluvia
uniform float t, fuerza, viento, k, brillo, remolino;
uniform vec3 col;
uniform vec4 fuego;        // x, y, radio, fuerza
uniform vec2 tam;
uniform vec3 vista;       // (x, y, zoom): el rectángulo de la escena que se pinta, y px de escena por píxel pintado

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

// una capa: celdas de s px; en cada una (con probabilidad dens) un copo de radio r que cae a vel px/s
float capa(vec2 px, float s, float r, float vel, float dens, float desen, float estrella, float semilla) {
    float deriva = t * vel * (0.15 + viento * 0.12);
    vec2 q = vec2(px.x - deriva, px.y - t * vel) + semilla * 131.0;
    vec2 cel0 = floor(q / s);
    float a = 0.0;
    for (int i = -1; i <= 1; i++) {
        vec2 cel = cel0 + vec2(float(i), 0.0);
        if (h21(cel + semilla) > dens) continue;
        float fa = h21(cel + 2.3) * 6.2832;
        vec2 c = (cel + vec2(0.5, h21(cel + 5.1))) * s;
        float rr = r * (0.7 + 0.6 * h21(cel + 3.7));
        // (si queda lejos en vertical no llega hasta aquí: ni su vaivén ni su forma; una estrella llega a 1,6 radios)
        if (abs(q.y - c.y) > rr * 1.6 + 0.45 * s * remolino) continue;
        c.x += sin(t * (0.6 + 0.8 * h21(cel + 8.8)) + fa) * 0.35 * s;  // su vaivén
        c += vec2(cos(t * 1.7 + fa), sin(t * 1.7 + fa)) * (0.45 * s * remolino);  // la racha: un remolino
        vec2 d = q - c;
        float L = length(d);
        float f = smoothstep(rr, rr * (1.0 - desen), L);
        if (estrella > 0.0 && h21(cel + 6.6) < estrella) {  // una estrellita de 6 puntas: brazos finos y un centro
            float th = atan(d.y, d.x) + t * 0.5 * (h21(cel + 1.1) - 0.5);
            float brazo = pow(abs(cos(3.0 * th)), 10.0);
            f = max(smoothstep(rr * 1.6, rr * 0.3, L) * brazo, smoothstep(rr * 0.45, rr * 0.2, L));
        }
        a = max(a, f * (0.6 + 0.4 * h21(cel + 9.1)));
    }
    return a;
}

// las pequeñas miden menos que un píxel de un monitor que reduce la escena: dos muestras (como las juntaba GTK al reducirla)
float fina(vec2 px, float s, float r, float vel, float dens, float desen, float semilla) {
    if (vista.z < 1.2) return capa(px, s, r, vel, dens, desen, 0.0, semilla);
    vec2 m = vec2(0.45, 0.45);
    return 0.5 * (capa(px - m, s, r, vel, dens, desen, 0.0, semilla) + capa(px + m, s, r, vel, dens, desen, 0.0, semilla));
}

void main() {
    vec2 px = vista.xy + gl_FragCoord.xy * vista.z;
    vec4 f = texture(fondo, (px + 0.5) / tam);
    float cielo = f.r, suelo = f.g, prof = max(suelo - 0.05, 0.0);
    float d0 = 0.3 + 0.7 * fuerza;
    float a = 0.0;
    // (R5: las lejanas, solo donde se ven)
    if (cielo > 0.0) a = max(a, 0.55 * cielo * fina(px, 14.0 * k, 0.9 * k, 26.0 * k, 0.6 * d0, 0.5, 1.0));
    float medio = max(cielo, step(0.01, suelo) * (1.0 - smoothstep(0.15, 0.35, prof)));
    if (medio > 0.0) a = max(a, 0.7 * medio * fina(px, 24.0 * k, 1.5 * k, 44.0 * k, 0.5 * d0, 0.55, 2.0));
    a = max(a, 0.8 * capa(px, 44.0 * k, 2.6 * k, 75.0 * k, 0.42 * d0, 0.6, 0.0, 3.0));
    a = max(a, 0.85 * capa(px, 120.0 * k, 7.0 * k, 150.0 * k, 0.32 * d0, 0.75, 0.45, 4.0));
    vec3 luz = col * brillo;
    float df = length((px - fuego.xy) / vec2(1.0, 1.3)) / fuego.z;
    luz += vec3(1.0, 0.6, 0.3) * fuego.w * exp(-df * df);
    color = tramar(vec4(luz * a, a * 0.92));
}
