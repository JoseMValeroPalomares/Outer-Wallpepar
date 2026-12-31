#version 330 core
// La Vía Láctea en su sitio (cielofisico.ViaLactea), a 1/3 como numpy, pero girando con el cielo de forma continua.
out vec4 color;
uniform sampler2D celdas;   // por celda: (declinación, ángulo horario fijo) en radianes, y cuánto cielo se ve
uniform sampler2D via_rgb;  // la luz de la Vía Láctea (l, b) → rgb
uniform sampler2D via_abs;  // y su polvo (absorción)
uniform float lst;          // tiempo sidéreo local (rad)
uniform vec3 M0, M1, M2;    // ICRS → galácticas (filas)
uniform float px, b0, noche, brillo;
void main() {
    ivec2 q = ivec2(gl_FragCoord.xy);
    vec4 c = texelFetch(celdas, q, 0);
    float ra = lst - c.g;
    vec3 v = vec3(cos(c.r) * cos(ra), cos(c.r) * sin(ra), sin(c.r));
    vec3 gal = vec3(dot(M0, v), dot(M1, v), dot(M2, v));
    float l = mod(degrees(atan(gal.y, gal.x)), 360.0);
    float b = degrees(asin(clamp(gal.z, -1.0, 1.0)));
    ivec2 n = textureSize(via_rgb, 0);
    ivec2 t = ivec2(int(clamp(l * px, 0.0, float(n.x - 1))), int(clamp((b0 - b) * px, 0.0, float(n.y - 1))));
    float dentro = (abs(b) < b0 - 0.5 ? 1.0 : 0.0) * c.b * noche;
    color = tramar(vec4(texelFetch(via_rgb, t, 0).rgb * dentro * brillo, texelFetch(via_abs, t, 0).r * dentro));
}
