`include "../../../rtl/common/macros.svh"

module frog_quartus_vga_ram
#(
    parameter string INIT_FILE_0 = "UNUSED",
    parameter string INIT_FILE_1 = "UNUSED",
    parameter string INIT_FILE_2 = "UNUSED",
    parameter string INIT_FILE_3 = "UNUSED"
) (
    input  logic                            clk,
    input  logic                            clk_25MHz,
    input  logic                            cpu_ready_Q103H,
    input  logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] cpu_byte_addr_Q103H,
    input  logic                            cpu_wr_en_Q103H,
    input  logic [3:0]                      cpu_lane_wr_en_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]              cpu_wr_word_Q103H,
    input  logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] pixel_byte_addr,
    output logic [rv_pkg::RV_XLEN-1:0]              cpu_read_word_Q103H,
    output logic [7:0]                      pixel_read_byte
);

    logic [7:0] cpu_lane_read [0:3];
    logic [7:0] pixel_lane_read [0:3];
    logic [1:0] pixel_lane;

    assign cpu_read_word_Q103H = {
        cpu_lane_read[3], cpu_lane_read[2], cpu_lane_read[1], cpu_lane_read[0]
    };

    `DFF(pixel_lane, pixel_byte_addr[1:0], clk_25MHz)

    always_comb begin
        case (pixel_lane)
            2'd0:    pixel_read_byte = pixel_lane_read[0];
            2'd1:    pixel_read_byte = pixel_lane_read[1];
            2'd2:    pixel_read_byte = pixel_lane_read[2];
            default: pixel_read_byte = pixel_lane_read[3];
        endcase
    end

    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_0)) u_frog_quartus_vga_lane_lane0 (
        .clk                    (clk),
        .clk_25MHz              (clk_25MHz),
        .cpu_ready_Q103H        (cpu_ready_Q103H),
        .cpu_word_addr_Q103H    (cpu_byte_addr_Q103H[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H        (cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[0]),
        .cpu_wr_byte_Q103H      (cpu_wr_word_Q103H[7:0]),
        .pixel_word_addr        (pixel_byte_addr[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H    (cpu_lane_read[0]),
        .pixel_read_byte        (pixel_lane_read[0])
    );

    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_1)) u_frog_quartus_vga_lane_lane1 (
        .clk                    (clk),
        .clk_25MHz              (clk_25MHz),
        .cpu_ready_Q103H        (cpu_ready_Q103H),
        .cpu_word_addr_Q103H    (cpu_byte_addr_Q103H[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H        (cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[1]),
        .cpu_wr_byte_Q103H      (cpu_wr_word_Q103H[15:8]),
        .pixel_word_addr        (pixel_byte_addr[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H    (cpu_lane_read[1]),
        .pixel_read_byte        (pixel_lane_read[1])
    );

    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_2)) u_frog_quartus_vga_lane_lane2 (
        .clk                    (clk),
        .clk_25MHz              (clk_25MHz),
        .cpu_ready_Q103H        (cpu_ready_Q103H),
        .cpu_word_addr_Q103H    (cpu_byte_addr_Q103H[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H        (cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[2]),
        .cpu_wr_byte_Q103H      (cpu_wr_word_Q103H[23:16]),
        .pixel_word_addr        (pixel_byte_addr[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H    (cpu_lane_read[2]),
        .pixel_read_byte        (pixel_lane_read[2])
    );

    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_3)) u_frog_quartus_vga_lane_lane3 (
        .clk                    (clk),
        .clk_25MHz              (clk_25MHz),
        .cpu_ready_Q103H        (cpu_ready_Q103H),
        .cpu_word_addr_Q103H    (cpu_byte_addr_Q103H[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H        (cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[3]),
        .cpu_wr_byte_Q103H      (cpu_wr_word_Q103H[31:24]),
        .pixel_word_addr        (pixel_byte_addr[rv_pkg::FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H    (cpu_lane_read[3]),
        .pixel_read_byte        (pixel_lane_read[3])
    );

endmodule
