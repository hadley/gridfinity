import os
import subprocess
import re
import sys

SCAD_FILE = "gridfinity-extended-bins-simplified.scad"

def parse_boxes(path="boxes.md"):
    """Parse boxes.md, returning list of (grid_name, grid_w, grid_d, boxes) tuples."""
    grids = []
    current_name = None
    current_w = None
    current_d = None
    current_boxes = []

    with open(path) as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("%"):
                continue
            # Match grid header like "# Top (4.5 x 11.5)"
            header = re.match(r"^#\s+(.+?)\s*\(([\d.]+)\s*x\s*([\d.]+)\)", line)
            if header:
                if current_name is not None:
                    grids.append((current_name, current_w, current_d, current_boxes))
                current_name = header.group(1)
                current_w = float(header.group(2))
                current_d = float(header.group(3))
                current_boxes = []
                continue
            # Match box size like "4.5 x 2.5"
            box = re.match(r"^([\d.]+)\s*x\s*([\d.]+)$", line)
            if box:
                current_boxes.append((float(box.group(1)), float(box.group(2))))
                continue
            sys.exit(f"ERROR: {path}:{lineno}: unrecognized line: {line}")

    if current_name is not None:
        grids.append((current_name, current_w, current_d, current_boxes))

    return grids

def fmt(v):
    return str(int(v)) if v == int(v) else str(v)

def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")

def check_sizes(grids):
    """Verify that boxes in each grid sum to the grid's total area."""
    ok = True
    for name, grid_w, grid_d, boxes in grids:
        expected = grid_w * grid_d
        actual = sum(w * d for w, d in boxes)
        if abs(actual - expected) > 0.001:
            print(f"ERROR: {name} grid area is {fmt(expected)} but boxes sum to {fmt(actual)}")
            ok = False
        else:
            print(f"OK: {name} grid ({fmt(grid_w)} x {fmt(grid_d)} = {fmt(expected)}) matches box total")
    return ok

grids = parse_boxes()

if not check_sizes(grids):
    sys.exit(1)

os.makedirs("bins", exist_ok=True)

# Render all boxes
n_total = sum(len(boxes) for _, _, _, boxes in grids)
n = 0
for grid_name, _, _, boxes in grids:
    slug = slugify(grid_name)
    for j, (width, depth) in enumerate(boxes, 1):
        n += 1
        outfile = f"bins/{slug}-{j:02d}-{fmt(width)}x{fmt(depth)}.stl"
        pad = len(str(n_total))
        print(f"Rendering {n:>{pad}}/{n_total}: {outfile}")

    result = subprocess.run([
        "openscad",
        "-o", outfile,
        "-D", f"width=[{width}, 0]",
        "-D", f"depth=[{depth}, 0]",
        "-D", 'label_style="disabled"',
        "-D", "enable_magnets=false",
        SCAD_FILE,
    ], capture_output=True, text=True)
    # Show stderr but filter out deprecation warnings (in gray)
    for line in result.stderr.splitlines():
        if "DEPRECATED" not in line:
            print(f"\033[90m{line}\033[0m", file=sys.stderr)
    if result.returncode != 0:
        sys.exit(result.returncode)

print("Done!")
