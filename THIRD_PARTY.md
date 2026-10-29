# Third-Party Dependencies and Licenses

Namma Space adheres strictly to permissively licensed tools suitable for commercial and production deployment. The original Inria 3D Gaussian Splatting codebase (which carries a non-commercial research license) is explicitly excluded.

| Component / Library | Version / Target | License | Purpose in Pipeline | Upstream Reference |
| :--- | :--- | :--- | :--- | :--- |
| **COLMAP** | 3.9+ (CUDA) | BSD 3-Clause | Structure-from-Motion, camera pose estimation, feature extraction & matching | [colmap/colmap](https://github.com/colmap/colmap) |
| **gsplat** | 1.0+ | Apache 2.0 | CUDA-accelerated rasterization & training of Gaussian Splats | [nerfstudio-project/gsplat](https://github.com/nerfstudio-project/gsplat) |
| **Nerfstudio** | 1.1+ | Apache 2.0 | Modular NeRF/3DGS pipeline framework, splatfacto model | [nerfstudio-project/nerfstudio](https://github.com/nerfstudio-project/nerfstudio) |
| **OpenCV** (opencv-python) | 4.11.0.86 | Apache 2.0 | Equirectangular projection, remap, image QC, Laplacian sharpness, exposure | [opencv/opencv](https://github.com/opencv/opencv) |
| **NumPy** | 1.26.4 | BSD 3-Clause | Numerical computations, rotations, coordinate transforms | [numpy/numpy](https://github.com/numpy/numpy) |
| **SciPy** | 1.16.0 | BSD 3-Clause | Rotation representations (Rotation.from_euler), optimization | [scipy/scipy](https://github.com/scipy/scipy) |
| **Pillow** | 11.3.0 | HPND | Image ingestion, metadata extraction, contact sheets | [python-pillow/Pillow](https://github.com/python-pillow/Pillow) |
| **Trimesh** | 5.1.0 | MIT | Point cloud I/O, bounding box filtering, spatial queries | [mikedh/trimesh](https://github.com/mikedh/trimesh) |
| **PyTorch** | 2.1+ (CUDA) | BSD-style (Modified) | Deep learning framework, tensor compute, autograd | [pytorch/pytorch](https://github.com/pytorch/pytorch) |
| **LPIPS** | 0.1.4 | BSD 2-Clause | Learned Perceptual Image Patch Similarity evaluation metric | [richzhang/PerceptualSimilarity](https://github.com/richzhang/PerceptualSimilarity) |
| **Three.js** | r128+ | MIT | Web 3D rendering for Stage 8 orientation sanity check & mesh viewing | [mrdoob/three.js](https://github.com/mrdoob/three.js) |
| **@mkkellogg/gaussian-splats-3d** | 0.4.5 | MIT | Photorealistic WebGL 3D Gaussian Splatting continuous rasterizer | [mkkellogg/GaussianSplats3D](https://github.com/mkkellogg/GaussianSplats3D) |
| **Trimesh** | 5.1.0 | MIT | Point cloud I/O, Alpha Shape 3D mesh surface reconstruction, GLTF/GLB export | [mikedh/trimesh](https://github.com/mikedh/trimesh) |
