// 640x480 VGA timing generator
//----------------------------------------------------------
// Own the pixel-domain horizontal/vertical counters and active-low sync pulses.
//----------------------------------------------------------

`include "../../common/macros.svh"

module rv_vga_sync_gen
(
    input  logic         clk_25MHz,
    input  logic         rst,

    output logic [9:0]   pixel_x,
    output logic [9:0]   pixel_y,
    output rv_pkg::t_vga_outputs sync_outputs,
    output rv_pkg::t_vga_status  sync_status
);

    logic [9:0] next_pixel_x;
    logic [9:0] next_pixel_y;

    assign next_pixel_x = pixel_x == rv_pkg::FROG_VGA_H_TOTAL - 1 ? '0 : pixel_x + 1'b1;
    assign next_pixel_y = pixel_x != rv_pkg::FROG_VGA_H_TOTAL - 1 ? pixel_y :
                          pixel_y == rv_pkg::FROG_VGA_V_TOTAL - 1 ? '0 : pixel_y + 1'b1;

    assign sync_status.visible = (pixel_x < rv_pkg::FROG_VGA_H_VISIBLE) &&
                                 (pixel_y < rv_pkg::FROG_VGA_V_VISIBLE);
    assign sync_status.hblank = pixel_x >= rv_pkg::FROG_VGA_H_VISIBLE;
    assign sync_status.vblank = pixel_y >= rv_pkg::FROG_VGA_V_VISIBLE;

    assign sync_outputs.r = '0;
    assign sync_outputs.g = '0;
    assign sync_outputs.b = '0;
    assign sync_outputs.hs = !((pixel_x >= rv_pkg::FROG_VGA_H_VISIBLE + rv_pkg::FROG_VGA_H_FRONT_PORCH) &&
                               (pixel_x < rv_pkg::FROG_VGA_H_VISIBLE + rv_pkg::FROG_VGA_H_FRONT_PORCH +
                                          rv_pkg::FROG_VGA_H_SYNC));
    assign sync_outputs.vs = !((pixel_y >= rv_pkg::FROG_VGA_V_VISIBLE + rv_pkg::FROG_VGA_V_FRONT_PORCH) &&
                               (pixel_y < rv_pkg::FROG_VGA_V_VISIBLE + rv_pkg::FROG_VGA_V_FRONT_PORCH +
                                          rv_pkg::FROG_VGA_V_SYNC));

    `DFF_RST_VAL(pixel_x, next_pixel_x, clk_25MHz, rst, '0)
    `DFF_RST_VAL(pixel_y, next_pixel_y, clk_25MHz, rst, '0)

    `FROG_ASSERT_KNOWN(vga_sync_outputs_known, clk_25MHz, rst, sync_outputs)
    `FROG_ASSERT(vga_sync_h_count_in_range, clk_25MHz, rst,
                 pixel_x < rv_pkg::FROG_VGA_H_TOTAL)
    `FROG_ASSERT(vga_sync_v_count_in_range, clk_25MHz, rst,
                 pixel_y < rv_pkg::FROG_VGA_V_TOTAL)

endmodule
