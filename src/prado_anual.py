"""Ciclo del primer plano de Lumbre. Los cambios se reparten a lo largo de varias semanas."""
import math

from figuras import curva, linea, ovalo
from generate import ss

PRIMAVERA, VERANO, OTOÑO, INVIERNO = range(4)
DIAS_MUESTRA = (110, 205, 297, 15)


def mezcla(dia):
    """Una o dos estaciones visibles con sus pesos. La misma vegetación a ambos lados de Año Nuevo."""
    for nueva, (a, b) in enumerate(((53, 91), (145, 171), (248, 278), (315, 349))):
        anterior = (nueva - 1) % 4
        if dia <= a:
            return [(anterior, 1.)]
        if dia < b:
            f = ss(a, b, dia)
            return [(anterior, 1 - f), (nueva, f)]
    return [(INVIERNO, 1.)]


def amapola(tinta, sol, x, alto, dx, r):
    """Dos pétalos al trasluz y el centro oscuro, con el tallo anclado bajo el borde."""
    u, v = x + dx, -alto
    tallo = [(x, 5), (x + .08*dx, .64*v), (u - .3*dx, v + 3), (u, v)]
    curva(tinta, tallo, 1.65, (.09, .14, .045))
    curva(sol, tallo, .55, (.57, .54, .16))
    ovalo(tinta, x + .21*dx + 4, .44*v, 7, 1.3, -.75, (.18, .24, .08))
    ang = math.atan2(dx, alto)
    for ctx in (tinta, sol):
        ctx.save()
        ctx.translate(u, v)
        ctx.rotate(ang)
    for lado in (-1, 1):
        col = (.83, .105, .055) if lado > 0 else (.63, .055, .028)
        ovalo(tinta, lado*.36*r, -.26*r, .72*r, .48*r, -lado*.62, col)
        ovalo(sol, lado*.48*r, -.47*r, .57*r, .32*r, -lado*.62, (.99, .32, .075))
    ovalo(tinta, 0, -.12*r, .74*r, .47*r, .13, (.89, .18, .078))
    ovalo(tinta, 0, .13*r, .27*r, .17*r, 0, (.084, .048, .038))
    for ctx in (tinta, sol):
        ctx.restore()


def rama(tinta, sol, x, alto, dx, rng, otoño):
    """Escaramujos y hojas de cobre en otoño. En invierno quedan las cabezuelas secas."""
    u, v = x + dx, -alto
    curva(tinta, [(x, 4), (x, .36*v), (x + .66*dx, .67*v), (u, v)], 2, (.135, .083, .042))
    for i in range(7):
        lado = (-1)**i
        t = 1 - i*.094
        a, b = x + dx*t**1.5, v*t
        p, q = a + lado*rng.uniform(6, 18), b - rng.uniform(7, 16)
        curva(tinta, [(a, b), (a+lado*3, b-5), (p, q+5), (p, q)], 1.1, (.21, .134, .071))
        if otoño:
            r = rng.uniform(1.45, 2.45)
            ovalo(tinta, p, q, r, 1.4*r, .31*lado, (.46, .085, .021))
            ovalo(sol, p-.6, q-1, .95, 1.35, 0, (.92, .37, .1))
            if rng.random() < .62:
                ang = lado * rng.uniform(.14, 1.16)
                largo = rng.uniform(8, 17)
                du, dv = -lado * largo * math.cos(ang), -lado * largo * math.sin(ang)
                ovalo(tinta, a+du/2, b+dv/2, largo/2, largo*.18, ang, (.39, .146, .032))
                linea(sol, [(a, b), (a+du, b+dv)], .72, (.88, .49, .15))
        else:
            for j in range(-2, 3):
                fin = p+j*2.35, q-6+j*j*.85
                linea(tinta, [(p, q), fin], .77, (.29, .213, .128))
                ovalo(tinta, *fin, 1.2, 1.8, j*.52, (.39, .341, .259))
                ovalo(sol, fin[0], fin[1]-.87, 1.25, .6, 0, (.82, .76, .64))


def orla(tinta, sol, origen, tam, rng, estacion):
    if estacion == PRIMAVERA:
        for i in range(3):
            amapola(tinta, sol, origen+rng.uniform(-12, 12), tam*(.51+.21*i),
                    rng.uniform(-.22, .45)*tam, rng.uniform(4.5, 8.5))
    else:
        rama(tinta, sol, origen, tam*rng.uniform(.61, .94), tam*rng.uniform(-.18, .31), rng, estacion == OTOÑO)


def rodal(ctx, rng, estacion):
    """Pequeños grupos que se repiten con variaciones hacia el fondo de la loma."""
    for _ in range(23):
        x, y = rng.normal(0, 35), rng.normal(0, 8)
        if abs(x) > 76 or abs(y) > 12:
            continue
        if estacion == OTOÑO:
            col = rng.choice(((.45, .186, .039), (.24, .085, .029), (.66, .35, .072)))
            ovalo(ctx, x, y, rng.uniform(2, 5), rng.uniform(.7, 1.6), rng.uniform(-.6, .6), col)
            continue
        dx, h = rng.uniform(-6, 6), rng.uniform(8, 24)
        u, v = x+dx, y-h
        curva(ctx, [(x, y), (x, y-h*.6), (u, v+4), (u, v)], .9, (.148, .185, .052))
        if estacion == PRIMAVERA:
            color = (.87, .134, .047) if rng.random() < .58 else (.96, .83, .53)
            ovalo(ctx, u, v, rng.uniform(1.7, 3.4), 1.8, .25, color)
            ovalo(ctx, u, v+.5, .82, .63, 0, (.25, .15, .043))
        else:
            ovalo(ctx, u, v, .85, 2.3, dx*.08, (.51, .42, .29))
