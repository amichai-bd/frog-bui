// Software-driven SoC integration test for the deterministic mmio-basic image.
// The CPU retire stream is checked by the architectural reference model while
// the top observes the generated-image loads, DMEM signature, and public MMIO.

`timescale 1ns / 1ps

module tb_soc_software_mmio_basic
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h4d4d_494f;

    logic clk;
    logic clk_25MHz;
    logic debug_halt_ack;
    t_debug_mem_resp debug_mem_resp;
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
    int unsigned image_load_checks;
    int unsigned platform_checks;
    int unsigned platform_errors;

    rv_cpu_tb_if tb_if(clk);

    rv_cpu u_rv_cpu (
        .clk                        (clk),
        .rst                        (tb_if.rst),
        .debug_halt_req             (!tb_if.run_phase),
        .debug_pc_rst               (tb_if.debug_pc_rst),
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
        .debug_mem_req              (tb_if.debug_mem_req),
        .fpga_inputs                (fpga_inputs),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .debug_mem_resp             (debug_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs),
        .vga_outputs                (vga_outputs),
        .vga_status                 (vga_status)
    );

    assign tb_if.load_use_hazard_Q102H =
        u_rv_cpu.u_rv_ctrl.load_use_hazard_Q102H;

    initial clk = 1'b0;
    initial clk_25MHz = 1'b0;
    always #5 clk = ~clk;
    always #20 clk_25MHz = ~clk_25MHz;

    task automatic check_word(
        input string case_name,
        input logic [31:0] actual,
        input logic [31:0] expected
    );
        platform_checks++;
        if (actual !== expected) begin
            platform_errors++;
            $display("FAIL category=soc-platform case=%s expected=0x%08x actual=0x%08x",
                     case_name, expected, actual);
        end
    endtask

    initial begin
        rv_cpu_tb_config tb_config = new();
        soc_software_env env;
        int unsigned text_sentinel_address;
        int unsigned text_sentinel_value;
        int unsigned font_sentinel_address;
        int unsigned font_sentinel_value;
        int unsigned imem_initial_word;
        int unsigned dmem_initial_word;

        fpga_inputs = '0;
        fpga_inputs.ps2_clk = 1'b1;
        fpga_inputs.ps2_data = 1'b1;
        image_load_checks = 0;
        platform_checks = 0;
        platform_errors = 0;

        if (!$value$plusargs("TEXT_SENTINEL_ADDRESS=%d", text_sentinel_address) ||
            !$value$plusargs("TEXT_SENTINEL_VALUE=%h", text_sentinel_value) ||
            !$value$plusargs("FONT_SENTINEL_ADDRESS=%d", font_sentinel_address) ||
            !$value$plusargs("FONT_SENTINEL_VALUE=%h", font_sentinel_value) ||
            !$value$plusargs("IMEM_INITIAL_WORD=%h", imem_initial_word) ||
            !$value$plusargs("DMEM_INITIAL_WORD=%h", dmem_initial_word)) begin
            $display("RESULT: FAIL");
            $fatal(1, "required generated-image sentinel plusargs are missing");
        end

        // Poison first so a missing/empty readmemh cannot look like a valid
        // zero-filled image load.
        #1;
        for (int i = 0; i < FROG_IMEM_SIZE_WORDS; i++)
            u_rv_memory_subsystem.u_rv_imem.imem_rf[i] = 32'ha5a5_a5a5;
        for (int i = 0; i < FROG_DMEM_SIZE_WORDS; i++)
            u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[i] = 32'ha5a5_a5a5;
        for (int i = 0; i < FROG_VGA_TEXT_SIZE_BYTES; i++)
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram.text_mem[i] = 8'ha5;
        for (int i = 0; i < FROG_VGA_FONT_SIZE_BYTES; i++)
            u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram.font_mem[i] = 8'ha5;

        $readmemh(
            "dmem.hex",
            u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf
        );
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

        if (u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[0] !==
            dmem_initial_word) begin
            $fatal(1, "DMEM generated image did not load");
        end
        image_load_checks++;
        if (u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_text_mem_wrap.u_rv_vga_text_ram
                .text_mem[text_sentinel_address] !== text_sentinel_value[7:0]) begin
            $fatal(1, "VGA text generated image did not load");
        end
        image_load_checks++;
        if (u_rv_memory_subsystem.u_rv_vga_subsystem
                .u_rv_vga_font_mem_wrap.u_rv_vga_font_ram
                .font_mem[font_sentinel_address] !== font_sentinel_value[7:0]) begin
            $fatal(1, "VGA font generated image did not load");
        end
        image_load_checks++;

        tb_config.program_path = "imem.hex";
        env = new(
            tb_if,
            tb_config,
            EXPECTED_SIGNATURE_ADDRESS,
            EXPECTED_SIGNATURE_VALUE
        );
        env.run();

        if (u_rv_memory_subsystem.u_rv_imem.imem_rf[0] !==
            imem_initial_word) begin
            $fatal(1, "IMEM generated image did not load");
        end
        image_load_checks++;
        check_word("signature", u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[0],
                   EXPECTED_SIGNATURE_VALUE);
        check_word("ledr-register", mmio_regs.ledr, 32'h0000_0155);
        check_word("ledr-output", {22'b0, fpga_outputs.ledr}, 32'h0000_0155);
        check_word("hex0", mmio_regs.hex[0], 32'h0000_003f);
        check_word("hex1", mmio_regs.hex[1], 32'h0000_0006);
        check_word("hex2", mmio_regs.hex[2], 32'h0000_005b);
        check_word("hex3", mmio_regs.hex[3], 32'h0000_004f);
        check_word("hex4", mmio_regs.hex[4], 32'h0000_0066);
        check_word("hex5", mmio_regs.hex[5], 32'h0000_006d);
        check_word("vga-color", mmio_regs.vga_text_color, 32'h0000_00f4);

        $display("SoC software TB summary: selector=mmio-basic retires=%0d reference_checks=%0d image_load_checks=%0d platform_checks=%0d errors=%0d",
                 env.scoreboard.checked_count, env.reference_model.observed_commits,
                 image_load_checks, platform_checks,
                 env.scoreboard.error_count + platform_errors);
        if (env.passed && platform_errors == 0 && image_load_checks == 4) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
