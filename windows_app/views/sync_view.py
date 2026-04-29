"""
Vista Sincronización USB.
"""

import threading
import customtkinter as ctk
from tkinter import messagebox


class SyncView(ctk.CTkFrame):
    def __init__(self, master, sync_mgr, **kwargs):
        super().__init__(master, corner_radius=0, fg_color="transparent", **kwargs)
        self.sync_mgr = sync_mgr
        self._sincronizando = False
        self._build()
        self._actualizar_estado()

    def _build(self):
        ctk.CTkLabel(
            self, text="🔄 Sincronización USB",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="white",
        ).pack(pady=(28, 6), padx=24, anchor="w")

        ctk.CTkLabel(
            self,
            text="Conecta tu móvil Android al ordenador por cable USB antes de sincronizar.\n"
                 "Asegúrate de que la depuración USB esté activada en el móvil.",
            font=ctk.CTkFont(size=12),
            text_color="#aaa",
            justify="left",
        ).pack(padx=24, anchor="w")

        # Estado dispositivo
        estado_frame = ctk.CTkFrame(self, fg_color="#16213e", corner_radius=10)
        estado_frame.pack(fill="x", padx=24, pady=20)

        ctk.CTkLabel(estado_frame, text="Estado del dispositivo:",
                     font=ctk.CTkFont(size=12), text_color="#ccc").pack(side="left", padx=16, pady=12)
        self._lbl_estado = ctk.CTkLabel(
            estado_frame, text="Comprobando…",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#fbbf24",
        )
        self._lbl_estado.pack(side="left", padx=8)

        ctk.CTkButton(
            estado_frame, text="🔄 Comprobar", width=130, height=30,
            command=self._actualizar_estado,
        ).pack(side="right", padx=16, pady=12)

        # Información de sync
        info_frame = ctk.CTkFrame(self, fg_color="#16213e", corner_radius=10)
        info_frame.pack(fill="x", padx=24, pady=4)

        for texto in [
            "✔ Sincronización bidireccional completa (base de datos + fotos)",
            "✔ Resolución de conflictos automática (gana el más reciente)",
            "✔ Las fotos nuevas de Android se descargan al PC",
            "✔ Proceso seguro — no modifica datos sin verificación",
        ]:
            ctk.CTkLabel(info_frame, text=texto, font=ctk.CTkFont(size=11),
                         text_color="#888").pack(anchor="w", padx=16, pady=3)

        # Botón principal
        self._btn_sync = ctk.CTkButton(
            self, text="▶  Iniciar sincronización",
            width=240, height=48,
            fg_color="#e94560", hover_color="#c73652",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._sincronizar,
            state="disabled",
        )
        self._btn_sync.pack(pady=20)

        # Barra de progreso
        self._prog = ctk.CTkProgressBar(self, mode="indeterminate")
        self._prog.pack(fill="x", padx=24)
        self._prog.stop()

        # Log
        self._log = ctk.CTkTextbox(self, height=260, font=ctk.CTkFont(family="Courier", size=11))
        self._log.pack(fill="x", padx=24, pady=12)
        self._log.configure(state="disabled")

    def _actualizar_estado(self):
        conectado = self.sync_mgr.dispositivo_conectado()
        if conectado:
            self._lbl_estado.configure(text="📱 Android conectado", text_color="#4ade80")
            self._btn_sync.configure(state="normal")
        else:
            self._lbl_estado.configure(text="📵 Sin dispositivo", text_color="#f87171")
            self._btn_sync.configure(state="disabled")

    def _log_msg(self, msg: str):
        self._log.configure(state="normal")
        self._log.insert("end", msg + "\n")
        self._log.see("end")
        self._log.configure(state="disabled")

    def _sincronizar(self):
        if self._sincronizando:
            return
        if not self.sync_mgr.dispositivo_conectado():
            messagebox.showwarning("Sin dispositivo", "No hay ningún Android conectado por USB.")
            return

        self._sincronizando = True
        self._btn_sync.configure(state="disabled", text="Sincronizando…")
        self._prog.start()
        self._log.configure(state="normal")
        self._log.delete("1.0", "end")
        self._log.configure(state="disabled")
        self._log_msg("Iniciando sincronización…")

        def _hilo():
            stats = self.sync_mgr.sincronizar(
                progreso_cb=lambda msg: self.after(0, lambda m=msg: self._log_msg(m))
            )
            self.after(0, lambda s=stats: self._sync_terminada(s))

        threading.Thread(target=_hilo, daemon=True).start()

    def _sync_terminada(self, stats: dict):
        self._prog.stop()
        self._sincronizando = False
        self._btn_sync.configure(state="normal", text="▶  Iniciar sincronización")

        errores = stats.get("errores", [])
        self._log_msg(
            f"\n{'✅' if not errores else '⚠️'} Sincronización finalizada:\n"
            f"   Enviadas al Android:   {stats.get('enviadas_a_android', 0)}\n"
            f"   Recibidas de Android:  {stats.get('recibidas_de_android', 0)}\n"
            f"   Fotos enviadas:        {stats.get('fotos_enviadas', 0)}\n"
            f"   Fotos recibidas:       {stats.get('fotos_recibidas', 0)}\n"
        )
        if errores:
            for e in errores:
                self._log_msg(f"   ⚠ {e}")

        titulo = "Sincronización completada" if not errores else "Sincronización con advertencias"
        messagebox.showinfo(titulo, "El proceso de sincronización ha finalizado.\nRevisa el log para más detalles.")
