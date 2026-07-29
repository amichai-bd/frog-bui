// Directed RV32I smoke testbench for issue #15.
//
// Categories: arith, branch, jump, load_store. Failures name the category.
// ModelSim ASE does not evaluate FROG_ASSERT*, so checks are procedural.
//
// Committed under src/dv/; builder runs it via -rv32i_smoke.

`timescale 1ns / 1ps

module tb_rv32i_smoke
    import rv_pkg::*;
();

    localparam int IMEM_LOAD_WORDS = 96;
    localparam int EXPECTED_RETIRES = 36;
    localparam int TIMEOUT_CYCLES = 4000;
    localparam logic [RV_INSN_W-1:0] NOP_INSTRUCTION = 32'h0000_0013;

    typedef struct {
        string                category;
        logic [RV_ADDR_W-1:0] pc;
        logic                 rf_write_en;
        logic [4:0]           rf_rd;
        logic [RV_XLEN-1:0]   rf_data;
        logic                 mem_valid;
        logic                 mem_write;
        logic [RV_ADDR_W-1:0] mem_addr;
        logic [RV_XLEN-1:0]   mem_wdata;
        logic [RV_XLEN-1:0]   mem_rdata;
    } t_expect;

    logic clk;
    logic rst;
    logic debug_halt_req;
    logic debug_pc_rst;
    logic debug_halt_ack;
    t_debug_mem_req  debug_mem_req;
    t_debug_mem_resp debug_mem_resp;

    logic [RV_INSN_W-1:0] imem_instruction_Q101H;
    logic [RV_ADDR_W-1:0] imem_word_addr_Q100H;
    logic                 imem_rd_en_Q100H;
    t_core2mem_req        core2dmem_req_Q103H;
    logic                 core2dmem_req_valid_Q103H;
    logic                 core2dmem_ready_Q103H;
    logic [RV_XLEN-1:0]   dmem_rd_data_Q104H;
    t_retire              retire_Q104H;
    logic                 retire_valid_Q104H;
    t_fpga_inputs         fpga_inputs;
    t_fpga_outputs        fpga_outputs;
    t_mmio_regs           mmio_regs;

    logic run_phase;
    int   retire_count;
    int   drain_retires;
    int   error_count;
    int   load_use_stall_cycles;

    t_expect expected [EXPECTED_RETIRES];

    rv_cpu u_rv_cpu (
        .clk                        (clk),
        .rst                        (rst),
        .debug_halt_req             (debug_halt_req),
        .debug_pc_rst               (debug_pc_rst),
        .debug_halt_ack             (debug_halt_ack),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .retire_Q104H               (retire_Q104H),
        .retire_valid_Q104H         (retire_valid_Q104H)
    );

    rv_memory_subsystem u_rv_memory_subsystem (
        .clk                        (clk),
        .rst                        (rst),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .debug_mem_req              (debug_mem_req),
        .fpga_inputs                (fpga_inputs),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .debug_mem_resp             (debug_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs)
    );

    initial clk = 1'b0;
    always #5 clk = ~clk;

    assign debug_halt_req = !run_phase;
    assign fpga_inputs    = '0;

    function automatic t_expect exp_alu(string cat, int index, logic [4:0] rd,
                                        logic [31:0] data);
        t_expect item = '{default: '0};
        item.category    = cat;
        item.pc          = index * 4;
        item.rf_write_en = 1'b1;
        item.rf_rd       = rd;
        item.rf_data     = data;
        return item;
    endfunction

    function automatic t_expect exp_br(string cat, int index);
        t_expect item = '{default: '0};
        item.category = cat;
        item.pc       = index * 4;
        return item;
    endfunction

    function automatic t_expect exp_store(string cat, int index, logic [31:0] addr,
                                          logic [31:0] wdata);
        t_expect item = '{default: '0};
        item.category  = cat;
        item.pc        = index * 4;
        item.mem_valid = 1'b1;
        item.mem_write = 1'b1;
        item.mem_addr  = addr;
        item.mem_wdata = wdata;
        return item;
    endfunction

    function automatic t_expect exp_load(string cat, int index, logic [4:0] rd,
                                         logic [31:0] data, logic [31:0] addr);
        t_expect item = exp_alu(cat, index, rd, data);
        item.mem_valid = 1'b1;
        item.mem_addr  = addr;
        item.mem_rdata = data;
        return item;
    endfunction

    initial begin
        // arith (program indices 0-12)
        expected[0]  = exp_alu("arith", 0, 5'd1, 32'h0000_1000);
        expected[1]  = exp_alu("arith", 1, 5'd1, 32'h0000_1005);
        expected[2]  = exp_alu("arith", 2, 5'd2, 32'h0000_0003);
        expected[3]  = exp_alu("arith", 3, 5'd3, 32'h0000_1008);
        expected[4]  = exp_alu("arith", 4, 5'd4, 32'h0000_1005);
        expected[5]  = exp_alu("arith", 5, 5'd5, 32'h0000_100a);
        expected[6]  = exp_alu("arith", 6, 5'd6, 32'h0000_100b);
        expected[7]  = exp_alu("arith", 7, 5'd7, 32'h0000_000b);
        expected[8]  = exp_alu("arith", 8, 5'd8, 32'h0000_00b0);
        expected[9]  = exp_alu("arith", 9, 5'd9, 32'h0000_002c);
        expected[10] = exp_alu("arith", 10, 5'd10, 32'hffff_fff8);
        expected[11] = exp_alu("arith", 11, 5'd11, 32'hffff_fffe);
        expected[12] = exp_alu("arith", 12, 5'd12, 32'h0000_0030);
        // branch (flushed slots omitted)
        expected[13] = exp_br("branch", 13);
        expected[14] = exp_alu("branch", 15, 5'd13, 32'h0000_0022);
        expected[15] = exp_br("branch", 16);
        expected[16] = exp_alu("branch", 17, 5'd14, 32'h0000_0033);
        expected[17] = exp_alu("branch", 18, 5'd15, 32'h0000_0001);
        expected[18] = exp_alu("branch", 19, 5'd16, 32'h0000_0002);
        expected[19] = exp_br("branch", 20);
        expected[20] = exp_alu("branch", 22, 5'd17, 32'h0000_0055);
        expected[21] = exp_br("branch", 23);
        expected[22] = exp_alu("branch", 25, 5'd18, 32'h0000_0077);
        // jump
        expected[23] = exp_alu("jump", 26, 5'd19, 32'h0000_006c);
        expected[24] = exp_alu("jump", 28, 5'd20, 32'h0000_0099);
        expected[25] = exp_alu("jump", 29, 5'd22, 32'h0000_0080);
        expected[26] = exp_alu("jump", 30, 5'd21, 32'h0000_007c);
        expected[27] = exp_alu("jump", 32, 5'd23, 32'h0000_00bb);
        // load_store
        expected[28] = exp_alu("load_store", 33, 5'd24, 32'h1000_0000);
        expected[29] = exp_alu("load_store", 34, 5'd25, 32'h0000_0123);
        expected[30] = exp_store("load_store", 35, 32'h1000_0000, 32'h0000_0123);
        expected[31] = exp_load("load_store", 36, 5'd26, 32'h0000_0123, 32'h1000_0000);
        expected[32] = exp_alu("load_store", 37, 5'd27, 32'h0000_0124);
        expected[33] = exp_load("load_store", 38, 5'd28, 32'h0000_0023, 32'h1000_0000);
        expected[34] = exp_load("load_store", 39, 5'd29, 32'h0000_0001, 32'h1000_0001);
        expected[35] = exp_alu("load_store", 40, 5'd30, 32'h0000_0055);
    end

    task automatic check_field(string cat, string name, int index,
                               logic [31:0] actual, logic [31:0] expect_value);
        if (actual !== expect_value) begin
            error_count++;
            $display("FAIL category=%s retire[%0d] %-12s expected 0x%08x actual 0x%08x",
                     cat, index, name, expect_value, actual);
        end
    endtask

    always @(posedge clk) begin
        if (!rst && retire_valid_Q104H) begin
            if (retire_count >= EXPECTED_RETIRES) begin
                drain_retires++;
                if (retire_Q104H.instruction !== NOP_INSTRUCTION) begin
                    error_count++;
                    $display("FAIL category=drain retire past program at pc 0x%08x",
                             retire_Q104H.pc);
                end
            end else begin
                check_field(expected[retire_count].category, "pc", retire_count,
                            retire_Q104H.pc, expected[retire_count].pc);
                check_field(expected[retire_count].category, "rf_write_en", retire_count,
                            {31'b0, retire_Q104H.rf_write_en},
                            {31'b0, expected[retire_count].rf_write_en});
                check_field(expected[retire_count].category, "rf_rd", retire_count,
                            {27'b0, retire_Q104H.rf_rd},
                            {27'b0, expected[retire_count].rf_rd});
                if (expected[retire_count].rf_write_en) begin
                    check_field(expected[retire_count].category, "rf_data", retire_count,
                                retire_Q104H.rf_data, expected[retire_count].rf_data);
                end
                check_field(expected[retire_count].category, "mem_valid", retire_count,
                            {31'b0, retire_Q104H.mem_valid},
                            {31'b0, expected[retire_count].mem_valid});
                check_field(expected[retire_count].category, "mem_write", retire_count,
                            {31'b0, retire_Q104H.mem_write},
                            {31'b0, expected[retire_count].mem_write});
                check_field(expected[retire_count].category, "mem_addr", retire_count,
                            retire_Q104H.mem_addr, expected[retire_count].mem_addr);
                check_field(expected[retire_count].category, "mem_wdata", retire_count,
                            retire_Q104H.mem_wdata, expected[retire_count].mem_wdata);
                check_field(expected[retire_count].category, "mem_rdata", retire_count,
                            retire_Q104H.mem_rdata, expected[retire_count].mem_rdata);
            end
            retire_count++;
        end
    end

    always @(posedge clk) begin
        if (!rst && u_rv_cpu.u_rv_ctrl.load_use_hazard_Q102H)
            load_use_stall_cycles++;
    end

    logic [RV_INSN_W-1:0] program_words [IMEM_LOAD_WORDS];

    initial begin
        retire_count          = 0;
        drain_retires         = 0;
        error_count           = 0;
        load_use_stall_cycles = 0;
        run_phase             = 1'b0;
        debug_pc_rst          = 1'b0;
        debug_mem_req         = '0;
        rst                   = 1'b1;

        for (int i = 0; i < IMEM_LOAD_WORDS; i++) program_words[i] = NOP_INSTRUCTION;
        $readmemh("program.hex", program_words);

        repeat (4) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);

        for (int i = 0; i < IMEM_LOAD_WORDS; i++) begin
            debug_mem_req.cmd     = MEM_CMD_WRITE;
            debug_mem_req.address = FROG_IMEM_BASE_ADDR + (i * 4);
            debug_mem_req.wr_data = program_words[i];
            debug_mem_req.byte_en = MEM_BYTE_EN_WORD;
            @(posedge clk);
        end
        debug_mem_req = '0;
        @(posedge clk);

        run_phase = 1'b1;

        fork
            begin
                wait (retire_count == EXPECTED_RETIRES);
                repeat (10) @(posedge clk);
            end
            begin
                repeat (TIMEOUT_CYCLES) @(posedge clk);
                error_count++;
                $display("FAIL category=timeout after %0d cycles with %0d retires",
                         TIMEOUT_CYCLES, retire_count);
            end
        join_any

        if (load_use_stall_cycles == 0) begin
            error_count++;
            $display("FAIL category=load_store load-use stall never fired");
        end
        if (retire_count < EXPECTED_RETIRES) begin
            error_count++;
            $display("FAIL category=coverage %0d retires, expected %0d",
                     retire_count, EXPECTED_RETIRES);
        end

        $display("--------------------------------------------------");
        $display("checked retires       : %0d of %0d expected",
                 (retire_count < EXPECTED_RETIRES) ? retire_count
                                                   : EXPECTED_RETIRES,
                 EXPECTED_RETIRES);
        $display("drain nop retires     : %0d", drain_retires);
        $display("load-use stall cycles : %0d", load_use_stall_cycles);
        $display("errors                : %0d", error_count);
        if (error_count == 0) $display("RESULT: PASS");
        else                  $display("RESULT: FAIL");
        $display("--------------------------------------------------");
        $finish;
    end

endmodule
