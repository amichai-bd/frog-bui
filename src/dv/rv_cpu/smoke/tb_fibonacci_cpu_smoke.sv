`timescale 1ns / 1ps

module tb_fibonacci_cpu_smoke
    import rv_pkg::*;
();
    localparam logic [31:0] EXPECTED_FIFTH = 32'd3;
    localparam logic [31:0] EXPECTED_SIXTH = 32'd5;
    localparam logic [31:0] DONE_SIGNATURE = 32'h4649424f;
    localparam int MAX_CYCLES = 2000;

    logic clk = 1'b0;
    logic clk_25MHz = 1'b0;
    logic rst = 1'b1;
    logic debug_halt_ack;
    logic [RV_INSN_W-1:0] imem_instruction_Q101H;
    logic [RV_ADDR_W-1:0] imem_word_addr_Q100H;
    logic imem_rd_en_Q100H;
    t_core2mem_req core2dmem_req_Q103H;
    logic core2dmem_req_valid_Q103H;
    logic core2dmem_ready_Q103H;
    logic [RV_XLEN-1:0] dmem_rd_data_Q104H;
    t_retire retire_Q104H;
    logic retire_valid_Q104H;
    t_debug_mem_resp debug_mem_resp;
    t_fpga_outputs fpga_outputs;
    t_mmio_regs mmio_regs;
    t_vga_outputs vga_outputs;
    t_vga_status vga_status;
    string imem_hex;
    string dmem_hex;

    always #5 clk = ~clk;
    always #20 clk_25MHz = ~clk_25MHz;

    rv_cpu u_rv_cpu (
        .clk(clk), .rst(rst), .debug_halt_req(1'b0), .debug_pc_rst(1'b0),
        .debug_halt_ack(debug_halt_ack),
        .imem_instruction_Q101H(imem_instruction_Q101H),
        .dmem_rd_data_Q104H(dmem_rd_data_Q104H),
        .imem_word_addr_Q100H(imem_word_addr_Q100H),
        .imem_rd_en_Q100H(imem_rd_en_Q100H),
        .core2dmem_req_Q103H(core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H(core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H(core2dmem_ready_Q103H),
        .retire_Q104H(retire_Q104H), .retire_valid_Q104H(retire_valid_Q104H)
    );

    rv_memory_subsystem u_rv_memory_subsystem (
        .clk(clk), .clk_25MHz(clk_25MHz), .rst(rst),
        .imem_word_addr_Q100H(imem_word_addr_Q100H),
        .imem_rd_en_Q100H(imem_rd_en_Q100H),
        .core2dmem_req_Q103H(core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H(core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H(core2dmem_ready_Q103H),
        .debug_mem_req('0), .fpga_inputs('0),
        .imem_instruction_Q101H(imem_instruction_Q101H),
        .dmem_rd_data_Q104H(dmem_rd_data_Q104H),
        .debug_mem_resp(debug_mem_resp), .fpga_outputs(fpga_outputs),
        .mmio_regs(mmio_regs), .vga_outputs(vga_outputs), .vga_status(vga_status)
    );

    initial begin
        if (!$value$plusargs("IMEM_HEX=%s", imem_hex) ||
            !$value$plusargs("DMEM_HEX=%s", dmem_hex)) begin
            $fatal(1, "missing IMEM_HEX/DMEM_HEX plusargs");
        end
        $readmemh(imem_hex, u_rv_memory_subsystem.u_rv_imem.imem_rf);
        $readmemh(dmem_hex, u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf);
        repeat (4) @(posedge clk);
        rst <= 1'b0;

        for (int cycle = 0; cycle < MAX_CYCLES; cycle++) begin
            @(posedge clk);
            if (u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[2] == DONE_SIGNATURE) begin
                logic [31:0] fifth;
                logic [31:0] sixth;
                fifth = u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[0];
                sixth = u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[1];
                $display("Fibonacci CPU TB summary: fifth=%0d expected=%0d sixth=%0d expected=%0d cycles=%0d",
                         fifth, EXPECTED_FIFTH, sixth, EXPECTED_SIXTH, cycle);
                if (fifth == EXPECTED_FIFTH && sixth == EXPECTED_SIXTH) begin
                    $display("RESULT: PASS");
                    $finish;
                end
                $display("RESULT: FAIL wrong CPU-produced Fibonacci values");
                $fatal(1);
            end
        end

        $display("Fibonacci CPU TB summary: timeout fifth=%0d sixth=%0d done=0x%08x last_pc=0x%08x last_insn=0x%08x",
                 u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[0],
                 u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[1],
                 u_rv_memory_subsystem.u_rv_dmem_ram.dmem_rf[2],
                 retire_Q104H.pc, retire_Q104H.instruction);
        $display("RESULT: FAIL timeout waiting for CPU completion signature");
        $fatal(1);
    end
endmodule
