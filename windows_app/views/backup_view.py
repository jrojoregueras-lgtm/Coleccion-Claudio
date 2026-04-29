"""
Vista Copias de Seguridad.
"""

import threading
from tkinter import filedialog, messagebox
import customtkinter as ctk


class BackupView(ctk.CTkFrame):
    def __init__(self, master, backup_mgr, **kwargs):
        super().__init__(master, corner_radius=0, fg_color="transparent", **kwargs)
        self.backup_mgr = backup_mgr
        self.grid_columnconfigure(0, weight=1)
        self._build()
        self._refrescar_lista()

    def _build(self):
        ctk.CTkLabel(
            self, text="💾 Copias de seguridad",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color="white",
        ).pack(pady=(28, 6), padx=24, anchor="w")

        # Botones principales
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=24, pady=12)

        ctk.CTkButton(
            btn_frame, text="📦 Crear copia de seguridad",
            width=240, height=42,
            fg_color="#e94560", hover_color="#c73652",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._crear,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_frame, text="📂 Restaurar desde archivo…",
            width=220, height=42,
            fg_color="#0f3460", hover_color="#1a4a80",
            font=ctk.CTkFont(size=13),
            command=self._restaurar_externo,
        ).pack(side="left")

        # Estado
        self._lbl_estado = ctk.CTkLabel(
            self, text="", font=ctk.CTkFont(size=12), text_color="#4ade80"
        )
        self._lbl_estado.pack(padx=24, anchor="w")

        # Barra de progreso
        self._prog = ctk.CTkProgressBar(self, mode="indeterminate")
        self._prog.pack(fill="x", padx=24, pady=4)
        self._prog.stop()

        # Lista de backups existentes
        ctk.CTkLabel(
            self, text="Copias disponibles:",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#ccc",
        ).pack(padx=24, pady=(16, 4), anchor="w")

        self._lista_frame = ctk.CTkScrollableFrame(self, fg_color="#0d0d1a", height=380)
        self._lista_frame.pack(fill="both", expand=True, padx=24, pady=8)
        self._lista_frame.grid_columnconfigure((0, 1, 2), weight=1)

    def _refrescar_lista(self):
        for w in self._lista_frame.winfo_children():
            w.destroy()

        backups = self.backup_mgr.listar_backups()
        if not backups:
            ctk.CTkLabel(
                self._lista_frame, text="No hay copias de seguridad todavía.",
                text_color="#555",
            ).pack(pady=20)
            return

        # Cabecera
        for col, txt in enumerate(["Nombre", "Fecha", "Tamaño", "Acciones"]):
            ctk.CTkLabel(
                self._lista_frame, text=txt,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#888",
            ).grid(row=0, column=col, padx=8, pady=4, sticky="w")

        for i, b in enumerate(backups, 1):
            ctk.CTkLabel(
                self._lista_frame, text=b["nombre"],
                font=ctk.CTkFont(size=11), text_color="#ccc",
            ).grid(row=i, column=0, padx=8, pady=4, sticky="w")
            ctk.CTkLabel(
                self._lista_frame, text=b["fecha"],
                font=ctk.CTkFont(size=11), text_color="#aaa",
            ).grid(row=i, column=1, padx=8)
            ctk.CTkLabel(
                self._lista_frame, text=f"{b['tamanio_mb']} MB",
                font=ctk.CTkFont(size=11), text_color="#aaa",
            ).grid(row=i, column=2, padx=8)
            ctk.CTkButton(
                self._lista_frame, text="↩ Restaurar",
                width=100, height=26,
                fg_color="#6b2121", hover_color="#8b2e2e",
                font=ctk.CTkFont(size=11),
                command=lambda path=b["path"]: self._restaurar(path),
            ).grid(row=i, column=3, padx=8, pady=3)

    def _crear(self):
        self._prog.start()
        self._lbl_estado.configure(text="Creando backup…", text_color="#fbbf24")

        def _hilo():
            try:
                path = self.backup_mgr.crear_backup(
                    progreso_cb=lambda m: self.after(0, lambda msg=m: self._lbl_estado.configure(text=msg))
                )
                self.after(0, lambda: self._prog.stop())
                self.after(0, self._refrescar_lista)
                self.after(0, lambda: messagebox.showinfo(
                    "Backup creado", f"Copia de seguridad creada:\n{path}"
                ))
            except Exception as e:
                self.after(0, lambda: self._prog.stop())
                self.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=_hilo, daemon=True).start()

    def _restaurar(self, path: str):
        if not messagebox.askyesno(
            "Confirmar restauración",
            "¿Restaurar esta copia de seguridad?\n"
            "Los datos actuales serán reemplazados. Esta acción no se puede deshacer."
        ):
            return
        self._prog.start()
        self._lbl_estado.configure(text="Restaurando…", text_color="#fbbf24")

        def _hilo():
            try:
                self.backup_mgr.restaurar_backup(
                    path,
                    progreso_cb=lambda m: self.after(0, lambda msg=m: self._lbl_estado.configure(text=msg))
                )
                self.after(0, lambda: self._prog.stop())
                self.after(0, lambda: messagebox.showinfo("Restaurado", "Copia restaurada correctamente. Reinicia la app."))
            except Exception as e:
                self.after(0, lambda: self._prog.stop())
                self.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=_hilo, daemon=True).start()

    def _restaurar_externo(self):
        path = filedialog.askopenfilename(
            title="Seleccionar backup",
            filetypes=[("Backup Botellitas", "*.zip"), ("Todos", "*.*")]
        )
        if path:
            self._restaurar(path)
