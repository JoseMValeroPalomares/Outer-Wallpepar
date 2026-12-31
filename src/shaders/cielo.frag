#version 330 core
// El cielo iluminado por el Sol real (cielofisico.color_cielo, ahora por píxel): día con la forma de Preetham,
// atardecer, hora azul y anochecer mezclados por la altura del Sol; cubierto gris; con transparencia sobre lo de awww.
// Delante van (de Python): las constantes de color, escena.glsl (mirada) y el tramado.
out vec4 color;
uniform sampler2D visible;  // cuánto cielo se ve en cada píxel (visible_fondo)
uniform vec3 sol;           // altura (rad, ≥ −0,5°), acimut (rad), acimut (grados)
uniform vec4 pesos;         // anochecer, hora azul, atardecer, día (suman 1)
uniform float pY[5];        // Preetham: coeficientes A–E de la luminancia
uniform float F0;           // Preetham: F(0, θs) (el cénit)
uniform float brillo;       // luminancia del cénit
uniform float sat_ef;       // saturación (1 + (sat − 1) · peso del día)
uniform float cubierto;     // 0 despejado … 1 cubierto
uniform float plano;        // la mediana de la luminancia del cielo (para el gris del cubierto)
uniform float eclipse_f;    // 1 − 0,95 · eclipse
uniform float alfa;         // opacidad del velo
uniform vec3 rasante;       // peso, paso al día, grados del Sol bajo el horizonte
uniform vec3 tono_alto, tono_medio, tono_bajo;

float Fp(float th, float ga) {
    return (1.0 + pY[0] * exp(pY[1] / max(cos(th), 0.02))) * (1.0 + pY[2] * exp(pY[3] * ga) + pY[4] * cos(ga) * cos(ga));
}

vec3 degradado(vec3 arriba, vec3 abajo, float alt_c, float escala, out float t) {
    t = exp(-alt_c / escala);
    return arriba * (1.0 - t) + abajo * t;
}

float g2(float x) { return exp(-x * x); }

void main() {
    vec2 p = gl_FragCoord.xy;  // centro del píxel; fila 0 = arriba (gl.VERT_PANTALLA)
    float vis = bloque(visible, ivec2(p)).r;
    float al = vis * alfa;
    if (al <= 0.0) { color = vec4(0.0); return; }
    vec2 aa = mirada(p);
    float alt_c = clamp(aa.x, 0.0, 89.0), az = aa.y;
    float ra = radians(alt_c), raz = radians(az);
    float cosg = sin(ra) * sin(sol.x) + cos(ra) * cos(sol.x) * cos(raz - sol.y);
    float gamma = acos(clamp(cosg, -1.0, 1.0));
    float daz = abs(mod(az - sol.z + 180.0, 360.0) - 180.0);
    float lado = g2(daz / 70.0);
    vec3 rgb = vec3(0.0);
    float t;
    if (pesos.w > 0.0) {  // día
        float Yr = clamp(Fp(radians(90.0 - alt_c), gamma) / F0, 0.0, 12.0);
        vec3 col = degradado(AZUL_ZENIT, CALIMA, alt_c, 18.0, t);
        float rel = (1.0 + 0.45 * (1.0 - exp(-max(Yr - 1.0, 0.0) / 1.5)) - 0.2 * clamp(1.0 - Yr, 0.0, 1.0)) * (1.0 + 0.75 * t);
        float cerca = g2(gamma / 0.22);
        col = col * (1.0 - 0.4 * cerca) + BLANCO_SOL * (0.4 * cerca);
        rgb += pesos.w * col * rel;
    }
    if (pesos.z > 0.0) {  // atardecer
        vec3 col = degradado(MALVA, MELOCOTON, alt_c, 40.0, t);
        float enfrente = 1.0 - lado;
        col = col * (1.0 - 0.35 * t * enfrente) + ROSADO * (0.35 * t * enfrente);
        float brillo_sol = 1.6 * exp(-alt_c / 14.0) * g2(daz / 110.0) + 1.4 * g2(gamma / 0.22);
        if (VIVA) {
            col += t * (1.0 - t) * vec3(0.94, 0.35, 0.50);
            brillo_sol *= 0.78;
        }
        col = col * (1.0 + 0.55 * t) + ORO * brillo_sol;
        rgb += pesos.z * col;
    }
    if (pesos.y > 0.0) {  // hora azul
        vec3 col = degradado(AZUL_HORA, LAVANDA, alt_c, 20.0, t);
        col = col * (1.0 + 0.4 * t) + NARANJA_ROSA * (1.4 * exp(-alt_c / 6.0) * lado);
        rgb += pesos.y * col;
    }
    if (pesos.x > 0.0) {  // anochecer
        vec3 col = degradado(INDIGO, VIOLETA, alt_c, 30.0, t);
        col = col * (1.0 + 0.8 * t) + ROJIZO * (2.4 * exp(-alt_c / 5.0) * g2(daz / 120.0));
        rgb += pesos.x * col;
    }
    if (rasante.x > 0.0) {  // cielofisico.crepusculo
        float dia = rasante.y, frente = g2((180.0 - daz) / 58.0);
        float solar = g2(daz / 88.0);
        float velo = g2(alt_c / (20.0 + 10.0 * dia)) * (0.67 + 0.33 * solar);
        float orilla = g2(alt_c / (6.0 + 6.0 * dia)) * (0.27 + 0.73 * solar);
        vec3 col = mix(mix(tono_alto, tono_medio, velo), tono_bajo, orilla);
        col += g2(gamma / 0.185) * vec3(0.09, 0.19, 0.115);
        float arco = 5.0 + 2.2 * rasante.z;
        col += frente * g2((alt_c - arco) / 5.5) * vec3(0.23, 0.082, 0.055);
        float sombra = frente * g2(alt_c / (0.62 * arco)) * (1.0 - 0.73 * dia);
        col = mix(col, vec3(0.225, 0.25, 0.415), sombra);
        rgb = mix(rgb, col * 3.35, rasante.x);
    }
    rgb *= brillo;
    float lum = dot(rgb, LUMA);
    rgb = lum + (rgb - lum) * sat_ef;
    if (cubierto > 0.0) {
        lum = dot(rgb, LUMA);
        vec3 gris = GRIS_NUBE * (0.4 * lum + 0.6 * plano) * 0.75;
        rgb = rgb * (1.0 - 0.85 * cubierto) + gris * (0.85 * cubierto);
    }
    rgb = clamp(rgb, 0.0, 1.0) * eclipse_f;
    color = tramar(vec4(rgb * al, al));
}
