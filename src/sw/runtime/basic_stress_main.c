#include <frog/basic.h>
#include <frog/cooperative.h>
#include <frog/csr.h>
#include <frog/keyboard_input.h>
#include <frog/console_input.h>
#include <frog/ps2.h>
#include <frog/vga_text.h>

volatile uint32_t frog_demo_signature __attribute__((section(".frog_signature")));
volatile uint32_t stress_metrics[32];
volatile uint32_t stress_buffer[256], stress_command[2];
typedef struct {uint32_t before;basic_vm vm;uint32_t after;} guarded_vm;
static guarded_vm first_vm,second_vm;
static guarded_vm *const instances[2]={&first_vm,&second_vm};
static uint8_t scratch[2][2];
static frog_keyboard_input_t keyboard;
static uint8_t keys[64];
static unsigned head,tail;
static const char source[] =
    "10 let i = 0\n20 lEt s = 0\n30 LET @(i) = i * I + 3 * i + 7\n"
    "40 LET S = S + @(I)\n50 LET I = I + 1\n60 IF I < 256 THEN 30\n"
    "70 IF S <> 5659392 THEN 900\n80 LET C = C + 1\n90 POKE M, C\n"
    "100 LET K = KEY()\n110 YIELD\n120 GOTO 10\n900 POKE M + 1, 255\n910 END\n";

void frog_trap_handler(uint32_t cause,uint32_t pc,uint32_t value)
{
    ++stress_metrics[2];
    if(cause!=2u||value!=0xffffffffu)++stress_metrics[0];
    frog_csr_write(mepc,pc+4u);
}
static void csr_test(void)
{
    frog_csr_write(mscratch,0x55aa55aau);
    if(frog_csr_read(mscratch)!=0x55aa55aau)++stress_metrics[0];
    frog_csr_write(mcountinhibit,5);
    frog_csr_write(mcycle,0xffffff80u);frog_csr_write(mcycleh,0);
    frog_csr_write(minstret,0xffffff80u);frog_csr_write(minstreth,0);
    if(frog_csr_read(cycle)!=0xffffff80u||frog_csr_read(time)!=0xffffff80u||
       frog_csr_read(instret)!=0xffffff80u)++stress_metrics[0];
    frog_csr_write(mcountinhibit,0);
    for(volatile unsigned i=0;i<1024;++i)__asm__ volatile("nop");
    frog_csr_write(mcountinhibit,5);
    if(frog_csr_read(mcycleh)!=1u||frog_csr_read(minstreth)!=1u)++stress_metrics[0];
    if(frog_csr_read(cycle)!=frog_csr_read(time)||frog_csr_read(instret)!=frog_csr_read(minstret))++stress_metrics[0];
    frog_csr_write(mcycle,0);frog_csr_write(mcycleh,0);
    frog_csr_write(minstret,0);frog_csr_write(minstreth,0);
    frog_csr_write(mcountinhibit,0);
    __asm__ volatile(".word 0xffffffff");
    if(stress_metrics[2]!=1)++stress_metrics[0];
    stress_metrics[1]=1;
}
static int32_t getkey(void *ctx)
{
    unsigned id=(unsigned)(uintptr_t)ctx;
    if(id||head==tail)return 0;
    uint8_t c=keys[tail];tail=(tail+1u)&63u;
    ++stress_metrics[13];stress_metrics[14]=c;
    stress_metrics[15]=(stress_metrics[15]<<5)-stress_metrics[15]+c;
    return c;
}
static int poke(void *ctx,uint32_t address,uint32_t value)
{
    unsigned id=(unsigned)(uintptr_t)ctx;
    uintptr_t base=(uintptr_t)scratch[id];
    if(address<base||address>=base+2)return 0;
    scratch[id][address-base]=(uint8_t)value;return 1;
}
static void vm_task(void *ctx)
{
    unsigned id=(unsigned)(uintptr_t)ctx;
    basic_vm *v=&instances[id]->vm;
    uint32_t begin=frog_csr_read(mcycle),inst=frog_csr_read(minstret);
    basic_run(v,16);
    uint32_t elapsed=frog_csr_read(mcycle)-begin;
    uint32_t count=frog_csr_read(minstret)-inst;
    if(elapsed>stress_metrics[8+id])stress_metrics[8+id]=elapsed;
    stress_metrics[20+id]+=elapsed;stress_metrics[22+id]+=count;
    stress_metrics[4+id]=v->statements;
    if(v->yielded){
        if(v->vars['S'-'A']!=5659392||scratch[id][0]!=(uint8_t)v->vars[2])++stress_metrics[0];
        stress_metrics[6+id]=(uint32_t)v->vars[2];
    }
    if(v->error||v->ended||scratch[id][1]||instances[id]->before!=0x12345678u||instances[id]->after!=0x87654321u)++stress_metrics[0];
}
static void services(void *ctx)
{
    (void)ctx;frog_keyboard_event_t e;char c;
    for(unsigned i=0;i<8;++i){
        if(frog_keyboard_input_poll(&keyboard,&e)!=FROG_KEYBOARD_POLL_EVENT)break;
        if(frog_console_input_feed_event(&e,&c)){
            unsigned next=(head+1u)&63u;
            if(next==tail)++stress_metrics[12];
            else{keys[head]=(uint8_t)c;head=next;++stress_metrics[11];}
        }
    }
    uint32_t sequence=stress_command[0];
    if(sequence!=stress_command[1]){
        for(unsigned i=0;i<256;++i){
            uint32_t expected=sequence^(i<<16)^0x5a39c7e1u;
            if(stress_buffer[i]!=expected)++stress_metrics[0];
            stress_buffer[i]=~expected;
        }
        stress_command[1]=sequence;++stress_metrics[16];
    }
    ++stress_metrics[3];
    stress_metrics[17]=frog_csr_read(mcycleh);
    stress_metrics[18]=frog_csr_read(mcycle);
    stress_metrics[19]=frog_csr_read(minstret);
    if((stress_metrics[3]&255u)==0){
        frog_vga_text_write(5,20+((stress_metrics[3]>>8)&31u),219);
        frog_vga_text_write(5,20+(((stress_metrics[3]>>8)+1u)&31u),32);
    }
    if(stress_metrics[0])frog_vga_text_write_string(3,20,"FAIL - READ STRESS METRICS");
}
int main(void)
{
    csr_test();
    frog_vga_text_clear();frog_vga_text_color_write(10,0);
    frog_vga_text_write_string(1,20,"FROG BASIC / TWO LIVE INTERPRETERS");
    frog_vga_text_write_string(3,20,"CSR + ARRAY CHECKSUM + UART STRESS");
    frog_ps2_set_enabled(1);frog_keyboard_input_init(&keyboard);frog_keyboard_input_clear(&keyboard);
    for(unsigned i=0;i<2;++i){
        instances[i]->before=0x12345678u;instances[i]->after=0x87654321u;
        basic_io io={(void *)(uintptr_t)i,getkey,0,poke,0,0,0};
        if(!basic_load(&instances[i]->vm,source,io))++stress_metrics[0];
        instances[i]->vm.vars['M'-'A']=(int32_t)(uintptr_t)scratch[i];
    }
    frog_task tasks[]={{services,0,0},{vm_task,0,0},{vm_task,(void *)1,0}};
    frog_demo_signature=0x53545253u;
    for(;;)frog_cooperative_dispatch(tasks,3);
}
