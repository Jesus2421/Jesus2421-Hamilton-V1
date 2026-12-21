import sys
import platform

def check_python() -> None:
    print("\n[1/4] Python y sistema")
    print(f"  Python : {sys.version.split()[0]}")
    print(f"  Sistema: {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"  Ruta   : {sys.executable}")
