import os
import re
import json

def load_config(config_path="configs/project.yaml"):
    """
    Loads project configuration YAML file.
    Uses PyYAML if available, or falls back to an internal parser.
    """
    try:
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    except ImportError:
        pass

    # Built-in lightweight fallback parser for configs/project.yaml
    cfg = {}
    with open(config_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    current_dict = cfg
    dict_stack = [(0, cfg)]

    for raw_line in lines:
        line = raw_line.split("#")[0].rstrip()
        if not line:
            continue
        indent = len(raw_line) - len(raw_line.lstrip())
        
        while dict_stack and indent < dict_stack[-1][0]:
            dict_stack.pop()
        current_dict = dict_stack[-1][1]

        if ":" in line:
            key, val = line.strip().split(":", 1)
            key = key.strip()
            val = val.strip()

            if val == "":
                new_dict = {}
                current_dict[key] = new_dict
                dict_stack.append((indent + 2, new_dict))
                continue

            # Parse scalars
            if val.lower() == "true":
                v = True
            elif val.lower() == "false":
                v = False
            elif val.startswith("[") and val.endswith("]"):
                items = val[1:-1].split(",")
                v = []
                for it in items:
                    it = it.strip()
                    try:
                        v.append(float(it) if "." in it else int(it))
                    except ValueError:
                        v.append(it)
            elif val.startswith("{") and val.endswith("}"):
                # inline dict: {yaw_deg: 180, half_width_deg: 35, nadir_pitch_deg: -60}
                items = val[1:-1].split(",")
                v = {}
                for it in items:
                    subk, subv = it.split(":")
                    subk = subk.strip()
                    subv = subv.strip()
                    try:
                        v[subk] = float(subv) if "." in subv else int(subv)
                    except ValueError:
                        v[subk] = subv
            else:
                try:
                    v = float(val) if "." in val else int(val)
                except ValueError:
                    v = val
            current_dict[key] = v

    return cfg
