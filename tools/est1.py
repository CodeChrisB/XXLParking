import sys; sys.path.insert(0,r'C:\Users\cbuch\gta6-analysis\scratch\phone')
from mem import *
arr=q(base+0x7BD5BE8)
def hx(b):
    return ' '.join(b[i:i+8].hex() for i in range(0,len(b),8))
for i in [int(x) for x in sys.argv[1:]]:
    e=big(arr+i*0x90,0x90); r=e[8:]
    print('== idx',i,'hash %08X'%struct.unpack_from('<I',e,0)[0])
    for o in range(0,0x88,0x20): print('  +%02X'%o, hx(r[o:o+0x20]))
    def sub(off,cnt_off,sz,name):
        p=struct.unpack_from('<Q',r,off)[0]; c=struct.unpack_from('<H',r,cnt_off)[0]
        for k in range(c):
            print('   %s[%d] @%X:'%(name,k,p+k*sz), hx(big(p+k*sz,sz)))
    sub(0x10,0x18,8,'a10'); sub(0x40,0x48,0x10,'ent'); sub(0x50,0x58,0x40,'lot')
    for o in (0x20,0x60,0x70):
        p=struct.unpack_from('<Q',r,o)[0]
        if 0x10000<p<(1<<47): print('   ptr+%X -> %s'%(o,hx(big(p,0x40))))
