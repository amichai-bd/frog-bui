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
    import rv_pkg::*;
(
    input  logic                 clk,
    input  logic                 rst,

    input  logic                 ready_Q103H,  // response advance enable
    input  logic [RV_ADDR_W-1:0] imem_word_addr_Q100H,
    input  logic                 imem_rd_en_Q100H,
    input  t_mem_word_req        req_Q103H,

    output logic [RV_INSN_W-1:0] imem_instruction_Q101H,
    output logic [RV_XLEN-1:0]   rd_word_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [FROG_IMEM_WORD_IDX_W-1:0] fetch_word_idx_Q100H;
    logic [FROG_IMEM_WORD_IDX_W-1:0] data_word_idx_Q103H;
    logic [RV_INSN_W-1:0]            fetch_read_word_Q101H;
    logic [RV_XLEN-1:0]              data_read_word_Q103H;

    assign fetch_word_idx_Q100H = imem_word_addr_Q100H[FROG_IMEM_WORD_IDX_W-1:0];
    assign data_word_idx_Q103H  = req_Q103H.word_idx[FROG_IMEM_WORD_IDX_W-1:0];

    //----------------------------------------------------------
    // Fetch read
    //----------------------------------------------------------

    assign imem_instruction_Q101H = fetch_read_word_Q101H;

    //----------------------------------------------------------
    // Storage array
    //----------------------------------------------------------

`ifdef FROG_QUARTUS
    // Board synthesis uses an explicit dual-port primitive to avoid the large
    // inferred-array elaboration cost. Issue #33 owns its MIF binding.
    frog_quartus_imem u_frog_quartus_imem (
        .clk                    (clk),
        .fetch_word_idx_Q100H   (fetch_word_idx_Q100H),
        .data_word_idx_Q103H    (data_word_idx_Q103H),
        .data_ready_Q103H       (ready_Q103H),
        .data_wr_en_Q103H       (req_Q103H.wr_en),
        .data_lane_wr_en_Q103H  (req_Q103H.lane_wr_en),
        .data_wr_word_Q103H     (req_Q103H.wr_word),
        .fetch_read_word_Q101H  (fetch_read_word_Q101H),
        .data_read_word_Q103H   (data_read_word_Q103H)
    );
`else
    logic [RV_INSN_W-1:0] imem_rf [FROG_IMEM_SIZE_WORDS];

    assign fetch_read_word_Q101H = imem_rf[fetch_word_idx_Q100H];
    assign data_read_word_Q103H  = imem_rf[data_word_idx_Q103H];

    initial begin
        for (int i = 0; i < FROG_IMEM_SIZE_WORDS; i++) begin
            imem_rf[i] = '0;
        end
    end

    // Behavioral memory used by portable simulation.
    always @(posedge clk) begin
        if (req_Q103H.wr_en) begin
            if (req_Q103H.lane_wr_en[0]) imem_rf[data_word_idx_Q103H][7:0]   <= req_Q103H.wr_word[7:0];
            if (req_Q103H.lane_wr_en[1]) imem_rf[data_word_idx_Q103H][15:8]  <= req_Q103H.wr_word[15:8];
            if (req_Q103H.lane_wr_en[2]) imem_rf[data_word_idx_Q103H][23:16] <= req_Q103H.wr_word[23:16];
            if (req_Q103H.lane_wr_en[3]) imem_rf[data_word_idx_Q103H][31:24] <= req_Q103H.wr_word[31:24];
        end
    end
`endif

`ifdef FROG_QUARTUS
    // Port B captures Q103H at the rising edge and directly publishes Q104H.
    assign rd_word_Q104H = rst ? '0 : data_read_word_Q103H;
`else
    always @(posedge clk) begin
        if (rst)              rd_word_Q104H <= '0;
        else if (ready_Q103H) rd_word_Q104H <= data_read_word_Q103H;
    end
`endif

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(imem_instruction_known, clk, rst, imem_instruction_Q101H)

    `FROG_ASSERT(imem_fetch_word_addr_in_range, clk, rst,
                 imem_rd_en_Q100H |-> (imem_word_addr_Q100H < FROG_IMEM_SIZE_WORDS))

    `FROG_ASSERT(imem_data_word_idx_in_range, clk, rst,
                 (req_Q103H.rd_en || req_Q103H.wr_en) |->
                     (req_Q103H.word_idx < FROG_IMEM_SIZE_WORDS))

endmodule
