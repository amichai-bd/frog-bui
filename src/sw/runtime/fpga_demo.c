#include <stdbool.h>
#include <stdint.h>

#include <frog/mmio.h>
#include <frog/vga_text.h>

#define FROG_FPGA_DEMO_READY 0x46504741u
#define FROG_FPGA_DEMO_WAITING 0x001u
#define FROG_FPGA_DEMO_ANSWER_READY 0x002u
#define FROG_FPGA_DEMO_DONE 0x155u

#define FROG_FPGA_DEMO_QUESTION_ROW 8u
#define FROG_FPGA_DEMO_QUESTION_COLUMN 32u
#define FROG_FPGA_DEMO_ANSWER_ROW 10u
#define FROG_FPGA_DEMO_PROMPT_COLUMN 32u
#define FROG_FPGA_DEMO_ANSWER_COLUMN 40u
#define FROG_FPGA_DEMO_HELP_ROW 12u
#define FROG_FPGA_DEMO_HELP_COLUMN 20u
#define FROG_FPGA_DEMO_ACK_ROW 14u
#define FROG_FPGA_DEMO_ACK_COLUMN 26u

#define FROG_FPGA_DEMO_QUESTION "WHAT IS 2 + 2?"
#define FROG_FPGA_DEMO_PROMPT "ANSWER: ____"
#define FROG_FPGA_DEMO_HELP "UART: HALT, WRITE ANSWER, FLAG=2, RESUME"
#define FROG_FPGA_DEMO_ACK "ANSWER RECEIVED - THANK YOU"

volatile uint32_t frog_demo_signature
    __attribute__((section(".frog_signature")));

static void frog_fpga_demo_initialize(void)
{
    frog_vga_text_clear();
    frog_vga_text_color_write(0x00u, 0x0fu);
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_QUESTION_ROW,
        FROG_FPGA_DEMO_QUESTION_COLUMN,
        FROG_FPGA_DEMO_QUESTION
    );
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_ANSWER_ROW,
        FROG_FPGA_DEMO_PROMPT_COLUMN,
        FROG_FPGA_DEMO_PROMPT
    );
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_HELP_ROW,
        FROG_FPGA_DEMO_HELP_COLUMN,
        FROG_FPGA_DEMO_HELP
    );
    frog_demo_signature = FROG_FPGA_DEMO_READY;
    frog_ledr_write(FROG_FPGA_DEMO_WAITING);
}

static bool frog_fpga_demo_answer_ready(void)
{
    return frog_ledr_read() == FROG_FPGA_DEMO_ANSWER_READY;
}

static void frog_fpga_demo_acknowledge(void)
{
    (void)frog_vga_text_write_string(
        FROG_FPGA_DEMO_ACK_ROW,
        FROG_FPGA_DEMO_ACK_COLUMN,
        FROG_FPGA_DEMO_ACK
    );
    frog_ledr_write(FROG_FPGA_DEMO_DONE);
}

int main(void)
{
    frog_fpga_demo_initialize();

    while (!frog_fpga_demo_answer_ready()) {
        // The UART/debug host halts the CPU before writing the answer and flag.
    }
    frog_fpga_demo_acknowledge();

    for (;;) {
    }
}
