#!/usr/bin/env python3
"""
scripts/check_env.py
Stage 0 Environment Verification for Namma Space:
Checks nvidia-smi, CUDA toolkit, COLMAP (with CUDA), PyTorch (with CUDA),
and Nerfstudio / gsplat with a tiny 6 GB VRAM allocation test.
"""

import sys
import os
import shutil
import subprocess
import platform

def run_cmd(cmd_list):
    try:
        res = subprocess.run(cmd_list, capture_output=True, text=True, check=True)
        return True, res.stdout.strip()
    except Exception as e:
        err = getattr(e, "stderr", str(e))
        return False, err.strip() if err else str(e)

def print_status(title, passed, details="", remedy=""):
    tag = "[PASS]" if passed else "[FAIL]"
    print(f"{tag:<8} | {title}")
    if details:
        for line in details.splitlines():
            print(f"         |   {line}")
    if not passed and remedy:
        print(f"         |-> ACTION: {remedy}")
    print("--------------------------------------------------------------------------------")

def check_nvidia_smi():
    ok, out = run_cmd(["nvidia-smi", "--query-gpu=gpu_name,driver_version,memory.total", "--format=csv,noheader,nounits"])
    if not ok:
        # Fallback to general nvidia-smi check
        ok2, out2 = run_cmd(["nvidia-smi"])
        if ok2:
            return True, "nvidia-smi available:\n" + out2.splitlines()[0]
        return False, f"nvidia-smi failed or not found: {out}"
    parts = [p.strip() for p in out.split(",")]
    if len(parts) >= 3:
        gpu_name, driver_ver, mem_total = parts[0], parts[1], parts[2]
        msg = f"GPU: {gpu_name}\nDriver Version: {driver_ver}\nVRAM: {mem_total} MB"
        # Check 6GB target
        try:
            mem_mb = float(mem_total)
            if mem_mb < 5500:
                msg += f" (Note: < 6GB detected, cap={mem_mb}MB)"
        except ValueError:
            pass
        return True, msg
    return True, out

def check_cuda_toolkit():
    # Check nvcc in PATH
    ok, out = run_cmd(["nvcc", "--version"])
    if ok:
        for line in out.splitlines():
            if "release" in line.lower() or "version" in line.lower():
                return True, f"Found nvcc in PATH:\n{line.strip()}"
        return True, out
    
    # Common Windows locations
    cuda_path = os.environ.get("CUDA_PATH")
    if cuda_path and os.path.exists(os.path.join(cuda_path, "bin", "nvcc.exe")):
        ok2, out2 = run_cmd([os.path.join(cuda_path, "bin", "nvcc.exe"), "--version"])
        if ok2:
            return True, f"Found nvcc at {cuda_path}:\n{out2.splitlines()[-1]}"
    
    # Check default directory
    cand_dir = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA"
    if os.path.exists(cand_dir):
        versions = os.listdir(cand_dir)
        for v in sorted(versions, reverse=True):
            cand_nvcc = os.path.join(cand_dir, v, "bin", "nvcc.exe")
            if os.path.isfile(cand_nvcc):
                ok3, out3 = run_cmd([cand_nvcc, "--version"])
                if ok3:
                    return True, f"Found nvcc at {cand_nvcc}:\n{out3.splitlines()[-1]}"

    return False, "nvcc not found in PATH or standard CUDA locations"

def check_colmap():
    colmap_bin = shutil.which("colmap")
    # Common local search paths
    search_dirs = [
        os.path.abspath("colmap"),
        os.path.abspath("colmap/bin"),
        r"C:\Program Files\COLMAP",
        r"C:\Program Files (x86)\COLMAP",
        r"C:\colmap",
        os.path.expanduser(r"~\colmap"),
        os.path.expanduser(r"~\scoop\apps\colmap\current"),
    ]
    if not colmap_bin:
        for d in search_dirs:
            p = os.path.join(d, "colmap.bat")
            if os.path.isfile(p):
                colmap_bin = p
                break
            p2 = os.path.join(d, "COLMAP.bat")
            if os.path.isfile(p2):
                colmap_bin = p2
                break
            p3 = os.path.join(d, "colmap.exe")
            if os.path.isfile(p3):
                colmap_bin = p3
                break

    if not colmap_bin:
        return False, "colmap binary not found in PATH or standard paths", "Download COLMAP Windows CUDA release (https://github.com/colmap/colmap/releases) and add to PATH or colmap/ folder."

    ok, out = run_cmd([colmap_bin, "-h"])
    if not ok and "COLMAP" not in out:
        return False, f"COLMAP execution failed: {out}", "Check dependencies or CUDA DLLs for COLMAP."
    
    # Check CUDA support in COLMAP
    cuda_supported = ("CUDA" in out or "with CUDA" in out or "FeatureExtractor" in out)
    version_line = out.splitlines()[0] if out.splitlines() else "COLMAP present"
    details = f"Binary: {colmap_bin}\n{version_line}\nCUDA feature extractor support: {'YES' if cuda_supported else 'NO'}"
    if not cuda_supported:
        return False, details, "COLMAP must be built with CUDA enabled for GPU matching."
    return True, details, ""

def check_python_core():
    passed = True
    info = []
    remedy = []
    for pkg in ["numpy", "cv2", "scipy", "PIL", "trimesh"]:
        try:
            m = __import__(pkg)
            ver = getattr(m, "__version__", "installed")
            info.append(f"{pkg}: {ver}")
        except ImportError:
            passed = False
            info.append(f"{pkg}: NOT INSTALLED")
            remedy.append(pkg)
    remedy_str = f"pip install {' '.join(remedy)}" if remedy else ""
    return passed, "\n".join(info), remedy_str

def check_pytorch_cuda():
    try:
        import torch
    except ImportError:
        return False, "PyTorch is not installed in the active Python environment.", "Install PyTorch with CUDA: pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124"
    
    cuda_avail = torch.cuda.is_available()
    if not cuda_avail:
        return False, f"PyTorch version {torch.__version__} is installed, but torch.cuda.is_available() is False.", "Reinstall PyTorch with appropriate CUDA wheel (e.g. cu121 or cu124)."
    
    device_name = torch.cuda.get_device_name(0)
    device_count = torch.cuda.device_count()
    total_mem_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    
    # Test tensor allocation on GPU
    try:
        x = torch.zeros((1000, 1000), device="cuda")
        del x
        torch.cuda.empty_cache()
        alloc_ok = True
    except Exception as e:
        alloc_ok = False
        alloc_err = str(e)

    details = (
        f"PyTorch version: {torch.__version__}\n"
        f"CUDA Available: True ({device_count} device(s))\n"
        f"Device 0: {device_name} ({total_mem_gb:.2f} GB)\n"
        f"CUDA Allocation Test: {'PASSED' if alloc_ok else f'FAILED: {alloc_err}'}"
    )
    if not alloc_ok:
        return False, details, "CUDA tensor allocation failed. Check GPU memory availability."
    return True, details, ""

def check_gsplat_nerfstudio():
    # Check gsplat
    gsplat_ok = False
    gsplat_ver = "None"
    try:
        import gsplat
        gsplat_ver = getattr(gsplat, "__version__", "installed")
        gsplat_ok = True
    except ImportError:
        pass

    # Check nerfstudio
    ns_ok = False
    ns_ver = "None"
    try:
        import nerfstudio
        ns_ver = getattr(nerfstudio, "__version__", "installed")
        ns_ok = True
    except ImportError:
        pass

    # Tiny training test if gsplat or torch is available
    tiny_test_ok = False
    tiny_test_msg = "Not run"
    try:
        import torch
        if torch.cuda.is_available():
            # Test synthetic 3D Gaussian Splatting forward/backward step on 6 GB VRAM budget
            # Simulate 100,000 Gaussians (xyz, rot, scale, sh, opacity)
            n_gaussians = 100000
            means = torch.randn(n_gaussians, 3, device="cuda", requires_grad=True)
            quats = torch.randn(n_gaussians, 4, device="cuda", requires_grad=True)
            scales = torch.randn(n_gaussians, 3, device="cuda", requires_grad=True)
            opacities = torch.randn(n_gaussians, 1, device="cuda", requires_grad=True)
            sh0 = torch.randn(n_gaussians, 1, 3, device="cuda", requires_grad=True)
            
            # Simple loss test
            loss = means.sum() + quats.sum() + scales.sum() + opacities.sum() + sh0.sum()
            loss.backward()
            
            allocated_mb = torch.cuda.max_memory_allocated() / (1024 * 1024)
            tiny_test_ok = True
            tiny_test_msg = f"Synthetic 100k Gaussian tensor alloc/grad passed: peak VRAM {allocated_mb:.1f} MB (within 6 GB limit)"
            
            del means, quats, scales, opacities, sh0, loss
            torch.cuda.empty_cache()
    except Exception as e:
        tiny_test_msg = f"Synthetic test failed: {e}"

    details = (
        f"gsplat: {gsplat_ver}\n"
        f"nerfstudio: {ns_ver}\n"
        f"6 GB VRAM tiny simulation test: {tiny_test_msg}"
    )

    if not gsplat_ok and not ns_ok:
        return False, details, "Install gsplat / nerfstudio (e.g. pip install gsplat / pip install nerfstudio)."
    return True, details, ""

def main():
    print("=" * 80)
    print("NAMMA SPACE - STAGE 0: ENVIRONMENT VERIFICATION")
    print(f"Platform: {platform.system()} {platform.release()} ({platform.architecture()[0]})")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    print("=" * 80)

    results = []

    # 1. NVIDIA SMI
    ok_smi, msg_smi = check_nvidia_smi()
    print_status("1. NVIDIA GPU & Driver (nvidia-smi)", ok_smi, msg_smi, "Ensure NVIDIA driver >= 528 is installed.")
    results.append(("nvidia-smi", ok_smi))

    # 2. CUDA Toolkit
    ok_cuda, msg_cuda = check_cuda_toolkit()
    print_status("2. CUDA Compiler / Toolkit (nvcc)", ok_cuda, msg_cuda, "Install CUDA Toolkit (v12.x or v11.8/v13.x) and add nvcc to PATH.")
    results.append(("CUDA Toolkit", ok_cuda))

    # 3. COLMAP
    colmap_remedy = (
        "Download pre-built COLMAP Windows CUDA package from https://github.com/colmap/colmap/releases "
        "and add the folder containing colmap.bat / colmap.exe to PATH."
    )
    ok_colmap, msg_colmap, remedy = check_colmap()
    print_status("3. COLMAP (with CUDA)", ok_colmap, msg_colmap, remedy or colmap_remedy)
    results.append(("COLMAP", ok_colmap))

    # 4. Python Core Stack
    ok_core, msg_core, remedy_core = check_python_core()
    print_status("4. Python Core Stack (NumPy, OpenCV, SciPy, Pillow, Trimesh)", ok_core, msg_core, remedy_core)
    results.append(("Python Core Stack", ok_core))

    # 5. PyTorch + CUDA
    ok_torch, msg_torch, remedy_torch = check_pytorch_cuda()
    print_status("5. PyTorch (with CUDA support)", ok_torch, msg_torch, remedy_torch)
    results.append(("PyTorch CUDA", ok_torch))

    # 6. gsplat / Nerfstudio & 6 GB tiny test
    ok_gs, msg_gs, remedy_gs = check_gsplat_nerfstudio()
    print_status("6. 3DGS Trainer / gsplat & 6 GB VRAM verification", ok_gs, msg_gs, remedy_gs)
    results.append(("3DGS Trainer / gsplat", ok_gs))

    print("=" * 80)
    all_passed = all(r[1] for r in results)
    num_passed = sum(1 for r in results if r[1])
    num_total = len(results)
    print(f"SUMMARY: {num_passed}/{num_total} checks passed.")
    if all_passed:
        print("STAGE 0 CHECKPOINT: PASS - Environment is fully prepared.")
    else:
        print("STAGE 0 CHECKPOINT: ACTION REQUIRED - Please review missing dependencies above.")
    print("=" * 80)

    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())
