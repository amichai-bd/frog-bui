// Reusable executable SoC software-image harness.
// All controlled memory backdoors are confined to this adapter; tests use the
// public CPU debug, FPGA-input, MMIO, VGA-output, and retire boundaries.

`timescale 1ns / 1ps
`include "common/macros.svh"

module soc_software_harness
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
();
    localparam logic [31:0] IMAGE_POISON_WORD = 32'ha5a5_a5a5;
    localparam logic [7:0]  IMAGE_POISON_BYTE = 8'ha5;
    localparam int DEBUG_WAIT_CYCLES = 64;
    localparam int VGA_FRAME_GUARD_CYCLES = FROG_VGA_H_TOTAL * FROG_VGA_V_TOTAL * 2;
    localparam int UART_CLKS_PER_BIT = 4;
    localparam int UART_TRANSACTION_WAIT_CYCLES = 4096;

    logic clk;
    logic clk_25MHz;
    logic debug_halt_ack;
    t_debug_mem_resp debug_mem_resp;
    logic cpu_debug_halt_req;
    logic cpu_debug_pc_rst;
    t_debug_mem_req selected_debug_mem_req;
    t_debug_mem_req uart_debug_mem_req;
    logic uart_debug_mem_req_valid;
    logic uart_debug_halt_req;
    logic uart_debug_pc_rst;
    uart_ctrl_pkg::t_uart_ctrl_debug_req uart_debug_req;
    logic uart_debug_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_debug_resp uart_debug_resp;
    uart_ctrl_pkg::t_uart_ctrl_application_input_req uart_application_input_req;
    logic uart_application_input_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_application_input_resp uart_application_input_resp;
    uart_ctrl_pkg::t_uart_ctrl_application_input_req uart_ps2_input_req;
    logic uart_ps2_input_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_application_input_resp uart_ps2_input_resp;
    uart_ctrl_pkg::t_uart_ctrl_mmio_req uart_mmio_req;
    logic uart_mmio_req_valid;
    uart_ctrl_pkg::t_uart_ctrl_mmio_resp uart_mmio_resp;
    logic [15:0] uart_crc_error_count;
    logic [15:0] uart_frame_error_count;
    logic uart_serial_rx;
    logic uart_serial_tx;
    logic uart_transaction_active;
    logic [RV_INSN_W-1:0] imem_instruction_Q101H;
    logic [RV_ADDR_W-1:0] imem_word_addr_Q100H;
    logic                 imem_rd_en_Q100H;
    t_core2mem_req        core2dmem_req_Q103H;
    logic                 core2dmem_req_valid_Q103H;
    logic                 core2dmem_ready_Q103H;
    logic [RV_XLEN-1:0]   dmem_rd_data_Q104H;
    t_fpga_inputs         fpga_inputs;
    t_fpga_outputs        fpga_outputs;
    t_mmio_regs           mmio_regs;
    t_vga_outputs         vga_outputs;
    t_vga_status          vga_status;

    int unsigned imem_loaded_words;
    int unsigned dmem_loaded_words;
    int unsigned text_loaded_bytes;
    int unsigned font_loaded_bytes;
    logic [31:0] imem_initial_word;
    logic [31:0] imem_last_word;
    logic [31:0] dmem_initial_word;
    logic [31:0] dmem_last_word;
    int unsigned text_sentinel_address;
    logic [7:0] text_sentinel_value;
    logic [7:0] text_last_value;
    int unsigned font_sentinel_address;
    logic [7:0] font_sentinel_value;
    logic [7:0] font_last_value;
    int unsigned retire_count;
    int unsigned retire_count_during_uart_transaction;
    int unsigned uart_status_retire_count;
    int unsigned uart_rx_data_retire_count;
    logic [7:0] uart_rx_data_retired;
    logic [3:0] uart_rx_data_retired_byte_en;
    int unsigned uart_application_request_count;
    int unsigned uart_ps2_input_request_count;
    int unsigned uart_debug_request_count;
    int unsigned uart_mmio_request_count;
    int unsigned uart_debug_memory_request_count;
    int unsigned uart_debug_halt_cycle_count;
    int unsigned uart_debug_pc_reset_count;
    int unsigned cpu_halt_during_uart_transaction_count;

    rv_cpu_tb_if tb_if(clk);

    rv_cpu u_rv_cpu (
        .clk                        (clk),
        .rst                        (tb_if.rst),
        .debug_halt_req             (cpu_debug_halt_req),
        .debug_pc_rst               (cpu_debug_pc_rst),
        .debug_halt_ack             (debug_halt_ack),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .retire_Q104H               (tb_if.retire_Q104H),
        .retire_valid_Q104H         (tb_if.retire_valid_Q104H)
    );

    rv_memory_subsystem u_rv_memory_subsystem (
        .clk                        (clk),
        .clk_25MHz                  (clk_25MHz),
        .rst                        (tb_if.rst),
        .rst_25MHz                  (tb_if.rst),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .debug_mem_req              (selected_debug_mem_req),
        .fpga_inputs                (fpga_inputs),
        .application_input_host_req       (uart_application_input_req),
        .application_input_host_req_valid (uart_application_input_req_valid),
        .ps2_input_host_req               (uart_ps2_input_req),
        .ps2_input_host_req_valid         (uart_ps2_input_req_valid),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .debug_mem_resp             (debug_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs),
        .vga_outputs                (vga_outputs),
        .vga_status                 (vga_status),
        .application_input_host_resp (uart_application_input_resp),
        .ps2_input_host_resp          (uart_ps2_input_resp)
    );

    assign cpu_debug_halt_req = !tb_if.run_phase || uart_debug_halt_req;
    assign cpu_debug_pc_rst = tb_if.debug_pc_rst || uart_debug_pc_rst;
    assign selected_debug_mem_req = uart_debug_mem_req_valid ?
                                    uart_debug_mem_req : tb_if.debug_mem_req;
    assign uart_mmio_resp.ready = uart_mmio_req_valid;
    assign uart_mmio_resp.status = uart_ctrl_pkg::UART_CTRL_STATUS_UNKNOWN_OPCODE;
    assign uart_mmio_resp.rd_data = '0;

    uart_ctrl #(
        .CLKS_PER_BIT     (UART_CLKS_PER_BIT),
        .USE_DEBUG_MEMORY (1'b1)
    ) u_uart_ctrl (
        .clk                         (clk),
        .rst                         (tb_if.rst),
        .uart_rx                     (uart_serial_rx),
        .uart_tx                     (uart_serial_tx),
        .mmio_req                    (uart_mmio_req),
        .mmio_req_valid              (uart_mmio_req_valid),
        .mmio_resp                   (uart_mmio_resp),
        .debug_req                   (uart_debug_req),
        .debug_req_valid             (uart_debug_req_valid),
        .debug_resp                  (uart_debug_resp),
        .application_input_req       (uart_application_input_req),
        .application_input_req_valid (uart_application_input_req_valid),
        .application_input_resp      (uart_application_input_resp),
        .ps2_input_req               (uart_ps2_input_req),
        .ps2_input_req_valid         (uart_ps2_input_req_valid),
        .ps2_input_resp              (uart_ps2_input_resp),
        .crc_error_count             (uart_crc_error_count),
        .frame_error_count           (uart_frame_error_count)
    );

    rv_uart_debug_ctrl u_rv_uart_debug_ctrl (
        .clk                  (clk),
        .rst                  (tb_if.rst),
        .uart_req             (uart_debug_req),
        .uart_req_valid       (uart_debug_req_valid),
        .uart_resp            (uart_debug_resp),
        .debug_mem_req        (uart_debug_mem_req),
        .debug_mem_req_valid  (uart_debug_mem_req_valid),
        .debug_mem_resp       (debug_mem_resp),
        .debug_halt_ack       (debug_halt_ack),
        .debug_halt_req       (uart_debug_halt_req),
        .debug_pc_rst         (uart_debug_pc_rst)
    );

    assign tb_if.load_use_hazard_Q102H = 1'b0;
    assign tb_if.debug_mem_resp = debug_mem_resp;
    assign tb_if.debug_halt_ack = debug_halt_ack;

    initial clk = 1'b0;
    initial clk_25MHz = 1'b0;
    always #5 clk = ~clk;
    always #20 clk_25MHz = ~clk_25MHz;

    initial begin
        tb_if.rst = 1'b1;
        tb_if.run_phase = 1'b0;
        tb_if.debug_pc_rst = 1'b0;
        tb_if.debug_mem_req = '0;
        fpga_inputs = '0;
        fpga_inputs.ps2_clk = 1'b1;
        fpga_inputs.ps2_data = 1'b1;
        uart_serial_rx = 1'b1;
        uart_transaction_active = 1'b0;
    end

    always_ff @(posedge clk) begin
        if (tb_if.rst) begin
            retire_count <= 0;
            retire_count_during_uart_transaction <= 0;
            uart_status_retire_count <= 0;
            uart_rx_data_retire_count <= 0;
            uart_rx_data_retired <= '0;
            uart_rx_data_retired_byte_en <= '0;
            uart_application_request_count <= 0;
            uart_ps2_input_request_count <= 0;
            uart_debug_request_count <= 0;
            uart_mmio_request_count <= 0;
            uart_debug_memory_request_count <= 0;
            uart_debug_halt_cycle_count <= 0;
            uart_debug_pc_reset_count <= 0;
            cpu_halt_during_uart_transaction_count <= 0;
        end else begin
            if (tb_if.retire_valid_Q104H) begin
                retire_count <= retire_count + 1;
                if (uart_transaction_active)
                    retire_count_during_uart_transaction <=
                        retire_count_during_uart_transaction + 1;
                if (tb_if.retire_Q104H.mem_valid &&
                    !tb_if.retire_Q104H.mem_write &&
                    (tb_if.retire_Q104H.mem_addr ==
                     FROG_MMIO_BASE_ADDR + MMIO_STATUS_OFFSET))
                    uart_status_retire_count <= uart_status_retire_count + 1;
                if (tb_if.retire_Q104H.mem_valid &&
                    !tb_if.retire_Q104H.mem_write &&
                    (tb_if.retire_Q104H.mem_addr ==
                     FROG_MMIO_BASE_ADDR + MMIO_RX_DATA_OFFSET)) begin
                    uart_rx_data_retire_count <= uart_rx_data_retire_count + 1;
                    uart_rx_data_retired <= tb_if.retire_Q104H.mem_rdata[7:0];
                    uart_rx_data_retired_byte_en <=
                        tb_if.retire_Q104H.mem_byte_en;
                end
            end
            if (uart_application_input_req_valid)
                uart_application_request_count <=
                    uart_application_request_count + 1;
            if (uart_ps2_input_req_valid)
                uart_ps2_input_request_count <=
                    uart_ps2_input_request_count + 1;
            if (uart_debug_req_valid)
                uart_debug_request_count <= uart_debug_request_count + 1;
            if (uart_mmio_req_valid)
                uart_mmio_request_count <= uart_mmio_request_count + 1;
            if (uart_debug_mem_req_valid)
                uart_debug_memory_request_count <=
                    uart_debug_memory_request_count + 1;
            if (uart_debug_halt_req)
                uart_debug_halt_cycle_count <= uart_debug_halt_cycle_count + 1;
            if (uart_debug_pc_rst)
                uart_debug_pc_reset_count <= uart_debug_pc_reset_count + 1;
            if (uart_transaction_active && cpu_debug_halt_req)
                cpu_halt_during_uart_transaction_count <=
                    cpu_halt_during_uart_transaction_count + 1;
        end
    end

    function automatic bit valid_image_sha256(input string value);
        byte character;
        if (value.len() != 64)
            return 1'b0;
        for (int index = 0; index < value.len(); index++) begin
            character = value.getc(index);
            if (!(((character >= 8'h30) && (character <= 8'h39)) ||
                  ((character >= 8'h41) && (character <= 8'h46)) ||
                  ((character >= 8'h61) && (character <= 8'h66))))
                return 1'b0;
        end
        return 1'b1;
    endfunction

    task automatic fail_oracle(
        input string selector,
        input string image_sha256,
        input string oracle,
        input string detail,
        inout int unsigned errors
    );
        errors++;
        $display("FAIL selector=%s image_sha256=%s time=%0t oracle=%s %s",
                 selector, image_sha256, $time, oracle, detail);
    endtask

    task automatic check_word_value(
        input string selector,
        input string image_sha256,
        input string oracle,
        input logic [31:0] actual,
        input logic [31:0] expected,
        inout int unsigned checks,
        inout int unsigned errors
    );
        checks++;
        if (actual !== expected) begin
            fail_oracle(
                selector,
                image_sha256,
                oracle,
                $sformatf("expected=0x%08x observed=0x%08x", expected, actual),
                errors
            );
        end
    endtask

    task automatic check_byte_value(
        input string selector,
        input string image_sha256,
        input string oracle,
        input logic [7:0] actual,
        input logic [7:0] expected,
        inout int unsigned checks,
        inout int unsigned errors
    );
        checks++;
        if (actual !== expected) begin
            fail_oracle(
                selector,
                image_sha256,
                oracle,
                $sformatf("expected=0x%02x observed=0x%02x", expected, actual),
                errors
            );
        end
    endtask

    task automatic prepare_image(
        input string selector,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        int unsigned text_sentinel_value_arg;
        int unsigned text_last_value_arg;
        int unsigned font_sentinel_value_arg;
        int unsigned font_last_value_arg;
        int unsigned imem_initial_word_arg;
        int unsigned imem_last_word_arg;
        int unsigned dmem_initial_word_arg;
        int unsigned dmem_last_word_arg;
        bit plusargs_ok;

        if (!valid_image_sha256(image_sha256)) begin
            fail_oracle(selector, image_sha256, "image-sha256",
                        "required image hash must be exactly 64 hexadecimal characters",
                        errors);
            return;
        end
        plusargs_ok =
            $value$plusargs("IMEM_LOADED_WORDS=%d", imem_loaded_words) &&
            $value$plusargs("IMEM_INITIAL_WORD=%h", imem_initial_word_arg) &&
            $value$plusargs("IMEM_LAST_WORD=%h", imem_last_word_arg) &&
            $value$plusargs("DMEM_LOADED_WORDS=%d", dmem_loaded_words) &&
            $value$plusargs("DMEM_INITIAL_WORD=%h", dmem_initial_word_arg) &&
            $value$plusargs("DMEM_LAST_WORD=%h", dmem_last_word_arg) &&
            $value$plusargs("TEXT_LOADED_BYTES=%d", text_loaded_bytes) &&
            $value$plusargs("TEXT_SENTINEL_ADDRESS=%d", text_sentinel_address) &&
            $value$plusargs("TEXT_SENTINEL_VALUE=%h", text_sentinel_value_arg) &&
            $value$plusargs("TEXT_LAST_VALUE=%h", text_last_value_arg) &&
            $value$plusargs("FONT_LOADED_BYTES=%d", font_loaded_bytes) &&
            $value$plusargs("FONT_SENTINEL_ADDRESS=%d", font_sentinel_address) &&
            $value$plusargs("FONT_SENTINEL_VALUE=%h", font_sentinel_value_arg) &&
            $value$plusargs("FONT_LAST_VALUE=%h", font_last_value_arg);
        if (!plusargs_ok) begin
            fail_oracle(selector, image_sha256, "image-plusargs",
                        "required generated-image metadata is missing", errors);
            return;
        end

        imem_initial_word = imem_initial_word_arg;
        imem_last_word = imem_last_word_arg;
        dmem_initial_word = dmem_initial_word_arg;
        dmem_last_word = dmem_last_word_arg;
        text_sentinel_value = text_sentinel_value_arg[7:0];
        text_last_value = text_last_value_arg[7:0];
        font_sentinel_value = font_sentinel_value_arg[7:0];
        font_last_value = font_last_value_arg[7:0];

        if (imem_loaded_words == 0 ||
            imem_loaded_words > RV_CPU_TB_IMEM_WORDS ||
            dmem_loaded_words == 0 ||
            dmem_loaded_words > FROG_DMEM_SIZE_WORDS ||
            text_loaded_bytes == 0 ||
            text_loaded_bytes > FROG_VGA_TEXT_SIZE_BYTES ||
            font_loaded_bytes == 0 ||
            font_loaded_bytes > FROG_VGA_FONT_SIZE_BYTES) begin
            fail_oracle(selector, image_sha256, "image-bounds",
                        "generated-image length is outside destination capacity",
                        errors);
            return;
        end

        #1;
        for (int i = 0; i < FROG_IMEM_SIZE_WORDS; i++)
            u_rv_memory_subsystem.u_rv_imem.imem_rf[i] = IMAGE_POISON_WORD;
        for (int i = 0; i < FROG_DMEM_SIZE_WORDS; i++)
            u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[i] = IMAGE_POISON_WORD;
        for (int i = 0; i < FROG_VGA_TEXT_SIZE_BYTES; i++)
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram.text_mem[i] =
                IMAGE_POISON_BYTE;
        for (int i = 0; i < FROG_VGA_FONT_SIZE_BYTES; i++)
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram.font_mem[i] =
                IMAGE_POISON_BYTE;

        $readmemh("dmem.hex", u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf);
        $readmemh(
            "vga_text.hex",
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram.text_mem
        );
        $readmemh(
            "vga_font.hex",
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram.font_mem
        );

        check_word_value(
            selector, image_sha256, "image-dmem-first",
            u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[0],
            dmem_initial_word, checks, errors
        );
        check_word_value(
            selector, image_sha256, "image-dmem-last",
            u_rv_memory_subsystem.u_rv_dmem_ram
                .dmem_rf[dmem_loaded_words - 1],
            dmem_last_word, checks, errors
        );
        if (dmem_loaded_words < FROG_DMEM_SIZE_WORDS) begin
            check_word_value(
                selector, image_sha256, "image-dmem-untouched",
                u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[dmem_loaded_words],
                IMAGE_POISON_WORD, checks, errors
            );
        end
        check_byte_value(
            selector, image_sha256, "image-vga-text-sentinel",
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram
                .text_mem[text_sentinel_address],
            text_sentinel_value, checks, errors
        );
        check_byte_value(
            selector, image_sha256, "image-vga-text-last",
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram
                .text_mem[text_loaded_bytes - 1],
            text_last_value, checks, errors
        );
        if (text_loaded_bytes < FROG_VGA_TEXT_SIZE_BYTES) begin
            check_byte_value(
                selector, image_sha256, "image-vga-text-untouched",
                u_rv_memory_subsystem.u_rv_vga_subsystem
                    .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram
                    .text_mem[text_loaded_bytes],
                IMAGE_POISON_BYTE, checks, errors
            );
        end
        check_byte_value(
            selector, image_sha256, "image-vga-font-sentinel",
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram
                .font_mem[font_sentinel_address],
            font_sentinel_value, checks, errors
        );
        check_byte_value(
            selector, image_sha256, "image-vga-font-last",
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram
                .font_mem[font_loaded_bytes - 1],
            font_last_value, checks, errors
        );
        if (font_loaded_bytes < FROG_VGA_FONT_SIZE_BYTES) begin
            check_byte_value(
                selector, image_sha256, "image-vga-font-untouched",
                u_rv_memory_subsystem.u_rv_vga_subsystem
                    .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram
                    .font_mem[font_loaded_bytes],
                IMAGE_POISON_BYTE, checks, errors
            );
        end
    endtask

    task automatic verify_imem_image(
        input string selector,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        check_word_value(
            selector, image_sha256, "image-imem-first",
            u_rv_memory_subsystem.u_rv_imem.imem_rf[0],
            imem_initial_word, checks, errors
        );
        check_word_value(
            selector, image_sha256, "image-imem-last",
            u_rv_memory_subsystem.u_rv_imem.imem_rf[imem_loaded_words - 1],
            imem_last_word, checks, errors
        );
        if (imem_loaded_words < RV_CPU_TB_IMEM_WORDS) begin
            check_word_value(
                selector, image_sha256, "image-imem-untouched",
                u_rv_memory_subsystem.u_rv_imem.imem_rf[imem_loaded_words],
                IMAGE_POISON_WORD, checks, errors
            );
        end
    endtask

    task automatic halt_for_observation(
        input string selector,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit halted;

        halted = 1'b0;
        tb_if.run_phase = 1'b0;
        for (int cycle = 0; cycle < DEBUG_WAIT_CYCLES; cycle++) begin
            @(posedge clk);
            #1;
            if (debug_halt_ack) begin
                halted = 1'b1;
                break;
            end
        end
        checks++;
        if (!halted) begin
            fail_oracle(selector, image_sha256, "debug-halt",
                        "CPU did not acknowledge halt before observation", errors);
        end
    endtask

    task automatic debug_read_word(
        input logic [31:0] address,
        output logic [31:0] value,
        output bit ok
    );
        ok = 1'b0;
        value = '0;
        @(negedge clk);
        tb_if.debug_mem_req = '{
            cmd: MEM_CMD_READ,
            address: address,
            wr_data: '0,
            byte_en: MEM_BYTE_EN_WORD
        };
        for (int cycle = 0; cycle < DEBUG_WAIT_CYCLES; cycle++) begin
            @(posedge clk);
            #1;
            if (debug_mem_resp.status == DEBUG_MEM_STATUS_DONE) begin
                value = debug_mem_resp.rd_data;
                ok = 1'b1;
                break;
            end
            if (debug_mem_resp.status == DEBUG_MEM_STATUS_ERROR)
                break;
        end
        @(negedge clk);
        tb_if.debug_mem_req = '0;
        @(posedge clk);
    endtask

    task automatic expect_debug_word(
        input string selector,
        input string image_sha256,
        input string oracle,
        input logic [31:0] address,
        input logic [31:0] expected,
        input logic [31:0] mask,
        inout int unsigned checks,
        inout int unsigned errors
    );
        logic [31:0] actual;
        bit ok;

        debug_read_word(address, actual, ok);
        checks++;
        if (!ok) begin
            fail_oracle(
                selector, image_sha256, oracle,
                $sformatf("debug read failed address=0x%08x", address), errors
            );
        end else if ((actual & mask) !== (expected & mask)) begin
            fail_oracle(
                selector, image_sha256, oracle,
                $sformatf("address=0x%08x expected=0x%08x observed=0x%08x mask=0x%08x",
                          address, expected, actual, mask),
                errors
            );
        end
    endtask

    task automatic expect_debug_byte(
        input string selector,
        input string image_sha256,
        input string oracle,
        input logic [31:0] address,
        input logic [7:0] expected,
        inout int unsigned checks,
        inout int unsigned errors
    );
        logic [31:0] actual;
        logic [7:0] actual_byte;
        bit ok;

        debug_read_word(address & 32'hffff_fffc, actual, ok);
        actual_byte = actual >> (8 * address[1:0]);
        checks++;
        if (!ok) begin
            fail_oracle(
                selector, image_sha256, oracle,
                $sformatf("debug read failed address=0x%08x", address), errors
            );
        end else if (actual_byte !== expected) begin
            fail_oracle(
                selector, image_sha256, oracle,
                $sformatf("address=0x%08x expected=0x%02x observed=0x%02x",
                          address, expected, actual_byte),
                errors
            );
        end
    endtask

    task automatic expect_text_string(
        input string selector,
        input string image_sha256,
        input int unsigned row,
        input int unsigned column,
        input string expected,
        inout int unsigned checks,
        inout int unsigned errors
    );
        for (int index = 0; index < expected.len(); index++) begin
            expect_debug_byte(
                selector,
                image_sha256,
                $sformatf("vga-text-row%0d-column%0d", row, column + index),
                FROG_VGA_TEXT_BASE_ADDR + row * FROG_VGA_TEXT_COLS +
                    column + index,
                expected[index],
                checks,
                errors
            );
        end
    endtask

    task automatic expect_font_row(
        input string selector,
        input string image_sha256,
        input logic [7:0] codepoint,
        input int unsigned row,
        input logic [7:0] expected,
        inout int unsigned checks,
        inout int unsigned errors
    );
        expect_debug_byte(
            selector,
            image_sha256,
            $sformatf("vga-font-code%0d-row%0d", codepoint, row),
            FROG_VGA_FONT_BASE_ADDR + codepoint * FROG_VGA_GLYPH_HEIGHT + row,
            expected,
            checks,
            errors
        );
    endtask

    function automatic logic [15:0] dv_uart_crc16_byte(
        input logic [15:0] current_crc,
        input logic [7:0] value
    );
        logic [15:0] next_crc;

        next_crc = current_crc ^ {value, 8'h00};
        for (int bit_index = 0; bit_index < 8; bit_index++)
            next_crc = next_crc[15] ?
                       (next_crc << 1) ^ 16'h1021 : (next_crc << 1);
        return next_crc;
    endfunction

    task automatic drive_uart_serial_byte(input logic [7:0] value);
        uart_serial_rx = 1'b0;
        repeat (UART_CLKS_PER_BIT) @(negedge clk);
        for (int bit_index = 0; bit_index < 8; bit_index++) begin
            uart_serial_rx = value[bit_index];
            repeat (UART_CLKS_PER_BIT) @(negedge clk);
        end
        uart_serial_rx = 1'b1;
        repeat (UART_CLKS_PER_BIT) @(negedge clk);
    endtask

    task automatic drive_uart_ps2_input(
        input string selector,
        input string image_sha256,
        input logic [31:0] scan_codes,
        input logic [3:0] byte_en,
        input logic [7:0] seq,
        inout int unsigned checks,
        inout int unsigned errors
    );
        logic [13:0][7:0] packet_bytes;
        logic [15:0] crc;
        int unsigned requests_before;
        bit request_seen;
        bit idle_seen;

        packet_bytes = '0;
        packet_bytes[0] = uart_ctrl_pkg::UART_CTRL_REQ_SOF;
        packet_bytes[1] = uart_ctrl_pkg::UART_CTRL_VERSION;
        packet_bytes[2] = uart_ctrl_pkg::UART_CTRL_CMD_PS2_INPUT;
        packet_bytes[3] = seq;
        packet_bytes[8] = scan_codes[7:0];
        packet_bytes[9] = scan_codes[15:8];
        packet_bytes[10] = scan_codes[23:16];
        packet_bytes[11] = scan_codes[31:24];
        packet_bytes[12] = {4'h0, byte_en};
        packet_bytes[13] = 8'h01;
        crc = uart_ctrl_pkg::UART_CTRL_CRC16_INIT;
        requests_before = uart_ps2_input_request_count;
        uart_transaction_active = 1'b1;

        for (int byte_index = 0;
             byte_index < uart_ctrl_pkg::UART_CTRL_CRC_BYTES;
             byte_index++) begin
            crc = dv_uart_crc16_byte(crc, packet_bytes[byte_index]);
            drive_uart_serial_byte(packet_bytes[byte_index]);
        end
        drive_uart_serial_byte(crc[7:0]);
        drive_uart_serial_byte(crc[15:8]);

        request_seen = 1'b0;
        for (int cycle = 0; cycle < UART_TRANSACTION_WAIT_CYCLES; cycle++) begin
            @(posedge clk);
            #1;
            if (uart_ps2_input_request_count > requests_before) begin
                request_seen = 1'b1;
                break;
            end
        end
        checks++;
        if (!request_seen)
            fail_oracle(selector, image_sha256, "uart-ps2-dispatch",
                        "serialized packet did not publish a PS/2-input request",
                        errors);
        else begin
            checks++;
            if (u_uart_ctrl.response_status !==
                uart_ctrl_pkg::UART_CTRL_STATUS_OK)
                fail_oracle(
                    selector, image_sha256, "uart-ps2-response",
                    $sformatf("expected=0x%02x observed=0x%02x",
                              uart_ctrl_pkg::UART_CTRL_STATUS_OK,
                              u_uart_ctrl.response_status),
                    errors
                );
        end

        idle_seen = 1'b0;
        for (int cycle = 0; cycle < UART_TRANSACTION_WAIT_CYCLES; cycle++) begin
            @(posedge clk);
            #1;
            if (request_seen &&
                (u_uart_ctrl.state == uart_ctrl_pkg::UART_CTRL_IDLE)) begin
                idle_seen = 1'b1;
                break;
            end
        end
        uart_transaction_active = 1'b0;
        checks++;
        if (!idle_seen)
            fail_oracle(selector, image_sha256, "uart-ps2-completion",
                        "UART dispatcher did not return to idle", errors);
    endtask

    task automatic drive_uart_application_input_byte(
        input string selector,
        input string image_sha256,
        input logic [7:0] value,
        inout int unsigned checks,
        inout int unsigned errors
    );
        logic [13:0][7:0] packet_bytes;
        logic [15:0] crc;
        int unsigned requests_before;
        bit request_seen;
        bit idle_seen;

        packet_bytes = '0;
        packet_bytes[0] = uart_ctrl_pkg::UART_CTRL_REQ_SOF;
        packet_bytes[1] = uart_ctrl_pkg::UART_CTRL_VERSION;
        packet_bytes[2] = uart_ctrl_pkg::UART_CTRL_CMD_APPLICATION_INPUT;
        packet_bytes[3] = 8'h84;
        packet_bytes[8] = value;
        packet_bytes[12] = 8'h01;
        packet_bytes[13] = 8'h01;
        crc = 16'hffff;
        requests_before = uart_application_request_count;
        uart_transaction_active = 1'b1;

        for (int byte_index = 0;
             byte_index < uart_ctrl_pkg::UART_CTRL_CRC_BYTES;
             byte_index++) begin
            crc = dv_uart_crc16_byte(crc, packet_bytes[byte_index]);
            drive_uart_serial_byte(packet_bytes[byte_index]);
        end
        drive_uart_serial_byte(crc[7:0]);
        drive_uart_serial_byte(crc[15:8]);

        request_seen = 1'b0;
        for (int cycle = 0; cycle < UART_TRANSACTION_WAIT_CYCLES; cycle++) begin
            @(posedge clk);
            #1;
            if (uart_application_request_count > requests_before) begin
                request_seen = 1'b1;
                break;
            end
        end
        checks++;
        if (!request_seen) begin
            fail_oracle(selector, image_sha256, "uart-application-dispatch",
                        "serialized packet did not publish an application-input request",
                        errors);
        end else begin
            checks++;
            if (u_uart_ctrl.response_status !==
                uart_ctrl_pkg::UART_CTRL_STATUS_OK)
                fail_oracle(
                    selector, image_sha256, "uart-application-response",
                    $sformatf("expected=0x%02x observed=0x%02x",
                              uart_ctrl_pkg::UART_CTRL_STATUS_OK,
                              u_uart_ctrl.response_status),
                    errors
                );
        end

        idle_seen = 1'b0;
        for (int cycle = 0; cycle < UART_TRANSACTION_WAIT_CYCLES; cycle++) begin
            @(posedge clk);
            #1;
            if (request_seen &&
                (u_uart_ctrl.state == uart_ctrl_pkg::UART_CTRL_IDLE)) begin
                idle_seen = 1'b1;
                break;
            end
        end
        uart_transaction_active = 1'b0;
        checks++;
        if (!idle_seen)
            fail_oracle(selector, image_sha256, "uart-transaction-completion",
                        "UART dispatcher did not return to idle", errors);
    endtask

    task automatic drive_ps2_bit(input logic bit_value);
        fpga_inputs.ps2_data = bit_value;
        #17;
        fpga_inputs.ps2_clk = 1'b0;
        #43;
        fpga_inputs.ps2_clk = 1'b1;
        #37;
    endtask

    task automatic drive_ps2_frame(
        input logic [7:0] scan_code,
        input logic inject_parity_error,
        input logic inject_frame_error
    );
        logic odd_parity;

        odd_parity = ~^scan_code;
        drive_ps2_bit(1'b0);
        for (int bit_index = 0; bit_index < 8; bit_index++)
            drive_ps2_bit(scan_code[bit_index]);
        drive_ps2_bit(odd_parity ^ inject_parity_error);
        drive_ps2_bit(!inject_frame_error);
        repeat (4) @(posedge clk);
    endtask

    task automatic wait_ps2_fifo_empty(
        input int unsigned timeout_cycles,
        output bit observed
    );
        observed = 1'b0;
        for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
            @(posedge clk);
            if (u_rv_memory_subsystem.ps2_status.fifo_empty === 1'b1) begin
                observed = 1'b1;
                break;
            end
        end
    endtask

    task automatic drive_console_sequence(
        input string selector,
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        static logic [7:0] text_scancodes [0:11] = '{
            8'h2b, 8'h2d, 8'h44, 8'h34, 8'h29, 8'h21,
            8'h44, 8'h31, 8'h1b, 8'h44, 8'h4b, 8'h24
        };
        bit receiver_enabled;

        receiver_enabled = 1'b0;
        for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
            @(posedge clk);
            if (tb_if.rst === 1'b0 && mmio_regs.ps2_enable === 1'b1) begin
                receiver_enabled = 1'b1;
                break;
            end
        end
        checks++;
        if (!receiver_enabled) begin
            fail_oracle(selector, image_sha256, "ps2-enable",
                        "console software never enabled the PS/2 receiver", errors);
            return;
        end

        // If the malformed repeated break prefix were accepted, the following
        // Caps Lock make would be consumed as a release and text would stay lower-case.
        drive_ps2_frame(8'hf0, 1'b0, 1'b0);
        drive_ps2_frame(8'hf0, 1'b1, 1'b0);
        drive_ps2_frame(8'h58, 1'b0, 1'b0);
        for (int index = 0; index < 12; index++)
            drive_ps2_frame(text_scancodes[index], 1'b0, 1'b0);
        checks += 15;
    endtask

    task automatic wait_for_vga_level(
        input logic expected,
        input string field_name,
        output bit ok
    );
        ok = 1'b0;
        for (int cycle = 0; cycle < VGA_FRAME_GUARD_CYCLES; cycle++) begin
            @(posedge clk_25MHz);
            #1;
            if ((field_name == "visible" && vga_status.visible === expected) ||
                (field_name == "hblank" && vga_status.hblank === expected) ||
                (field_name == "vblank" && vga_status.vblank === expected) ||
                (field_name == "hs" && vga_outputs.hs === expected) ||
                (field_name == "vs" && vga_outputs.vs === expected)) begin
                ok = 1'b1;
                break;
            end
        end
    endtask

    task automatic expect_vga_pixels(
        input string selector,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit ok;

        wait_for_vga_level(1'b1, "vblank", ok);
        if (ok)
            wait_for_vga_level(1'b0, "vblank", ok);
        if (ok)
            wait_for_vga_level(1'b1, "visible", ok);
        if (!ok) begin
            fail_oracle(selector, image_sha256, "vga-frame-start",
                        "timed out waiting for a complete frame boundary", errors);
            return;
        end

        // The first visible line is row zero. Advance to y=33, where custom
        // glyph row 1 is 0x81: x=0 is foreground and x=1 is background.
        for (int row = 1; row <= 33; row++) begin
            wait_for_vga_level(1'b0, "visible", ok);
            if (ok)
                wait_for_vga_level(1'b1, "visible", ok);
            if (!ok) begin
                fail_oracle(selector, image_sha256, "vga-custom-glyph-line",
                            $sformatf("timed out before visible row %0d", row),
                            errors);
                return;
            end
        end

        checks++;
        if ({vga_outputs.r, vga_outputs.g, vga_outputs.b} !== 12'hfff) begin
            fail_oracle(
                selector, image_sha256, "vga-foreground-pixel",
                $sformatf("expected=0xfff observed=0x%03x",
                          {vga_outputs.r, vga_outputs.g, vga_outputs.b}), errors
            );
        end
        @(posedge clk_25MHz);
        #1;
        checks++;
        if ({vga_outputs.r, vga_outputs.g, vga_outputs.b} !== 12'h00a) begin
            fail_oracle(
                selector, image_sha256, "vga-background-pixel",
                $sformatf("expected=0x00a observed=0x%03x",
                          {vga_outputs.r, vga_outputs.g, vga_outputs.b}), errors
            );
        end
    endtask

    task automatic expect_vga_sync_and_blanking(
        input string selector,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        int unsigned low_cycles;
        bit ok;

        wait_for_vga_level(1'b1, "hblank", ok);
        checks++;
        if (!ok || {vga_outputs.r, vga_outputs.g, vga_outputs.b} !== 12'h000) begin
            fail_oracle(
                selector, image_sha256, "vga-blanked-rgb",
                $sformatf("hblank_seen=%0b observed_rgb=0x%03x", ok,
                          {vga_outputs.r, vga_outputs.g, vga_outputs.b}), errors
            );
        end

        wait_for_vga_level(1'b1, "hs", ok);
        if (ok)
            wait_for_vga_level(1'b0, "hs", ok);
        if (!ok) begin
            fail_oracle(
                selector, image_sha256, "vga-hsync-transition",
                "did not observe a complete high-to-low transition", errors
            );
            low_cycles = 0;
        end else begin
            low_cycles = 1;
            while (vga_outputs.hs === 1'b0 &&
                   low_cycles <= FROG_VGA_H_SYNC) begin
                @(posedge clk_25MHz);
                #1;
                if (vga_outputs.hs === 1'b0)
                    low_cycles++;
            end
        end
        check_word_value(
            selector, image_sha256, "vga-hsync-active-low-width",
            low_cycles, FROG_VGA_H_SYNC, checks, errors
        );

        wait_for_vga_level(1'b1, "vs", ok);
        if (ok)
            wait_for_vga_level(1'b0, "vs", ok);
        if (!ok) begin
            fail_oracle(
                selector, image_sha256, "vga-vsync-transition",
                "did not observe a complete high-to-low transition", errors
            );
            low_cycles = 0;
        end else begin
            low_cycles = 1;
            while (vga_outputs.vs === 1'b0 &&
                   low_cycles <= FROG_VGA_V_SYNC * FROG_VGA_H_TOTAL) begin
                @(posedge clk_25MHz);
                #1;
                if (vga_outputs.vs === 1'b0)
                    low_cycles++;
            end
        end
        check_word_value(
            selector, image_sha256, "vga-vsync-active-low-width",
            low_cycles, FROG_VGA_V_SYNC * FROG_VGA_H_TOTAL,
            checks, errors
        );
    endtask

    task automatic expect_cpu_vga_status(
        input string selector,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit ok;

        wait_for_vga_level(1'b0, "visible", ok);
        if (ok)
            wait_for_vga_level(1'b1, "visible", ok);
        if (!ok) begin
            fail_oracle(selector, image_sha256, "vga-status-visible-wait",
                        "visible interval was not observed", errors);
            return;
        end
        repeat (8) @(posedge clk);
        expect_debug_word(
            selector, image_sha256, "vga-status-visible",
            FROG_MMIO_BASE_ADDR + MMIO_VGA_STATUS_OFFSET,
            32'h0000_0001, 32'h0000_0007, checks, errors
        );

        wait_for_vga_level(1'b0, "hblank", ok);
        if (ok)
            wait_for_vga_level(1'b1, "hblank", ok);
        if (!ok) begin
            fail_oracle(selector, image_sha256, "vga-status-hblank-wait",
                        "horizontal blanking was not observed", errors);
            return;
        end
        repeat (8) @(posedge clk);
        expect_debug_word(
            selector, image_sha256, "vga-status-hblank",
            FROG_MMIO_BASE_ADDR + MMIO_VGA_STATUS_OFFSET,
            32'h0000_0002, 32'h0000_0003, checks, errors
        );

        wait_for_vga_level(1'b0, "vblank", ok);
        if (ok)
            wait_for_vga_level(1'b1, "vblank", ok);
        if (!ok) begin
            fail_oracle(selector, image_sha256, "vga-status-vblank-wait",
                        "vertical blanking was not observed", errors);
            return;
        end
        repeat (8) @(posedge clk);
        expect_debug_word(
            selector, image_sha256, "vga-status-vblank",
            FROG_MMIO_BASE_ADDR + MMIO_VGA_STATUS_OFFSET,
            32'h0000_0004, 32'h0000_0005, checks, errors
        );
    endtask

    `FROG_ASSERT_NEVER(soc_software_debug_source_collision, clk, tb_if.rst,
                       uart_debug_mem_req_valid &&
                       (tb_if.debug_mem_req.cmd != MEM_CMD_NONE))
endmodule
