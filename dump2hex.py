#!/usr/bin/env python3
"""TARA16 memory dump (CSV: address,hex,decimal) -> Logisim hex files for a 2-RAM, big-endian design.

  RAM1 = bytes at EVEN addresses (high byte of each 16-bit word)
  RAM2 = bytes at ODD  addresses (low  byte of each 16-bit word)
  Entry i of each RAM = word at byte address 2*i (RAM address = byte address >> 1).

Usage: python3 dump2hex.py memory_dump.csv [-p prime20] [-o outdir] [--swap]
  -> prime20_RAM1.hex, prime20_RAM2.hex   (default prefix = CSV file name)
  --swap exchanges RAM1/RAM2 if your RAM1 is the odd-address (low byte) RAM.
"""
import argparse, csv, os, sys

ap = argparse.ArgumentParser()
ap.add_argument("csv")
ap.add_argument("-p", "--prefix")
ap.add_argument("-o", "--outdir", default=".")
ap.add_argument("--swap", action="store_true")
a = ap.parse_args()

mem = {}
with open(a.csv, newline="") as f:
    for row in csv.reader(f):
        if len(row) < 2:
            continue
        try:
            addr = int(row[0].strip(), 0)
            val = int(row[1].strip(), 16)
        except ValueError:
            continue                      # header / junk line
        if not 0 <= val <= 0xFF:
            sys.exit(f"bad byte value at {row[0]}: {row[1]}")
        mem[addr] = val
if not mem:
    sys.exit("no data rows found")

depth = (max(mem) >> 1) + 1               # entries per RAM
even = [mem.get(2 * i, 0) for i in range(depth)]
odd = [mem.get(2 * i + 1, 0) for i in range(depth)]
r1, r2 = (odd, even) if a.swap else (even, odd)

prefix = a.prefix or os.path.splitext(os.path.basename(a.csv))[0]
os.makedirs(a.outdir, exist_ok=True)
for n, data in (("RAM1", r1), ("RAM2", r2)):
    path = os.path.join(a.outdir, f"{prefix}_{n}.hex")
    with open(path, "w") as f:
        f.write("v2.0 raw\n")
        for i in range(0, len(data), 8):
            f.write(" ".join(f"{b:02x}" for b in data[i:i + 8]) + "\n")
    print(f"wrote {path}  ({len(data)} entries x 8 bits)")
