"""Disassemble a native handler in game_scarlett_master.exe by RVA (x64)."""
import struct
import sys
import capstone

EXE = r"D:\GameLauncher\GTAVI\Grand Theft Auto VI\game\game_scarlett_master.exe"


def sections(f):
    f.seek(0)
    dos = f.read(64)
    pe = struct.unpack_from("<I", dos, 0x3C)[0]
    f.seek(pe)
    hdr = f.read(24)
    magic = struct.unpack_from("<H", hdr, 0)[0]
    nsec = struct.unpack_from("<H", hdr, 2)[0]
    optsz = struct.unpack_from("<H", hdr, 16)[0]
    f.seek(pe + 24 + optsz)
    out = []
    for _ in range(nsec):
        s = f.read(40)
        name = s[:8].rstrip(b"\0").decode("ascii", "replace")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", s, 8)
        out.append((name, vaddr, vsize, rptr, rsize))
    return out


def rva2off(secs, rva):
    for name, vaddr, vsize, rptr, rsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rsize):
            return rptr + (rva - vaddr)
    return None


def main():
    rva = int(sys.argv[1], 16)
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    with open(EXE, "rb") as f:
        secs = sections(f)
        off = rva2off(secs, rva)
        if off is None:
            print("rva not in a section")
            return
        for s in secs:
            print("#", s[0], hex(s[1]), hex(s[2]), hex(s[3]), hex(s[4]))
        f.seek(off)
        code = f.read(count * 15)
    for i, ins in enumerate(md.disasm(code, rva)):
        print(f"{ins.address:012X}  {ins.mnemonic:8} {ins.op_str}")
        if i + 1 >= count:
            break


if __name__ == "__main__":
    main()
