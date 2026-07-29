// Data memory storage array
//----------------------------------------------------------
// 1. Hold the data-memory words with byte-lane write enables.
// 2. Answer a Q103H request with a registered Q104H read word.
//----------------------------------------------------------
// Byte lanes and load extraction are already applied by `rv_ls`, so this block
// only sees whole region-local words.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_dmem_ram
    import rv_pkg::*;
(
    input  logic               clk,
    input  logic               rst,
    input  logic               ready_Q103H,  // response advance enable
    input  t_mem_word_req      req_Q103H,

    output logic [RV_XLEN-1:0] rd_word_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [RV_XLEN-1:0]              dmem_rf [FROG_DMEM_SIZE_WORDS];
    logic [FROG_DMEM_WORD_IDX_W-1:0] word_idx_Q103H;

    assign word_idx_Q103H = req_Q103H.word_idx[FROG_DMEM_WORD_IDX_W-1:0];

    //----------------------------------------------------------
    // Storage array
    //----------------------------------------------------------

    // Power-up state, so a load from a never-written word is a known zero rather
    // than X until issue #19 loads a software image
    initial begin
        for (int i = 0; i < FROG_DMEM_SIZE_WORDS; i++) begin
            dmem_rf[i] = '0;
        end
    end

    // Memory-inference exception to the macro rule: the array is too large for
    // `DFF_MEM_RST`, and the read is registered so the response lands in Q104H.
    // Plain `always` because the power-up state above also drives the array.
    // A held stage repeats the same write, which merges to the same word
    always @(posedge clk) begin
        if (req_Q103H.wr_en) begin
            if (req_Q103H.lane_wr_en[0]) dmem_rf[word_idx_Q103H][7:0]   <= req_Q103H.wr_word[7:0];
            if (req_Q103H.lane_wr_en[1]) dmem_rf[word_idx_Q103H][15:8]  <= req_Q103H.wr_word[15:8];
            if (req_Q103H.lane_wr_en[2]) dmem_rf[word_idx_Q103H][23:16] <= req_Q103H.wr_word[23:16];
            if (req_Q103H.lane_wr_en[3]) dmem_rf[word_idx_Q103H][31:24] <= req_Q103H.wr_word[31:24];
        end

        if (rst)             rd_word_Q104H <= '0;
        else if (ready_Q103H) rd_word_Q104H <= dmem_rf[word_idx_Q103H];
    end

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(dmem_ram_req_known, clk, rst, req_Q103H)

    // A request must land inside the array the memory map declares.
    `FROG_ASSERT(dmem_ram_word_idx_in_range, clk, rst,
                 (req_Q103H.rd_en || req_Q103H.wr_en) |->
                     (req_Q103H.word_idx < FROG_DMEM_SIZE_WORDS))

    `FROG_ASSERT_NEVER(dmem_ram_write_without_lanes, clk, rst,
                       req_Q103H.wr_en && (req_Q103H.lane_wr_en == MEM_BYTE_EN_NONE))

endmodule
