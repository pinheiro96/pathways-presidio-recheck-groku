import hashlib
B58="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58check(ver, payload):
    d=bytes([ver])+payload; d+=hashlib.sha256(hashlib.sha256(d).digest()).digest()[:4]
    n=int.from_bytes(d,'big'); s=''
    while n: n,r=divmod(n,58); s=B58[r]+s
    return '1'*(len(d)-len(d.lstrip(b'\0')))+s
CH="qpzry9x8gf2tvdw0s3jn54khce6mua7l"
def _pm(v):
    G=[0x3b6a57b2,0x26508e6d,0x1ea119fa,0x3d4233dd,0x2a1462b3]; c=1
    for x in v:
        b=c>>25; c=(c&0x1ffffff)<<5^x
        for i in range(5): c^=G[i] if (b>>i)&1 else 0
    return c
def _hrp(h): return [ord(x)>>5 for x in h]+[0]+[ord(x)&31 for x in h]
def convert(data,f,t):
    acc=0;bits=0;r=[]
    for v in data:
        acc=(acc<<f)|v;bits+=f
        while bits>=t: bits-=t; r.append((acc>>bits)&((1<<t)-1))
    if bits: r.append((acc<<(t-bits))&((1<<t)-1))
    return r
def segwit(ver, prog, hrp="bc"):
    const=1 if ver==0 else 0x2bc830a3
    d=[ver]+convert(prog,8,5)
    pm=_pm(_hrp(hrp)+d+[0]*6)^const
    return hrp+'1'+''.join(CH[x] for x in d+[(pm>>5*(5-i))&31 for i in range(6)])
def script_to_addr(cls, ns, script_hex):
    """ns = compressed-script code from dump (0 p2pkh,1 p2sh, 2-5 pubkey, >=6 raw)"""
    s=bytes.fromhex(script_hex)
    if ns==0: return b58check(0,s)
    if ns==1: return b58check(5,s)
    if len(s)==22 and s[0]==0 and s[1]==20: return segwit(0,s[2:])
    if len(s)==34 and s[0]==0 and s[1]==32: return segwit(0,s[2:])
    if len(s)==34 and s[0]==0x51 and s[1]==32: return segwit(1,s[2:])
    return None
if __name__=="__main__":
    assert script_to_addr(0,3,"0014"+"751e76e8199196d454941c45d1b3a323f1433bd6")=="bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4"
    assert b58check(0,bytes.fromhex("62e907b15cbf27d5425399ebf6f0fb50ebb88f18"))=="1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
    print("addr ok")
