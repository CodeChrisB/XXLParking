# callers.py img RVA... : find E8/E9 rel32 and rip-relative refs (lea/mov) to function RVAs
import pefile,numpy as np,sys,bisect
pe=pefile.PE(sys.argv[1],fast_load=True); d=pe.__data__
pe.parse_data_directories([3]); E=sorted((e.struct.BeginAddress,e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION); B=[e[0] for e in E]
T=[int(x,16) for x in sys.argv[2:]]
for s in pe.sections:
    if not s.Characteristics&0x20000000: continue
    raw=np.frombuffer(bytes(d[s.PointerToRawData:s.PointerToRawData+s.SizeOfRawData]),np.uint8); n=len(raw)-4
    disp=(raw[:n].astype(np.int64)|raw[1:n+1].astype(np.int64)<<8|raw[2:n+2].astype(np.int64)<<16|raw[3:n+3].astype(np.int64)<<24)
    disp=np.where(disp>=1<<31,disp-(1<<32),disp); pos=np.arange(n,dtype=np.int64)+s.VirtualAddress
    t=pos+4+disp
    for tg in T:
        for p in np.nonzero(t==tg)[0]:
            r=int(pos[p]); k=bisect.bisect_right(B,r)-1; op=raw[p-1]; op2=raw[p-2]
            kind={0xE8:'call',0xE9:'jmp'}.get(int(op),'ref %02x%02x'%(op2,op))
            print('%08X -> %08X %s fn=%08X'%(r-1,tg,kind,E[k][0] if E[k][0]<=r<E[k][1] else 0))
