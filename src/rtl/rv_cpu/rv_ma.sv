// Memory-access stage (Q103H to Q104H)
//----------------------------------------------------------
// 1. Build the data-memory request from the execute-stage payload.
// 2. Select the pre-writeback value that does not depend on memory.
// 3. Carry the payload and the memory effect into the writeback boundary.
//----------------------------------------------------------
// The ALU computed rs1+imm in Q102H, so the access address arrives here as
// `alu_out_Q103H`. Control owns the command, width, and sign extension.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_ma
(
    input  logic                 clk,
    input  logic                 rst,
    input  rv_pkg::t_ma_ctrl             ctrl,
    input  logic [rv_pkg::RV_ADDR_W-1:0] pc_Q103H,
    input  logic [rv_pkg::RV_INSN_W-1:0] instruction_Q103H,
    input  logic [rv_pkg::RV_ADDR_W-1:0] pc_plus4_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]   alu_out_Q103H,
    input  rv_pkg::t_csr_trace          csr_trace_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]   csr_rd_data_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]   dmem_wr_data_Q103H,

    output rv_pkg::t_core2mem_req        core2dmem_req_Q103H,
    output logic                 core2dmem_req_valid_Q103H,
    output logic [rv_pkg::RV_XLEN-1:0]   wb_data_Q103H,

    output logic [rv_pkg::RV_ADDR_W-1:0] pc_Q104H,
    output logic [rv_pkg::RV_INSN_W-1:0] instruction_Q104H,
    output logic [rv_pkg::RV_XLEN-1:0]   pre_wb_data_Q104H,
    output rv_pkg::t_core2mem_req        core2dmem_req_Q104H,
    output rv_pkg::t_csr_trace          csr_trace_Q104H,
    output logic                 core2dmem_req_valid_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [1:0] dmem_addr_offset_Q103H;
    logic       dmem_addr_aligned_Q103H;

    //----------------------------------------------------------
    // Data-memory request
    //----------------------------------------------------------

    assign core2dmem_req_valid_Q103H =
        ctrl.dmem_rd_en_Q103H || ctrl.dmem_wr_en_Q103H;

    assign core2dmem_req_Q103H.cmd       = ctrl.dmem_wr_en_Q103H ? rv_pkg::MEM_CMD_WRITE :
                                           ctrl.dmem_rd_en_Q103H ? rv_pkg::MEM_CMD_READ :
                                                                   rv_pkg::MEM_CMD_NONE;
    assign core2dmem_req_Q103H.address   = alu_out_Q103H;
    assign core2dmem_req_Q103H.wr_data   = dmem_wr_data_Q103H;
    assign core2dmem_req_Q103H.byte_en   = ctrl.dmem_byte_en_Q103H;
    assign core2dmem_req_Q103H.is_signed = ctrl.dmem_sign_ext_Q103H;

    //----------------------------------------------------------
    // Pre-writeback selection
    //----------------------------------------------------------

    // Mux for every writeback source except memory, which is not back yet. The
    // load-use stall covers a consumer that needs the load result from here.
    always_comb begin
        unique case (ctrl.sel_wb_Q103H)
            rv_pkg::WB_SEL_ALU:      wb_data_Q103H = alu_out_Q103H;
            rv_pkg::WB_SEL_PC_PLUS4: wb_data_Q103H = pc_plus4_Q103H;
            rv_pkg::WB_SEL_CSR:      wb_data_Q103H = csr_rd_data_Q103H;
            default:         wb_data_Q103H = '0;  // WB_SEL_NONE and WB_SEL_MEM
        endcase
    end

    //----------------------------------------------------------
    // Address alignment
    //----------------------------------------------------------

    // Q102H detects and traps misalignment before this request stage; retain
    // the local alignment check as a structural assertion on issued accesses.
    assign dmem_addr_offset_Q103H = core2dmem_req_Q103H.address[1:0];

    assign dmem_addr_aligned_Q103H =
        (ctrl.dmem_byte_en_Q103H == rv_pkg::MEM_BYTE_EN_WORD) ? (dmem_addr_offset_Q103H == 2'b00) :
        (ctrl.dmem_byte_en_Q103H == rv_pkg::MEM_BYTE_EN_HALF) ? (dmem_addr_offset_Q103H[0] == 1'b0) :
                                                        1'b1;

    //----------------------------------------------------------
    // Pipeline registers
    `DFF_RST_EN(csr_trace_Q104H, csr_trace_Q103H, clk, ctrl.ready_Q103H, rst, '0)
    //----------------------------------------------------------

    // Q103H -> Q104H stage boundary, held when control holds the stage
    `DFF_RST_EN(pc_Q104H, pc_Q103H, clk, ctrl.ready_Q103H, rst, '0)
    `DFF_RST_EN(instruction_Q104H, instruction_Q103H, clk, ctrl.ready_Q103H, rst, '0)
    `DFF_RST_EN(pre_wb_data_Q104H, wb_data_Q103H, clk, ctrl.ready_Q103H, rst, '0)

    // The request is staged so the retire record can publish the memory effect
    `DFF_RST_EN(core2dmem_req_Q104H, core2dmem_req_Q103H, clk, ctrl.ready_Q103H, rst, '0)
    `DFF_RST_EN(core2dmem_req_valid_Q104H, core2dmem_req_valid_Q103H, clk, ctrl.ready_Q103H, rst, 1'b0)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(ma_req_valid_known, clk, rst, core2dmem_req_valid_Q103H)
    `FROG_ASSERT_KNOWN(ma_wb_data_known, clk, rst, wb_data_Q103H)

    // Only a real access may name a command, and only a command may be an access.
    `FROG_ASSERT(ma_req_cmd_matches_valid, clk, rst,
                 core2dmem_req_valid_Q103H ==
                     (core2dmem_req_Q103H.cmd != rv_pkg::MEM_CMD_NONE))

    `FROG_ASSERT(ma_req_known_when_valid, clk, rst,
                 core2dmem_req_valid_Q103H |-> !$isunknown(core2dmem_req_Q103H))

    // Alignment only has meaning for an access that is actually issued.
    `FROG_ASSERT(ma_req_addr_aligned_for_width, clk, rst,
                 core2dmem_req_valid_Q103H |-> dmem_addr_aligned_Q103H)

    `FROG_ASSERT_STABLE_WHEN(ma_payload_stable_when_held, clk, rst,
                             !ctrl.ready_Q103H, pre_wb_data_Q104H)

endmodule
