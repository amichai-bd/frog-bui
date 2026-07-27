// Register file (Q101H read, Q104H writeback)
//----------------------------------------------------------
// 1. Store the architectural integer registers.
// 2. Keep x0 hardwired to zero.
// 3. Provide two asynchronous read ports and one writeback port.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_regfile
    import rv_pkg::*;
(
    input  logic                    clk,
    input  logic                    rst,

    input  logic [RV_REG_IDX_W-1:0] reg_src1_Q101H,
    input  logic [RV_REG_IDX_W-1:0] reg_src2_Q101H,

    input  t_wb2rf_req              wb2rf_req_Q104H,

    output logic [RV_XLEN-1:0]      reg_data1_Q101H,
    output logic [RV_XLEN-1:0]      reg_data2_Q101H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [RV_XLEN-1:0] rf[RV_REG_COUNT];
    logic [RV_XLEN-1:0] next_rf_Q104H[RV_REG_COUNT];
    logic               rf_write_en_Q104H;

    //----------------------------------------------------------
    // Register file write
    //----------------------------------------------------------

    // x0 ignores writes, so only x1-x31 can update from writeback.
    assign rf_write_en_Q104H =
        wb2rf_req_Q104H.reg_write_en_Q104H &&
        (wb2rf_req_Q104H.reg_dst_Q104H != RV_REG_ZERO);

    genvar reg_idx;
    generate
        for (reg_idx = 0; reg_idx < RV_REG_COUNT; reg_idx++) begin : gen_next_rf
            localparam logic [RV_REG_IDX_W-1:0] REG_ADDR = reg_idx;
            logic rf_entry_write_en_Q104H;

            if (reg_idx == 0) begin : gen_x0
                assign next_rf_Q104H[reg_idx] = '0;
            end else begin : gen_writable_reg
                assign rf_entry_write_en_Q104H =
                    rf_write_en_Q104H && (wb2rf_req_Q104H.reg_dst_Q104H == REG_ADDR);

                assign next_rf_Q104H[reg_idx] =
                    rf_entry_write_en_Q104H ? wb2rf_req_Q104H.wb_data_Q104H : rf[reg_idx];
            end
        end
    endgenerate

    //----------------------------------------------------------
    // Register file read
    //----------------------------------------------------------

    // Reads from x0 are hardwired to zero, independent of stored state.
    assign reg_data1_Q101H = (reg_src1_Q101H == RV_REG_ZERO) ? '0 : rf[reg_src1_Q101H];
    assign reg_data2_Q101H = (reg_src2_Q101H == RV_REG_ZERO) ? '0 : rf[reg_src2_Q101H];

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_MEM_RST(rf, next_rf_Q104H, clk, rst, 1'b1)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(regfile_reg_src1_known, clk, rst, reg_src1_Q101H)
    `FROG_ASSERT_KNOWN(regfile_reg_src2_known, clk, rst, reg_src2_Q101H)
    `FROG_ASSERT(regfile_x0_zero, clk, rst, rf[RV_REG_ZERO] == '0)

endmodule
