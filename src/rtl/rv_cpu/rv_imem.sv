// Instruction memory
//----------------------------------------------------------
// 1. Answer the Q100H fetch word combinationally for the shared fetch/decode cycle.
// 2. Answer a Q103H load with a registered Q104H read word.
// 3. Accept debug/image-load writes.
//----------------------------------------------------------
// The fetch read must stay combinational: `rv_if` presents Q100H and Q101H in
// the same cycle, which is what makes a taken branch leave exactly one
// wrong-path instruction to flush.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_imem
(
    input  logic                 clk,
    input  logic                 rst,

    input  logic                 ready_Q103H,  // response advance enable
    input  logic [rv_pkg::RV_ADDR_W-1:0] imem_word_addr_Q100H,
    input  logic                 imem_rd_en_Q100H,
    input  rv_pkg::t_mem_word_req        req_Q103H,

    output logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H,
    output logic [rv_pkg::RV_XLEN-1:0]   rd_word_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [rv_pkg::RV_INSN_W-1:0]            imem_rf [0:rv_pkg::FROG_IMEM_SIZE_WORDS-1];
    logic [rv_pkg::FROG_IMEM_WORD_IDX_W-1:0] fetch_word_idx_Q100H;
    logic [rv_pkg::FROG_IMEM_WORD_IDX_W-1:0] data_word_idx_Q103H;

    assign fetch_word_idx_Q100H = imem_word_addr_Q100H[rv_pkg::FROG_IMEM_WORD_IDX_W-1:0];
    assign data_word_idx_Q103H  = req_Q103H.word_idx[rv_pkg::FROG_IMEM_WORD_IDX_W-1:0];

    //----------------------------------------------------------
    // Fetch read
    //----------------------------------------------------------

    assign imem_instruction_Q101H = imem_rf[fetch_word_idx_Q100H];

    //----------------------------------------------------------
    // Storage array
    //----------------------------------------------------------

    // FROG_RTL_EXCEPTION: ram - image/debug storage must retain its explicit
    // write port and asynchronous fetch contract for synthesis inference.
    always_ff @(posedge clk) begin
        if (req_Q103H.wr_en) begin
            if (req_Q103H.lane_wr_en[0]) imem_rf[data_word_idx_Q103H][7:0]   <= req_Q103H.wr_word[7:0];
            if (req_Q103H.lane_wr_en[1]) imem_rf[data_word_idx_Q103H][15:8]  <= req_Q103H.wr_word[15:8];
            if (req_Q103H.lane_wr_en[2]) imem_rf[data_word_idx_Q103H][23:16] <= req_Q103H.wr_word[23:16];
            if (req_Q103H.lane_wr_en[3]) imem_rf[data_word_idx_Q103H][31:24] <= req_Q103H.wr_word[31:24];
        end

        if (rst)              rd_word_Q104H <= '0;
        else if (ready_Q103H) rd_word_Q104H <= imem_rf[data_word_idx_Q103H];
    end

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(imem_instruction_known, clk, rst, imem_instruction_Q101H)

    `FROG_ASSERT(imem_fetch_word_addr_in_range, clk, rst,
                 imem_rd_en_Q100H |-> (imem_word_addr_Q100H < rv_pkg::FROG_IMEM_SIZE_WORDS))

    `FROG_ASSERT(imem_data_word_idx_in_range, clk, rst,
                 (req_Q103H.rd_en || req_Q103H.wr_en) |->
                     (req_Q103H.word_idx < rv_pkg::FROG_IMEM_SIZE_WORDS))

endmodule
