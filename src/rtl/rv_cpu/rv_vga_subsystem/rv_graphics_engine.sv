// VGA text graphics engine
//----------------------------------------------------------
// Pipeline text and font RAM reads into aligned RGB and sync outputs.
//----------------------------------------------------------

`include "../../common/macros.svh"

module rv_graphics_engine
(
    input  logic                           clk_25MHz,
    input  logic                           rst,
    input  logic [9:0]                     pixel_x,
    input  logic [9:0]                     pixel_y,
    input  rv_pkg::t_vga_outputs                   sync_outputs,
    input  rv_pkg::t_vga_status                    sync_status,
    input  logic [7:0]                     text_char_code,
    input  logic [7:0]                     font_row,
    input  logic [7:0]                     text_color,

    output logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] text_byte_addr,
    output logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] font_byte_addr,
    output rv_pkg::t_vga_outputs                   vga_outputs,
    output rv_pkg::t_vga_status                    vga_status
);

    localparam rv_pkg::t_vga_outputs VGA_OUTPUTS_RESET = '{hs: 1'b1, vs: 1'b1, default: '0};

    logic [2:0] glyph_col_Q1H;
    logic [2:0] glyph_col_Q2H;
    logic [3:0] glyph_row_Q1H;
    (* ASYNC_REG = "TRUE" *) logic [7:0] text_color_meta_Q1H;
    (* ASYNC_REG = "TRUE" *) logic [7:0] text_color_sync_Q2H;
    logic [7:0] active_color_Q3H;
    logic [7:0] next_active_color_Q3H;
    logic       font_pixel;

    rv_pkg::t_vga_outputs sync_outputs_Q1H;
    rv_pkg::t_vga_outputs sync_outputs_Q2H;
    rv_pkg::t_vga_status  sync_status_Q1H;
    rv_pkg::t_vga_status  sync_status_Q2H;
    rv_pkg::t_vga_color   foreground_color;
    rv_pkg::t_vga_color   background_color;

    // Address one byte per 8x16 text cell; unused window bytes are not scanned.
    assign text_byte_addr = sync_status.visible ?
                            ((pixel_y >> 4) * rv_pkg::FROG_VGA_TEXT_COLS) + (pixel_x >> 3) :
                            '0;
    assign font_byte_addr = {text_char_code, glyph_row_Q1H};

    assign next_active_color_Q3H = ((pixel_x == '0) && (pixel_y == '0)) ?
                               text_color_sync_Q2H : active_color_Q3H;
    assign foreground_color = rv_pkg::vga_color_from_index(active_color_Q3H[7:4]);
    assign background_color = rv_pkg::vga_color_from_index(active_color_Q3H[3:0]);
    assign font_pixel = font_row[7 - glyph_col_Q2H];

    assign vga_outputs.hs = rst ? 1'b1 : sync_outputs_Q2H.hs;
    assign vga_outputs.vs = rst ? 1'b1 : sync_outputs_Q2H.vs;
    assign vga_outputs.r = !sync_status_Q2H.visible ? '0 :
                           font_pixel ? foreground_color.r : background_color.r;
    assign vga_outputs.g = !sync_status_Q2H.visible ? '0 :
                           font_pixel ? foreground_color.g : background_color.g;
    assign vga_outputs.b = !sync_status_Q2H.visible ? '0 :
                           font_pixel ? foreground_color.b : background_color.b;
    assign vga_status = sync_status_Q2H;

    // Two pixel cycles align the synchronous text and font RAM reads.
    `DFF_RST_VAL(glyph_col_Q1H, pixel_x[2:0], clk_25MHz, rst, '0)
    `DFF_RST_VAL(glyph_col_Q2H, glyph_col_Q1H, clk_25MHz, rst, '0)
    `DFF_RST_VAL(glyph_row_Q1H, pixel_y[3:0], clk_25MHz, rst, '0)
    `DFF_RST_VAL(sync_outputs_Q1H, sync_outputs, clk_25MHz, rst, VGA_OUTPUTS_RESET)
    `DFF_RST_VAL(sync_outputs_Q2H, sync_outputs_Q1H, clk_25MHz, rst, VGA_OUTPUTS_RESET)
    `DFF_RST_VAL(sync_status_Q1H, sync_status, clk_25MHz, rst, '0)
    `DFF_RST_VAL(sync_status_Q2H, sync_status_Q1H, clk_25MHz, rst, '0)

    // FROG_RTL_EXCEPTION: cdc - software holds this multi-bit color value
    // stable; a direct two-stage sample becomes active only on frame boundary.
    always_ff @(posedge clk_25MHz) begin
        if (rst) begin
            text_color_meta_Q1H <= rv_pkg::FROG_VGA_TEXT_COLOR_RESET[7:0];
            text_color_sync_Q2H <= rv_pkg::FROG_VGA_TEXT_COLOR_RESET[7:0];
        end else begin
            text_color_meta_Q1H <= text_color;
            text_color_sync_Q2H <= text_color_meta_Q1H;
        end
    end
    `DFF_RST_VAL(active_color_Q3H, next_active_color_Q3H, clk_25MHz, rst,
                 rv_pkg::FROG_VGA_TEXT_COLOR_RESET[7:0])

    `FROG_ASSERT(vga_graphics_text_addr_in_range, clk_25MHz, rst,
                 sync_status.visible |->
                     (text_byte_addr < rv_pkg::FROG_VGA_TEXT_VISIBLE_BYTES))
    `FROG_ASSERT(vga_graphics_font_addr_in_range, clk_25MHz, rst,
                 font_byte_addr < rv_pkg::FROG_VGA_FONT_SIZE_BYTES)
    `FROG_ASSERT_KNOWN(vga_graphics_outputs_known, clk_25MHz, rst, vga_outputs)

endmodule
