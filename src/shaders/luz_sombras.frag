#version 330 core
flat in float peso;
out vec4 color;
void main() { color = vec4(peso, 0.0, 0.0, 0.0); }
