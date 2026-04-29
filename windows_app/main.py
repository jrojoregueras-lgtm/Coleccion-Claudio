import os, sys, warnings
warnings.filterwarnings("ignore")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if sys.platform == "win32":
    import subprocess
    _orig = subprocess.Popen.__init__
    def _patched(self, args, **kw):
        if "creationflags" not in kw:
            kw["creationflags"] = subprocess.CREATE_NO_WINDOW
        _orig(self, args, **kw)
    subprocess.Popen.__init__ = _patched

import customtkinter as ctk
from core.logger import setup_logger, get_logger, verificar_integridad_bd
from core.theme import get_tema, cargar_config
from core.database import Database
from core.sync_manager import SyncManager, BackupManager
from windows_app.views.main_window import MainWindow

DATA_DIR   = os.path.join(os.path.expanduser("~"), "Botellitas")
DB_PATH    = os.path.join(DATA_DIR, "botellitas.db")
FOTOS_PATH = os.path.join(DATA_DIR, "fotos")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")

for d in [DATA_DIR, FOTOS_PATH, BACKUP_DIR]:
    os.makedirs(d, exist_ok=True)

def main():
    setup_logger()
    log = get_logger()
    log.info("Iniciando Botellitas")

    # Verificar integridad BD
    if os.path.exists(DB_PATH):
        ok, msg = verificar_integridad_bd(DB_PATH)
        if not ok:
            log.error(f"BD dañada: {msg}")

    t = get_tema()
    ctk.set_appearance_mode(t["ctk_mode"])
    ctk.set_default_color_theme(t["ctk_color"])

    db         = Database(DB_PATH)
    sync_mgr   = SyncManager(db, FOTOS_PATH)
    backup_mgr = BackupManager(db, FOTOS_PATH, BACKUP_DIR)

    app = MainWindow(db=db, sync_mgr=sync_mgr, backup_mgr=backup_mgr, fotos_path=FOTOS_PATH)
    app.mainloop()

if __name__ == "__main__":
    main()
