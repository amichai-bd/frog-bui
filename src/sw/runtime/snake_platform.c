#include <frog/snake_platform.h>
#include <frog/snake_compare.h>
#include <frog/cooperative.h>
#include <frog/keyboard_input.h>
#include <frog/console_input.h>
#include <frog/ps2.h>
#include <frog/vga_text.h>
#include <frog/mmio.h>
#include <frog/csr.h>

volatile uint32_t frog_demo_signature __attribute__((section(".frog_signature")));
/* UART-readable telemetry; cycle counters measure active work, excluding sleep. */
volatile uint32_t snake_metrics[16];
static uint8_t scratch[256];
static frog_keyboard_input_t keyboard;
static uint8_t keys[32];
static unsigned head,tail;
static snake_engine engine;
static uint32_t deadline,active_cycles,active_instructions;
static int waiting;
static uint32_t cycles(void){return frog_csr_read(0xb00);}
static uint32_t retired(void){return frog_csr_read(0xb02);}
static void number(unsigned row,unsigned col,uint32_t value)
{
    char out[11]; unsigned i=10;
    out[i]=0;
    /* Shift/subtract decimal conversion avoids an RV32M dependency. */
    do {
        uint32_t q=0,r=0;
        for(int bit=31;bit>=0;--bit){r=(r<<1)|((value>>(unsigned)bit)&1u);if(r>=10){r-=10;q|=1u<<(unsigned)bit;}}
        out[--i]=(char)('0'+r);value=q;
    } while(value);
    frog_vga_text_write_string(row,col,&out[i]);
}
static void draw(void *ctx,int32_t x,int32_t y,int32_t glyph)
{
    (void)ctx;
    if(x>=0&&x<44&&y>=0&&y<21)frog_vga_text_write((unsigned)y+4u,(unsigned)x+18u,(uint8_t)glyph);
}
static void status(void *ctx,int32_t score,int32_t phase)
{
    (void)ctx;
    if(phase==0){
        frog_vga_text_clear();frog_vga_text_color_write(10,0);
        frog_vga_text_write_string(0,20,engine.mode?"FROG SNAKE / BASIC IN C":"FROG SNAKE / COMPILED C");
        for(int x=0;x<44;++x){draw(0,x,0,219);draw(0,x,20,219);}
        for(int y=1;y<20;++y){draw(0,0,y,219);draw(0,43,y,219);}
        frog_vga_text_write_string(27,18,"ENTER START  WASD MOVE  P PAUSE  R RESET  Q QUIT");
        frog_vga_text_write_string(29,18,"COOPERATIVE RUNTIME / 25 MHZ");
    }
    frog_vga_text_write_string(2,18,"SCORE       STATE                     ");
    number(2,24,(uint32_t)score);
    const char *name=phase==0?"READY":phase==1?"RUNNING":phase==2?"PAUSED":phase==3?"GAME OVER":"STOPPED";
    frog_vga_text_write_string(2,36,name);
    snake_metrics[6]=(uint32_t)score;snake_metrics[7]=(uint32_t)phase;
    frog_ledr_write(phase==3?1023u:(uint32_t)score);
}
static int32_t key(void *ctx)
{
    int32_t k=0;(void)ctx;
    if(head!=tail){k=keys[tail];tail=(tail+1u)&31u;}
    return k;
}
static int32_t peek(void *ctx,uint32_t address)
{
    (void)ctx;
    if((address>=(uintptr_t)snake_food&&address<(uintptr_t)snake_food+16u)||
       (address>=(uintptr_t)scratch&&address<(uintptr_t)scratch+sizeof(scratch))||
       (address>=FROG_VGA_TEXT_BASE&&address<FROG_VGA_TEXT_BASE+2400u))
        return *(volatile uint8_t *)(uintptr_t)address;
    return -1;
}
static int poke(void *ctx,uint32_t address,uint32_t value)
{
    (void)ctx;
    if((address>=(uintptr_t)scratch&&address<(uintptr_t)scratch+sizeof(scratch))||
       (address>=FROG_VGA_TEXT_BASE&&address<FROG_VGA_TEXT_BASE+2400u)){
        *(volatile uint8_t *)(uintptr_t)address=(uint8_t)value;return 1;
    }
    return 0;
}
static void input_task(void *ctx)
{
    frog_keyboard_event_t e;char c;(void)ctx;
    for(unsigned n=0;n<8;++n){
        frog_keyboard_poll_result_t result=frog_keyboard_input_poll(&keyboard,&e);
        if(result!=FROG_KEYBOARD_POLL_EVENT)break;
        if(frog_console_input_feed_event(&e,&c)){
            if(c>='A'&&c<='Z')c=(char)(c-'A'+'a');
            unsigned next=(head+1u)&31u;
            if(next!=tail){keys[head]=(uint8_t)c;head=next;++snake_metrics[8];}
            else ++snake_metrics[9];
        }
    }
}
static void game_task(void *ctx)
{
    (void)ctx;
    if(snake_metrics[10])return;
    if(waiting&&(int32_t)(cycles()-deadline)<0)return;
    waiting=0;
    uint32_t begin=cycles(),inst=retired();int done=engine.slice();
    active_instructions+=retired()-inst;active_cycles+=cycles()-begin;
    ++snake_metrics[2];snake_metrics[11]=engine.statements();
    if(done<0){snake_metrics[10]=1;frog_vga_text_write_string(26,18,"BASIC ERROR");return;}
    if(done){
        snake_metrics[3]=active_cycles;snake_metrics[12]=active_instructions;
        if(active_cycles>snake_metrics[4])snake_metrics[4]=active_cycles;
        snake_metrics[13]+=active_cycles;snake_metrics[14]+=active_instructions;
        ++snake_metrics[5];snake_metrics[15]=scratch[0];
        active_cycles=0;active_instructions=0;
        int dir=engine.direction();
        deadline=cycles()+((dir==1||dir==3)?12500000u:6250000u);
        waiting=1;
    }
}
static void heartbeat(void *ctx){(void)ctx;++snake_metrics[1];}
int snake_platform_run(snake_engine e)
{
    engine=e;snake_metrics[0]=e.mode;
    frog_ps2_set_enabled(1);frog_keyboard_input_init(&keyboard);frog_keyboard_input_clear(&keyboard);
    basic_io io={0,key,peek,poke,draw,status,0};
    engine.init(io,(uint32_t)(uintptr_t)snake_food,(uint32_t)(uintptr_t)scratch);
    frog_demo_signature=0x42415349u;
    frog_task tasks[]={{input_task,0,0},{game_task,0,0},{heartbeat,0,0}};
    for(;;)frog_cooperative_dispatch(tasks,3);
}
