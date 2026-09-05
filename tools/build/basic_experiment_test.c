#include <frog/basic.h>
#include <frog/cooperative.h>
#include <frog/snake_compare.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

#define FOOD 0x10001000u
#define SCRATCH 0x10002000u
typedef struct {int key,score,phase;unsigned draws;unsigned char screen[21][44],scratch[256];} device;
static int32_t getkey(void *ctx){device *d=ctx;int k=d->key;d->key=0;return k;}
static int32_t peek(void *ctx,uint32_t a)
{
    device *d=ctx;
    if(a>=FOOD&&a<FOOD+16)return snake_food[a-FOOD];
    if(a>=SCRATCH&&a<SCRATCH+256)return d->scratch[a-SCRATCH];
    return -1;
}
static int poke(void *ctx,uint32_t a,uint32_t value)
{
    device *d=ctx;if(a<SCRATCH||a>=SCRATCH+256)return 0;
    d->scratch[a-SCRATCH]=(unsigned char)value;return 1;
}
static void draw(void *ctx,int32_t x,int32_t y,int32_t value)
{
    device *d=ctx;assert(x>=0&&x<44&&y>=0&&y<21);d->screen[y][x]=(unsigned char)value;++d->draws;
}
static void status(void *ctx,int32_t score,int32_t phase)
{
    device *d=ctx;d->score=score;d->phase=phase;if(!phase)memset(d->screen,0,sizeof(d->screen));
}
static basic_io io(device *d){return (basic_io){d,getkey,peek,poke,draw,status,0};}
static basic_vm vm;
static snake_c native;
static device a,b;
static unsigned compared;
static void to_yield(void)
{
    unsigned slices=0;
    do{basic_run(&vm,16);assert(++slices<1000);}while(!vm.yielded&&!vm.error&&!vm.ended);
    if(vm.error)fprintf(stderr,"BASIC error line %u pc %u\n",vm.error_line,vm.pc);
    assert(!vm.error);
}
static void compare(void)
{
    assert(native.length==vm.vars['L'-'A']);
    assert(native.direction==vm.vars['D'-'A']);
    assert(native.phase==vm.vars['P'-'A']);
    assert(native.apple_x==vm.vars[0]&&native.apple_y==vm.vars[1]);
    assert(native.food_index==vm.vars['E'-'A']);
    assert(native.ticks==vm.vars['T'-'A']);
    for(int i=0;i<native.length;++i){assert(native.x[i]==vm.array[i]);assert(native.y[i]==vm.array[96+i]);}
    assert(a.phase==b.phase&&a.score==b.score);
    assert(!memcmp(a.screen,b.screen,sizeof(a.screen)));
    assert(!memcmp(a.scratch,b.scratch,sizeof(a.scratch)));
    ++compared;
}
static void start(void)
{
    memset(&a,0,sizeof(a));memset(&b,0,sizeof(b));
    snake_c_init(&native,io(&a),FOOD,SCRATCH);
    assert(basic_load(&vm,snake_basic_source,io(&b)));
    vm.vars['F'-'A']=FOOD;vm.vars['M'-'A']=SCRATCH;to_yield();compare();
}
static void step(int key)
{
    a.key=b.key=key;snake_c_step(&native);to_yield();compare();
}
static void idle_slice(void *ctx){basic_run(ctx,7);}
static void count_slice(void *ctx){++*(unsigned *)ctx;}
static void language_tests(void)
{
    basic_vm v;device d={0};unsigned counter=0;
    assert(basic_load(&v,"10 LET A = 2 + 3 * 4\n20 LET @(2) = A\n30 POKE 268443648, @(2)\n40 LET B = PEEK(268443648)\n50 END\n",io(&d)));
    basic_run(&v,100);assert(v.ended&&!v.error&&v.vars[0]==14&&v.vars[1]==14);
    const char *bad[]={"10 LET @(256) = 1\n","10 LET A = @(0-1)\n","10 GOTO 999\n",
        "10 LET A = (1\n","10 LET A = 4294967296\n","10 BOGUS\n","10 POKE 1, 2\n",
        "10 LET A = 1 JUNK\n"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(*bad);++i){assert(basic_load(&v,bad[i],io(&d)));basic_run(&v,100);assert(v.error);}
    assert(!basic_load(&v,"10 END\n10 END\n",io(&d)));
    assert(!basic_load(&v,"20 END\n10 END\n",io(&d)));
    assert(basic_load(&v,"10 GOTO 10\n",io(&d)));
    frog_task tasks[]={{idle_slice,&v,0},{count_slice,&counter,0}};
    for(unsigned i=0;i<1000;++i)frog_cooperative_dispatch(tasks,2);
    assert(counter==1000&&v.statements==7000&&!v.error);
    puts("PASS language arithmetic, bounds/errors, PEEK/POKE, cooperative fairness");
}
static void syntax_regressions(void)
{
    basic_vm v;device d={0};
    assert(basic_load(&v,"10 lEt a = 7\n20 IF A = 7 tHeN 40\n30 LET A = 0\n40 pOkE 268443648,a\n50 eNd\n  \t",io(&d)));
    basic_run(&v,20);assert(v.ended&&!v.error&&d.scratch[0]==7);
    const char *bad[]={"10 LET A = 9 junk\n","10 LET @(0) = 9 junk\n",
        "10 POKE 268443648,9 junk\n","10 DRAW 1,1,219 junk\n",
        "10 STATUS 9,1 junk\n","10 END junk\n","10 YIELD junk\n",
        "10 GOTO 10 junk\n","10 IF 1 THEN 10 junk\n","10 REM123\n"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(*bad);++i){
        memset(&d,0,sizeof(d));assert(basic_load(&v,bad[i],io(&d)));
        basic_run(&v,1);assert(v.error&&v.error_line==10);
        assert(v.vars[0]==0&&v.array[0]==0&&d.scratch[0]==0&&d.draws==0);
        assert(d.score==0&&d.phase==0&&!v.ended&&!v.yielded&&v.pc==1);
    }
    char source[8192];unsigned used=0;
    for(unsigned i=0;i<256;++i)used+=(unsigned)snprintf(source+used,sizeof(source)-used,"%u YIELD\n",i*251);
    for(unsigned i=0;i<256;++i){
        assert(basic_load(&v,source,io(&d)));
        char jump[48];snprintf(jump,sizeof(jump),"GOTO %u\n",i*251);
        v.lines[0]=jump;basic_run(&v,1);assert(!v.error&&v.pc==i);
    }
    puts("PASS mixed case, trailing whitespace, no malformed statement writes, all 256 binary-search targets");
}
static void stress_tests(void)
{
    struct {unsigned before;basic_vm v;unsigned after;} guarded;
    char source[8192];unsigned used=0;
    basic_io empty={0};
    guarded.before=0x12345678u;guarded.after=0x87654321u;
    for(unsigned i=0;i<256;++i)used+=(unsigned)snprintf(source+used,sizeof(source)-used,"%u LET A = A + 1\n",i);
    assert(basic_load(&guarded.v,source,empty));basic_run(&guarded.v,300);
    assert(!guarded.v.error&&guarded.v.ended&&guarded.v.vars[0]==256);
    snprintf(source+used,sizeof(source)-used,"256 END\n");
    assert(!basic_load(&guarded.v,source,empty));
    assert(basic_load(&guarded.v,"10 LET A = 4294967295 + 2\n20 LET B = -2147483648 - 1\n30 LET C = -7 * -9\n40 END\n",empty));
    basic_run(&guarded.v,10);
    assert(!guarded.v.error&&guarded.v.vars[0]==1&&guarded.v.vars[1]==2147483647&&guarded.v.vars[2]==63);
    for(unsigned depth=0;depth<64;++depth){
        used=(unsigned)sprintf(source,"10 LET A = ");
        for(unsigned j=0;j<depth;++j)source[used++]='(';
        source[used++]='1';
        for(unsigned j=0;j<depth;++j)source[used++]=')';
        source[used++]='\n';source[used]=0;
        assert(basic_load(&guarded.v,source,empty));basic_run(&guarded.v,10);
        assert((guarded.v.error!=0)==(depth>=24));
    }
    unsigned seed=0x935182afu;
    for(unsigned trial=0;trial<100000;++trial){
        used=(unsigned)sprintf(source,"10 ");
        unsigned length=trial%500;
        for(unsigned j=0;j<length;++j){seed=seed*1664525u+1013904223u;source[used++]=(char)(1+(seed>>24)%126);}
        source[used]=0;
        if(basic_load(&guarded.v,source,empty))basic_run(&guarded.v,32);
        assert(guarded.before==0x12345678u&&guarded.after==0x87654321u);
        assert(guarded.v.statements<=32);
    }
    start();step(13);
    native.length=vm.vars['L'-'A']=95;
    for(int i=1;i<95;++i){native.x[i]=vm.array[i]=1+(i-1)%42;native.y[i]=vm.array[96+i]=11+(i-1)/42;}
    native.apple_x=vm.vars[0]=13;native.apple_y=vm.vars[1]=10;
    step(0);assert(native.length==96);
    step(0);assert(native.length==96&&native.phase==1);
    puts("PASS 100000 malformed sources, 256/257 lines, depth 0..63, arithmetic wrap, length 95/96 arrays");
}
int main(void)
{
    language_tests();syntax_regressions();stress_tests();start();assert(a.phase==0);
    step(0);assert(native.x[0]==12);
    step(13);step('a');assert(native.x[0]==13&&native.direction==0);
    step('p');int x=native.x[0];step(0);assert(native.x[0]==x);
    step('p');step('r');step(13);
    step('w');for(int i=0;i<4;++i)step(0);
    step('a');for(int i=0;i<3;++i)step(0);
    assert(native.x[0]==8&&native.y[0]==5&&native.length==5&&a.score==1);
    for(int i=0;i<8;++i)step(0);
    assert(a.phase==3);step('q');assert(a.phase==4);step('r');assert(a.phase==0&&a.scratch[0]==0);
    /* Entering the cell vacated by the tail is legal, but a body cell is not. */
    start();step(13);
    int xs[]={3,3,2,2},ys[]={3,2,2,3};
    for(int i=0;i<4;++i){native.x[i]=vm.array[i]=xs[i];native.y[i]=vm.array[96+i]=ys[i];}
    native.direction=vm.vars['D'-'A']=1;
    step('a');assert(a.phase==1&&native.x[0]==2&&native.y[0]==3);
    start();step(13);
    for(int i=0;i<4;++i){native.x[i]=vm.array[i]=xs[i];native.y[i]=vm.array[96+i]=ys[i];}
    native.direction=vm.vars['D'-'A']=0;
    step('w');assert(a.phase==3);
    puts("PASS independent expected outcomes: start, reversal, pause, apple growth, wall, quit, tail/body");
    unsigned seed=12345;
    const int keys[]={0,0,0,13,'w','a','s','d','p','q','r'};
    start();clock_t begin=clock();
    for(unsigned i=0;i<1000000;++i){seed=seed*1664525u+1013904223u;step(keys[(seed>>16)%11]);}
    printf("PASS %u frame comparisons (state, complete arena pixels, score, scratch), %.3f host seconds\n",
           compared,(double)(clock()-begin)/CLOCKS_PER_SEC);
    return 0;
}
