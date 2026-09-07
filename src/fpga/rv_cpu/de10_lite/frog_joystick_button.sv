// Active-low external joystick switch: synchronize, then qualify both edges.
`include "../../../rtl/common/macros.svh"

module frog_joystick_button #(
    parameter int unsigned DEBOUNCE_CYCLES = 250000 // 10 ms at 25 MHz
) (
    input  logic clk,
    input  logic rst,
    input  logic button_n,
    output logic pressed
);
    localparam int COUNT_W = (DEBOUNCE_CYCLES > 1) ? $clog2(DEBOUNCE_CYCLES) : 1;
    (* preserve, altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *)
    (* ASYNC_REG = "TRUE" *) logic button_meta_Q1H;
    (* preserve, altera_attribute = "-name SYNCHRONIZER_IDENTIFICATION FORCED_IF_ASYNCHRONOUS" *)
    (* ASYNC_REG = "TRUE" *) logic button_sync_Q2H;
    logic [COUNT_W-1:0] count;
    logic [COUNT_W-1:0] next_count;
    logic next_pressed;
    logic matches_state;
    logic qualified;

    assign matches_state = (!button_sync_Q2H == pressed);
    assign qualified = !matches_state && (count == COUNT_W'(DEBOUNCE_CYCLES - 1));
    assign next_count = (matches_state || qualified) ? '0 : count + 1'b1;
    assign next_pressed = qualified ? !button_sync_Q2H : pressed;

    // Only the first stage sees the asynchronous pin. Reset means released.
    // FROG_RTL_EXCEPTION: cdc - explicit two-stage asynchronous input receiver.
    always_ff @(posedge clk) begin
        if (rst) begin
            button_meta_Q1H <= 1'b1;
            button_sync_Q2H <= 1'b1;
        end else begin
            button_meta_Q1H <= button_n;
            button_sync_Q2H <= button_meta_Q1H;
        end
    end
    `DFF_RST(count, next_count, clk, rst)
    `DFF_RST(pressed, next_pressed, clk, rst)

    `FROG_ASSERT_NO_RST(button_debounce_parameter, clk, DEBOUNCE_CYCLES > 0)
    `FROG_ASSERT(button_count_range, clk, rst, count < DEBOUNCE_CYCLES)
    `FROG_ASSERT_KNOWN(button_pressed_known, clk, rst, pressed)
    `FROG_ASSERT_STABLE_WHEN(button_stable_until_qualified, clk, rst, !qualified, pressed)
endmodule
