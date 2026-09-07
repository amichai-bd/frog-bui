// Alternate ADC1 channels 1/2 (DE10-Lite Arduino A0/A1).
`include "../../../rtl/common/macros.svh"

module frog_joystick_sampler (
    input  logic        clk,
    input  logic        rst,
    output logic        command_valid,
    input  logic        command_ready,
    output logic [4:0]  command_channel,
    input  logic        response_valid,
    input  logic [4:0]  response_channel,
    input  logic [11:0] response_data,
    output logic [11:0] joystick_x,
    output logic [11:0] joystick_y
);
    logic select_y;
    logic next_select_y;
    logic [11:0] next_joystick_x;
    logic [11:0] next_joystick_y;

    // Hold command fields while the ADC applies backpressure.
    assign command_valid = !rst;
    assign command_channel = select_y ? 5'd2 : 5'd1;
    assign next_select_y = (command_valid && command_ready) ? !select_y : select_y;

    // Responses are tagged and registered in the platform clock domain.
    assign next_joystick_x = (response_valid && response_channel == 5'd1) ?
                              response_data : joystick_x;
    assign next_joystick_y = (response_valid && response_channel == 5'd2) ?
                              response_data : joystick_y;
    `DFF_RST(select_y, next_select_y, clk, rst)
    `DFF_RST(joystick_x, next_joystick_x, clk, rst)
    `DFF_RST(joystick_y, next_joystick_y, clk, rst)

    `FROG_ASSERT_STABLE_WHEN(joystick_command_held, clk, rst,
                            command_valid && !command_ready, command_channel)
    `FROG_ASSERT_KNOWN(joystick_samples_known, clk, rst, {joystick_x, joystick_y})
endmodule
