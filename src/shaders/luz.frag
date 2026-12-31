#version 330 core
// La luz del Sol y del cielo sobre el paisaje (LuzDia._calcular): los objetos con la cara que mira al Sol más
// iluminada, el suelo con la luz que le llega y la sombra proyectada (ya desenfocada en x; aquí, en y). Se suma a lo
// de awww (alfa 0).
//
// El suelo (fase E, docs/estilo.md §2): verde hierba (el tono de `hierba`, con la textura del albedo), iluminado por el
// Sol y el cielo según su relieve (relieve.r: hacia dónde mira en horizontal; .g: hacia arriba; .b: oclusión) y por
// profundidad (relieve.a: 0 en la cresta, 1 abajo): la cresta, con más luz; abajo, en sombra y más frío. De noche,
// añil (`noche`). Los objetos no cambian: sus siluetas contra el cielo (y lo oculto) siguen igual.
out vec4 color;
uniform sampler2D este, oeste, arriba, ambiente, suelo, sombra, relieve, lejos;
uniform vec3 wdir;    // pesos de los mapas este, oeste y arriba (suman 1)
uniform vec3 solc;    // color del Sol · intensidad
uniform vec3 ambc;    // luz del cielo sobre los objetos
uniform vec3 dirc;    // Sol directo sobre el suelo (0 si no hay)
uniform vec3 sueloc;  // luz del cielo sobre el suelo
uniform vec3 hierba;  // color del suelo (albedo; su textura viene del mapa `suelo`)
uniform vec3 frio;    // tono de la sombra de abajo (luminancia ~1)
uniform vec3 noche;   // luz del suelo de noche (en la cresta)
uniform vec4 forma;   // x: lado del Sol (−1 este … +1 oeste) · fuerza; y: peso de «mira arriba»; z: luz abajo; w: frío abajo
uniform float alb_lum; // luminancia media del albedo del mapa `suelo` (para sacar su textura)
uniform float caida;   // cómo cae la luz de la cresta hacia abajo
uniform vec2 resp;     // el resplandor del Sol bajo sobre el suelo: x del Sol (px) y ancho (px)
uniform vec3 respc;    // su color · fuerza (0 con el Sol alto)
uniform vec3 horizc;   // el color del cielo junto al horizonte (las colinas lejanas, por su bruma)
uniform vec4 dorado;   // rgb: el albedo de la hierba a contraluz rasante (ocre); a: cuánto lo usa el Sol directo
uniform sampler2D charcos;  // la hondura de cada punto del suelo (cielofisico.mapa_charcos)
uniform float mojado;  // el suelo mojado (0 seco … 1 empapado): más oscuro, con brillo del cielo y charcos
uniform float charcos_suaves;
uniform vec4 fuego_r;  // el reflejo de la hoguera en los charcos: x, y (en la banda), ancho, largo
uniform vec3 fuego_c;  // su color · fuerza
uniform sampler2D luces;  // lo que iluminan la guirnalda y el farol (cielofisico.mapa_luces)
uniform float luces_f;     // lo encendidas que están (0 de día)
uniform sampler2D espigas;
uniform float sol_i;
uniform vec4 sierra;  // tarde (−1: original), altura de la sombra, fila del pie, inversa del alto
uniform vec3 lado_l;   // (L5) la luz rasante de lo lejano: de qué lado da el Sol allí (−1 izquierda … +1 derecha), contraste y fuerza
uniform vec4 nieve_l;  // la nieve de la montaña: metros en la fila 0, metros por fila, desde qué altura, k
uniform vec4 luna_l;   // la luz de la Luna en lo lejano: color · fuerza, y de qué lado da
uniform int r;        // radio del desenfoque de la sombra
uniform float con_sombra;

const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);
const float ALB_LUCES = 0.42;
const vec3 ROCA = vec3(0.36, 0.33, 0.32);  // cielofisico.ROCA
const vec3 NIEVE = vec3(1.15, 1.20, 1.32);  // cielofisico.NIEVE_L (de más: la bruma se come parte)

float h21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}
float ruido(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(h21(i), h21(i + vec2(1, 0)), u.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), u.x), u.y);
}

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec3 luz = (bloque(este, p).rgb * wdir.x + bloque(oeste, p).rgb * wdir.y
                + bloque(arriba, p).rgb * wdir.z) * solc;
    luz += bloque(ambiente, p).rgb * ambc;
    luz += bloque(arriba, p).rgb * noche * 0.35;  // de noche, lo de arriba de los objetos coge el añil del cielo
    vec3 su = bloque(suelo, p).rgb;
    float s = 0.0;
    if (con_sombra > 0.5) {
        int H = textureSize(sombra, 0).y - 1;
        for (int d = -2 * r; d <= 2 * r; d++)
            s += float(2 * r + 1 - abs(d)) * texelFetch(sombra, ivec2(p.x, clamp(p.y + d, 0, H)), 0).r;
        float n = float(2 * r + 1);
        s = s / (n * n);
    }
    vec4 rel = bloque(relieve, p);
    float tex = dot(su, LUMA) / alb_lum;  // la textura del suelo (0 fuera de él)
    vec3 base = hierba * tex;
    float cresta = 1.0 - rel.a;
    float cara = clamp(1.0 + rel.r * forma.x + rel.g * forma.y, 0.3, 2.0);
    vec3 base_sol = mix(hierba, dorado.rgb, dorado.a * cresta * cresta) * tex;  // el Sol bajo dora la cresta
    vec3 dia = (base_sol * dirc * (1.0 - 0.85 * s) * cara + base * sueloc * (0.9 + 0.1 * rel.g)) * rel.b;
    float dx = (gl_FragCoord.x - resp.x) / resp.y;
    dia += dorado.rgb * tex * respc * exp(-dx * dx) * pow(cresta, 1.5);
    dia *= mix(forma.z, 1.0, pow(cresta, caida));
    dia = mix(dia, dot(dia, LUMA) * frio, (1.0 - cresta) * forma.w);
    if (sierra.x >= 0.0 && tex > 0.0 && con_sombra > 0.5) {
        float brillo = (0.14 + 0.86 * dorado.a) * sol_i * tex * texelFetch(espigas, p, 0).r;
        dia += brillo * (1.0 - 0.85 * s) * vec3(0.64, 0.37, 0.16);
    }
    vec3 noc = noche * tex * mix(0.35, 1.0, pow(cresta, caida)) * rel.b;
    luz += dia + noc;
    vec3 lu = vec3(0.0);
    if (luces_f > 0.01) {  // la guirnalda y el farol iluminan lo de alrededor (el suelo y los objetos, con su color)
        lu = bloque(luces, p).rgb * luces_f;
        luz += lu * (tex * ALB_LUCES + bloque(ambiente, p).rgb * 0.6);
    }
    if (mojado > 0.02) {  // mojado: más oscuro, un brillo del cielo hacia la cresta (rasante) y los charcos (cielofisico._mojar)
        float sm = clamp(tex * 3.0, 0.0, 1.0);
        luz += -(dia + noc) * (0.3 * mojado) + horizc * (0.1 * mojado) * cresta * cresta * sm;
        float ch = bloque(charcos, p).r;
        float m = clamp((ch - (1.0 - 0.55 * mojado)) / 0.04, 0.0, 1.0) * sm;
        if (charcos_suaves > 0.5) m *= (0.17 + 0.83 * smoothstep(0.1, 0.77, rel.a)) * (0.42 + 0.58 * ch);
        if (m > 0.0) {
            vec2 q = gl_FragCoord.xy;
            float ref = exp(-pow((q.x - fuego_r.x) / fuego_r.z, 2.0)) * exp(-max(q.y - fuego_r.y, 0.0) / fuego_r.w)
                      * step(fuego_r.y, q.y);
            vec3 refl = horizc * 0.9 + noche * 0.7 + ref * fuego_c + lu * 0.8;
            luz += (refl - luz) * (m * 0.85);
        }
    }
    // las colinas lejanas (lejos.r: cobertura; .g: cobertura · bruma): el cielo del horizonte y, lo que no es bruma,
    // hierba lejana con la luz del día (o el añil de la noche)
    // la montaña (E11): lejos.b, cobertura · ladera (−1 este … +1 oeste: la luz rasante del lado del Sol), lejos.a,
    // cobertura · roca
    vec4 lj = bloque(lejos, p);
    float ld = lj.b / max(lj.r, 1e-3), ro = lj.a / max(lj.r, 1e-3);
    vec3 alb = mix(hierba, ROCA, ro);
    float nv = 0.0, alto = nieve_l.x + nieve_l.y * gl_FragCoord.y;
    if (lj.r > 0.0 && alto + 450.0 > nieve_l.z) {  // la nieve: más abajo por las vaguadas, a manchas en su borde
        vec2 q = gl_FragCoord.xy / nieve_l.w;
        float n = 0.5 * ruido(q / vec2(34.0, 60.0)) + 0.3 * ruido(q / vec2(11.0, 26.0) + 3.1) + 0.2 * ruido(q / vec2(4.0, 9.0) + 8.7);
        nv = smoothstep(-70.0, 130.0, alto - nieve_l.z + (n - 0.5) * 1100.0) * smoothstep(0.0, 0.25, ro);
        alb = mix(alb, NIEVE, nv);
    }
    float rasa = clamp(1.0 + lado_l.y * ld * lado_l.x, 0.12, 2.6);
    vec3 lejano = alb * (sueloc * 0.9 * (1.0 + 0.15 * ld * lado_l.x) + dirc * lado_l.z * rasa) + noche * (0.6 + 0.55 * nv)
                + alb * luna_l.rgb * clamp(1.0 + 0.9 * ld * luna_l.w, 0.1, 2.0);
    vec3 aire = horizc;
    if (sierra.x >= 0.0 && lj.r > 0.0) {
        float altura = (sierra.z - gl_FragCoord.y) * sierra.w;
        float sol = smoothstep(-0.16, 0.12, altura - sierra.y + 0.14 * ld * lado_l.x);
        aire *= 1.0 + sierra.x * vec3(-0.27, -0.26, 0.04);
        vec3 tinte = vec3(0.87, 0.94, 1.13) + sierra.x * vec3(-0.09, -0.23, 0.18);
        lejano *= tinte * (1.0 - 0.42 * sierra.x * (1.0 - sol));
        lejano += dirc * vec3(1.0, 0.61, 0.32) * (sierra.x * sol * ro * max(0.0, 0.23 + ld * tanh(8.0 * lado_l.x) * 3.2));
    }
    luz += lj.g * (aire + noche * 0.8) + (lj.r - lj.g) * lejano;  // (de noche, la bruma, añil tenue)
    color = tramar(vec4(clamp(luz, 0.0, 1.0), 0.0));
}
