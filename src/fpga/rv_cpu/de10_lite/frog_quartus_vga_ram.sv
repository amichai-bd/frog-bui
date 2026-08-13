// MAX 10 VGA byte-memory primitive used only by the Quartus board build.

module frog_quartus_vga_lane
    import rv_pkg::*;
#(
    parameter string INIT_FILE = "UNUSED"
) (
    input  logic                           clk,
    input  logic                           clk_25MHz,
    input  logic                           cpu_ready_Q103H,
    input  logic [FROG_VGA_WORD_IDX_W-1:0] cpu_word_addr_Q103H,
    input  logic                           cpu_wr_en_Q103H,
    input  logic [7:0]                     cpu_wr_byte_Q103H,
    input  logic [FROG_VGA_WORD_IDX_W-1:0] pixel_word_addr,
    output logic [7:0]                     cpu_read_byte_Q103H,
    output logic [7:0]                     pixel_read_byte
);

    altsyncram #(
        .operation_mode                       ("BIDIR_DUAL_PORT"),
        .intended_device_family               ("MAX 10"),
        .ram_block_type                       ("M9K"),
        .width_a                              (8),
        .widthad_a                            (FROG_VGA_WORD_IDX_W),
        .numwords_a                           (FROG_VGA_TEXT_SIZE_WORDS),
        .width_byteena_a                      (1),
        .width_b                              (8),
        .widthad_b                            (FROG_VGA_WORD_IDX_W),
        .numwords_b                           (FROG_VGA_TEXT_SIZE_WORDS),
        .width_byteena_b                      (1),
        .address_reg_a                        ("CLOCK0"),
        .data_reg_a                           ("CLOCK0"),
        .wrcontrol_wraddress_reg_a            ("CLOCK0"),
        .address_reg_b                        ("CLOCK1"),
        .outdata_reg_a                        ("UNREGISTERED"),
        .outdata_reg_b                        ("UNREGISTERED"),
        .read_during_write_mode_mixed_ports   ("DONT_CARE"),
        .read_during_write_mode_port_a        ("OLD_DATA"),
        .init_file                            (INIT_FILE),
        .init_file_layout                     ("PORT_A"),
        .power_up_uninitialized               ("FALSE")
    ) u_altsyncram (
        .clock0          (clk),
        .clock1          (clk_25MHz),
        .address_a       (cpu_word_addr_Q103H),
        .address_b       (pixel_word_addr),
        .data_a          (cpu_wr_byte_Q103H),
        .data_b          (8'b0),
        .wren_a          (cpu_wr_en_Q103H),
        .wren_b          (1'b0),
        .rden_a          (1'b1),
        .rden_b          (1'b1),
        .byteena_a       (1'b1),
        .byteena_b       (1'b1),
        .clocken0        (1'b1),
        .clocken1        (1'b1),
        .clocken2        (1'b1),
        .clocken3        (1'b1),
        .aclr0           (1'b0),
        .aclr1           (1'b0),
        .addressstall_a  (!cpu_ready_Q103H),
        .addressstall_b  (1'b0),
        .q_a             (cpu_read_byte_Q103H),
        .q_b             (pixel_read_byte)
    );

endmodule

module frog_quartus_vga_ram
    import rv_pkg::*;
#(
    parameter string INIT_FILE_0 = "UNUSED",
    parameter string INIT_FILE_1 = "UNUSED",
    parameter string INIT_FILE_2 = "UNUSED",
    parameter string INIT_FILE_3 = "UNUSED"
) (
    input  logic                            clk,
    input  logic                            clk_25MHz,
    input  logic                            cpu_ready_Q103H,
    input  logic [FROG_VGA_BYTE_IDX_W-1:0] cpu_byte_addr_Q103H,
    input  logic                            cpu_wr_en_Q103H,
    input  logic [3:0]                      cpu_lane_wr_en_Q103H,
    input  logic [RV_XLEN-1:0]              cpu_wr_word_Q103H,
    input  logic [FROG_VGA_BYTE_IDX_W-1:0] pixel_byte_addr,
    output logic [RV_XLEN-1:0]              cpu_read_word_Q103H,
    output logic [7:0]                      pixel_read_byte
);

    logic [7:0] cpu_lane_read [0:3];
    logic [7:0] pixel_lane_read [0:3];
    logic [1:0] pixel_lane;

    assign cpu_read_word_Q103H = {
        cpu_lane_read[3], cpu_lane_read[2], cpu_lane_read[1], cpu_lane_read[0]
    };

    always @(posedge clk_25MHz) begin
        pixel_lane <= pixel_byte_addr[1:0];
    end

    always_comb begin
        case (pixel_lane)
            2'd0:    pixel_read_byte = pixel_lane_read[0];
            2'd1:    pixel_read_byte = pixel_lane_read[1];
            2'd2:    pixel_read_byte = pixel_lane_read[2];
            default: pixel_read_byte = pixel_lane_read[3];
        endcase
    end

    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_0)) u_lane0 (
        .clk, .clk_25MHz, .cpu_ready_Q103H,
        .cpu_word_addr_Q103H(cpu_byte_addr_Q103H[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H(cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[0]),
        .cpu_wr_byte_Q103H(cpu_wr_word_Q103H[7:0]),
        .pixel_word_addr(pixel_byte_addr[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H(cpu_lane_read[0]), .pixel_read_byte(pixel_lane_read[0])
    );
    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_1)) u_lane1 (
        .clk, .clk_25MHz, .cpu_ready_Q103H,
        .cpu_word_addr_Q103H(cpu_byte_addr_Q103H[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H(cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[1]),
        .cpu_wr_byte_Q103H(cpu_wr_word_Q103H[15:8]),
        .pixel_word_addr(pixel_byte_addr[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H(cpu_lane_read[1]), .pixel_read_byte(pixel_lane_read[1])
    );
    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_2)) u_lane2 (
        .clk, .clk_25MHz, .cpu_ready_Q103H,
        .cpu_word_addr_Q103H(cpu_byte_addr_Q103H[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H(cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[2]),
        .cpu_wr_byte_Q103H(cpu_wr_word_Q103H[23:16]),
        .pixel_word_addr(pixel_byte_addr[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H(cpu_lane_read[2]), .pixel_read_byte(pixel_lane_read[2])
    );
    frog_quartus_vga_lane #(.INIT_FILE(INIT_FILE_3)) u_lane3 (
        .clk, .clk_25MHz, .cpu_ready_Q103H,
        .cpu_word_addr_Q103H(cpu_byte_addr_Q103H[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_wr_en_Q103H(cpu_wr_en_Q103H && cpu_lane_wr_en_Q103H[3]),
        .cpu_wr_byte_Q103H(cpu_wr_word_Q103H[31:24]),
        .pixel_word_addr(pixel_byte_addr[FROG_VGA_BYTE_IDX_W-1:2]),
        .cpu_read_byte_Q103H(cpu_lane_read[3]), .pixel_read_byte(pixel_lane_read[3])
    );

endmodule
