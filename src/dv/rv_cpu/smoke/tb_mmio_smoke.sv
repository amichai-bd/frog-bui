`timescale 1ns/1ps

module tb_mmio_smoke;
    import rv_pkg::*;

    logic clk = 1'b0;
    logic rst = 1'b1;
    logic ready_Q103H = 1'b1;
    t_mem_word_req req_Q103H = '0;
    t_fpga_inputs fpga_inputs = '0;
    logic [RV_XLEN-1:0] rd_word_Q104H;
    t_fpga_outputs fpga_outputs;
    t_mmio_regs mmio_regs;

    always #5 clk = ~clk;

    rv_mmio dut (.*);

    task automatic drive_read(input logic [31:0] offset,
                              input logic [31:0] expected);
        req_Q103H = '{rd_en: 1'b1, wr_en: 1'b0, word_idx: offset >> 2,
                      lane_wr_en: MEM_BYTE_EN_NONE, wr_word: '0};
        @(posedge clk);
        #1;
        if (rd_word_Q104H !== expected) begin
            $fatal(1, "MMIO read offset=%08x expected=%08x actual=%08x",
                   offset, expected, rd_word_Q104H);
        end
        req_Q103H = '0;
    endtask

    task automatic drive_write(input logic [31:0] offset,
                               input logic [31:0] value,
                               input logic [3:0] lanes);
        req_Q103H = '{rd_en: 1'b0, wr_en: 1'b1, word_idx: offset >> 2,
                      lane_wr_en: lanes, wr_word: value};
        @(posedge clk);
        #1;
        req_Q103H = '0;
    endtask

    initial begin
        repeat (2) @(posedge clk);
        rst = 1'b0;
        @(posedge clk);
        #1;

        if ((mmio_regs !== MMIO_REGS_RESET_VALUE) || (fpga_outputs !== '0))
            $fatal(1, "MMIO reset/default mismatch");

        fpga_inputs.sw = 10'h2a5;
        fpga_inputs.key = 2'b10;
        drive_read(MMIO_SW_OFFSET, 32'h0000_02a5);
        drive_read(MMIO_KEY_OFFSET, 32'h0000_0002);

        drive_write(MMIO_LEDR_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        drive_read(MMIO_LEDR_OFFSET, 32'h0000_03ff);
        if (fpga_outputs.ledr !== 10'h3ff)
            $fatal(1, "LEDR output mismatch");

        drive_write(MMIO_HEX0_OFFSET, 32'hffff_12ff, MEM_BYTE_EN_WORD);
        drive_read(MMIO_HEX0_OFFSET, 32'h0000_00ff);
        drive_write(MMIO_HEX0_OFFSET, 32'h0000_003c, 4'b0001);
        drive_read(MMIO_HEX0_OFFSET, 32'h0000_003c);
        if (fpga_outputs.hex0 !== 8'h3c)
            $fatal(1, "HEX0 output mismatch");

        drive_write(MMIO_SW_OFFSET, 32'h0, MEM_BYTE_EN_WORD);
        drive_read(MMIO_SW_OFFSET, 32'h0000_02a5);
        drive_read(32'h0000_0058, 32'h0000_0000);

        $display("MMIO TB summary: reset/read/write/mask/read-only/unmapped checks passed");
        $display("RESULT: PASS");
        $finish;
    end
endmodule
