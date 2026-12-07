// Parse a Bitcoin Core dumptxoutset (v2) file into fixed 24-byte records.
// record: u64 value_sats | u32 height | u8 class | u8 flags | u16 pad | u64 script_hash(FNV-1a)
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
static FILE*f; static uint8_t buf[1<<20]; static size_t bl=0,bp=0;
static inline int gc(void){ if(bp==bl){ bl=fread(buf,1,sizeof buf,f); bp=0; if(!bl) return -1;} return buf[bp++]; }
static uint64_t varint(void){ uint64_t n=0; for(;;){ int c=gc(); if(c<0){fprintf(stderr,"EOF\n");exit(2);} n=(n<<7)|(c&0x7f); if(c&0x80) n++; else return n; } }
static uint64_t compact(void){ int c=gc(); if(c<253) return c; int k=c==253?2:c==254?4:8; uint64_t v=0; for(int i=0;i<k;i++) v|=(uint64_t)gc()<<(8*i); return v; }
static uint64_t decamt(uint64_t x){ if(!x) return 0; x--; int e=x%10; x/=10; uint64_t n; if(e<9){ int d=(x%9)+1; x/=9; n=x*10+d;} else n=x+1; while(e--) n*=10; return n; }
enum {P2PKH=0,P2SH,P2PK,P2WPKH,P2WSH,P2TR,P2MR,P2A,MULTISIG,OPRET,WITOTHER,OTHER};
int main(int argc,char**argv){
  f=fopen(argv[1],"rb"); FILE*o=fopen(argv[3],"w"); FILE*ix=fopen(argv[2],"r"); uint64_t limit=~0ULL; uint64_t want=~0ULL; if(fscanf(ix,"%llu",(unsigned long long*)&want)!=1) want=~0ULL;
  uint8_t hdr[51]; if(fread(hdr,1,51,f)!=51) return 1; uint64_t total; memcpy(&total,hdr+43,8);
  fprintf(stderr,"magic ok=%d version=%u total=%llu\n",!memcmp(hdr,"utxo\xff",5),hdr[5]|hdr[6]<<8,(unsigned long long)total);
  uint64_t n=0; static uint8_t sc[20000];
  while(n<total && n<limit && want!=~0ULL){
    uint8_t txid[32]; for(int i=0;i<32;i++) txid[i]=gc();
    uint64_t k=compact();
    while(k--){
      uint64_t vout=compact(); uint64_t code=varint(); uint64_t amt=decamt(varint()); uint64_t ns=varint();
      uint8_t cls=0; size_t len; uint64_t h=1469598103934665603ULL;
      if(ns<6){ len=(ns<2)?20:32; for(size_t i=0;i<len;i++) sc[i]=gc(); cls= ns==0?P2PKH: ns==1?P2SH:P2PK; h^=ns; h*=1099511628211ULL;}
      else { len=ns-6; if(len>sizeof sc){fprintf(stderr,"big script\n");exit(3);} for(size_t i=0;i<len;i++) sc[i]=gc();
        if(len==22&&sc[0]==0&&sc[1]==20) cls=P2WPKH; else if(len==34&&sc[0]==0&&sc[1]==32) cls=P2WSH;
        else if(len==34&&sc[0]==0x51&&sc[1]==32) cls=P2TR; else if(len==34&&sc[0]==0x52&&sc[1]==32) cls=P2MR;
        else if(len==4&&sc[0]==0x51&&sc[1]==2&&sc[2]==0x4e&&sc[3]==0x73) cls=P2A;
        else if(len>0&&sc[0]==0x6a) cls=OPRET; else if(len>0&&sc[len-1]==0xae) cls=MULTISIG;
        else if(len>=2&&sc[0]>=0x51&&sc[0]<=0x60) cls=WITOTHER; else if((len==35&&sc[0]==33&&sc[34]==0xac)||(len==67&&sc[0]==65&&sc[66]==0xac)) cls=P2PK; else cls=OTHER; h^=0xff; h*=1099511628211ULL; }
      for(size_t i=0;i<len;i++){ h^=sc[i]; h*=1099511628211ULL; }
      if(n==want){ fprintf(o,"%llu\t",(unsigned long long)n); for(int i=0;i<32;i++) fprintf(o,"%02x",txid[31-i]); fprintf(o,"\t%llu\t%llu\t%llu\t%d\t",(unsigned long long)vout,(unsigned long long)(code>>1),(unsigned long long)amt,(int)ns); for(size_t i=0;i<len;i++) fprintf(o,"%02x",sc[i]); fprintf(o,"\n"); if(fscanf(ix,"%llu",(unsigned long long*)&want)!=1) want=~0ULL; }
      uint8_t rec[24]; uint32_t height=code>>1; uint8_t fl=code&1; memset(rec,0,24);
      memcpy(rec,&amt,8); memcpy(rec+8,&height,4); rec[12]=cls; rec[13]=fl|((ns>=2&&ns<=5)?(ns<<1):0); memcpy(rec+16,&h,8);
      n++;
    }
  }
  fclose(o); fprintf(stderr,"parsed %llu\n",(unsigned long long)n); return 0; }
