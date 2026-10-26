#!/usr/bin/env python3
"""
scripts/pipeline.py
Central CLI driver for Namma Space stages:
- ingest   (Stage 1)
- crops    (Stage 2)
- sfm      (Stage 3)
- scale    (Stage 4)
- train    (Stage 5)
- cleanup  (Stage 6)
- export   (Stage 7)
- check    (Stage 8)
"""

import sys
import os
import time
import argparse

def main():
    parser = argparse.ArgumentParser(description="Namma Space Pipeline Runner")
    parser.add_argument("stage", choices=["ingest", "crops", "sfm", "scale", "train", "cleanup", "export", "check"],
                        help="Pipeline stage to execute")
    parser.add_argument("--room", type=str, default="living", help="Target room name (default: living)")
    parser.add_argument("--config", type=str, default="configs/project.yaml", help="Path to config")
    args = parser.parse_args()

    t0 = time.time()
    print(f"\n=======================================================")
    print(f" NAMMA SPACE PIPELINE: Stage '{args.stage}' on room '{args.room}'")
    print(f"=======================================================\n")

    if args.stage == "ingest":
        from stage1_qc import run_stage1_qc
        run_stage1_qc(args.room, args.config)
    elif args.stage == "crops":
        from stage2_crops import run_stage2_crops
        run_stage2_crops(args.room, args.config)
    elif args.stage == "sfm":
        from stage3_sfm import run_stage3_sfm
        run_stage3_sfm(args.room, args.config)
    elif args.stage == "scale":
        from stage4_scale import run_stage4_scale
        run_stage4_scale(args.room, args.config)
    elif args.stage == "train":
        from stage5_train import run_stage5_train
        run_stage5_train(args.room, args.config)
    elif args.stage == "cleanup":
        from stage6_cleanup import run_stage6_cleanup
        run_stage6_cleanup(args.room, args.config)
    elif args.stage == "export":
        from stage7_export import run_stage7_export
        run_stage7_export(args.room, args.config)
    elif args.stage == "check":
        from stage8_check import run_stage8_check
        run_stage8_check(args.room, args.config)

    dt = time.time() - t0
    print(f"\n[INFO] Stage '{args.stage}' completed in {dt:.2f} seconds.")

if __name__ == "__main__":
    main()
