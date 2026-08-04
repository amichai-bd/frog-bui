// VGA text graphics engine
//----------------------------------------------------------
// Pipeline text and font RAM reads into aligned RGB and sync outputs.
//----------------------------------------------------------

`include "../../common/macros.svh"

module rv_graphics_engine
    import rv_pkg::*;
(
    input  logic                           clk_25MHz,
    input  logic                           rst,
    input  logic [9:0]                     pixel_x,
    input  logic [9:0]                     pixel_y,
    input  t_vga_outputs                   sync_outputs,
    input  t_vga_status                    sync_status,
    input  logic [7:0]                     text_char_code,
    input  logic [7:0]                     font_row,
    input  logic [7:0]                     text_color,

    output logic [FROG_VGA_BYTE_IDX_W-1:0] text_byte_addr,
    output logic [FROG_VGA_BYTE_IDX_W-1:0] font_byte_addr,
    output t_vga_outputs                   vga_outputs,
    output t_vga_status                    vga_status
);

    localparam t_vga_outputs VGA_OUTPUTS_RESET = '{hs: 1'b1, vs: 1'b1, default: '0};

    logic [2:0] glyph_col_P1;
    logic [2:0] glyph_col_P2;
    logic [3:0] glyph_row_P1;
    logic [7:0] color_sync_P1;
    logic [7:0] color_sync_P2;
    logic [7:0] active_color;
    logic [7:0] next_active_color;
    logic       font_pixel;

    t_vga_outputs sync_outputs_P1;
    t_vga_outputs sync_outputs_P2;
    t_vga_status  sync_status_P1;
    t_vga_status  sync_status_P2;
    t_vga_color   foreground_color;
    t_vga_color   background_color;

    // Address one byte per 8x16 text cell; unused window bytes are not scanned.
    assign text_byte_addr = sync_status.visible ?
                            ((pixel_y >> 4) * FROG_VGA_TEXT_COLS) + (pixel_x >> 3) :
                            '0;
    assign font_byte_addr = {text_char_code, glyph_row_P1};

    assign next_active_color = ((pixel_x == '0) && (pixel_y == '0)) ?
                               color_sync_P2 : active_color;
    assign foreground_color = vga_color_from_index(active_color[7:4]);
    assign background_color = vga_color_from_index(active_color[3:0]);
    assign font_pixel = font_row[7 - glyph_col_P2];

    assign vga_outputs.hs = rst ? 1'b1 : sync_outputs_P2.hs;
    assign vga_outputs.vs = rst ? 1'b1 : sync_outputs_P2.vs;
    assign vga_outputs.r = !sync_status_P2.visible ? '0 :
                           font_pixel ? foreground_color.r : background_color.r;
    assign vga_outputs.g = !sync_status_P2.visible ? '0 :
                           font_pixel ? foreground_color.g : background_color.g;
    assign vga_outputs.b = !sync_status_P2.visible ? '0 :
                           font_pixel ? foreground_color.b : background_color.b;
    assign vga_status = sync_status_P2;

    // Two pixel cycles align the synchronous text and font RAM reads.
    `DFF_RST_VAL(glyph_col_P1, pixel_x[2:0], clk_25MHz, rst, '0)
    `DFF_RST_VAL(glyph_col_P2, glyph_col_P1, clk_25MHz, rst, '0)
    `DFF_RST_VAL(glyph_row_P1, pixel_y[3:0], clk_25MHz, rst, '0)
    `DFF_RST_VAL(sync_outputs_P1, sync_outputs, clk_25MHz, rst, VGA_OUTPUTS_RESET)
    `DFF_RST_VAL(sync_outputs_P2, sync_outputs_P1, clk_25MHz, rst, VGA_OUTPUTS_RESET)
    `DFF_RST_VAL(sync_status_P1, sync_status, clk_25MHz, rst, '0)
    `DFF_RST_VAL(sync_status_P2, sync_status_P1, clk_25MHz, rst, '0)

    // Multi-bit CDC exception: software holds the color register stable; the
    // synchronized value becomes active only at the next frame boundary.
    `DFF_RST_VAL(color_sync_P1, text_color, clk_25MHz, rst,
                 FROG_VGA_TEXT_COLOR_RESET[7:0])
    `DFF_RST_VAL(color_sync_P2, color_sync_P1, clk_25MHz, rst,
                 FROG_VGA_TEXT_COLOR_RESET[7:0])
    `DFF_RST_VAL(active_color, next_active_color, clk_25MHz, rst,
                 FROG_VGA_TEXT_COLOR_RESET[7:0])

    `FROG_ASSERT(vga_graphics_text_addr_in_range, clk_25MHz, rst,
                 sync_status.visible |->
                     (text_byte_addr < FROG_VGA_TEXT_VISIBLE_BYTES))
    `FROG_ASSERT(vga_graphics_font_addr_in_range, clk_25MHz, rst,
                 font_byte_addr < FROG_VGA_FONT_SIZE_BYTES)
    `FROG_ASSERT_KNOWN(vga_graphics_outputs_known, clk_25MHz, rst, vga_outputs)

endmodule
