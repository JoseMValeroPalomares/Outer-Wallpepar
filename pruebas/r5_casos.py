"""Los casos de r5_iguales.py: cada pieza tocada en R5, pintada suelta (sirven con el código de antes y con el de ahora)."""


def todos(caso, c, rng, T0, NOCHE, v):
    import astro

    def estrellas():
        import estrellas_reales as er
        E = er.EstrellasReales(c, astro.lugar())
        for lim_sol, t in ((-30, NOCHE), (-30, NOCHE + 11), (-8, NOCHE + 3 * 3600)):
            yield E.sprites(t, lim_sol, None, tr=NOCHE)
        E.excluir = (c.W * 0.4, c.H * 0.3, 80.0)
        yield E.sprites(NOCHE + 4 * 3600, -30, dict(fase=0.6, alt=30), tr=NOCHE)
    caso("estrellas reales (b7)", estrellas)

    def notas():
        er_obj(c)
        import conocimiento
        import panel
        K = conocimiento.Conocimiento(c, {})
        for t in (NOCHE - 4 * 3600, NOCHE - 4 * 3600 + 21, NOCHE - 2 * 3600):
            c.t_cielo = t
            if K.firma is None:
                n, e = panel.notas()
                K.actualizar(n, e)
            yield K.sprites(t)
    caso("constelación de las notas (d8)", notas)

    for figura, t_c in (("Orión", NOCHE), ("Hexágono de invierno", NOCHE), ("Osa Mayor", NOCHE + 2 * 3600)):
        def viva(figura=figura, t_c=t_c):
            import constelacion_viva as cv_
            v.vivas = None
            c.t_cielo = t_c
            er_obj(c)
            cv_.Vivas(c, None, rng())
            d = cv_.Dibujo(c, rng(), T0, figura)
            assert d.ok, figura
            for e in (2.03, d.t_lineas + 0.31, d.t_lineas + 2.17, d.t_nombre + 0.6, d.t_nombre + 4, d.t_apagar + 1.4):
                yield d.sprites(T0 + e)
        caso(f"se dibuja {figura} (d7)", viva)


    import inspect
    import numpy as np

    def arboles(coef, luz, aviva):
        def pasos():
            import hierba_cerca
            import viento
            V = viento.Vivos(c)
            H = hierba_cerca.HierbaCerca(c, V)

            class Luz:
                pass
            lz = Luz()
            lz.coef, lz.sol = coef, None
            con_t = "t" in inspect.signature(V.sprites).parameters
            for i in range(12):
                t = T0 + i / 8
                cr, av = np.array(luz(i), np.float32), np.array(aviva(i), np.float32)
                V.actualizar(t, dict(viento_kmh=20, rachas_kmh=30), 3.0)
                extra = (t,) if con_t else ()
                yield V.sprites(coef, cr, av, 0.4, *extra) + H.sprites(lz, cr, 0.4, *extra)
        return pasos
    noche_ = {}
    dia_ = {"este": (0.1, 0.08, 0.06), "oeste": (0.3, 0.25, 0.18), "arriba": (0.5, 0.48, 0.42), "ambiente": (0.3, 0.33, 0.4)}
    caso("árboles con la gigante (c10)", arboles(noche_, lambda i: (0.2 + 0.02 * np.sin(i), 0.06 + 0.004 * np.sin(i), 0.03), lambda i: (0, 0, 0)))
    caso("árboles con un rayo de día (c10)", arboles(dia_, lambda i: np.array((0.8, 0.85, 1.0)) * (0.9 * (i % 4 == 1) + 0.2 * (i % 4 == 2)), lambda i: (0, 0, 0)))
    caso("árboles, hoguera avivada (c10)", arboles(noche_, lambda i: (0.01, 0.01, 0.015), lambda i: np.array((1.0, 0.6, 0.25)) * (0.5 + 0.1 * (i % 3))))
    caso("árboles con la supernova (c10)", arboles(noche_, lambda i: np.array((3.0, 3.2, 3.6)) * (1 - i / 12), lambda i: (0, 0, 0)))
    caso("árboles con luz quieta (c10)", arboles(dia_, lambda i: (0.02, 0.02, 0.03), lambda i: (0, 0, 0)))


    def evento(nombre, *instantes, semilla=5, prepara=None):
        def pasos():
            import fisica  # noqa: F401
            import cielo as cl
            ev = cl.EVENTOS[nombre](c, rng(semilla), T0 + 700)
            if prepara:
                prepara(ev)
            for e in instantes:
                yield ev.sprites(T0 + 700 + e)
        return pasos
    caso("cometa (d6)", evento("cometa", 20, 20.17, 21.6, 60))
    caso("CME (d3, d6)", evento("cme", 12, 40, 90, 120))
    for s_ in (1, 2, 3, 4):
        caso(f"CME semilla {s_} (R8)", evento("cme", 12, 40, 90, 170, semilla=s_))

    def en_la_estrella(nombre, *instantes, semilla=1):
        def pasos():
            import fisica  # noqa: F401
            import generate as g
            import cielo as cl
            ev = cl.EVENTOS[nombre](c, rng(semilla), T0 + 700)
            for e in instantes:
                t = T0 + 700 + e
                tc = t % g.SEGUNDOS_CICLO
                yield ev.sprites_estrella(c, t, c.radio(tc), c.color(tc))
        return pasos
    for s_ in (1, 2):
        caso(f"llamarada {s_} (R8)", en_la_estrella("llamarada", 0.5, 1, 1.1, 3, 8, 15, semilla=s_))
        caso(f"protuberancia {s_} (R8)", en_la_estrella("protuberancia", 5, 12, 20, semilla=s_))
    for s_ in (1, 2, 3, 4):
        caso(f"aurora {s_} (d5)", evento("aurora", 15, 40, 40.17, 75, semilla=s_))
    for s_ in (1, 2, 3):
        caso(f"bólido {s_} (b20)", evento("bolido", 0.8, 1.5, 2.2, 3, 5, semilla=s_))
        caso(f"fugaz {s_} (b20)", evento("fugaz", 0.1, 0.25, 0.4, semilla=s_))


    def estrella(*tcs):
        def pasos():
            for tc in tcs:
                V = c.vida
                R, col = V.radio(tc), V.color(tc)
                a, b = V.brillo(T0 + tc, tc, R, col)
                d, e = V.renacer(T0 + tc, tc)
                yield d + a + b + e + [V.disco_protoplanetario(tc)]
        return pasos
    caso("el glóbulo (b8)", estrella(12, 40, 40.125, 100, 150, 185))
    caso("el disco de polvo (b9)", estrella(160, 220, 220.125, 300, 400, 438))
    caso("los picos de la estrella (b10)", estrella(230, 500, 800, 1000))

    def gigante(*tcs, dia=0.0):  # (todo el sistema: el disco, los halos que laten, las órbitas y los planetas)
        def pasos():
            for tc in tcs:
                yield c.sprites(T0 + tc, (), cada_estrella=1.0, cada_planeta=2.0, atenuar=1 - 0.82 * dia, noche=1 - dia, dia=dia)
        return pasos
    caso("gigante que crece (R8)", gigante(961, 975, 1000, 1050, 1100))
    caso("gigante que late (R8)", gigante(*(1150 + i / 12 for i in range(6)), *(1225 + i / 12 for i in range(6))))
    caso("gigante, al final (R8)", gigante(1270, 1284, 1289, 1289.9))
    caso("gigante de día (R8)", gigante(1100, 1225, 1225.1, 1280, dia=1.0))

    def nubes():
        import avisos
        import mundo
        mu = mundo.Mundo(c, v.astro, avisos.config().get("mundo", {}), None)
        campo = 0.5 + 0.5 * np.sin(np.arange((c.W // 4 + 2) * (c.H // 4 + 2), dtype=np.float32) / 977)

        class Nubes:
            campos = True

            def tapa(self, X, Y):
                return campo[: len(X)]

            def cobertura(self):
                return 1.0
        mu.nubes_r, mu.f_dia = Nubes(), 0.0
        for n in (1, 3):
            yield mu.nubes_encendidas(T0, [("cielo", (0.9, 0.8, 0.5), 0.6, 900.0 * (i + 1), 300.0 + 80 * i) for i in range(n)])
    caso("nubes encendidas (b12)", nubes)


    def registro():
        import nubes
        N = nubes.Nubes(c)
        for e, cob, dia in ((0, 0.5, 0.0), (0.5, 0.5, 0.0), (2.2, 0.5, 0.4), (2.4, 0.0, 0.4)):
            yield N.sprites(T0 + e, cob, dia)
        N.sprites(T0 + 3, 0.5)
        N.soplar(T0 + 3)
        for e in (4.5, 6, 8):
            yield N.sprites(T0 + e, 0.5)
    caso("nubes del registro (c13)", registro)

    def constelaciones():
        import avisos
        er_obj(c).sprites(NOCHE, -30, None)
        ev = avisos.Constelaciones(c, rng(), T0)
        for e in (1.3, 6, 6.07, ev.t_tic + 1, ev.dur - 0.8):
            yield ev.sprites(T0 + e)
    caso("se encienden las constelaciones (d9)", constelaciones)

    def temporada(nochevieja):
        def pasos():
            import temporada as tm
            tp = tm.Temporada(c)
            for grupos in (tp._guirnalda("siempre"), tp._guirnalda("navidad"), tp._ramas(nochevieja)):
                import cielo as cl
                yield [cl.Sprite(x, y, a) for gr in grupos for x, y, a, _ in gr]
        return pasos
    caso("guirnalda y ramas (d11)", temporada(False))


def ultimos(caso, c, rng, T0, NOCHE, v):
    """Los bajos: farolillos (d16), la Tierra (d17), la onda (d18), la frase de las luciérnagas (d12), la Luna (b19)."""
    def farolillos():
        import avisos
        f = avisos.Farolillos(c)
        for i in range(8):
            yield f.sprites(T0 + 3.7 * i)
    caso("farolillos (d16)", farolillos)

    def tierra():
        import temporada_eventos  # noqa: F401 (antes: se importan en círculo)
        import dias_eventos
        e = dias_eventos.Tierra(c, rng(), T0)
        for s in (12, 25, 25.5, 42, 60, 74):
            yield e.sprites(T0 + s)
    caso("la Tierra (d17)", tierra)

    def onda():
        import guinos
        e = guinos.Onda(c, rng(), T0)
        for s in (0.5, 2, 5, 9, 14):
            yield e.sprites(T0 + s)
    caso("la onda (d18)", onda)

    def frase():
        import mensajes
        E = mensajes.Escritura(c, "Todavía estás a tiempo")
        E.en_curso = lambda t, *a: t  # (los segundos de la escritura, a mano)
        for s in (0.8, 3.0, 6.5, 9.0, 14.0, 17.0, 20.0):
            x = E.sprite(s, 0, 0, 1.0)
            yield [x] if x is not None else []
    caso("escriben las luciérnagas (d12)", frase)

    def luna():
        import astro
        import mundo
        A, L = astro.Astro(), mundo.Luna(c, {})
        for d in (0, 0.2, 3, 9, 14):
            yield L.sprites(A, NOCHE + d * 86400, 0.0)
    caso("la Luna (b19)", luna)


def er_obj(c):
    """Las estrellas reales de la escena, como las pone mundo.py."""
    if getattr(c, "estrellas_obj", None) is None:
        import astro
        import estrellas_reales as er
        c.estrellas_obj = er.EstrellasReales(c, astro.lugar())
    return c.estrellas_obj
