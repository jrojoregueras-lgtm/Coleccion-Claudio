"""
Vista Estadísticas — gráficos de la colección con tkinter Canvas (sin matplotlib).
"""
import os, sys, math, colorsys
import customtkinter as ctk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from core.theme import get_tema

PALETA = ["#e94560","#0f3460","#4ade80","#fbbf24","#a78bfa","#38bdf8",
          "#fb923c","#f472b6","#34d399","#60a5fa","#facc15","#c084fc"]

def _pie_chart(canvas, datos, cx, cy, r, titulo):
    """Dibuja un gráfico circular en el canvas tkinter."""
    import tkinter as tk
    total = sum(v for _,v in datos)
    if total == 0:
        return
    angulo = -90.0
    for i,(label,val) in enumerate(datos[:12]):
        pct = val / total
        deg = pct * 360
        color = PALETA[i % len(PALETA)]
        canvas.create_arc(
            cx-r, cy-r, cx+r, cy+r,
            start=angulo, extent=deg,
            fill=color, outline="",
        )
        # Etiqueta radial si el sector es grande
        if pct > 0.05:
            mid_ang = math.radians(angulo + deg/2)
            lx = cx + (r*0.68) * math.cos(mid_ang)
            ly = cy + (r*0.68) * math.sin(mid_ang)
            canvas.create_text(lx, ly, text=f"{pct*100:.0f}%",
                               fill="white", font=("Segoe UI", 8, "bold"))
        angulo += deg
    canvas.create_text(cx, cy-r-14, text=titulo,
                       fill="white", font=("Segoe UI", 11, "bold"))

def _bar_chart(canvas, datos, x0, y0, ancho, alto, titulo, color_bar):
    """Dibuja un gráfico de barras horizontal."""
    import tkinter as tk
    if not datos:
        return
    maximo = max(v for _,v in datos)
    n = min(len(datos), 10)
    h_bar = max(18, (alto - 30) // n - 4)
    canvas.create_text(x0 + ancho//2, y0-14, text=titulo,
                       fill="white", font=("Segoe UI", 11, "bold"))
    for i,(label,val) in enumerate(datos[:n]):
        y = y0 + i*(h_bar+4)
        bar_w = int((val/maximo) * (ancho - 110)) if maximo else 0
        canvas.create_rectangle(x0+90, y, x0+90+bar_w, y+h_bar,
                                 fill=color_bar, outline="")
        canvas.create_text(x0+85, y+h_bar//2, text=label[:14],
                           fill="white", font=("Segoe UI", 9), anchor="e")
        canvas.create_text(x0+90+bar_w+4, y+h_bar//2, text=str(val),
                           fill="#aaa", font=("Segoe UI", 9), anchor="w")


class EstadisticasView(ctk.CTkFrame):
    def __init__(self, master, db, fotos_path, **kw):
        t = get_tema()
        super().__init__(master, corner_radius=0, fg_color=t["bg_principal"], **kw)
        self.db = db
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._build(t)

    def _build(self, t):
        ctk.CTkLabel(self, text="📊 Estadísticas de la colección",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=t["texto"]).grid(row=0, column=0, pady=(20,4), padx=24, sticky="w")

        scroll = ctk.CTkScrollableFrame(self, fg_color=t["bg_principal"])
        scroll.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        scroll.grid_columnconfigure(0, weight=1)

        botellas = self.db.listar_botellas()
        total    = len(botellas)

        # ── Tarjetas resumen ─────────────────────────────────────
        resumen = ctk.CTkFrame(scroll, fg_color="transparent")
        resumen.pack(fill="x", padx=24, pady=16)

        grads = [b["graduacion"] for b in botellas if b.get("graduacion")]
        precios = [b["precio"] for b in botellas if b.get("precio")]
        con_foto = sum(1 for b in botellas if b.get("foto_path") and
                       os.path.exists(b["foto_path"]))

        tarjetas = [
            ("🍾 Total botellas", str(total)),
            ("📷 Con foto",       f"{con_foto} ({int(con_foto/total*100) if total else 0}%)"),
            ("🌡️ Grad. media",   f"{sum(grads)/len(grads):.1f}%" if grads else "—"),
            ("💶 Precio medio",   f"{sum(precios)/len(precios):.2f}€" if precios else "—"),
            ("💶 Valor total",    f"{sum(precios):.2f}€" if precios else "—"),
        ]
        for titulo, valor in tarjetas:
            card = ctk.CTkFrame(resumen, fg_color=t["bg_card"],
                                corner_radius=10, border_color=t["borde"], border_width=1)
            card.pack(side="left", padx=6, ipadx=14, ipady=10)
            ctk.CTkLabel(card, text=titulo, font=ctk.CTkFont(size=11),
                         text_color=t["texto_sec"]).pack()
            ctk.CTkLabel(card, text=valor, font=ctk.CTkFont(size=20, weight="bold"),
                         text_color=t["acento"]).pack()

        # ── Gráficos canvas ──────────────────────────────────────
        import tkinter as tk
        bg = t["bg_card"]

        canvas = tk.Canvas(scroll, bg=bg, highlightthickness=0,
                           width=1100, height=560)
        canvas.pack(padx=24, pady=8, fill="x")

        # Conteos por campo
        def contar(campo):
            from collections import Counter
            c = Counter(b.get(campo) for b in botellas if b.get(campo))
            return sorted(c.items(), key=lambda x: -x[1])

        tipo_data    = contar("tipo_licor")
        pais_data    = contar("pais")
        destil_data  = contar("destileria")
        envase_data  = contar("tipo_envase")

        # Pie: tipo de licor
        _pie_chart(canvas, tipo_data, 160, 200, 130, "Por tipo de licor")
        # Pie: país
        _pie_chart(canvas, pais_data, 480, 200, 130, "Por país")
        # Barras: destilería top10
        _bar_chart(canvas, destil_data, 650, 40, 420, 260,
                   "Top destilerías", t["acento2"])
        # Barras: tipo envase
        _bar_chart(canvas, envase_data, 650, 320, 420, 220,
                   "Tipos de envase", t["acento"])

        # Leyenda tipo licor
        ly = 360
        for i,(label,val) in enumerate(tipo_data[:12]):
            col = PALETA[i % len(PALETA)]
            canvas.create_rectangle(30, ly, 46, ly+12, fill=col, outline="")
            canvas.create_text(50, ly+6, text=f"{label} ({val})",
                               fill="white", font=("Segoe UI",9), anchor="w")
            ly += 16
            if i == 5:
                ly = 360
                canvas.move("all",0,0)  # noop, las leyendas van a la derecha del 1er pie

        # Leyenda país (a la derecha del 2do pie)
        ly2 = 360
        for i,(label,val) in enumerate(pais_data[:12]):
            col = PALETA[i % len(PALETA)]
            canvas.create_rectangle(355, ly2, 371, ly2+12, fill=col, outline="")
            canvas.create_text(375, ly2+6, text=f"{label} ({val})",
                               fill="white", font=("Segoe UI",9), anchor="w")
            ly2 += 16

        # Histograma de graduaciones
        canvas2 = tk.Canvas(scroll, bg=bg, highlightthickness=0,
                            width=1100, height=200)
        canvas2.pack(padx=24, pady=(0,16), fill="x")
        if grads:
            from collections import Counter
            rangos = [f"{int(g//5)*5}-{int(g//5)*5+5}%" for g in grads]
            conteo = Counter(rangos)
            datos_hist = sorted(conteo.items(), key=lambda x: x[0])
            _bar_chart(canvas2, datos_hist, 20, 30, 580, 160,
                       "Distribución de graduaciones", "#4ade80")
        if precios:
            from collections import Counter
            rangos_p = [f"{int(p//20)*20}-{int(p//20)*20+20}€" for p in precios]
            conteo_p = Counter(rangos_p)
            datos_hp = sorted(conteo_p.items(), key=lambda x: float(x[0].split("-")[0]))
            _bar_chart(canvas2, datos_hp, 620, 30, 460, 160,
                       "Distribución de precios", t["aviso"])
