`timescale 1ns/1ps

module tb_csr_smoke;
    import rv_pkg::*;

    logic clk = 1'b0;
    logic rst = 1'b1;
    t_csr_req csr_req_Q102H = '0;
    logic csr_req_valid_Q102H = 1'b0;
    t_csr_trap_req csr_trap_req_Q102H = '0;
    t_retire retire_Q104H = '0;
    logic retire_valid_Q104H = 1'b0;
    t_csr_resp csr_resp_Q102H;
    int unsigned checks = 0;

    always #5 clk = ~clk;

    rv_csr dut (.*);

    task automatic idle;
        @(negedge clk);
        csr_req_Q102H = '0;
        csr_req_valid_Q102H = 1'b0;
        csr_trap_req_Q102H = '0;
        retire_Q104H = '0;
        retire_valid_Q104H = 1'b0;
    endtask

    task automatic expect_value(
        input string name,
        input logic [31:0] actual,
        input logic [31:0] expected
    );
        checks++;
        if (actual !== expected)
            $fatal(1, "CSR check %s expected=%08x actual=%08x", name,
                   expected, actual);
    endtask

    task automatic expect_counter(
        input string name,
        input logic [63:0] actual,
        input logic [63:0] expected
    );
        checks++;
        if (actual !== expected)
            $fatal(1, "CSR counter check %s expected=%016x actual=%016x",
                   name, expected, actual);
    endtask

    task automatic read_csr(
        input logic [11:0] addr,
        input logic [31:0] expected
    );
        @(negedge clk);
        csr_req_Q102H = '{op: CSR_OP_SET, addr: addr, wr_data: '0,
                          write_en: 1'b0};
        csr_req_valid_Q102H = 1'b1;
        #1;
        expect_value("read", csr_resp_Q102H.rd_data, expected);
        expect_value("read-legal", {31'b0, csr_resp_Q102H.illegal}, 0);
        idle();
    endtask

    task automatic write_csr(
        input t_csr_op op,
        input logic [11:0] addr,
        input logic [31:0] source,
        input logic [31:0] expected_old,
        input logic [31:0] expected_new
    );
        @(negedge clk);
        csr_req_Q102H = '{op: op, addr: addr, wr_data: source,
                          write_en: 1'b1};
        csr_req_valid_Q102H = 1'b1;
        #1;
        expect_value("write-old", csr_resp_Q102H.rd_data, expected_old);
        expect_value("write-new", csr_resp_Q102H.wr_data, expected_new);
        expect_value("write-legal", {31'b0, csr_resp_Q102H.illegal}, 0);
        @(posedge clk);
        #1;
        idle();
    endtask

    initial begin
        repeat (2) @(posedge clk);
        @(negedge clk);
        rst = 1'b0;
        @(posedge clk);

        read_csr(CSR_MVENDORID, CSR_MVENDORID_VALUE);
        read_csr(CSR_MARCHID, CSR_MARCHID_VALUE);
        read_csr(CSR_MIMPID, CSR_MIMPID_VALUE);
        read_csr(CSR_MHARTID, CSR_MHARTID_VALUE);
        read_csr(CSR_MISA, CSR_MISA_VALUE);

        write_csr(CSR_OP_WRITE, CSR_MSCRATCH, 32'h1234_5678,
                  32'h0000_0000, 32'h1234_5678);
        write_csr(CSR_OP_SET, CSR_MSCRATCH, 32'h0000_00f0,
                  32'h1234_5678, 32'h1234_56f8);
        write_csr(CSR_OP_CLEAR, CSR_MSCRATCH, 32'h0000_0070,
                  32'h1234_56f8, 32'h1234_5688);
        read_csr(CSR_MSCRATCH, 32'h1234_5688);

        // A SET with a zero source is the architectural read-only form.
        @(negedge clk);
        csr_req_Q102H = '{op: CSR_OP_SET, addr: CSR_MSCRATCH,
                          wr_data: '0, write_en: 1'b0};
        csr_req_valid_Q102H = 1'b1;
        #1;
        expect_value("zero-source-read", csr_resp_Q102H.rd_data,
                     32'h1234_5688);
        @(posedge clk);
        #1;
        expect_value("zero-source-no-write", dut.csr_state.mscratch,
                     32'h1234_5688);
        idle();

        // mtvec/mepc are direct-mode, word-aligned addresses.
        write_csr(CSR_OP_WRITE, CSR_MTVEC, 32'h0000_0183,
                  32'h0000_0000, 32'h0000_0183);
        read_csr(CSR_MTVEC, 32'h0000_0180);
        write_csr(CSR_OP_WRITE, CSR_MEPC, 32'h0000_0247,
                  32'h0000_0000, 32'h0000_0247);
        read_csr(CSR_MEPC, 32'h0000_0244);

        // Writing a read-only or unknown CSR is itself an illegal instruction.
        @(negedge clk);
        csr_req_Q102H = '{op: CSR_OP_WRITE, addr: CSR_MVENDORID,
                          wr_data: 32'hffff_ffff, write_en: 1'b1};
        csr_req_valid_Q102H = 1'b1;
        csr_trap_req_Q102H.pc = 32'h0000_0040;
        csr_trap_req_Q102H.instruction = 32'hf110_9073;
        #1;
        expect_value("readonly-illegal", {31'b0, csr_resp_Q102H.illegal}, 1);
        expect_value("readonly-redirect", csr_resp_Q102H.redirect_pc,
                     32'h0000_0180);
        @(posedge clk);
        #1;
        expect_value("readonly-mepc", dut.csr_state.mepc, 32'h0000_0040);
        expect_value("readonly-mcause", dut.csr_state.mcause,
                     CSR_MCAUSE_ILLEGAL_INSTRUCTION);
        expect_value("readonly-mtval", dut.csr_state.mtval, 32'hf110_9073);
        idle();

        @(negedge clk);
        csr_req_Q102H = '{op: CSR_OP_SET, addr: 12'h7ff, wr_data: '0,
                          write_en: 1'b0};
        csr_req_valid_Q102H = 1'b1;
        csr_trap_req_Q102H.pc = 32'h0000_0044;
        csr_trap_req_Q102H.instruction = 32'h7ff0_2073;
        #1;
        expect_value("unknown-illegal", {31'b0, csr_resp_Q102H.illegal}, 1);
        @(posedge clk);
        #1;
        expect_value("unknown-mepc", dut.csr_state.mepc, 32'h0000_0044);
        expect_value("unknown-mtval", dut.csr_state.mtval, 32'h7ff0_2073);
        idle();

        // A general illegal encoding captures exact PC/instruction and redirects.
        @(negedge clk);
        csr_trap_req_Q102H = '{illegal_instruction: 1'b1, exception: 1'b0,
                               exception_cause: '0, exception_value: '0,
                               mret: 1'b0,
                               pc: 32'h0000_008c,
                               instruction: 32'hffff_ffff};
        #1;
        expect_value("illegal-redirect", csr_resp_Q102H.redirect_pc,
                     32'h0000_0180);
        expect_value("illegal-redirect-valid",
                     {31'b0, csr_resp_Q102H.redirect}, 1);
        @(posedge clk);
        #1;
        expect_value("illegal-mepc", dut.csr_state.mepc, 32'h0000_008c);
        expect_value("illegal-mcause", dut.csr_state.mcause,
                     CSR_MCAUSE_ILLEGAL_INSTRUCTION);
        expect_value("illegal-mtval", dut.csr_state.mtval, 32'hffff_ffff);
        idle();

        @(negedge clk);
        csr_trap_req_Q102H.mret = 1'b1;
        #1;
        expect_value("mret-redirect", csr_resp_Q102H.redirect_pc,
                     32'h0000_008c);
        expect_value("mret-valid", {31'b0, csr_resp_Q102H.redirect}, 1);
        idle();

        // Freeze both counters so writable halves and aliases are exact.
        write_csr(CSR_OP_WRITE, CSR_MCOUNTINHIBIT, 32'hffff_ffff,
                  32'h0000_0000, 32'hffff_ffff);
        read_csr(CSR_MCOUNTINHIBIT, CSR_MCOUNTINHIBIT_WR_MASK);
        write_csr(CSR_OP_WRITE, CSR_MCYCLE, 32'hffff_fffe,
                  dut.csr_state.mcycle, 32'hffff_fffe);
        write_csr(CSR_OP_WRITE, CSR_MCYCLEH, 32'hffff_ffff,
                  32'h0000_0000, 32'hffff_ffff);
        read_csr(CSR_CYCLE, 32'hffff_fffe);
        read_csr(CSR_CYCLEH, 32'hffff_ffff);
        read_csr(CSR_TIME, 32'hffff_fffe);
        read_csr(CSR_TIMEH, 32'hffff_ffff);

        // Enable mcycle only: two cycles cross the 64-bit rollover boundary.
        write_csr(CSR_OP_WRITE, CSR_MCOUNTINHIBIT,
                  32'h0000_0004, CSR_MCOUNTINHIBIT_WR_MASK,
                  32'h0000_0004);
        repeat (2) @(posedge clk);
        #1;
        expect_counter("mcycle-rollover", {dut.csr_state.mcycleh,
                                            dut.csr_state.mcycle}, 64'h0);

        // Freeze both counters again and position minstret at rollover - 1.
        write_csr(CSR_OP_WRITE, CSR_MCOUNTINHIBIT,
                  CSR_MCOUNTINHIBIT_WR_MASK, 32'h0000_0004,
                  CSR_MCOUNTINHIBIT_WR_MASK);
        write_csr(CSR_OP_WRITE, CSR_MINSTRET, 32'hffff_fffe,
                  32'h0000_0000, 32'hffff_fffe);
        write_csr(CSR_OP_WRITE, CSR_MINSTRETH, 32'hffff_ffff,
                  32'h0000_0000, 32'hffff_ffff);

        // Enable minstret only. Two commits roll over; a trap event does not.
        write_csr(CSR_OP_WRITE, CSR_MCOUNTINHIBIT, 32'h0000_0001,
                  CSR_MCOUNTINHIBIT_WR_MASK, 32'h0000_0001);
        @(negedge clk);
        retire_valid_Q104H = 1'b1;
        retire_Q104H.trap = 1'b0;
        repeat (2) @(posedge clk);
        retire_Q104H.trap = 1'b1;
        @(posedge clk);
        #1;
        expect_counter("minstret-rollover-trap-inhibit",
                       {dut.csr_state.minstreth, dut.csr_state.minstret},
                       64'h0);
        idle();

        // With both counters enabled, cycles continue during pipeline stall or
        // debug hold (represented at this value-only boundary by no commits),
        // while minstret remains unchanged.
        write_csr(CSR_OP_WRITE, CSR_MCOUNTINHIBIT, 32'h0000_0000,
                  32'h0000_0001, 32'h0000_0000);
        begin
            logic [63:0] cycle_before;
            logic [63:0] instret_before;
            cycle_before = {dut.csr_state.mcycleh, dut.csr_state.mcycle};
            instret_before = {dut.csr_state.minstreth,
                              dut.csr_state.minstret};
            repeat (3) @(posedge clk);
            #1;
            expect_counter("mcycle-pipeline-stall-debug-hold",
                           {dut.csr_state.mcycleh, dut.csr_state.mcycle},
                           cycle_before + 64'd3);
            expect_counter("minstret-pipeline-stall-debug-hold",
                           {dut.csr_state.minstreth,
                            dut.csr_state.minstret}, instret_before);
        end

        // Reset deterministically clears counters and trap state and restores
        // the non-zero LFSR seed.
        @(negedge clk);
        rst = 1'b1;
        @(posedge clk);
        #1;
        expect_counter("mcycle-reset",
                       {dut.csr_state.mcycleh, dut.csr_state.mcycle}, 64'h0);
        expect_counter("minstret-reset",
                       {dut.csr_state.minstreth, dut.csr_state.minstret}, 64'h0);
        expect_value("mepc-reset", dut.csr_state.mepc, 32'h0);
        expect_value("mcause-reset", dut.csr_state.mcause, 32'h0);
        expect_value("mtval-reset", dut.csr_state.mtval, 32'h0);
        expect_value("lfsr-reset", dut.csr_state.frog_lfsr,
                     CSR_FROG_LFSR_RESET);
        @(negedge clk);
        rst = 1'b0;

        // A zero LFSR write maps to the non-zero reset seed.
        @(negedge clk);
        csr_req_Q102H = '{op: CSR_OP_WRITE, addr: CSR_FROG_LFSR,
                          wr_data: 32'h0000_0000, write_en: 1'b1};
        csr_req_valid_Q102H = 1'b1;
        #1;
        expect_value("lfsr-zero-write-value", csr_resp_Q102H.wr_data, 0);
        expect_value("lfsr-zero-write-legal",
                     {31'b0, csr_resp_Q102H.illegal}, 0);
        @(posedge clk);
        #1;
        expect_value("lfsr-zero-seed", dut.csr_state.frog_lfsr,
                     CSR_FROG_LFSR_RESET);
        idle();

        $display("CSR TB summary: operations/traps/mret/counters/lfsr checks=%0d",
                 checks);
        $display("RESULT: PASS");
        $finish;
    end
endmodule
