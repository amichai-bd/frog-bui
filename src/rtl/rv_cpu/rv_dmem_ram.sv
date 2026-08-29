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
(
    input  logic               clk,
    input  logic               rst,
    input  logic               ready_Q103H,  // response advance enable
    input  rv_pkg::t_mem_word_req      req_Q103H,
    input  rv_pkg::t_mem_word_req      host_req,

    output logic [rv_pkg::RV_XLEN-1:0] rd_word_Q104H,
    output logic [rv_pkg::RV_XLEN-1:0] host_rd_word
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [rv_pkg::FROG_DMEM_WORD_IDX_W-1:0] word_idx_Q103H;
    logic [rv_pkg::RV_XLEN-1:0]              read_word_Q103H;

    assign word_idx_Q103H = req_Q103H.word_idx[rv_pkg::FROG_DMEM_WORD_IDX_W-1:0];

    //----------------------------------------------------------
    // Storage array
    //----------------------------------------------------------

`ifdef FROG_QUARTUS
    // Board synthesis uses an explicit initialized primitive.
    frog_quartus_dmem #(
        .INIT_FILE  ("mif/frog_cpu_de10_lite.dmem.mif")
    ) u_frog_quartus_dmem (
        .clk                 (clk),
        .word_idx_Q103H      (word_idx_Q103H),
        .ready_Q103H         (ready_Q103H),
        .wr_en_Q103H         (req_Q103H.wr_en),
        .lane_wr_en_Q103H    (req_Q103H.lane_wr_en),
        .wr_word_Q103H       (req_Q103H.wr_word),
        .host_word_idx      (host_req.word_idx[rv_pkg::FROG_DMEM_WORD_IDX_W-1:0]),
        .host_wr_en         (host_req.wr_en),
        .host_lane_wr_en    (host_req.lane_wr_en),
        .host_wr_word       (host_req.wr_word),
        .read_word_Q103H     (read_word_Q103H),
        .host_read_word     (host_rd_word)
    );
`else
    logic [rv_pkg::RV_XLEN-1:0] dmem_rf [0:rv_pkg::FROG_DMEM_SIZE_WORDS-1];

    assign read_word_Q103H = dmem_rf[word_idx_Q103H];

    // Behavioral memory used by portable simulation.
    // FROG_RTL_EXCEPTION: ram - portable RAM write port retains the
    // inference-visible byte-lane shape used by the shared contract.
    always_ff @(posedge clk) begin
        if (req_Q103H.wr_en) begin
            if (req_Q103H.lane_wr_en[0]) dmem_rf[word_idx_Q103H][7:0]   <= req_Q103H.wr_word[7:0];
            if (req_Q103H.lane_wr_en[1]) dmem_rf[word_idx_Q103H][15:8]  <= req_Q103H.wr_word[15:8];
            if (req_Q103H.lane_wr_en[2]) dmem_rf[word_idx_Q103H][23:16] <= req_Q103H.wr_word[23:16];
            if (req_Q103H.lane_wr_en[3]) dmem_rf[word_idx_Q103H][31:24] <= req_Q103H.wr_word[31:24];
        end
        if (host_req.wr_en) begin
            if (host_req.lane_wr_en[0]) dmem_rf[host_req.word_idx][7:0]   <= host_req.wr_word[7:0];
            if (host_req.lane_wr_en[1]) dmem_rf[host_req.word_idx][15:8]  <= host_req.wr_word[15:8];
            if (host_req.lane_wr_en[2]) dmem_rf[host_req.word_idx][23:16] <= host_req.wr_word[23:16];
            if (host_req.lane_wr_en[3]) dmem_rf[host_req.word_idx][31:24] <= host_req.wr_word[31:24];
        end
        if (host_req.rd_en) host_rd_word <= dmem_rf[host_req.word_idx];
    end
`endif

`ifdef FROG_QUARTUS
    // The primitive captures Q103H at the rising edge and directly publishes Q104H.
    assign rd_word_Q104H = rst ? '0 : read_word_Q103H;
`else
    // FROG_RTL_EXCEPTION: ram - registered response is part of the
    // portable RAM read port and preserves its documented Q104H latency.
    always_ff @(posedge clk) begin
        if (rst)              rd_word_Q104H <= '0;
        else if (ready_Q103H) rd_word_Q104H <= read_word_Q103H;
    end
`endif

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(dmem_ram_req_known, clk, rst, req_Q103H)

    // A request must land inside the array the memory map declares.
    `FROG_ASSERT(dmem_ram_word_idx_in_range, clk, rst,
                 (req_Q103H.rd_en || req_Q103H.wr_en) |->
                     (req_Q103H.word_idx < rv_pkg::FROG_DMEM_SIZE_WORDS))

    `FROG_ASSERT_NEVER(dmem_ram_write_without_lanes, clk, rst,
                       req_Q103H.wr_en && (req_Q103H.lane_wr_en == rv_pkg::MEM_BYTE_EN_NONE))

    `FROG_ASSERT_NEVER(dmem_ram_debug_write_without_lanes, clk, rst,
                       host_req.wr_en && (host_req.lane_wr_en == rv_pkg::MEM_BYTE_EN_NONE))

endmodule
