#!/usr/bin/env python3
"""(P) ¿Hace esperar la capa al escritorio? Dos árboles del código con la tormenta, arrancados a la vez y alternados cada 4 s (parados con
SIGSTOP), y una sonda que pide un dibujo mínimo cada 7 ms, como el compositor a 144 Hz. Normal y con dos juegos de nubes fundiéndose. ~50 s.
  python3 pruebas/p_alterna.py ÁRBOL_DE_ANTES     (tomas sueltas no valen: lo que haga el escritorio en ese rato pesa más)"""
import os,sys,time,signal,subprocess
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); O=P+"/pruebas/salidas/alterna"
UNA = """import os,sys,signal,runpy
PRUEBA=os.environ['PRUEBA']
sys.path.insert(0,os.environ["OUTER_ARBOL"]+"/src")
import nubes_reales as nr
Q=[]; o=nr.NubesReales.__init__
def i(self,*a,**k): o(self,*a,**k); Q.append(self)
nr.NubesReales.__init__=i
signal.signal(signal.SIGUSR1,lambda *a:[setattr(q,"t_regen",-1e12) for q in Q])
runpy.run_path(PRUEBA,run_name="__main__")
"""
sys.path.insert(0,P+"/src")
import gi; gi.require_version("Gtk","4.0"); gi.require_version("Gdk","4.0")
from gi.repository import Gtk,Gdk
import gl
Gtk.init(); c=Gdk.Display.get_default().create_gl_context(); c.set_allowed_apis(Gdk.GLAPI.GL); c.realize(); c.make_current(); gl.cargar(); gl.Destino(64,64).activar()
def sonda(s):
    e=[]; fin=time.time()+s
    while time.time()<fin:
        a=time.perf_counter(); gl.glClearColor(.1,.2,.3,1); gl.glClear(0x4000); gl.glFinish(); e.append((time.perf_counter()-a)*1e3); time.sleep(.007)
    return e
pr={}
for n,a,x in (("antes",os.path.abspath(sys.argv[1]),"e1"),("ahora",P,"e2")):
    e=dict(os.environ,OUTER_ARBOL=a,PRUEBA=P+"/pruebas/n_aguante.py",XDG_STATE_HOME=f"{O}/{x}",LD_PRELOAD="/usr/lib/libgtk4-layer-shell.so")
    os.makedirs(f"{O}/{x}",exist_ok=True)
    pr[n]=subprocess.Popen([sys.executable,"-c",UNA,"11:40 01-05","95 85 40 35 250 lluvia=9 codigo=95 rachas=60","tirones","200"],env=e,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    time.sleep(16)
    for fase in ("normal","fundido"):
        if fase=="fundido":
            for p in pr.values(): p.send_signal(signal.SIGCONT); p.send_signal(signal.SIGUSR1)
            time.sleep(6)
        r={"antes":[],"ahora":[],"nadie":[]}
        for p in pr.values(): p.send_signal(signal.SIGSTOP)
        r["nadie"]+=sonda(1.5)
        for n in ("antes","ahora","ahora","antes"):
            pr[n].send_signal(signal.SIGCONT); time.sleep(.3); r[n]+=sonda(3.5); pr[n].send_signal(signal.SIGSTOP); time.sleep(.1)
        r["nadie"]+=sonda(1.5)
        for n,e in r.items():
            e.sort(); print(f"{fase:8} {n}: vivo {n=='nadie' or pr[n].poll() is None} · mediana {e[len(e)//2]:.1f} · p95 {e[int(len(e)*.95)]:.1f} · p99 {e[int(len(e)*.99)]:.1f} ms · más de 7 ms {sum(x>7 for x in e)/len(e)*100:.1f} %",flush=True)
finally:
    for p in pr.values(): p.kill()
