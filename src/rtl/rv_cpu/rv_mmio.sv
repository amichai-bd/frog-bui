// MMIO register aperture
//----------------------------------------------------------
// 1. Hold the board-visible MMIO registers.
// 2. Return the addressed register word in Q104H.
// 3. Drive the FPGA-visible outputs and read back the FPGA-visible inputs.
//----------------------------------------------------------
// The UART host/control window is a register subset of this aperture rather than a
// separate fanout target. Its low words expose packetized application input;
// the remaining legacy debug words stay reserved because packet debug bypasses
// CPU MMIO.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_mmio
(
    input  logic               clk,
    input  logic               rst,
    input  logic               ready_Q103H,  // response advance enable
    input  rv_pkg::t_mem_word_req      req_Q103H,
    input  rv_pkg::t_mem_word_req      host_req,
    input  rv_pkg::t_fpga_inputs       fpga_inputs,
    input  rv_pkg::t_vga_status        vga_status,
    input  rv_pkg::t_mmio_ps2_status   ps2_status,
    input  rv_pkg::t_uart_application_input_status application_input_status,

    output logic [rv_pkg::RV_XLEN-1:0] rd_word_Q104H,
    output logic [rv_pkg::RV_XLEN-1:0] host_rd_word,
    output rv_pkg::t_fpga_outputs      fpga_outputs,
    output rv_pkg::t_mmio_regs         mmio_regs,
    output rv_pkg::t_mmio_ps2_pulses   ps2_pulses,
    output logic                       ps2_pop,
    output rv_pkg::t_uart_application_input_req application_input_req
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [31:0]        reg_offset_Q103H;
    logic [31:0]        host_reg_offset;
    logic [rv_pkg::RV_XLEN-1:0] rd_word_Q103H;
    logic [rv_pkg::RV_XLEN-1:0] host_rd_word_Q103H;
    logic [rv_pkg::RV_XLEN-1:0] merged_word_Q103H;
    logic [rv_pkg::RV_XLEN-1:0] host_merged_word;
    logic [rv_pkg::RV_XLEN-1:0] vga_status_word;
    logic [rv_pkg::RV_XLEN-1:0] ps2_data_word;
    logic [rv_pkg::RV_XLEN-1:0] ps2_status_word;
    logic [rv_pkg::RV_XLEN-1:0] uart_status_word;
    logic [rv_pkg::RV_XLEN-1:0] uart_rx_data_word;
    logic               ps2_control_write_accepted;
    logic               host_ps2_control_write_accepted;
    logic               uart_control_write_accepted;
    logic               host_uart_control_write_accepted;
    rv_pkg::t_mmio_regs next_mmio_regs;
    (* ASYNC_REG = "TRUE" *) rv_pkg::t_vga_status vga_status_meta_Q1H;
    (* ASYNC_REG = "TRUE" *) rv_pkg::t_vga_status vga_status_sync_Q2H;

    // The shaped request carries a word index; the offset table is byte based
    assign reg_offset_Q103H = {req_Q103H.word_idx[29:0], 2'b00};
    assign host_reg_offset = {host_req.word_idx[29:0], 2'b00};
    assign vga_status_word = {
        29'b0,
        vga_status_sync_Q2H.vblank,
        vga_status_sync_Q2H.hblank,
        vga_status_sync_Q2H.visible
    } & rv_pkg::MMIO_VGA_STATUS_RD_MASK;
    assign ps2_data_word = ps2_status.rd_valid ?
                           ({22'b0, ps2_status.rd_entry} & rv_pkg::MMIO_PS2_DATA_RD_MASK) :
                           '0;
    assign ps2_status_word = {
        20'b0,
        ps2_status.clock_activity_seen,
        ps2_status.error_seen,
        ps2_status.frame_error_seen,
        ps2_status.parity_error_seen,
        ps2_status.overflow_seen,
        ps2_status.fifo_count,
        ps2_status.fifo_full,
        ps2_status.fifo_empty,
        ps2_status.rd_valid
    } & rv_pkg::MMIO_PS2_STATUS_RD_MASK;
    always_comb begin
        uart_status_word = '0;
        uart_status_word[rv_pkg::MMIO_UART_STATUS_INPUT_READY_BIT] =
            application_input_status.ready;
        uart_status_word[rv_pkg::MMIO_UART_STATUS_INPUT_FULL_BIT] =
            application_input_status.full;
        uart_status_word[rv_pkg::MMIO_UART_STATUS_INPUT_COUNT_LSB +:
                         rv_pkg::UART_APPLICATION_INPUT_COUNT_W] =
            application_input_status.count;
        uart_status_word[rv_pkg::MMIO_UART_STATUS_INPUT_OVERFLOW_BIT] =
            application_input_status.overflow_seen;
        uart_status_word = uart_status_word & rv_pkg::MMIO_UART_STATUS_RD_MASK;
    end

    always_comb begin
        unique case (host_reg_offset)
            rv_pkg::MMIO_STATUS_OFFSET:         host_rd_word_Q103H = uart_status_word;
            rv_pkg::MMIO_CONTROL_OFFSET:        host_rd_word_Q103H = '0;
            rv_pkg::MMIO_RX_DATA_OFFSET:        host_rd_word_Q103H = uart_rx_data_word;
            rv_pkg::MMIO_TX_DATA_OFFSET:        host_rd_word_Q103H = '0;
            rv_pkg::MMIO_DEBUG_ADDR_OFFSET:     host_rd_word_Q103H = '0;
            rv_pkg::MMIO_DEBUG_DATA_OFFSET:     host_rd_word_Q103H = '0;
            rv_pkg::MMIO_HEX0_OFFSET:           host_rd_word_Q103H = mmio_regs.hex[0];
            rv_pkg::MMIO_HEX1_OFFSET:           host_rd_word_Q103H = mmio_regs.hex[1];
            rv_pkg::MMIO_HEX2_OFFSET:           host_rd_word_Q103H = mmio_regs.hex[2];
            rv_pkg::MMIO_HEX3_OFFSET:           host_rd_word_Q103H = mmio_regs.hex[3];
            rv_pkg::MMIO_HEX4_OFFSET:           host_rd_word_Q103H = mmio_regs.hex[4];
            rv_pkg::MMIO_HEX5_OFFSET:           host_rd_word_Q103H = mmio_regs.hex[5];
            rv_pkg::MMIO_LEDR_OFFSET:           host_rd_word_Q103H = mmio_regs.ledr;
            rv_pkg::MMIO_SW_OFFSET:             host_rd_word_Q103H = {22'b0, fpga_inputs.sw};
            rv_pkg::MMIO_KEY_OFFSET:            host_rd_word_Q103H = {30'b0, fpga_inputs.key};
            rv_pkg::MMIO_JOYSTICK_X_OFFSET: host_rd_word_Q103H =
                {20'b0, fpga_inputs.joystick_x} & rv_pkg::MMIO_JOYSTICK_X_RD_MASK;
            rv_pkg::MMIO_JOYSTICK_Y_OFFSET: host_rd_word_Q103H =
                {20'b0, fpga_inputs.joystick_y} & rv_pkg::MMIO_JOYSTICK_Y_RD_MASK;
            rv_pkg::MMIO_JOYSTICK_STATUS_OFFSET: host_rd_word_Q103H =
                {31'b0, fpga_inputs.joystick_pressed} & rv_pkg::MMIO_JOYSTICK_STATUS_RD_MASK;
            rv_pkg::MMIO_VGA_TEXT_COLOR_OFFSET: host_rd_word_Q103H = mmio_regs.vga_text_color;
            rv_pkg::MMIO_VGA_STATUS_OFFSET:     host_rd_word_Q103H = vga_status_word;
            rv_pkg::MMIO_PS2_DATA_OFFSET:       host_rd_word_Q103H = ps2_data_word;
            rv_pkg::MMIO_PS2_STATUS_OFFSET:     host_rd_word_Q103H = ps2_status_word;
            rv_pkg::MMIO_PS2_CONTROL_OFFSET:    host_rd_word_Q103H =
                {31'b0, mmio_regs.ps2_enable} & rv_pkg::MMIO_PS2_CONTROL_RD_MASK;
            default:                            host_rd_word_Q103H = '0;
        endcase
    end
    assign uart_rx_data_word = {24'b0, application_input_status.data} &
                               rv_pkg::MMIO_UART_RX_DATA_RD_MASK;

    //----------------------------------------------------------
    // Register read
    //----------------------------------------------------------

    // Read live SW/KEY inputs directly; reserved and unmapped bits return zero.
    always_comb begin
        unique case (reg_offset_Q103H)
            rv_pkg::MMIO_STATUS_OFFSET:     rd_word_Q103H = uart_status_word;
            rv_pkg::MMIO_CONTROL_OFFSET:    rd_word_Q103H = '0;
            rv_pkg::MMIO_RX_DATA_OFFSET:    rd_word_Q103H = uart_rx_data_word;
            rv_pkg::MMIO_TX_DATA_OFFSET:    rd_word_Q103H = '0;
            rv_pkg::MMIO_DEBUG_ADDR_OFFSET: rd_word_Q103H = '0;
            rv_pkg::MMIO_DEBUG_DATA_OFFSET: rd_word_Q103H = '0;
            rv_pkg::MMIO_HEX0_OFFSET:           rd_word_Q103H = mmio_regs.hex[0];
            rv_pkg::MMIO_HEX1_OFFSET:           rd_word_Q103H = mmio_regs.hex[1];
            rv_pkg::MMIO_HEX2_OFFSET:           rd_word_Q103H = mmio_regs.hex[2];
            rv_pkg::MMIO_HEX3_OFFSET:           rd_word_Q103H = mmio_regs.hex[3];
            rv_pkg::MMIO_HEX4_OFFSET:           rd_word_Q103H = mmio_regs.hex[4];
            rv_pkg::MMIO_HEX5_OFFSET:           rd_word_Q103H = mmio_regs.hex[5];
            rv_pkg::MMIO_LEDR_OFFSET:           rd_word_Q103H = mmio_regs.ledr;
            rv_pkg::MMIO_SW_OFFSET:             rd_word_Q103H = {22'b0, fpga_inputs.sw};
            rv_pkg::MMIO_KEY_OFFSET:            rd_word_Q103H = {30'b0, fpga_inputs.key};
            rv_pkg::MMIO_JOYSTICK_X_OFFSET: rd_word_Q103H =
                {20'b0, fpga_inputs.joystick_x} & rv_pkg::MMIO_JOYSTICK_X_RD_MASK;
            rv_pkg::MMIO_JOYSTICK_Y_OFFSET: rd_word_Q103H =
                {20'b0, fpga_inputs.joystick_y} & rv_pkg::MMIO_JOYSTICK_Y_RD_MASK;
            rv_pkg::MMIO_JOYSTICK_STATUS_OFFSET: rd_word_Q103H =
                {31'b0, fpga_inputs.joystick_pressed} & rv_pkg::MMIO_JOYSTICK_STATUS_RD_MASK;
            rv_pkg::MMIO_VGA_TEXT_COLOR_OFFSET: rd_word_Q103H = mmio_regs.vga_text_color;
            rv_pkg::MMIO_VGA_STATUS_OFFSET:     rd_word_Q103H = vga_status_word;
            rv_pkg::MMIO_PS2_DATA_OFFSET:       rd_word_Q103H = ps2_data_word;
            rv_pkg::MMIO_PS2_STATUS_OFFSET:     rd_word_Q103H = ps2_status_word;
            rv_pkg::MMIO_PS2_CONTROL_OFFSET:    rd_word_Q103H =
                {31'b0, mmio_regs.ps2_enable} & rv_pkg::MMIO_PS2_CONTROL_RD_MASK;
            default:                    rd_word_Q103H = '0;
        endcase
    end

    // Pop and clear side effects occur only when the memory stage advances.
    assign ps2_pop = ((ready_Q103H && req_Q103H.rd_en &&
                      (reg_offset_Q103H == rv_pkg::MMIO_PS2_DATA_OFFSET)) ||
                     (host_req.rd_en &&
                      (host_reg_offset == rv_pkg::MMIO_PS2_DATA_OFFSET))) &&
                     ps2_status.rd_valid;
    assign ps2_control_write_accepted = ready_Q103H && req_Q103H.wr_en &&
                                        (reg_offset_Q103H == rv_pkg::MMIO_PS2_CONTROL_OFFSET);
    assign host_ps2_control_write_accepted = host_req.wr_en &&
        (host_reg_offset == rv_pkg::MMIO_PS2_CONTROL_OFFSET);
    assign ps2_pulses.clear_fifo =
        (ps2_control_write_accepted &&
         merged_word_Q103H[rv_pkg::MMIO_PS2_CONTROL_CLEAR_FIFO_BIT]) ||
        (host_ps2_control_write_accepted &&
         host_merged_word[rv_pkg::MMIO_PS2_CONTROL_CLEAR_FIFO_BIT]);
    assign ps2_pulses.clear_errors =
        (ps2_control_write_accepted &&
         merged_word_Q103H[rv_pkg::MMIO_PS2_CONTROL_CLEAR_ERRORS_BIT]) ||
        (host_ps2_control_write_accepted &&
         host_merged_word[rv_pkg::MMIO_PS2_CONTROL_CLEAR_ERRORS_BIT]);
    assign application_input_req.pop =
        ((ready_Q103H && req_Q103H.rd_en &&
          (reg_offset_Q103H == rv_pkg::MMIO_RX_DATA_OFFSET)) ||
         (host_req.rd_en &&
          (host_reg_offset == rv_pkg::MMIO_RX_DATA_OFFSET))) &&
        application_input_status.ready;
    assign uart_control_write_accepted = ready_Q103H && req_Q103H.wr_en &&
                                         req_Q103H.lane_wr_en[0] &&
                                         (reg_offset_Q103H == rv_pkg::MMIO_CONTROL_OFFSET);
    assign host_uart_control_write_accepted = host_req.wr_en &&
        host_req.lane_wr_en[0] &&
        (host_reg_offset == rv_pkg::MMIO_CONTROL_OFFSET);
    assign application_input_req.clear =
        (uart_control_write_accepted &&
         merged_word_Q103H[rv_pkg::MMIO_UART_CONTROL_CLEAR_RX_BIT]) ||
        (host_uart_control_write_accepted &&
         host_merged_word[rv_pkg::MMIO_UART_CONTROL_CLEAR_RX_BIT]);
    assign application_input_req.clear_errors =
        (uart_control_write_accepted &&
         merged_word_Q103H[rv_pkg::MMIO_UART_CONTROL_CLEAR_ERRORS_BIT]) ||
        (host_uart_control_write_accepted &&
         host_merged_word[rv_pkg::MMIO_UART_CONTROL_CLEAR_ERRORS_BIT]);

    //----------------------------------------------------------
    // Register write
    //----------------------------------------------------------

    // Merge enabled byte lanes with the current addressed-register value.
    assign merged_word_Q103H = rv_pkg::mmio_merge_word(rd_word_Q103H,
                                               req_Q103H.wr_word,
                                               req_Q103H.lane_wr_en);
    assign host_merged_word = rv_pkg::mmio_merge_word(host_rd_word_Q103H,
                                                host_req.wr_word,
                                                host_req.lane_wr_en);

    // Decode writes, mask reserved bits, and ignore read-only devices.
    always_comb begin
        next_mmio_regs = mmio_regs;

        if (req_Q103H.wr_en) begin
            unique case (reg_offset_Q103H)
                rv_pkg::MMIO_HEX0_OFFSET:           next_mmio_regs.hex[0] = merged_word_Q103H & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX1_OFFSET:           next_mmio_regs.hex[1] = merged_word_Q103H & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX2_OFFSET:           next_mmio_regs.hex[2] = merged_word_Q103H & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX3_OFFSET:           next_mmio_regs.hex[3] = merged_word_Q103H & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX4_OFFSET:           next_mmio_regs.hex[4] = merged_word_Q103H & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX5_OFFSET:           next_mmio_regs.hex[5] = merged_word_Q103H & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_LEDR_OFFSET:           next_mmio_regs.ledr = merged_word_Q103H & rv_pkg::MMIO_LEDR_WR_MASK;
                rv_pkg::MMIO_VGA_TEXT_COLOR_OFFSET: next_mmio_regs.vga_text_color = merged_word_Q103H & rv_pkg::MMIO_VGA_TEXT_COLOR_WR_MASK;
                rv_pkg::MMIO_PS2_CONTROL_OFFSET: begin
                    if (ps2_control_write_accepted) begin
                        next_mmio_regs.ps2_enable =
                            merged_word_Q103H[rv_pkg::MMIO_PS2_CONTROL_ENABLE_BIT];
                    end
                end
                default:                    next_mmio_regs = mmio_regs;
            endcase
        end

        if (host_req.wr_en) begin
            unique case (host_reg_offset)
                rv_pkg::MMIO_HEX0_OFFSET:           next_mmio_regs.hex[0] = host_merged_word & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX1_OFFSET:           next_mmio_regs.hex[1] = host_merged_word & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX2_OFFSET:           next_mmio_regs.hex[2] = host_merged_word & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX3_OFFSET:           next_mmio_regs.hex[3] = host_merged_word & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX4_OFFSET:           next_mmio_regs.hex[4] = host_merged_word & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_HEX5_OFFSET:           next_mmio_regs.hex[5] = host_merged_word & rv_pkg::MMIO_HEX_WR_MASK;
                rv_pkg::MMIO_LEDR_OFFSET:           next_mmio_regs.ledr = host_merged_word & rv_pkg::MMIO_LEDR_WR_MASK;
                rv_pkg::MMIO_VGA_TEXT_COLOR_OFFSET: next_mmio_regs.vga_text_color = host_merged_word & rv_pkg::MMIO_VGA_TEXT_COLOR_WR_MASK;
                rv_pkg::MMIO_PS2_CONTROL_OFFSET: begin
                    if (host_ps2_control_write_accepted) begin
                        next_mmio_regs.ps2_enable =
                            host_merged_word[rv_pkg::MMIO_PS2_CONTROL_ENABLE_BIT];
                    end
                end
                default: next_mmio_regs = next_mmio_regs;
            endcase
        end
    end

    //----------------------------------------------------------
    // Board-visible outputs
    //----------------------------------------------------------

    assign fpga_outputs.hex0 = mmio_regs.hex[0][7:0];
    assign fpga_outputs.hex1 = mmio_regs.hex[1][7:0];
    assign fpga_outputs.hex2 = mmio_regs.hex[2][7:0];
    assign fpga_outputs.hex3 = mmio_regs.hex[3][7:0];
    assign fpga_outputs.hex4 = mmio_regs.hex[4][7:0];
    assign fpga_outputs.hex5 = mmio_regs.hex[5][7:0];
    assign fpga_outputs.ledr = mmio_regs.ledr[9:0];

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    // A held stage repeats the same write, which merges to the same word
    `DFF_RST_VAL(mmio_regs, next_mmio_regs, clk, rst, rv_pkg::MMIO_REGS_RESET_VALUE)

    // Q103H -> Q104H, so an MMIO read answers on the same stage as a DMEM read
    `DFF_RST_EN(rd_word_Q104H, rd_word_Q103H, clk, ready_Q103H, rst, '0)
    `DFF_RST(host_rd_word, host_rd_word_Q103H, clk, rst)

    // FROG_RTL_EXCEPTION: cdc - pixel-domain status is observed through a
    // direct two-stage synchronizer before CPU software reads it.
    always_ff @(posedge clk) begin
        if (rst) begin
            vga_status_meta_Q1H <= '0;
            vga_status_sync_Q2H <= '0;
        end else begin
            vga_status_meta_Q1H <= vga_status;
            vga_status_sync_Q2H <= vga_status_meta_Q1H;
        end
    end

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(mmio_rd_word_known, clk, rst, rd_word_Q103H)
    `FROG_ASSERT_KNOWN(mmio_regs_known, clk, rst, mmio_regs)
    `FROG_ASSERT_KNOWN(mmio_vga_status_known, clk, rst, vga_status_sync_Q2H)
    `FROG_ASSERT_KNOWN(mmio_ps2_status_known, clk, rst, ps2_status)
    `FROG_ASSERT_KNOWN(mmio_ps2_side_effects_known, clk, rst,
                       {ps2_pop, ps2_pulses})
    `FROG_ASSERT_KNOWN(mmio_uart_input_status_known, clk, rst,
                       application_input_status)
    `FROG_ASSERT_KNOWN(mmio_uart_input_side_effects_known, clk, rst,
                       application_input_req)
    `FROG_ASSERT_STABLE_WHEN(mmio_rd_word_stable_when_held, clk, rst,
                             !ready_Q103H, rd_word_Q104H)

    `FROG_ASSERT_NEVER(mmio_write_without_lanes, clk, rst,
                       req_Q103H.wr_en && (req_Q103H.lane_wr_en == rv_pkg::MEM_BYTE_EN_NONE))

    // A read-only input register must not become writable by accident.
    `FROG_ASSERT(mmio_input_regs_read_only, clk, rst,
                 (req_Q103H.wr_en && ((reg_offset_Q103H == rv_pkg::MMIO_SW_OFFSET) ||
                                      (reg_offset_Q103H == rv_pkg::MMIO_KEY_OFFSET) ||
                                      (reg_offset_Q103H == rv_pkg::MMIO_STATUS_OFFSET) ||
                                      (reg_offset_Q103H == rv_pkg::MMIO_RX_DATA_OFFSET) ||
                                      (reg_offset_Q103H == rv_pkg::MMIO_PS2_DATA_OFFSET) ||
                                      (reg_offset_Q103H == rv_pkg::MMIO_PS2_STATUS_OFFSET))) |->
                     (next_mmio_regs == mmio_regs))

endmodule
