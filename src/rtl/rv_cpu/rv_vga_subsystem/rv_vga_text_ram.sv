// VGA text byte memory
//----------------------------------------------------------
// CPU/debug access uses 32-bit words on clk; scanout reads one byte on clk_25MHz.
//----------------------------------------------------------

`include "../../common/macros.svh"

module rv_vga_text_ram
(
    input  logic                            clk,
    input  logic                            clk_25MHz,
    input  logic                            rst,
    input  logic                            rst_25MHz,
    input  logic                            ready_Q103H,

    input  logic                            cpu_rd_en_Q103H,
    input  logic                            cpu_wr_en_Q103H,
    input  logic [rv_pkg::FROG_VGA_WORD_IDX_W-1:0]  cpu_word_idx_Q103H,
    input  logic [3:0]                      cpu_lane_wr_en_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]              cpu_wr_word_Q103H,
    input  logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0]  pixel_byte_addr,

    output logic [rv_pkg::RV_XLEN-1:0]              cpu_rd_word_Q104H,
    output logic [7:0]                      pixel_char_code
);

    logic [7:0] text_mem [0:rv_pkg::FROG_VGA_TEXT_SIZE_BYTES-1];
    logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] cpu_byte_addr_Q103H;

    assign cpu_byte_addr_Q103H = {cpu_word_idx_Q103H, 2'b00};

    // FROG_RTL_EXCEPTION: ram - dual-clock byte RAM CPU port; macro expansion
    // would obscure the port shape Quartus needs for storage inference.
    always_ff @(posedge clk) begin
        if (cpu_wr_en_Q103H) begin
            if (cpu_lane_wr_en_Q103H[0]) text_mem[cpu_byte_addr_Q103H] <= cpu_wr_word_Q103H[7:0];
            if (cpu_lane_wr_en_Q103H[1]) text_mem[cpu_byte_addr_Q103H + 1'b1] <= cpu_wr_word_Q103H[15:8];
            if (cpu_lane_wr_en_Q103H[2]) text_mem[cpu_byte_addr_Q103H + 2'd2] <= cpu_wr_word_Q103H[23:16];
            if (cpu_lane_wr_en_Q103H[3]) text_mem[cpu_byte_addr_Q103H + 2'd3] <= cpu_wr_word_Q103H[31:24];
        end

        if (rst) begin
            cpu_rd_word_Q104H <= '0;
        end else if (ready_Q103H) begin
            cpu_rd_word_Q104H <= {
                text_mem[cpu_byte_addr_Q103H + 2'd3],
                text_mem[cpu_byte_addr_Q103H + 2'd2],
                text_mem[cpu_byte_addr_Q103H + 1'b1],
                text_mem[cpu_byte_addr_Q103H]
            };
        end
    end

    // FROG_RTL_EXCEPTION: ram - dual-clock byte RAM scanout port; retain the
    // direct registered read so the inferred read latency stays explicit.
    always_ff @(posedge clk_25MHz) begin
        if (rst_25MHz) pixel_char_code <= '0;
        else           pixel_char_code <= text_mem[pixel_byte_addr];
    end

    `FROG_ASSERT(vga_text_cpu_word_idx_in_range, clk, rst,
                 (cpu_rd_en_Q103H || cpu_wr_en_Q103H) |->
                     (cpu_word_idx_Q103H < rv_pkg::FROG_VGA_TEXT_SIZE_WORDS))
    `FROG_ASSERT_NEVER(vga_text_write_without_lanes, clk, rst,
                       cpu_wr_en_Q103H && (cpu_lane_wr_en_Q103H == rv_pkg::MEM_BYTE_EN_NONE))
    `FROG_ASSERT(vga_text_pixel_addr_in_range, clk_25MHz, rst_25MHz,
                 pixel_byte_addr < rv_pkg::FROG_VGA_TEXT_SIZE_BYTES)

endmodule
