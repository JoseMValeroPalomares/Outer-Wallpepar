#version 330 core
// (L3) Un sprite de la escena en lo que refleja la laguna: tal cual, con su opacidad (el sitio lo da el viewport; la mezcla,
// premultiplicada, la GPU).
in vec2 uv;
out vec4 color;
uniform sampler2D pieza;
uniform float op;
void main() { color = texture(pieza, uv) * op; }
