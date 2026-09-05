#include <frog/basic.h>
#include <frog/cooperative.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    unsigned char scratch[256];
    char printed[128];
    unsigned writes, draws, statuses, reads;
    int key;
} device;

static int32_t get_key(void *context)
{
    device *d=context;
    int key=d->key;
    d->key=0;
    return key;
}
static int32_t peek(void *context, uint32_t offset)
{
    device *d=context;
    ++d->reads;
    return offset<256 ? d->scratch[offset] : -1;
}
static int poke(void *context, uint32_t offset, uint32_t value)
{
    device *d=context;
    if (offset>=256) return 0;
    d->scratch[offset]=(unsigned char)value;
    ++d->writes;
    return 1;
}
static void draw(void *context, int32_t x, int32_t y, int32_t glyph)
{
    device *d=context;
    assert(x==1 && y==2 && glyph==219);
    ++d->draws;
}
static void status(void *context, int32_t score, int32_t phase)
{
    device *d=context;
    assert(score==7 && phase==1);
    ++d->statuses;
}
static void print(void *context, const char *text, uint32_t size)
{
    device *d=context;
    unsigned used=(unsigned)strlen(d->printed);
    assert(used+size+1<sizeof(d->printed));
    memcpy(d->printed+used,text,size);
    d->printed[used+size]='\n';
    d->printed[used+size+1]=0;
}
static basic_io io(device *d)
{
    return (basic_io){d,get_key,peek,poke,draw,status,print};
}
static void vm_task(void *context) { basic_run(context,7); }
static void count_task(void *context) { ++*(unsigned *)context; }

int main(void)
{
    basic_vm v;
    device d={0};
    const char *program="10 lEt a = 2+3*4\n20 LET @(255)=A\n"
        "30 POKE 255,@(255)\n40 LET B=PEEK(255)\n50 LET C=KEY()\n"
        "60 DRAW 1,2,219\n70 STATUS 7,1\n80 PRINT \"HELLO\"\n"
        "90 PRINT -2147483648\n100 PRINT\n110 WAIT 60000\n120 END\n";
    d.key=97;
    assert(basic_load(&v,program,io(&d)));
    basic_run(&v,100);
    assert(!v.error && !v.ended && v.yielded && v.wait_ms==60000);
    assert(v.vars[0]==14 && v.vars[1]==14 && v.vars[2]==97);
    assert(d.writes==1 && d.reads==1 && d.draws==1 && d.statuses==1);
    assert(!strcmp(d.printed,"HELLO\n-2147483648\n\n"));
    basic_run(&v,1);
    assert(v.ended && !v.error && !v.yielded && v.wait_ms==0);
    puts("PASS arithmetic, callbacks, PRINT, WAIT/resume, mixed case");

    const char *bad[]={"10 LET @(256)=1\n","10 LET A=@(-1)\n",
        "10 GOTO 999\n","10 LET A=(1\n","10 LET A=4294967296\n",
        "10 WAIT -1\n","10 WAIT 60001\n","10 POKE 256,1\n",
        "10 LET A=9 junk\n","10 LET @(0)=9 junk\n","10 POKE 0,9 junk\n",
        "10 DRAW 1,2,219 junk\n","10 STATUS 7,1 junk\n",
        "10 PRINT \"bad\" junk\n","10 PRINT \"unfinished\n",
        "10 END junk\n","10 YIELD junk\n","10 GOTO 10 junk\n",
        "10 IF 1 THEN 10 junk\n","10 REM123\n"};
    for (unsigned i=0;i<sizeof(bad)/sizeof(*bad);++i) {
        memset(&d,0,sizeof(d));
        assert(basic_load(&v,bad[i],io(&d)));
        basic_run(&v,32);
        assert(v.error && v.error_line==10);
        assert(!v.vars[0] && !v.array[0] && !d.writes && !d.draws && !d.statuses);
        assert(!d.printed[0] && !v.ended && !v.yielded);
    }
    assert(!basic_load(&v,"",io(&d)));
    assert(!basic_load(&v,"10 END\n10 END\n",io(&d)));
    assert(!basic_load(&v,"20 END\n10 END\n",io(&d)));
    assert(!basic_load(&v,"65536 END\n",io(&d)));
    assert(basic_load(&v,"10 END\n \t\r",io(&d)));
    assert(basic_load(&v,"10 LET A=4294967295+2\n20 LET B=-2147483648-1\n30 LET C=-7*-9\n40 END\n",io(&d)));
    basic_run(&v,10);
    assert(!v.error && v.vars[0]==1 && v.vars[1]==2147483647 && v.vars[2]==63);
    puts("PASS malformed statements, bounds, source table, arithmetic wrap");

    char source[8192]; unsigned used=0;
    for (unsigned i=0;i<256;++i)
        used+=(unsigned)snprintf(source+used,sizeof(source)-used,"%u YIELD\n",i*251);
    for (unsigned i=0;i<256;++i) {
        assert(basic_load(&v,source,io(&d)));
        char jump[48]; snprintf(jump,sizeof(jump),"GOTO %u\n",i*251);
        v.lines[0]=jump; basic_run(&v,1);
        assert(!v.error && v.pc==i);
    }
    snprintf(source+used,sizeof(source)-used,"65000 END\n");
    assert(!basic_load(&v,source,io(&d)));
    for (unsigned depth=0;depth<64;++depth) {
        used=(unsigned)sprintf(source,"10 LET A=");
        for (unsigned i=0;i<depth;++i) source[used++]='(';
        source[used++]='1';
        for (unsigned i=0;i<depth;++i) source[used++]=')';
        source[used++]='\n'; source[used]=0;
        assert(basic_load(&v,source,io(&d))); basic_run(&v,10);
        assert((v.error!=0)==(depth>=24));
    }
    unsigned counter=0;
    assert(basic_load(&v,"10 GOTO 10\n",io(&d)));
    frog_task tasks[]={{vm_task,&v,0},{count_task,&counter,0}};
    for (unsigned i=0;i<1000;++i) frog_cooperative_dispatch(tasks,2);
    assert(counter==1000 && v.statements==7000 && !v.error);
    puts("PASS all 256 jump targets, depth limits, cooperative bounded slices");

    struct { unsigned before; basic_vm vm; unsigned after; } guarded;
    guarded.before=0x12345678u; guarded.after=0x87654321u;
    unsigned seed=0x935182afu;
    for (unsigned trial=0;trial<100000;++trial) {
        used=(unsigned)sprintf(source,"10 ");
        for (unsigned j=0;j<trial%500;++j) {
            seed=seed*1664525u+1013904223u;
            source[used++]=(char)(1+(seed>>24)%126);
        }
        source[used]=0;
        if (basic_load(&guarded.vm,source,(basic_io){0})) basic_run(&guarded.vm,32);
        assert(guarded.before==0x12345678u && guarded.after==0x87654321u);
        assert(guarded.vm.statements<=32);
    }
    puts("PASS 100000 malformed-source cases under ASan/UBSan");
    return 0;
}
