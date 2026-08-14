// VGA text/font memory and scanout subsystem
//----------------------------------------------------------
// Integrate CPU/debug memory windows with the 25 MHz pixel-domain display path.
//----------------------------------------------------------

`include "../../common/macros.svh"

module rv_vga_subsystem
(
    input  logic               clk,
    input  logic               clk_25MHz,
    input  logic               rst,
    input  logic               rst_25MHz,
    input  logic               ready_Q103H,
    input  rv_pkg::t_mem_word_req      text_req_Q103H,
    input  rv_pkg::t_mem_word_req      font_req_Q103H,
    input  logic [7:0]         text_color,

    output logic [rv_pkg::RV_XLEN-1:0] text_rd_word_Q104H,
    output logic [rv_pkg::RV_XLEN-1:0] font_rd_word_Q104H,
    output rv_pkg::t_vga_outputs       vga_outputs,
    output rv_pkg::t_vga_status        vga_status
);

    logic [9:0] pixel_x;
    logic [9:0] pixel_y;
    logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] text_byte_addr;
    logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] font_byte_addr;
    logic [7:0] text_char_code;
    logic [7:0] font_row;
    rv_pkg::t_vga_outputs sync_outputs;
    rv_pkg::t_vga_status  sync_status;

    rv_vga_text_mem_wrap u_rv_vga_text_mem_wrap (
        .clk                (clk),
        .clk_25MHz          (clk_25MHz),
        .rst                (rst),
        .rst_25MHz          (rst_25MHz),
        .ready_Q103H        (ready_Q103H),
        .req_Q103H          (text_req_Q103H),
        .pixel_byte_addr    (text_byte_addr),
        .rd_word_Q104H      (text_rd_word_Q104H),
        .pixel_char_code    (text_char_code)
    );

    rv_vga_font_mem_wrap u_rv_vga_font_mem_wrap (
        .clk                (clk),
        .clk_25MHz          (clk_25MHz),
        .rst                (rst),
        .rst_25MHz          (rst_25MHz),
        .ready_Q103H        (ready_Q103H),
        .req_Q103H          (font_req_Q103H),
        .pixel_byte_addr    (font_byte_addr),
        .rd_word_Q104H      (font_rd_word_Q104H),
        .pixel_font_row     (font_row)
    );

    rv_vga_sync_gen u_rv_vga_sync_gen (
        .clk_25MHz      (clk_25MHz),
        .rst            (rst_25MHz),
        .pixel_x        (pixel_x),
        .pixel_y        (pixel_y),
        .sync_outputs   (sync_outputs),
        .sync_status    (sync_status)
    );

    rv_graphics_engine u_rv_graphics_engine (
        .clk_25MHz      (clk_25MHz),
        .rst            (rst_25MHz),
        .pixel_x        (pixel_x),
        .pixel_y        (pixel_y),
        .sync_outputs   (sync_outputs),
        .sync_status    (sync_status),
        .text_char_code (text_char_code),
        .font_row       (font_row),
        .text_color     (text_color),
        .text_byte_addr (text_byte_addr),
        .font_byte_addr (font_byte_addr),
        .vga_outputs    (vga_outputs),
        .vga_status     (vga_status)
    );

    `FROG_ASSERT_KNOWN(vga_subsystem_status_known, clk_25MHz, rst_25MHz,
                       vga_status)

endmodule
