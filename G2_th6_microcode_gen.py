#!/usr/bin/env python3
"""TARA control ROM generator (TH5/TH6, Condition B).

ROM address (11 bits) = { Z, N, OPCODE[4:0], TSTATE[3:0] }  -> 2048 words x 29 bits.
Output: Logisim "v2.0 raw" hex file (8 hex digits/word, 8 words/line).
T-states are taken strictly from G2_control_words_trace.txt.
Usage: python3 G00_th6_microcode_gen.py [--group 00] [--th 6]
"""
import argparse, sys

# ---------------------------------------------------------------- fields
FIELDS = [  # (name, lsb, width)
    ("BUS_SOURCE", 0, 3), ("DECODER_EN", 3, 1), ("PC_WE", 4, 1), ("PC_RST", 5, 1),
    ("PC_LOAD", 6, 1), ("MAR_LOAD", 7, 1), ("MAR_RST", 8, 1), ("MDR_LOAD", 9, 1),
    ("MDR_RST", 10, 1), ("IR_LOAD", 11, 1), ("IR_RST", 12, 1), ("IMM_LOAD", 13, 1),
    ("IMM_RST", 14, 1), ("ACC_LOAD", 15, 1), ("ACC_RST", 16, 1), ("REG_WE", 17, 1),
    ("REGFILE_RST", 18, 1), ("MEM_WRITE", 19, 1), ("ADD_OR_ORI", 20, 1),
    ("BITM_CTRL", 21, 1), ("LIH_WE_LFT_SHF", 22, 1), ("STATUS_RST", 23, 1),
    ("STATUS_WE", 24, 1), ("STEP_RESET", 25, 1), ("HALT", 26, 1),
    ("RA_FORCE", 27, 1), ("RD_FORCE", 28, 1),
]
FLD = {n: (l, w) for n, l, w in FIELDS}
WORD_BITS = 29
BUS = {"PC": 0, "MDR": 1, "IMM": 2, "MEM": 3, "IR": 4, "RF_A": 5, "RF_B": 6, "ALU": 7}
BUS_NAME = {v: k for k, v in BUS.items()}


def pack(**kw):
    w = 0
    for n, v in kw.items():
        l, wd = FLD[n]
        assert 0 <= v < (1 << wd), n
        w |= v << l
    return w


def get(w, n):
    l, wd = FLD[n]
    return (w >> l) & ((1 << wd) - 1)


def step(spec):
    """'BUS FLAG FLAG...' ; bus '-' = no bus source (DECODER_EN=0)."""
    t = spec.split()
    kw = {}
    if t[0] != "-":
        kw["BUS_SOURCE"] = BUS[t[0]]
        kw["DECODER_EN"] = 1
    for f in t[1:]:
        assert f in FLD and f not in kw, f
        kw[f] = 1
    return pack(**kw)


# ---------------------------------------------------------------- microprogram
OPS = {"NOP": 0, "HLT": 1, "MOV": 2, "LIL": 3, "LIH": 4, "LDW": 5, "STW": 6, "LDB": 7,
       "STB": 8, "ADD": 9, "SUB": 10, "ADDI": 11, "AND": 13, "OR": 14, "XOR": 15,
       "NOT": 16, "SHL": 17, "SHR": 18, "SLT": 19, "BZ": 20, "BN": 21, "JMP": 22,
       "CALL": 23, "RET": 24, "PUSH": 25, "POP": 26}
UNDEFINED = [o for o in range(32) if o not in OPS.values()]  # 12, 27..31

FETCH = ["PC PC_WE MAR_LOAD", "MEM MDR_LOAD", "MEM MDR_LOAD", "MDR IR_LOAD"]  # T0-T3

RR = ["RF_A ACC_LOAD", "RF_B STATUS_WE", "ALU REG_WE STEP_RESET"]
LOAD = ["- IMM_LOAD", "IMM ACC_LOAD", "RF_A ADD_OR_ORI", "ALU MAR_LOAD", "MEM MDR_LOAD",
        "MEM MDR_LOAD", "MDR REG_WE STEP_RESET"]
STORE = ["- IMM_LOAD", "IMM ACC_LOAD", "RF_A ADD_OR_ORI", "ALU MAR_LOAD",
         "RF_B MDR_LOAD", "MDR MEM_WRITE STEP_RESET"]
SHIFT = ["RF_A IMM_LOAD ACC_LOAD", "IMM STATUS_WE", "ALU REG_WE STEP_RESET"]
BRANCH_PRE = ["RF_A ACC_LOAD", "- STATUS_WE", "-"]                      # T4-T6 (both Z/N)
BRANCH_TAKEN = ["PC IMM_LOAD ACC_LOAD", "IMM ADD_OR_ORI", "ALU PC_WE PC_LOAD STEP_RESET"]  # T7-T9
BRANCH_NOT_TAKEN = ["- STEP_RESET"]                                       # T7
JUMP = ["PC IMM_LOAD ACC_LOAD", "IMM ADD_OR_ORI", "ALU PC_WE PC_LOAD STEP_RESET"]

EXEC = {  # steps starting at T4
    "NOP": ["- STEP_RESET"],
    "HLT": ["- HALT"],
    "MOV": ["RF_A REG_WE STEP_RESET"],
    "LIL": ["- IMM_LOAD", "IMM REG_WE STEP_RESET"],
    "LIH": ["RF_A IMM_LOAD ACC_LOAD BITM_CTRL", "IMM", "- ADD_OR_ORI LIH_WE_LFT_SHF",
            "ALU REG_WE STEP_RESET"],
    "LDW": LOAD, "LDB": LOAD, "STW": STORE, "STB": STORE,
    "ADD": RR, "SUB": RR, "AND": RR, "OR": RR, "XOR": RR, "NOT": RR, "SLT": RR,
    "ADDI": ["RF_A IMM_LOAD ACC_LOAD", "IMM ADD_OR_ORI STATUS_WE", "ALU REG_WE STEP_RESET"],
    "SHL": SHIFT, "SHR": SHIFT,
    "JMP": JUMP,
    "CALL": ["PC IMM_LOAD ACC_LOAD REG_WE RD_FORCE", "IMM ADD_OR_ORI",
             "ALU PC_WE PC_LOAD STEP_RESET"],
    "RET": ["RF_A PC_WE PC_LOAD STEP_RESET RA_FORCE"],
    "PUSH": ["RF_A ACC_LOAD RA_FORCE RD_FORCE", "IMM ADD_OR_ORI",
             "ALU REG_WE RA_FORCE RD_FORCE", "RF_A MAR_LOAD RA_FORCE",
             "RF_A MEM_WRITE STEP_RESET"],
    "POP": ["RF_A MAR_LOAD RA_FORCE", "MEM REG_WE", "MEM REG_WE",
            "RF_A ACC_LOAD RA_FORCE RD_FORCE", "IMM ADD_OR_ORI",
            "ALU REG_WE RA_FORCE RD_FORCE STEP_RESET"],
}
COND = {"BZ": "Z", "BN": "N"}   # opcode -> relevant condition signal
SAFE = pack(STEP_RESET=1)       # default / safe word


def program(name, taken):
    """Word list T0.. for instruction `name`; `taken` = relevant condition (cond ops only)."""
    seq = list(FETCH)
    if name in COND:
        seq += BRANCH_PRE + (BRANCH_TAKEN if taken else BRANCH_NOT_TAKEN)
    else:
        seq += EXEC[name]
    return [step(s) for s in seq]


# ---------------------------------------------------------------- ROM build
def addr(z, n, op, t):
    return (z << 10) | (n << 9) | (op << 4) | t


def build():
    rom = [SAFE] * 2048
    for z in (0, 1):
        for n in (0, 1):
            for name, op in OPS.items():
                taken = {"BZ": z, "BN": n}.get(name, 0)
                for t, w in enumerate(program(name, taken)):
                    rom[addr(z, n, op, t)] = w
            # undefined opcodes: fetch is still executed (IR holds stale/undefined opcode
            # during T0-T3 of the next instruction), execution = step reset => acts as NOP.
            for op in UNDEFINED:
                for t, s in enumerate(FETCH):
                    rom[addr(z, n, op, t)] = step(s)
                rom[addr(z, n, op, 4)] = SAFE
    return rom


# ---------------------------------------------------------------- checks
def decode_bus(w):
    return BUS_NAME[get(w, "BUS_SOURCE")] if get(w, "DECODER_EN") else None


BUS_LOADED_WE = ["REG_WE", "MEM_WRITE", "MAR_LOAD", "MDR_LOAD", "IR_LOAD"]
STATE_BITS = ["PC_WE", "PC_LOAD", "MAR_LOAD", "MDR_LOAD", "IR_LOAD", "IMM_LOAD", "ACC_LOAD",
              "REG_WE", "MEM_WRITE", "STATUS_WE", "HALT", "BITM_CTRL", "LIH_WE_LFT_SHF"]


def run_checks(rom, log):
    ok = True

    def report(name, errs):
        nonlocal ok
        log(f"[{'PASS' if not errs else 'FAIL'}] {name}")
        for e in errs[:10]:
            log("       " + e)
        ok &= not errs

    # 1. at most one bus source (encoded field; also no stray select bits when decoder off)
    errs = []
    for a, w in enumerate(rom):
        if not get(w, "DECODER_EN") and get(w, "BUS_SOURCE"):
            errs.append(f"addr {a:03x}: BUS_SOURCE set while DECODER_EN=0")
        if get(w, "DECODER_EN") and get(w, "BUS_SOURCE") not in BUS_NAME:
            errs.append(f"addr {a:03x}: invalid bus select")
    for name in OPS:                                   # symbolic level: one bus name per step
        for s in (FETCH + EXEC.get(name, BRANCH_PRE + BRANCH_TAKEN + BRANCH_NOT_TAKEN)):
            if sum(tok in BUS or tok == "-" for tok in s.split()) != 1:
                errs.append(f"{name}: step '{s}' has !=1 bus source")
    report("no control word selects more than one bus source", errs)

    # 2. every implemented instruction reaches STEP_RESET or HALT (all condition values)
    errs = []
    for name, op in OPS.items():
        for z in (0, 1):
            for n in (0, 1):
                end = None
                for t in range(16):
                    w = rom[addr(z, n, op, t)]
                    if get(w, "STEP_RESET") or get(w, "HALT"):
                        end = t
                        break
                if end is None:
                    errs.append(f"{name} Z={z} N={n}: never terminates")
    report("every implemented instruction asserts STEP_RESET or HALT", errs)

    # 3. MEM_READ (derived: bus source MEM) and MEM_WRITE never together
    errs = [f"addr {a:03x}" for a, w in enumerate(rom)
            if decode_bus(w) == "MEM" and get(w, "MEM_WRITE")]
    report("MEM_READ (bus=MEM) and MEM_WRITE never asserted together", errs)

    # 4. write enables only with valid source data
    #    bus-loaded enables need DECODER_EN; PC_WE with PC_LOAD needs a bus source.
    #    IMM_LOAD/ACC_LOAD/STATUS_WE take data from IR / RF / ALU directly (not the bus).
    errs = []
    for a, w in enumerate(rom):
        for f in BUS_LOADED_WE:
            if get(w, f) and not get(w, "DECODER_EN"):
                errs.append(f"addr {a:03x}: {f} without bus source")
        if get(w, "PC_WE") and get(w, "PC_LOAD") and not get(w, "DECODER_EN"):
            errs.append(f"addr {a:03x}: PC load without bus source")
        if get(w, "MEM_WRITE") and decode_bus(w) not in ("MDR", "RF_A"):
            errs.append(f"addr {a:03x}: MEM_WRITE with bus={decode_bus(w)}")
        if get(w, "REG_WE") and decode_bus(w) not in ("IMM", "ALU", "MDR", "RF_A", "MEM", "PC"):
            errs.append(f"addr {a:03x}: REG_WE with bus={decode_bus(w)}")
    report("write-enables never asserted without valid source data", errs)

    # 5. conditional-branch words differ only in the relevant condition
    errs = []
    for name, cond in COND.items():
        op = OPS[name]
        for t in range(16):
            for rel in (0, 1):                         # irrelevant signal must not matter
                ws = {rom[addr(*((rel, i) if cond == "Z" else (i, rel)), op, t)] for i in (0, 1)}
                if len(ws) != 1:
                    errs.append(f"{name} T{t}: depends on irrelevant condition")
            a0 = addr(*((0, 0) if cond == "Z" else (0, 0)), op, t)
            w0 = rom[addr(0, 0, op, t)]
            w1 = rom[addr(1, 0, op, t)] if cond == "Z" else rom[addr(0, 1, op, t)]
            if t <= 6 and w0 != w1:
                errs.append(f"{name} T{t}: differs before condition is latched")
            if t >= 10 and w0 != w1:
                errs.append(f"{name} T{t}: differs after branch end")
    report("conditional-branch words differ only by the relevant condition", errs)

    # 6. undefined opcodes cannot modify architectural state
    errs = []
    fetch_words = [step(s) for s in FETCH]
    for op in UNDEFINED:
        for z in (0, 1):
            for n in (0, 1):
                for t in range(16):
                    w = rom[addr(z, n, op, t)]
                    if t < 4:
                        if w != fetch_words[t]:
                            errs.append(f"op {op} T{t}: not common fetch word")
                    elif w != SAFE:
                        errs.append(f"op {op} T{t}: not safe step-reset word")
    report("no undefined opcode can modify architectural state (acts as NOP)", errs)
    return ok


# ---------------------------------------------------------------- output
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="00")
    ap.add_argument("--th", default="6")
    ap.add_argument("--ldb-ir-rst", action="store_true",
                    help="workaround: also assert IR_RST at LDB's last state (clears stale LDB opcode)")
    ap.add_argument("--no-header", action="store_true", help="omit the 'v2.0 raw' header line")
    a = ap.parse_args()
    base = f"G{a.group}_th{a.th}" + ("_irrst" if a.ldb_ir_rst else "")
    if a.ldb_ir_rst:
        EXEC["LDB"] = LOAD[:-1] + [LOAD[-1] + " IR_RST"]
    lines = []

    def log(s):
        print(s)
        lines.append(s)

    rom = build()
    log(f"TARA control ROM: 2048 words x {WORD_BITS} bits, address = {{Z,N,OP[4:0],T[3:0]}}")
    log(f"Defined opcodes: {len(OPS)}; undefined (NOP policy): {UNDEFINED}")
    ok = run_checks(rom, log)
    assert all(w < (1 << WORD_BITS) for w in rom)
    hexfile = f"{base}_control_rom.hex"
    with open(hexfile, "w") as f:
        if not a.no_header:
            f.write("v2.0 raw\n")
        for i in range(0, 2048, 8):
            f.write(" ".join(f"{w:08x}" for w in rom[i:i + 8]) + "\n")
    log(f"Wrote {hexfile}")
    with open(f"{base}_gen_log.txt", "w") as f:
        f.write("\n".join(lines) + "\n")
    log("ALL CHECKS PASSED" if ok else "CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
