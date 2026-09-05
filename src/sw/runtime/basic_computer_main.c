#include <frog/basic_computer.h>
#include <frog/cooperative.h>
#include <frog/keyboard_input.h>
#include <frog/console_input.h>
#include <frog/ps2.h>
#include <frog/vga_text.h>
#include <frog/mmio.h>
#include <frog/csr.h>

volatile uint32_t frog_demo_signature __attribute__((section(".frog_signature")));
volatile uint32_t computer_metrics[16];
static basic_computer computer;
static frog_keyboard_input_t keyboard;
static uint32_t previous_cycles,milliseconds;

static void input_task(void *context)
{
    (void)context;frog_keyboard_event_t event;char character;
    for(unsigned i=0;i<8;++i){
        if(frog_keyboard_input_poll(&keyboard,&event)!=FROG_KEYBOARD_POLL_EVENT)break;
        if(frog_console_input_feed_event(&event,&character))computer_key(&computer,(uint8_t)character);
    }
}
static void runtime_task(void *context)
{
    (void)context;uint32_t now=frog_csr_read(mcycle);
    /* Bounded polling intervals keep unsigned elapsed time valid across rollover. */
    while(now-previous_cycles>=25000u){previous_cycles+=25000u;++milliseconds;}
    uint32_t begin=frog_csr_read(mcycle);
    computer_tick(&computer,milliseconds);
    uint32_t elapsed=frog_csr_read(mcycle)-begin;
    if(elapsed>computer_metrics[13])computer_metrics[13]=elapsed;
}
static void display_task(void *context)
{
    (void)context;
    if(computer.screen_dirty){
        for(unsigned i=0;i<2400;++i)*(volatile uint8_t *)(uintptr_t)(FROG_VGA_TEXT_BASE+i)=computer.screen[i];
        computer.screen_dirty=0;
    }
    computer_metrics[0]=0x42434f4du;computer_metrics[1]=computer.running;
    computer_metrics[2]=computer.commands;computer_metrics[3]=computer.received;
    computer_metrics[4]=computer.dropped;computer_metrics[5]=computer.vm.statements;
    computer_metrics[6]=(uint32_t)computer.vm.error;computer_metrics[7]=computer.vm.error_line;
    computer_metrics[8]=computer.length;computer_metrics[9]=computer.dirty;
    computer_metrics[10]=frog_csr_read(mcycle);++computer_metrics[11];
    computer_metrics[12]=computer.vm.wait_ms;computer_metrics[14]=computer.starts;
    computer_metrics[15]=milliseconds;
}
int main(void)
{
    computer_init(&computer);frog_vga_text_color_write(10,0);
    frog_ps2_set_enabled(1);frog_keyboard_input_init(&keyboard);frog_keyboard_input_clear(&keyboard);
    previous_cycles=frog_csr_read(mcycle);frog_demo_signature=0x42434f4du;
    frog_task tasks[]={{input_task,0,0},{runtime_task,0,0},{display_task,0,0}};
    for(;;)frog_cooperative_dispatch(tasks,3);
}
