#version 330 core
// Las sombras proyectadas, como LuzDia.sombras (numpy): cada píxel de objeto deja n muestras por unidad de altura,
// desde su base hacia donde no está el Sol; aquí cada muestra es un punto de 1 px que se suma (mezcla ONE, ONE).
uniform sampler2D objetos;  // RGBA32F, 1024 de ancho: (x, y, altura sobre su base, alfa) de cada píxel de objeto
uniform vec2 s;             // desplazamiento (sx, sy) por píxel de altura
uniform int n;              // muestras por unidad de altura
uniform vec2 tam;           // (ancho, alto) de la franja del paisaje
uniform float atenua;       // hypot(sx, sy) / (260 k): las muy largas se desvanecen
flat out float peso;
void main() {
    int i = gl_VertexID % n, j = gl_VertexID / n;
    vec4 o = texelFetch(objetos, ivec2(j % 1024, j / 1024), 0);
    float hh = o.z + float(i) / float(n);
    float xd = roundEven(o.x + s.x * hh), yd = roundEven(o.y + o.z + s.y * hh);
    peso = o.w * exp(-hh * atenua);
    gl_Position = vec4((xd + 0.5) / tam.x * 2.0 - 1.0, (yd + 0.5) / tam.y * 2.0 - 1.0, 0.0, 1.0);
}
