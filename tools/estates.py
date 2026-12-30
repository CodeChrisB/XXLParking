import sys; sys.path.insert(0,r'C:\Users\cbuch\gta6-analysis\scratch\phone')
from mem import *
arr=q(base+0x7BD5BE8); n=struct.unpack('<H',rd(base+0x7BD5BF0,2))[0]
print('base %X arr %X n %d'%(base,arr,n))
d=big(arr,n*0x90)
for i in range(n):
    e=d[i*0x90:(i+1)*0x90]
    h=struct.unpack_from('<I',e,0)[0]
    r=e[8:]
    ints=struct.unpack_from('<3I',r,0x30)
    ec=struct.unpack_from('<H',r,0x48)[0]; lc=struct.unpack_from('<H',r,0x58)[0]; ac=struct.unpack_from('<H',r,0x18)[0]
    print('%3d %08X v30=%d v34=%d v38=%d ent=%d lots=%d arr10=%d | %s'%(i,h,*ints,ec,lc,ac,r[:0x30].hex()))
