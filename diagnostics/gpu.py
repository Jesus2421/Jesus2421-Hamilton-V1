
import time

def check_torch_cuda() -> None:
    print("\n[2/4] PyTorch y CUDA")
    try:
        import torch  # type: ignore
    except ImportError:
        print("  PyTorch no está instalado en este entorno de Python.")
        print("  La conversación con Ollama puede funcionar igualmente.")
        return

    print(f"  PyTorch instalado : {torch.__version__}")
    cuda_build = getattr(getattr(torch, "version", None), "cuda", None)
    print(f"  CUDA compilado    : {cuda_build}")
    cuda_ok = torch.cuda.is_available()
    print(f"  CUDA disponible   : {cuda_ok}")

    if not cuda_ok:
        print("  No se detecta CUDA desde PyTorch. Revisa la instalación si esperabas usarlo.")
        return

    try:
        device_index = torch.cuda.current_device()
        props = torch.cuda.get_device_properties(device_index)
        total_gib = props.total_memory / (1024 ** 3)
        free_bytes, total_bytes = torch.cuda.mem_get_info(device_index)
        print(f"  GPU               : {props.name}")
        print(f"  VRAM total        : {total_gib:.2f} GiB")
        print(f"  VRAM libre        : {free_bytes / (1024 ** 3):.2f} GiB")
        print(f"  Compute capability: {props.major}.{props.minor}")

        # Prueba breve de cálculo en GPU. No es un benchmark de IA ni de inferencia.
        size = 1024
        start = time.perf_counter()
        a = torch.randn((size, size), device=f"cuda:{device_index}")
        b = torch.randn((size, size), device=f"cuda:{device_index}")
        c = a @ b
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        print(f"  Prueba tensor     : OK ({size}x{size}, {elapsed:.3f} s)")
        print(f"  Comprobación      : resultado finito = {bool(torch.isfinite(c).all().item())}")
        del a, b, c
        torch.cuda.empty_cache()
    except Exception as exc:
        print(f"  Error al consultar/probar la GPU: {type(exc).__name__}: {exc}")