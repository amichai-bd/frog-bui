// Instruction memory
//----------------------------------------------------------
// 1. Answer the Q100H fetch word combinationally for the shared fetch/decode cycle.
// 2. Answer a Q103H load with a registered Q104H read word.
// 3. Accept host/image-load writes.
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
    input  rv_pkg::t_mem_word_req        host_req,

    output logic [rv_pkg::RV_INSN_W-1:0] imem_instruction_Q101H,
    output logic [rv_pkg::RV_XLEN-1:0]   rd_word_Q104H,
    output logic [rv_pkg::RV_XLEN-1:0]   host_rd_word
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    logic [rv_pkg::FROG_IMEM_WORD_IDX_W-1:0] fetch_word_idx_Q100H;
    logic [rv_pkg::FROG_IMEM_WORD_IDX_W-1:0] data_word_idx_Q103H;
    logic [rv_pkg::RV_INSN_W-1:0]            fetch_read_word_Q101H;
    logic [rv_pkg::RV_XLEN-1:0]              data_read_word_Q103H;
    rv_pkg::t_mem_word_req                    selected_data_req_Q103H;

    assign fetch_word_idx_Q100H = imem_word_addr_Q100H[rv_pkg::FROG_IMEM_WORD_IDX_W-1:0];
    assign selected_data_req_Q103H = (host_req.rd_en || host_req.wr_en) ? host_req : req_Q103H;
    assign data_word_idx_Q103H  = selected_data_req_Q103H.word_idx[rv_pkg::FROG_IMEM_WORD_IDX_W-1:0];

    //----------------------------------------------------------
    // Fetch read
    //----------------------------------------------------------

    assign imem_instruction_Q101H = fetch_read_word_Q101H;

    //----------------------------------------------------------
    // Storage array
    //----------------------------------------------------------

`ifdef FROG_QUARTUS
    // Board synthesis uses an explicit initialized dual-port primitive.
    frog_quartus_imem #(
        .INIT_FILE  ("mif/frog_cpu_de10_lite.imem.mif")
    ) u_frog_quartus_imem (
        .clk                    (clk),
        .fetch_word_idx_Q100H   (fetch_word_idx_Q100H),
        .data_word_idx_Q103H    (data_word_idx_Q103H),
        .data_ready_Q103H       (ready_Q103H || host_req.rd_en || host_req.wr_en),
        .data_wr_en_Q103H       (selected_data_req_Q103H.wr_en),
        .data_lane_wr_en_Q103H  (selected_data_req_Q103H.lane_wr_en),
        .data_wr_word_Q103H     (selected_data_req_Q103H.wr_word),
        .fetch_read_word_Q101H  (fetch_read_word_Q101H),
        .data_read_word_Q103H   (data_read_word_Q103H)
    );
`else
    logic [rv_pkg::RV_INSN_W-1:0] imem_rf [0:rv_pkg::FROG_IMEM_SIZE_WORDS-1];

    assign fetch_read_word_Q101H = imem_rf[fetch_word_idx_Q100H];
    assign data_read_word_Q103H  = imem_rf[data_word_idx_Q103H];

    // Behavioral memory used by portable simulation.
    // FROG_RTL_EXCEPTION: ram - portable RAM write port retains the
    // inference-visible byte-lane shape used by the shared contract.
    always_ff @(posedge clk) begin
        if (selected_data_req_Q103H.wr_en) begin
            if (selected_data_req_Q103H.lane_wr_en[0]) imem_rf[data_word_idx_Q103H][7:0]   <= selected_data_req_Q103H.wr_word[7:0];
            if (selected_data_req_Q103H.lane_wr_en[1]) imem_rf[data_word_idx_Q103H][15:8]  <= selected_data_req_Q103H.wr_word[15:8];
            if (selected_data_req_Q103H.lane_wr_en[2]) imem_rf[data_word_idx_Q103H][23:16] <= selected_data_req_Q103H.wr_word[23:16];
            if (selected_data_req_Q103H.lane_wr_en[3]) imem_rf[data_word_idx_Q103H][31:24] <= selected_data_req_Q103H.wr_word[31:24];
        end
        if (host_req.rd_en) host_rd_word <= data_read_word_Q103H;
    end
`endif

`ifdef FROG_QUARTUS
    // Port B captures Q103H at the rising edge and directly publishes Q104H.
    assign rd_word_Q104H = rst ? '0 : data_read_word_Q103H;
    assign host_rd_word = rst ? '0 : data_read_word_Q103H;
`else
    // FROG_RTL_EXCEPTION: ram - registered response is part of the
    // portable RAM read port and preserves its documented Q104H latency.
    always_ff @(posedge clk) begin
        if (rst)              rd_word_Q104H <= '0;
        else if (ready_Q103H) rd_word_Q104H <= data_read_word_Q103H;
    end
`endif

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT(imem_instruction_known, clk, rst,
                 !imem_rd_en_Q100H || !$isunknown(imem_instruction_Q101H))

    `FROG_ASSERT(imem_fetch_word_addr_in_range, clk, rst,
                 imem_rd_en_Q100H |-> (imem_word_addr_Q100H < rv_pkg::FROG_IMEM_SIZE_WORDS))

    `FROG_ASSERT(imem_data_word_idx_in_range, clk, rst,
                 (selected_data_req_Q103H.rd_en || selected_data_req_Q103H.wr_en) |->
                     (selected_data_req_Q103H.word_idx < rv_pkg::FROG_IMEM_SIZE_WORDS))

endmodule
