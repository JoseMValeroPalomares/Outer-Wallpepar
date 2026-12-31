#version 330 core
// (L3) El agua de la laguna y los cortijos (laguna.py). Las cuentas, en px del boceto (/ s) desde la orilla lejana.
out vec4 color;
uniform sampler2D fuente;   // lo de encima de la orilla (f0: x, y, ancho y alto en el lienzo)
uniform sampler2D lejos;    // cobertura de lo lejano (r): lo que no tapan la valla, la loma ni los árboles
uniform sampler2D curvas;   // por columna: orilla lejana, orilla de aquí, loma
uniform sampler2D detalle;  // r: paredes, g: tejados, b: juncos y matas
uniform sampler2D luz;      // la luz del paisaje (luz.frag) en el rectángulo de la laguna: el color de la colina de este lado
uniform vec2 origen;
uniform vec4 f0;
uniform float banda, s, estira, t, viento, dia;
uniform float sopla, lluvia;  // hacia dónde va el viento (−1, 1) y lo que llueve (0…1)
uniform float impactos;
uniform vec3 cenit;
uniform vec4 bruma;
uniform vec2 astro0, astro1;      // x, fuerza
uniform vec3 astro_c0, astro_c1;
uniform vec4 destello[3];         // rgb: el color de un relámpago, la aurora o unos fuegos; a: su x (−1: todo el cielo)
uniform vec4 ventanas[7];         // x, y, tamaño, encendida

float azar(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}

float ruido(vec2 p) {  // −1,5 … 1,5 aprox.
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = mix(azar(i), azar(i + vec2(1, 0)), f.x), b = mix(azar(i + vec2(0, 1)), azar(i + vec2(1, 1)), f.x);
    return (mix(a, b, f.y) - 0.5) * 3.0;
}

// Una gota abre un anillo y deja una segunda onda más tenue. Los centros quedan
// fijos sobre el agua y cambian solo al concluir el ciclo de cada celda.
float gota(vec2 p, float q) {
    vec2 celda = floor(p);
    float reloj = t * 1.25 + azar(celda);
    vec2 semilla = celda + floor(reloj) * vec2(0.13, 0.29);
    if (azar(semilla + 3.4) > lluvia) return 0.0;
    vec2 centro = 0.34 + 0.32 * vec2(azar(semilla + 1.0), azar(semilla + 2.0));
    float edad = fract(reloj);
    float r = length(fract(p) - centro);
    float radio = sqrt(edad) * mix(0.13, 0.32, q);
    float anillo = 1.0 - smoothstep(0.0, 0.053, abs(r - radio));
    float eco = 1.0 - smoothstep(0.0, 0.041, abs(r - radio + 0.084));
    return (anillo + 0.46 * eco) * (1.0 - edad);
}

vec3 arriba(float x, float y) {
    return texture(fuente, vec2((x - f0.x) / f0.z, clamp((y - f0.y) / f0.w, 0.002, 0.995))).rgb;
}

vec3 tierra(vec3 fondo, vec4 d) {  // los cortijos, con la luz que le da a la colina en que están
    float l = dot(fondo, vec3(0.2126, 0.7152, 0.0722));
    vec3 cal = min(mix(fondo, vec3(l), 0.35) * mix(1.3, 1.55, dia) + 0.02, 0.97);
    if (SIERRA) cal = min(cal + dia * vec3(0.23, 0.18, 0.13), 0.94) * (1.0 - d.a);
    fondo = mix(fondo, cal, d.r);
    return mix(fondo, fondo * vec3(0.95, 0.66, 0.55), d.g);
}

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec2 P = gl_FragCoord.xy + origen;
    float cob = bloque(lejos, ivec2(P.x, P.y - banda)).r;
    if (cob <= 0.0) { color = vec4(0.0); return; }
    vec4 cu = texelFetch(curvas, ivec2(p.x, 0), 0);
    vec4 d = texelFetch(detalle, p, 0);
    float o = cu.x, prof = (P.y - o) / s;  // px del boceto por debajo de la orilla lejana
    float agua = clamp(P.y - o + 0.5, 0.0, 1.0) * clamp(cu.y - P.y + 0.5, 0.0, 1.0);
    vec3 rgb = vec3(0.0);
    float alfa = 0.0;
    vec3 calido = vec3(1.0, 0.72, 0.36);

    if (agua > 0.0) {
        float q = clamp(prof / 190.0, 0.0, 1.0), esc = 0.035 + q;
        float x = P.x / s, v = 48.0 * log(q + 0.12);
        float corre = t * (0.25 + 0.5 * viento);
        float cerca = smoothstep(0.0, 0.12, q);  // junto a la orilla lejana las olas no se distinguen (y no parpadean)
        float ondas = 0.6 * ruido(vec2(x / (26.0 * esc + 6.0) + t * 0.06, v * 0.55 - corre))
                    + 0.6 * ruido(vec2(x / (17.0 * esc + 5.0) - t * 0.09, v * 0.8 - corre * 1.4 + 40.0));
        float finas = ruido(vec2(x / (9.0 * esc + 3.0) + t * 0.13, v * 1.25 - corre * 2.1 + 90.0));
        ondas *= cerca; finas *= cerca;
        float picado = impactos > 0.5 ? t * 3.0 : floor(t * 8.0) * 7.0;
        finas += lluvia * 0.9 * cerca * ruido(vec2(x / (3.0 * esc + 1.5), v * 3.0 + picado));
        float fza = 0.8 + 0.8 * viento;  // el viento riza y emborrona
        float roto = smoothstep(0.35, 1.2, viento + 0.35 * lluvia);  // con viento fuerte deja de ser un espejo, también a lo lejos
        vec3 refl = vec3(0.0);
        float peso = 0.0;
        for (int i = 0; i < 8; i++) {
            float k = float(i) / 7.0, w = 1.0 - 0.75 * k;
            float sube = prof * estira + 2.0 + pow(k, 1.6) * (4.0 + 95.0 * q) * (0.6 + 0.5 * viento) + k * 85.0 * roto + (ondas * 13.0 + finas * 6.0) * q * fza;
            float xr = P.x + (ondas * 4.0 + finas * 3.0) * (0.25 + q * 2.0) * fza * s;
            float yr = o - max(sube, 1.0) * s;
            refl += w * tierra(arriba(xr, yr), yr > origen.y ? texture(detalle, vec2(xr - origen.x, yr - origen.y) / vec2(textureSize(detalle, 0))) : vec4(0.0));
            peso += w;
        }
        refl /= peso;
        float media = dot(refl, vec3(0.2126, 0.7152, 0.0722));
        refl = mix(refl, vec3(media) * 0.5 + refl * 0.3 + vec3(0.02, 0.024, 0.04), 0.45 * (1.0 - dia));  // de noche, casi un solo tono
        vec3 hondo = cenit * vec3(0.30, 0.42, 0.46) + vec3(0.0, 0.003, 0.006);
        float R = 0.92 - 0.36 * q - 0.05 * clamp(ondas, 0.0, 2.0) * sqrt(q) - 0.22 * roto;
        rgb = refl * R + hondo * (1.0 - R);
        rgb *= 1.0 + roto * (0.16 * ondas + 0.14 * finas) * (0.4 + 0.6 * sqrt(q));  // la cara de cada ola
        if (SIERRA) {
            // Alternan facetas oscuras y reflejos del cielo incluso con poco viento.
            float filo = smoothstep(0.58, 1.15, finas + 0.26 * ondas);
            rgb += (cenit - rgb) * (0.16 * filo + 0.06 * cerca);
            rgb += vec3(1.0, 0.85, 0.74) * (0.11 * filo * dia);
        }
        float borrego = smoothstep(1.02, 1.3, ondas * 0.62 + finas * 0.5) * smoothstep(0.7, 1.25, viento) * cerca;
        rgb = mix(rgb, vec3(max(media, 0.03) * 1.25), 0.5 * borrego);
        rgb += vec3(0.010, 0.015, 0.032) * (1.0 - dia) * smoothstep(0.0, 0.2, q) * (0.8 + 0.4 * ondas);  // de noche, el brillo del cielo
        for (int i = 0; i < 3; i++) {
            float dx = destello[i].a < 0.0 ? 0.0 : (P.x - destello[i].a) / (420.0 * s);
            rgb += destello[i].rgb * exp(-dx * dx) * (0.85 + 0.25 * ondas + 0.12 * finas) * (0.6 + 0.4 * q);
        }
        float racha = clamp(ruido(vec2(x / 210.0 - sopla * t * 0.02 * (0.4 + viento), prof / 9.0 + t * 0.01)) * (0.5 + 0.7 * viento) - 0.35, 0.0, 1.0)
                    * clamp(prof / 12.0, 0.0, 1.0);
        rgb = mix(rgb, cenit, 0.35 * racha);
        rgb *= 1.0 - 0.35 * exp(-pow(prof / 1.6, 2.0));  // la línea húmeda de la orilla
        float chispa = clamp(ondas * 0.6 + finas * 0.6 + 0.6, 0.05, 1.5);
        float ancho = (7.0 + 62.0 * q) * (0.8 + 0.5 * viento);
        float g0 = (P.x - astro0.x) / s / ancho, g1 = (P.x - astro1.x) / s / ancho;
        float br = (0.45 + 0.55 * chispa) * (0.95 - 0.35 * q);
        rgb = mix(rgb, max(astro_c0, rgb), clamp(exp(-g0 * g0) * br * astro0.y, 0.0, 1.0));
        rgb = mix(rgb, max(astro_c1, rgb), clamp(exp(-g1 * g1) * br * astro1.y, 0.0, 1.0));
        for (int i = 0; i < 7; i++) {  // las ventanas de enfrente, alargadas en el agua
            vec4 a = ventanas[i];
            if (a.w < 0.01) continue;
            float dx = ((P.x - a.x) / s + ondas * 6.0 * esc) / (1.6 + 4.0 * q);
            rgb += 0.42 * a.w * exp(-dx * dx) * exp(-prof / 34.0) * clamp(0.55 + 0.7 * finas, 0.0, 1.3) * step(1.0, prof) * calido;
        }
        if (impactos > 0.5 && lluvia > 0.02) {
            vec2 sitio = P / (s * vec2(67.0, 18.0));
            float ondas_gota = gota(sitio, q) + 0.65 * gota(sitio + vec2(0.46, 1.55), q);
            rgb += ondas_gota * cerca * (0.03 + 0.21 * dia) * vec3(0.83, 0.94, 1.0);
        }
        // los juncos y matas de esta orilla, a contraluz: el color de su colina, más oscuro
        vec3 colina = texture(luz, vec2(P.x - origen.x, min(cu.y + 6.0 * s, cu.z - 2.0) - origen.y) / vec2(textureSize(detalle, 0))).rgb;
        rgb = mix(rgb, colina * 0.62, d.b);
        alfa = agua;
    }
    if (agua < 1.0) {  // tierra: solo se pintan los cortijos y el brillo de sus ventanas
        float casa = max(d.r, d.g) * step(P.y, o + 1.0);
        vec3 fondo = tierra(arriba(P.x, P.y), d);
        vec3 brillo = vec3(0.0);
        for (int i = 0; i < 7; i++) {
            vec4 a = ventanas[i];
            if (a.w < 0.01) continue;
            vec2 dd = (P - a.xy) / max(a.z, 0.62);
            float r2 = dot(dd, dd);
            brillo += a.w * (exp(-r2 / 2.6) + 0.10 * exp(-r2 / 90.0)) * calido;
        }
        // la orilla de aquí: una sombra fina bajo el agua
        float borde = exp(-pow((P.y - cu.y) / s / 2.2, 2.0)) * step(cu.y, P.y) * 0.25;
        rgb = rgb * agua + (fondo * casa + brillo) * (1.0 - agua);
        alfa = max(alfa, max(casa, borde) * (1.0 - agua) + agua);
    }
    if (VIVA && bruma.a > 0.0 && prof > -26.0 && prof < 16.0) {
        // El período divide los 7200 s del reloj de las olas.
        float fase = t * (6.2831853 / 360.0);
        vec2 uv = vec2(P.x / (176.0 * s), prof / 13.0);
        uv += vec2(0.65 * sin(fase), 0.18 * cos(fase));
        float velo = 0.58 + 0.34 * ruido(uv) + 0.15 * ruido(uv * vec2(2.7, 3.8));
        float a = bruma.a * clamp(velo, 0.0, 1.0) * smoothstep(-26.0, -6.0, prof)
                * (1.0 - smoothstep(0.0, 16.0, prof)) * smoothstep(0.0, 14.0, (cu.y - P.y) / s);
        rgb = mix(rgb, bruma.rgb, a);
        alfa += (1.0 - alfa) * a;
    }
    color = tramar(vec4(min(rgb, 1.0) * cob, alfa * cob));
}
