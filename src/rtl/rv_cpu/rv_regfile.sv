// Register file (Q101H read, Q104H writeback)
//----------------------------------------------------------
// 1. Store the architectural integer registers.
// 2. Keep x0 hardwired to zero.
// 3. Provide two asynchronous read ports and one writeback port.
// 4. Bypass the in-flight Q104H write into the same-cycle Q101H reads.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_regfile
(
    input  logic                    clk,
    input  logic                    rst,

    input  logic [rv_pkg::RV_REG_IDX_W-1:0] rs1_addr_Q101H,
    input  logic [rv_pkg::RV_REG_IDX_W-1:0] rs2_addr_Q101H,

    input  rv_pkg::t_wb2rf_req              wb2rf_req_Q104H,

    output logic [rv_pkg::RV_XLEN-1:0]      rs1_data_Q101H,
    output logic [rv_pkg::RV_XLEN-1:0]      rs2_data_Q101H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [rv_pkg::RV_XLEN-1:0] rf[0:rv_pkg::RV_REG_COUNT-1];
    logic [rv_pkg::RV_XLEN-1:0] next_rf_Q104H[0:rv_pkg::RV_REG_COUNT-1];
    logic               rf_write_en_Q104H;

    logic [rv_pkg::RV_XLEN-1:0] rf_rs1_data_Q101H;  // raw storage read, before bypass
    logic [rv_pkg::RV_XLEN-1:0] rf_rs2_data_Q101H;
    logic               bypass_rs1_Q101H;
    logic               bypass_rs2_Q101H;

    //----------------------------------------------------------
    // Register file write
    //----------------------------------------------------------

    // x0 ignores writes, so only x1-x31 can update from writeback.
    assign rf_write_en_Q104H =
        wb2rf_req_Q104H.reg_write_en_Q104H &&
        (wb2rf_req_Q104H.rd_Q104H != rv_pkg::RV_REG_ZERO);

    genvar reg_idx;
    generate
        for (reg_idx = 0; reg_idx < rv_pkg::RV_REG_COUNT; reg_idx++) begin : gen_next_rf
            localparam logic [rv_pkg::RV_REG_IDX_W-1:0] REG_ADDR = reg_idx;
            logic rf_entry_write_en_Q104H;

            if (reg_idx == 0) begin : gen_x0
                assign next_rf_Q104H[reg_idx] = '0;
            end else begin : gen_writable_reg
                // Case equality keeps an X/Z simulation address from selecting
                // any storage element; known hardware addresses keep normal equality.
                assign rf_entry_write_en_Q104H =
                    rf_write_en_Q104H && (wb2rf_req_Q104H.rd_Q104H === REG_ADDR);

                assign next_rf_Q104H[reg_idx] =
                    rf_entry_write_en_Q104H ? wb2rf_req_Q104H.wb_data_Q104H : rf[reg_idx];
            end
        end
    endgenerate

    //----------------------------------------------------------
    // Register file read
    //----------------------------------------------------------

    // Reads from x0 are hardwired to zero, independent of stored state.
    assign rf_rs1_data_Q101H = (rs1_addr_Q101H == rv_pkg::RV_REG_ZERO) ? '0 : rf[rs1_addr_Q101H];
    assign rf_rs2_data_Q101H = (rs2_addr_Q101H == rv_pkg::RV_REG_ZERO) ? '0 : rf[rs2_addr_Q101H];

    // Write-to-read bypass: the Q104H write only lands at the end of this cycle,
    // so a same-cycle Q101H read would otherwise see the stale value. This covers
    // the producer 3 ahead of the consumer, rv_exe forwarding covers 1 and 2.
    assign bypass_rs1_Q101H = rf_write_en_Q104H &&
                              (wb2rf_req_Q104H.rd_Q104H === rs1_addr_Q101H);
    assign bypass_rs2_Q101H = rf_write_en_Q104H &&
                              (wb2rf_req_Q104H.rd_Q104H === rs2_addr_Q101H);

    // Mux to choose between the stored value and the in-flight Q104H write
    assign rs1_data_Q101H = bypass_rs1_Q101H ? wb2rf_req_Q104H.wb_data_Q104H : rf_rs1_data_Q101H;
    assign rs2_data_Q101H = bypass_rs2_Q101H ? wb2rf_req_Q104H.wb_data_Q104H : rf_rs2_data_Q101H;

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_MEM_RST(rf, next_rf_Q104H, clk, rst, 1'b1)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(regfile_rs1_addr_known, clk, rst, rs1_addr_Q101H)
    `FROG_ASSERT_KNOWN(regfile_rs2_addr_known, clk, rst, rs2_addr_Q101H)
    `FROG_ASSERT(regfile_x0_zero, clk, rst, rf[rv_pkg::RV_REG_ZERO] == '0)
    `FROG_ASSERT_NEVER(regfile_no_x0_bypass, clk, rst,
                       bypass_rs1_Q101H && (rs1_addr_Q101H == rv_pkg::RV_REG_ZERO))
    `FROG_ASSERT_NEVER(regfile_no_x0_bypass_rs2, clk, rst,
                       bypass_rs2_Q101H && (rs2_addr_Q101H == rv_pkg::RV_REG_ZERO))

endmodule
