`timescale 1ns/1ps

module tb_regfile_smoke;
    logic clk = 1'b0;
    logic rst = 1'b1;
    logic [rv_pkg::RV_REG_IDX_W-1:0] rs1_addr_Q102H = '0;
    logic [rv_pkg::RV_REG_IDX_W-1:0] rs2_addr_Q102H = '0;
    rv_pkg::t_wb2rf_req wb2rf_req_Q104H = '0;
    logic [rv_pkg::RV_XLEN-1:0] rs1_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] rs2_data_Q102H;
    int unsigned checks = 0;

    always #5 clk = ~clk;

    rv_regfile dut (.*);

    task automatic expect_value(
        input string name,
        input logic [rv_pkg::RV_XLEN-1:0] actual,
        input logic [rv_pkg::RV_XLEN-1:0] expected
    );
        checks++;
        if (actual !== expected)
            $fatal(1, "regfile check %s expected=%08x actual=%08x", name,
                   expected, actual);
    endtask

    task automatic set_write(
        input logic write_en,
        input logic [rv_pkg::RV_REG_IDX_W-1:0] addr,
        input logic [rv_pkg::RV_XLEN-1:0] data
    );
        wb2rf_req_Q104H = '{reg_write_en_Q104H: write_en,
                             rd_Q104H: addr,
                             wb_data_Q104H: data};
    endtask

    task automatic expect_reads(
        input string name,
        input logic [rv_pkg::RV_REG_IDX_W-1:0] addr1,
        input logic [rv_pkg::RV_REG_IDX_W-1:0] addr2,
        input logic [rv_pkg::RV_XLEN-1:0] expected1,
        input logic [rv_pkg::RV_XLEN-1:0] expected2
    );
        rs1_addr_Q102H = addr1;
        rs2_addr_Q102H = addr2;
        #1;
        expect_value({name, "-rs1"}, rs1_data_Q102H, expected1);
        expect_value({name, "-rs2"}, rs2_data_Q102H, expected2);
    endtask

    initial begin
        repeat (2) @(posedge clk);
        @(negedge clk);
        rst = 1'b0;
        set_write(1'b0, '0, '0);

        // x0 is hard-wired zero even if a write is presented.
        @(negedge clk);
        set_write(1'b1, rv_pkg::RV_REG_ZERO, 32'hffff_ffff);
        expect_reads("x0-write-bypass", rv_pkg::RV_REG_ZERO, rv_pkg::RV_REG_ZERO, '0, '0);
        @(posedge clk);
        #1;
        expect_reads("x0-stored", rv_pkg::RV_REG_ZERO, rv_pkg::RV_REG_ZERO, '0, '0);

        // Cover every writable address through both asynchronous read ports.
        for (int unsigned addr = 1; addr < rv_pkg::RV_REG_COUNT; addr++) begin
            logic [rv_pkg::RV_XLEN-1:0] value;
            value = 32'h1000_0000 | addr;
            @(negedge clk);
            set_write(1'b1, addr[rv_pkg::RV_REG_IDX_W-1:0], value);
            expect_reads("all-addresses-bypass", addr[rv_pkg::RV_REG_IDX_W-1:0],
                         rv_pkg::RV_REG_ZERO, value, '0);
            @(posedge clk);
            #1;
            set_write(1'b0, '0, '0);
            expect_reads("all-addresses-stored", addr[rv_pkg::RV_REG_IDX_W-1:0],
                         addr[rv_pkg::RV_REG_IDX_W-1:0], value, value);
        end

        // A write/read collision must bypass on both independent read ports.
        @(negedge clk);
        set_write(1'b1, 5, 32'ha5a5_5a5a);
        expect_reads("collision-bypass", 5, 5, 32'ha5a5_5a5a, 32'ha5a5_5a5a);
        @(posedge clk);
        #1;
        set_write(1'b0, '0, '0);
        expect_reads("collision-stored", 5, 5, 32'ha5a5_5a5a, 32'ha5a5_5a5a);

        // Back-to-back writes cannot leak into the other addressed register.
        @(negedge clk);
        set_write(1'b1, 6, 32'h6666_6666);
        @(posedge clk);
        @(negedge clk);
        set_write(1'b1, 7, 32'h7777_7777);
        @(posedge clk);
        #1;
        set_write(1'b0, '0, '0);
        expect_reads("back-to-back", 6, 7, 32'h6666_6666, 32'h7777_7777);

        // Reset dominates an attempted write and clears every writable slot.
        @(negedge clk);
        rst = 1'b1;
        set_write(1'b1, 8, 32'h8888_8888);
        @(posedge clk);
        #1;
        set_write(1'b0, '0, '0);
        expect_reads("reset-write-suppression", 8, 31, '0, '0);
        @(negedge clk);
        rst = 1'b0;
        set_write(1'b0, '0, '0);

        // An unknown write address is a simulation-invalid request and must not
        // corrupt an already known register or create an accidental bypass.
        @(negedge clk);
        set_write(1'b1, 9, 32'h9999_9999);
        @(posedge clk);
        @(negedge clk);
        set_write(1'b1, 'x, 32'hdead_beef);
        expect_reads("x-address-no-bypass", 9, 10, 32'h9999_9999, '0);
        @(posedge clk);
        #1;
        set_write(1'b0, '0, '0);
        expect_reads("x-address-no-mutation", 9, 10, 32'h9999_9999, '0);

        $display("Regfile TB summary: x0/all-addresses/collision/back-to-back/reset/x-address checks=%0d", checks);
        $display("RESULT: PASS");
        $finish;
    end
endmodule
