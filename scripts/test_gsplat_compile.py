import os
import sys

# Configure environment before importing gsplat/torch
os.environ["TORCH_CUDA_ARCH_LIST"] = "8.9"
os.environ["NVCC_PREPEND_FLAGS"] = "-DCCCL_IGNORE_MSVC_TRADITIONAL_PREPROCESSOR_WARNING -Xcompiler /Zc:preprocessor"
os.environ["MAX_JOBS"] = "4"

print("Testing gsplat JIT compile...")
import torch
from gsplat.rendering import rasterization

N = 100
means = torch.randn(N, 3, device='cuda')
quats = torch.randn(N, 4, device='cuda')
quats = quats / quats.norm(dim=-1, keepdim=True)
scales = torch.rand(N, 3, device='cuda') * 0.1
opacities = torch.rand(N, device='cuda')
colors = torch.rand(N, 3, device='cuda')
viewmat = torch.eye(4, device='cuda').unsqueeze(0)
K = torch.tensor([[500., 0., 250.], [0., 500., 250.], [0., 0., 1.]], device='cuda').unsqueeze(0)

rendered, alphas, meta = rasterization(means, quats, scales, opacities, colors, viewmat, K, 500, 500)
print("Rasterization test succeeded! Rendered shape:", rendered.shape)
