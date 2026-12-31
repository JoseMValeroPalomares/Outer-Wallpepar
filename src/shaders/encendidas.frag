#version 330 core
// (J1) Las nubes encendidas por dentro por el destello de un evento o de un rayo, a 1/4 como numpy (mundo.nubes_encendidas):
// lo que tapan las nubes en cada punto (como nubes_reales.tapa) por la luz de cada foco, que cae con la distancia. Luz
// sumada (alfa 0).
out vec4 color;
uniform sampler2D capa0, capa1, capa2;  // altas, medias, bajas: el alfa de los campos (a 1/Q)
uniform vec3 hay, opac, vel;
uniform sampler2D filas;                // por fila de los campos: (dist, …)
uniform sampler2D vis;                  // cuánto cielo se ve (a 1/Q)
uniform float corrido;                  // Xoff − Xoff de los campos (px)
uniform vec4 foco[16];                  // x, y, 1 / (2σ²), nada
uniform vec3 luz[16];                   // color por intensidad
uniform float n;

void main() {
    vec2 X = (floor(gl_FragCoord.xy) + 0.5) * 4.0;  // en la escena (px)
    ivec2 lim = textureSize(capa0, 0) - 1, lv = textureSize(vis, 0) - 1, q = ivec2(X) / Q;
    int r = clamp(q.y, 0, lv.y);
    float s = corrido / texelFetch(filas, ivec2(r, 0), 0).r / float(Q), pasa = 1.0;
    ivec3 col = clamp(ivec3(q.x + MARGEN / Q) - ivec3(roundEven(s * vel)), ivec3(0), ivec3(lim.x));
    if (hay.x > 0.5) pasa *= 1.0 - texelFetch(capa0, ivec2(col.x, r), 0).r * opac.x;
    if (hay.y > 0.5) pasa *= 1.0 - texelFetch(capa1, ivec2(col.y, r), 0).r * opac.y;
    if (hay.z > 0.5) pasa *= 1.0 - texelFetch(capa2, ivec2(col.z, r), 0).r * opac.z;
    float tapa = (1.0 - pasa) * texelFetch(vis, ivec2(clamp(q.x, 0, lv.x), r), 0).r;
    vec3 suma = vec3(0.0);
    for (int i = 0; i < int(n); i++) {
        vec2 d = X - foco[i].xy;
        suma += luz[i] * exp(-dot(d, d) * foco[i].z);
    }
    color = tramar(vec4(suma * tapa, 0.0));
}
