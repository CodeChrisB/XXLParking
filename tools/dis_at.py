# dis_at.py img START_RVA LEN : linear disasm of a raw range
import pefile,capstone,sys
pe=pefile.PE(sys.argv[1],fast_load=True); d=pe.__data__; r=int(sys.argv[2],16); n=int(sys.argv[3],16)
o=pe.get_offset_from_rva(r)
for i in capstone.Cs(3,capstone.CS_MODE_64).disasm(bytes(d[o:o+n]),r): print(hex(i.address)[2:],i.mnemonic,i.op_str)
