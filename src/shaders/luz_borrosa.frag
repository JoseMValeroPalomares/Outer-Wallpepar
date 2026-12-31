#version 330 core
// La sombra recortada a 0–1 y desenfocada en x: dos cajas de radio r (como _borrosa) = un triángulo de 4r + 1.
out vec4 color;
uniform sampler2D acc;
uniform int r;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    int W = textureSize(acc, 0).x - 1;
    float s = 0.0;
    for (int d = -2 * r; d <= 2 * r; d++)
        s += float(2 * r + 1 - abs(d)) * clamp(texelFetch(acc, ivec2(clamp(p.x + d, 0, W), p.y), 0).r, 0.0, 1.0);
    float n = float(2 * r + 1);
    color = vec4(s / (n * n), 0.0, 0.0, 0.0);
}
