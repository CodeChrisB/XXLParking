# find rip-relative refs into [LO,HI) in executable sections; prints rva, target, function start (from .pdata)
import pefile,numpy as np,sys,bisect,capstone
img=sys.argv[1]; LO=int(sys.argv[2],16); HI=int(sys.argv[3],16)
pe=pefile.PE(img,fast_load=True); d=pe.__data__
pe.parse_data_directories([3]); E=sorted((e.struct.BeginAddress,e.struct.EndAddress) for e in pe.DIRECTORY_ENTRY_EXCEPTION); B=[e[0] for e in E]
md=capstone.Cs(3,capstone.CS_MODE_64); md.detail=True
def func(r):
    k=bisect.bisect_right(B,r)-1
    return E[k][0] if k>=0 and E[k][0]<=r<E[k][1] else None
hits=set()
for s in pe.sections:
    if not s.Characteristics&0x20000000: continue
    raw=np.frombuffer(bytes(d[s.PointerToRawData:s.PointerToRawData+s.SizeOfRawData]),np.uint8)
    n=len(raw)-4
    disp=(raw[:n].astype(np.int64)|raw[1:n+1].astype(np.int64)<<8|raw[2:n+2].astype(np.int64)<<16|raw[3:n+3].astype(np.int64)<<24)
    disp=np.where(disp>=1<<31,disp-(1<<32),disp)
    pos=np.arange(n,dtype=np.int64)+s.VirtualAddress
    for extra in (0,1,2,4):
        t=pos+4+extra+disp
        for p in np.nonzero((t>=LO)&(t<HI))[0]: hits.add(int(pos[p]))
# confirm by disassembling from function start
out=set()
for h in sorted(hits):
    f=func(h)
    if f is None:  # leaf without .pdata: try instruction starts just before the disp
        for st in range(h-1,h-12,-1):
            o=pe.get_offset_from_rva(st); ins=list(md.disasm(bytes(d[o:o+16]),st,1))
            if ins and ins[0].address+ins[0].size>h+3 and 'rip' in ins[0].op_str:
                i=ins[0]; t=i.address+i.size+[op.mem.disp for op in i.operands if op.type==3][0]
                if LO<=t<HI: out.add((i.address,-1,t,i.mnemonic+' '+i.op_str)); break
        continue
    o=pe.get_offset_from_rva(f); e=E[bisect.bisect_right(B,h)-1][1]
    for i in md.disasm(bytes(d[o:o+(e-f)]),f):
        if i.address<=h<i.address+i.size:
            if 'rip' in i.op_str:
                for op in i.operands:
                    if op.type==3 and op.mem.base==capstone.x86.X86_REG_RIP:
                        t=i.address+i.size+op.mem.disp
                        if LO<=t<HI: out.add((i.address,f,t,i.mnemonic+' '+i.op_str))
            break
for a,f,t,s in sorted(out,key=lambda x:(x[2],x[0])): print('%08X fn=%08X tgt=%08X  %s'%(a,f,t,s))
import os
if os.environ.get('RAW'):
    for h in sorted(hits): print('raw %08X fn=%s'%(h, '%08X'%func(h) if func(h) is not None else '-'))
