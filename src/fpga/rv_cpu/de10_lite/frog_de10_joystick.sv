// Board-only ADC binding; digital sampler is independently testable.
module frog_de10_joystick (
    input  logic        ref_clk_50MHz,
    input  logic        rst_ref,
    input  logic        clk,
    input  logic        rst,
    output logic [11:0] joystick_x,
    output logic [11:0] joystick_y
);
`ifdef FROG_QUARTUS
    wire [4:0] adc_pll_clocks;
    wire adc_pll_locked;
    logic adc_rst;
    logic command_valid;
    logic command_ready;
    logic [4:0] command_channel;
    logic response_valid;
    logic [4:0] response_channel;
    logic [11:0] response_data;

    // A full-width PLL bus makes C0 selection explicit: 50 / 5 = 10 MHz.
    altpll #(
        .intended_device_family ("MAX 10"),
        .operation_mode         ("NORMAL"),
        .inclk0_input_frequency (20000),
        .clk0_multiply_by       (1),
        .clk0_divide_by         (5),
        .compensate_clock       ("CLK0"),
        .width_clock            (5)
    ) u_adc_pll (
        .inclk  ({1'b0, ref_clk_50MHz}),
        .areset (rst_ref),
        .clk    (adc_pll_clocks),
        .locked (adc_pll_locked),
        .clkena (6'b111111),
        .extclkena (4'b1111),
        .pfdena (1'b1),
        .pllena (1'b1)
    );

    rv_button_reset_sync u_rv_button_reset_sync_adc (
        .clk (clk), .async_reset (rst || !adc_pll_locked), .rst (adc_rst)
    );

    frog_joystick_adc u_frog_joystick_adc (
        .clock_clk (clk),
        .reset_sink_reset_n (!adc_rst),
        .adc_pll_clock_clk (adc_pll_clocks[0]),
        .adc_pll_locked_export (adc_pll_locked),
        .command_valid (command_valid),
        .command_ready (command_ready),
        .command_channel (command_channel),
        .command_startofpacket (1'b1),
        .command_endofpacket (1'b1),
        .response_valid (response_valid),
        .response_channel (response_channel),
        .response_data (response_data),
        .response_startofpacket (),
        .response_endofpacket ()
    );

    frog_joystick_sampler u_frog_joystick_sampler (
        .clk (clk), .rst (adc_rst),
        .command_valid (command_valid), .command_ready (command_ready),
        .command_channel (command_channel),
        .response_valid (response_valid), .response_channel (response_channel),
        .response_data (response_data),
        .joystick_x (joystick_x), .joystick_y (joystick_y)
    );
`else
    // Portable board simulation has no analog source. DV drives the sampler
    // response interface or t_fpga_inputs explicitly to test nonzero samples.
    assign joystick_x = '0;
    assign joystick_y = '0;
`endif
endmodule
