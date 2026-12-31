#!/usr/bin/env python3
"""Las franjas con las que el viento dobla los árboles (Capa._dibujar): cuánto cuesta cada forma de dárselas a GTK y cuánto se aparta del
doblado exacto, con un bosque inventado. «hoy» es como se hacía hasta el 2026-12-13; «alineado», como se hace ahora; «trozos» (una
textura por franja) cuesta aún menos, pero deja rayitas entre franjas. Lupa en pruebas/salidas/franjas.png.
  LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so XDG_STATE_HOME=<temporal> python3 pruebas/franjas.py"""
import sys,time,math
import numpy as np
from pathlib import Path
RAIZ=Path(__file__).resolve().parent.parent; sys.path[:0]=[str(RAIZ/"src"),str(RAIZ/"pruebas")]
import gi
gi.require_version("Gtk","4.0"); gi.require_version("Gdk","4.0"); gi.require_version("Gsk","4.0")
from gi.repository import Gdk,Graphene,Gsk,Gtk
from toqueteo_util import descargar
Gtk.init()
R=Gsk.VulkanRenderer.new(); R.realize_for_display(Gdk.Display.get_default())
Z=Graphene.Rect().init(0,0,1920,1080)
import cielo_vivo as cv
rng=np.random.default_rng(0)
def arbol(w,h):
    a=np.zeros((h,w,4),np.float32); y,x=np.mgrid[:h,:w]
    m=(np.sin(x/7)*np.sin(y/9)>0.2)|(abs(x-w/2)<6); a[m]=(0.3,0.5,0.2,1); a[...,:3]*=(0.5+0.5*y/h)[...,None]; return a
arbs=[(rng.uniform(0,1700),rng.uniform(300,700),arbol(200,300)) for _ in range(20)]
texs=[cv.textura(a) for *_,a in arbs]
sub=[[cv.textura(np.ascontiguousarray(a[max(0,i):j])) for i,j in zip(range(0,300,38),[*range(38,300,38),300])] for *_,a in arbs]
r=lambda *v: Graphene.Rect().init(*v)
def bandas(h,t,k):
    ys=[*range(0,h,38),h]; d=lambda y: 9*math.sin(t*2+k)*((h-y)/h)**1.5
    return [(a,b,d(a),d(b)) for a,b in zip(ys,ys[1:])]
def cizalla(s,b,c): s.transform(Gsk.Transform.new().matrix(Graphene.Matrix().init_from_2d(1,0,b,1,c,0)))
def dibuja(s,modo,t,esc=1/1.17):
    s.scale(esc,esc)
    for k,((x,y,a),tex) in enumerate(zip(arbs,texs)):
        h,w=a.shape[:2]
        for i,(ya,yb,da,db) in enumerate(bandas(h,t,k)):
            b=(db-da)/(yb-ya); m=max(abs(da),abs(db))+2
            if modo=="alineado":
                A_,B_=round((y+ya)*esc),round((y+yb)*esc)
                if B_<=A_: continue
                s.push_clip(r(x-m,A_/esc,w+2*m,(B_-A_)/esc)); s.save(); cizalla(s,b,da-b*(y+ya)); s.append_texture(tex,r(x,y,w,h)); s.restore(); s.pop(); continue
            if modo in("hoy","simple","sin_recorte"):
                if modo!="sin_recorte": s.push_clip(r(x-m,y+ya,w+2*m,yb-ya))
                s.save(); cizalla(s,b,da-b*(y+ya))
                (s.append_scaled_texture(tex,Gsk.ScalingFilter.LINEAR,r(x,y,w,h)) if modo=="hoy" else s.append_texture(tex,r(x,y,w,h)))
                s.restore()
                if modo!="sin_recorte": s.pop()
            elif modo=="trozos":
                s.save(); cizalla(s,b,da-b*(y+ya)); s.append_texture(sub[k][i],r(x,y+ya,w,yb-ya)); s.restore()
            elif modo=="sin_cizalla":
                s.push_clip(r(x-m,y+ya,w+2*m,yb-ya)); s.append_texture(tex,r(x+da,y,w,h)); s.pop()
            elif modo=="nada": s.append_texture(sub[k][i],r(x+da,y+ya,w,yb-ya))

for modo in ("hoy","hoy","simple","alineado","trozos"):
    c=v=0
    for n in range(60):
        a=time.thread_time(); p=time.process_time()
        s=Gtk.Snapshot(); dibuja(s,modo,n/20,1/1.5814); nodo=s.to_node(); b=time.thread_time()
        tx=R.render_texture(nodo,Z)
        c+=b-a; v+=time.process_time()-p-(b-a); time.sleep(0.01)
    print(f"{modo:12} nodos {c/60*1000:5.2f} ms · pintar {v/60*1000:5.2f} ms",flush=True)

from PIL import Image
def exacta(t,esc=1/1.17,S=3):
    """cada pixel: de que punto de la textura viene (interpolada), sin franjas de GTK de por medio"""
    H,W=1080,1920; out=np.zeros((H,W,4),np.float32)
    for k,(x,y,a) in enumerate(arbs):
        h,w=a.shape[:2]; y0,y1=int(y*esc)-1,int((y+h)*esc)+2; x0,x1=max(0,int((x-12)*esc)),min(W,int((x+w+12)*esc)+2)
        y0=max(0,y0); y1=min(H,y1)
        yy,xx=np.mgrid[y0:y1,x0:x1].astype(np.float32); ye=(yy+.5)/esc-y; xe=(xx+.5)/esc-x
        dx=np.zeros_like(ye)
        for ya,yb,da,db in bandas(h,t,k):
            m=(ye>=ya)&(ye<yb); dx[m]=(da+(db-da)*(ye[m]-ya)/(yb-ya))
        u,v=xe-dx-.5,ye-.5; iu,iv=np.floor(u).astype(int),np.floor(v).astype(int); fu,fv=(u-iu)[...,None],(v-iv)[...,None]
        A=np.zeros((h+2,w+2,4),np.float32); A[1:-1,1:-1]=a
        g=lambda i,j: A[np.clip(i+1,0,h+1),np.clip(j+1,0,w+1)]
        c=(g(iv,iu)*(1-fu)+g(iv,iu+1)*fu)*(1-fv)+(g(iv+1,iu)*(1-fu)+g(iv+1,iu+1)*fu)*fv
        out[y0:y1,x0:x1]=c+out[y0:y1,x0:x1]*(1-c[...,3:])
    return out
ims={}
for esc in (1.0,1/1.5814):
    ex=exacta(1.3,esc); ims[esc]=[ex]
    for modo in ("hoy","simple","alineado"):
        s=Gtk.Snapshot(); dibuja(s,modo,1.3,esc); im=descargar(R.render_texture(s.to_node(),Z)); ims[esc].append(im)
        d=np.abs(im-ex)[...,:3]*255; m=ex[...,3]>0
        print(f"escala {esc:.2f} · {modo:8} frente a la exacta: media {d[m].mean():.2f} · p99 {np.percentile(d[m],99):.0f} · máx {d.max():.0f}",flush=True)
x,y,_=arbs[2]; filas=[]
for esc,l in ims.items():
    q=lambda im: np.asarray(Image.fromarray((np.clip(im[int(y*esc)+20:int(y*esc)+120,int(x*esc)+20:int(x*esc)+140,:3]*1.6,0,1)*255).astype(np.uint8)).resize((480,400),0))
    filas.append(np.concatenate([q(i) for i in l],1))
Image.fromarray(np.concatenate(filas)).save(RAIZ/"pruebas"/"salidas"/"franjas.png")
import os; os._exit(0)
