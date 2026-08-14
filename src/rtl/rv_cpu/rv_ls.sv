// Load/store unit (Q103H request, Q104H response)
//----------------------------------------------------------
// 1. Decode one access into exactly one memory-map region.
// 2. Position write byte lanes and write data for that region.
// 3. Extract and sign extend the Q104H read word for the CPU.
//----------------------------------------------------------
// This is the single owner of byte-lane positioning and load extraction, so
// the memories and register blocks behind it only see whole region-local words.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_ls
(
    input  logic               clk,
    input  logic               rst,

    input  logic               ready_Q103H,  // response advance enable
    input  rv_pkg::t_core2mem_req      mem_req_Q103H,
    input  logic               mem_req_valid_Q103H,
    input  logic               mem_req_is_debug_Q103H,

    input  logic [rv_pkg::RV_XLEN-1:0] imem_rd_word_Q104H,
    input  logic [rv_pkg::RV_XLEN-1:0] dmem_rd_word_Q104H,
    input  logic [rv_pkg::RV_XLEN-1:0] mmio_rd_word_Q104H,
    input  logic [rv_pkg::RV_XLEN-1:0] vga_text_rd_word_Q104H,
    input  logic [rv_pkg::RV_XLEN-1:0] vga_font_rd_word_Q104H,

    output rv_pkg::t_mem_word_req      imem_req_Q103H,
    output rv_pkg::t_mem_word_req      dmem_req_Q103H,
    output rv_pkg::t_mem_word_req      mmio_req_Q103H,
    output rv_pkg::t_mem_word_req      vga_text_req_Q103H,
    output rv_pkg::t_mem_word_req      vga_font_req_Q103H,

    output rv_pkg::t_core2mem_resp     mem_resp_Q104H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    rv_pkg::t_mem_region          region_Q103H;
    rv_pkg::t_mem_region          region_Q104H;
    logic [rv_pkg::RV_ADDR_W-1:0] region_base_Q103H;
    logic                 region_writable_Q103H;

    rv_pkg::t_mmio_access         access_Q103H;
    rv_pkg::t_mmio_access         access_Q104H;
    rv_pkg::t_mem_word_req        word_req_Q103H;

    logic                 rd_en_Q103H;
    logic                 wr_en_Q103H;
    logic [3:0]           req_byte_en_Q104H;
    logic                 req_is_signed_Q104H;
    logic                 resp_valid_Q104H;
    logic                 resp_error_Q104H;

    logic [rv_pkg::RV_XLEN-1:0]   selected_rd_word_Q104H;

    //----------------------------------------------------------
    // Region decode
    //----------------------------------------------------------

    // A request outside every window decodes to MEM_REGION_NONE and errors
    assign region_Q103H = mem_req_valid_Q103H ? rv_pkg::mem_region_from_addr(mem_req_Q103H.address)
                                             : rv_pkg::MEM_REGION_NONE;

    // Mux for the region base the access is made relative to
    always_comb begin
        unique case (region_Q103H)
            rv_pkg::MEM_REGION_IMEM:     region_base_Q103H = rv_pkg::FROG_IMEM_BASE_ADDR;
            rv_pkg::MEM_REGION_DMEM:     region_base_Q103H = rv_pkg::FROG_DMEM_BASE_ADDR;
            rv_pkg::MEM_REGION_MMIO:     region_base_Q103H = rv_pkg::FROG_MMIO_BASE_ADDR;
            rv_pkg::MEM_REGION_VGA_TEXT: region_base_Q103H = rv_pkg::FROG_VGA_TEXT_BASE_ADDR;
            rv_pkg::MEM_REGION_VGA_FONT: region_base_Q103H = rv_pkg::FROG_VGA_FONT_BASE_ADDR;
            default:             region_base_Q103H = '0;  // MEM_REGION_NONE
        endcase
    end

    // IMEM holds instructions and read-only data, so only the debug/image-load
    // path may write it
    assign region_writable_Q103H =
        (region_Q103H != rv_pkg::MEM_REGION_IMEM) || mem_req_is_debug_Q103H;

    assign rd_en_Q103H = mem_req_valid_Q103H &&
                         (mem_req_Q103H.cmd == rv_pkg::MEM_CMD_READ) &&
                         (region_Q103H != rv_pkg::MEM_REGION_NONE);
    assign wr_en_Q103H = mem_req_valid_Q103H &&
                         (mem_req_Q103H.cmd == rv_pkg::MEM_CMD_WRITE) &&
                         (region_Q103H != rv_pkg::MEM_REGION_NONE) &&
                         region_writable_Q103H;

    //----------------------------------------------------------
    // Byte-lane positioning
    //----------------------------------------------------------

    // The package helper turns a width-relative request into region-local lanes
    assign access_Q103H = rv_pkg::mmio_access_from_req(mem_req_Q103H.address,
                                               mem_req_Q103H.wr_data,
                                               mem_req_Q103H.byte_en,
                                               region_base_Q103H);

    assign word_req_Q103H.rd_en      = rd_en_Q103H;
    assign word_req_Q103H.wr_en      = wr_en_Q103H;
    assign word_req_Q103H.word_idx   = access_Q103H.local_addr >> 2;
    assign word_req_Q103H.lane_wr_en = wr_en_Q103H ? access_Q103H.byte_en : rv_pkg::MEM_BYTE_EN_NONE;
    assign word_req_Q103H.wr_word    = access_Q103H.wr_data;

    //----------------------------------------------------------
    // Region fanout
    //----------------------------------------------------------

    // One shaped access, gated per region so only the selected block reacts
    assign imem_req_Q103H     = region_Q103H == rv_pkg::MEM_REGION_IMEM     ? word_req_Q103H : '0;
    assign dmem_req_Q103H     = region_Q103H == rv_pkg::MEM_REGION_DMEM     ? word_req_Q103H : '0;
    assign mmio_req_Q103H     = region_Q103H == rv_pkg::MEM_REGION_MMIO     ? word_req_Q103H : '0;
    assign vga_text_req_Q103H = region_Q103H == rv_pkg::MEM_REGION_VGA_TEXT ? word_req_Q103H : '0;
    assign vga_font_req_Q103H = region_Q103H == rv_pkg::MEM_REGION_VGA_FONT ? word_req_Q103H : '0;

    //----------------------------------------------------------
    // Response selection
    //----------------------------------------------------------

    // Mux for the returning read word, steered by the staged region select
    always_comb begin
        unique case (region_Q104H)
            rv_pkg::MEM_REGION_IMEM:     selected_rd_word_Q104H = imem_rd_word_Q104H;
            rv_pkg::MEM_REGION_DMEM:     selected_rd_word_Q104H = dmem_rd_word_Q104H;
            rv_pkg::MEM_REGION_MMIO:     selected_rd_word_Q104H = mmio_rd_word_Q104H;
            rv_pkg::MEM_REGION_VGA_TEXT: selected_rd_word_Q104H = vga_text_rd_word_Q104H;
            rv_pkg::MEM_REGION_VGA_FONT: selected_rd_word_Q104H = vga_font_rd_word_Q104H;
            default:             selected_rd_word_Q104H = '0;  // MEM_REGION_NONE
        endcase
    end

    // Extraction and sign extension for the requested width
    assign mem_resp_Q104H.rd_data = rv_pkg::mmio_read_data_from_word(selected_rd_word_Q104H,
                                                             access_Q104H,
                                                             req_byte_en_Q104H,
                                                             req_is_signed_Q104H);
    assign mem_resp_Q104H.valid   = resp_valid_Q104H;
    assign mem_resp_Q104H.error   = resp_error_Q104H;

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    // Q103H -> Q104H. The memories answer in Q104H, so the shaping context that
    // describes the access has to travel with it
    `DFF_RST_EN(region_Q104H, region_Q103H, clk, ready_Q103H, rst, rv_pkg::MEM_REGION_NONE)
    `DFF_RST_EN(access_Q104H, access_Q103H, clk, ready_Q103H, rst, '0)
    `DFF_RST_EN(req_byte_en_Q104H, mem_req_Q103H.byte_en, clk, ready_Q103H, rst, '0)
    `DFF_RST_EN(req_is_signed_Q104H, mem_req_Q103H.is_signed, clk, ready_Q103H, rst, 1'b0)
    `DFF_RST_EN(resp_valid_Q104H, mem_req_valid_Q103H, clk, ready_Q103H, rst, 1'b0)

    // An unmapped address or a store into read-only IMEM is reported, not applied
    `DFF_RST_EN(resp_error_Q104H,
                mem_req_valid_Q103H && !rd_en_Q103H && !wr_en_Q103H,
                clk, ready_Q103H, rst, 1'b0)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(ls_region_known, clk, rst, region_Q103H)
    `FROG_ASSERT_KNOWN(ls_resp_valid_known, clk, rst, resp_valid_Q104H)

    // A valid access reaches exactly one block, or none of them and errors.
    `FROG_ASSERT_NEVER(ls_no_dual_region_access, clk, rst,
                       rd_en_Q103H && wr_en_Q103H)

    `FROG_ASSERT(ls_mapped_access_selects_region, clk, rst,
                 (rd_en_Q103H || wr_en_Q103H) |->
                     (region_Q103H != rv_pkg::MEM_REGION_NONE))

    `FROG_ASSERT(ls_rd_data_known_when_valid, clk, rst,
                 (resp_valid_Q104H && !resp_error_Q104H) |->
                     !$isunknown(mem_resp_Q104H.rd_data))

    // IMEM is read-only to the core; only the debug/image-load path may write it.
    `FROG_ASSERT_NEVER(ls_no_core_write_to_imem, clk, rst,
                       imem_req_Q103H.wr_en && !mem_req_is_debug_Q103H)

endmodule
