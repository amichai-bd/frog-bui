// Structured directed RV32I smoke testbench.
//
// The top only wires the DUT. rv_cpu_env owns stimulus, passive observation,
// commit filtering, checking, and pass/fail reporting.

`timescale 1ns / 1ps

module tb_rv32i_smoke
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
();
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
        .application_input_host_req       ('0),
        .application_input_host_req_valid (1'b0),
        .ps2_input_host_req               ('0),
        .ps2_input_host_req_valid         (1'b0),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .debug_mem_resp             (debug_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs),
        .vga_outputs                (vga_outputs),
        .vga_status                 (vga_status),
        .application_input_host_resp (),
        .ps2_input_host_resp          ()
    );

    assign fpga_inputs = '0;
    assign tb_if.load_use_hazard_Q102H = u_rv_cpu.u_rv_ctrl.load_use_hazard_Q102H;

    initial clk = 1'b0;
    initial clk_25MHz = 1'b0;
    always #5 clk = ~clk;
    always #20 clk_25MHz = ~clk_25MHz;

    // Exercise counter behavior in the integrated CPU, in addition to the
    // focused rv_csr component checks. A debug-held core must keep mcycle
    // moving without retiring, and a real load-use pipeline stall must not
    // freeze mcycle.
    initial begin : counter_integration_checks
        logic [63:0] mcycle_before;
        logic [63:0] minstret_before;

        wait (!tb_if.rst && !tb_if.run_phase && debug_halt_ack);
        @(negedge clk);
        mcycle_before = u_rv_cpu.u_rv_csr.mcycle;
        minstret_before = u_rv_cpu.u_rv_csr.minstret;
        repeat (3) @(posedge clk);
        #1;
        if (u_rv_cpu.u_rv_csr.mcycle !== (mcycle_before + 64'd3)) begin
            $fatal(1, "COUNTER-INTEGRATION debug hold froze mcycle");
        end
        if (u_rv_cpu.u_rv_csr.minstret !== minstret_before) begin
            $fatal(1, "COUNTER-INTEGRATION debug hold changed minstret");
        end

        wait (tb_if.load_use_hazard_Q102H);
        @(negedge clk);
        mcycle_before = u_rv_cpu.u_rv_csr.mcycle;
        @(posedge clk);
        #1;
        if (u_rv_cpu.u_rv_csr.mcycle !== (mcycle_before + 64'd1)) begin
            $fatal(1, "COUNTER-INTEGRATION load-use stall froze mcycle");
        end
        $display(
            "COUNTER-INTEGRATION PASS debug-hold and load-use-stall mcycle behavior"
        );
    end

    initial begin
        rv_cpu_tb_config tb_config = new();
        rv_cpu_env env = new(tb_if, tb_config);
        env.run();
    end
endmodule
