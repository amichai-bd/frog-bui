// VGA text-memory access wrapper
//----------------------------------------------------------
// Adapt the shaped CPU/debug word request to the text RAM and scanout port.
//----------------------------------------------------------

`include "../../common/macros.svh"

module rv_vga_text_mem_wrap
(
    input  logic                           clk,
    input  logic                           clk_25MHz,
    input  logic                           rst,
    input  logic                           rst_25MHz,
    input  logic                           ready_Q103H,
    input  rv_pkg::t_mem_word_req                  req_Q103H,
    input  logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] pixel_byte_addr,

    output logic [rv_pkg::RV_XLEN-1:0]             rd_word_Q104H,
    output logic [7:0]                     pixel_char_code
);

    rv_vga_text_ram u_rv_vga_text_ram (
        .clk                    (clk),
        .clk_25MHz              (clk_25MHz),
        .rst                    (rst),
        .rst_25MHz              (rst_25MHz),
        .ready_Q103H            (ready_Q103H),
        .cpu_rd_en_Q103H        (req_Q103H.rd_en),
        .cpu_wr_en_Q103H        (req_Q103H.wr_en),
        .cpu_word_idx_Q103H     (req_Q103H.word_idx[rv_pkg::FROG_VGA_WORD_IDX_W-1:0]),
        .cpu_lane_wr_en_Q103H   (req_Q103H.lane_wr_en),
        .cpu_wr_word_Q103H      (req_Q103H.wr_word),
        .pixel_byte_addr        (pixel_byte_addr),
        .cpu_rd_word_Q104H      (rd_word_Q104H),
        .pixel_char_code        (pixel_char_code)
    );

    `FROG_ASSERT_KNOWN(vga_text_req_known, clk, rst, req_Q103H)

endmodule
