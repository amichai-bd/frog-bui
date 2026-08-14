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

    logic [rv_pkg::FROG_VGA_BYTE_IDX_W-1:0] cpu_byte_addr_Q103H;
    logic [rv_pkg::RV_XLEN-1:0]             cpu_read_word_Q103H;
    logic [7:0]                     pixel_read_byte;

    assign cpu_byte_addr_Q103H = {cpu_word_idx_Q103H, 2'b00};

`ifdef FROG_QUARTUS
    frog_quartus_vga_ram #(
        .INIT_FILE_0  ("mif/frog_cpu_de10_lite.vga_text.lane0.mif"),
        .INIT_FILE_1  ("mif/frog_cpu_de10_lite.vga_text.lane1.mif"),
        .INIT_FILE_2  ("mif/frog_cpu_de10_lite.vga_text.lane2.mif"),
        .INIT_FILE_3  ("mif/frog_cpu_de10_lite.vga_text.lane3.mif")
    ) u_frog_quartus_vga_ram (
        .clk                    (clk),
        .clk_25MHz              (clk_25MHz),
        .cpu_ready_Q103H        (ready_Q103H),
        .cpu_byte_addr_Q103H    (cpu_byte_addr_Q103H),
        .cpu_wr_en_Q103H        (cpu_wr_en_Q103H),
        .cpu_lane_wr_en_Q103H   (cpu_lane_wr_en_Q103H),
        .cpu_wr_word_Q103H      (cpu_wr_word_Q103H),
        .pixel_byte_addr        (pixel_byte_addr),
        .cpu_read_word_Q103H    (cpu_read_word_Q103H),
        .pixel_read_byte        (pixel_read_byte)
    );
`else
    logic [7:0] text_mem [0:rv_pkg::FROG_VGA_TEXT_SIZE_BYTES-1];

    assign cpu_read_word_Q103H = {
        text_mem[cpu_byte_addr_Q103H + 2'd3],
        text_mem[cpu_byte_addr_Q103H + 2'd2],
        text_mem[cpu_byte_addr_Q103H + 1'b1],
        text_mem[cpu_byte_addr_Q103H]
    };

    // FROG_RTL_EXCEPTION: ram - portable dual-clock byte-RAM CPU port
    // retains the explicit byte lanes and registered read timing.
    always_ff @(posedge clk) begin
        if (cpu_wr_en_Q103H) begin
            if (cpu_lane_wr_en_Q103H[0]) text_mem[cpu_byte_addr_Q103H] <= cpu_wr_word_Q103H[7:0];
            if (cpu_lane_wr_en_Q103H[1]) text_mem[cpu_byte_addr_Q103H + 1'b1] <= cpu_wr_word_Q103H[15:8];
            if (cpu_lane_wr_en_Q103H[2]) text_mem[cpu_byte_addr_Q103H + 2'd2] <= cpu_wr_word_Q103H[23:16];
            if (cpu_lane_wr_en_Q103H[3]) text_mem[cpu_byte_addr_Q103H + 2'd3] <= cpu_wr_word_Q103H[31:24];
        end
    end

    // FROG_RTL_EXCEPTION: ram - portable scanout port preserves the
    // synchronous pixel read required by the dual-clock RAM contract.
    always_ff @(posedge clk_25MHz) begin
        pixel_read_byte <= text_mem[pixel_byte_addr];
    end
`endif

`ifdef FROG_QUARTUS
    assign cpu_rd_word_Q104H = rst ? '0 : cpu_read_word_Q103H;
`else
    // FROG_RTL_EXCEPTION: ram - the response register is the CPU RAM read
    // port and preserves the documented Q104H response hold behavior.
    always_ff @(posedge clk) begin
        if (rst)                   cpu_rd_word_Q104H <= '0;
        else if (ready_Q103H)      cpu_rd_word_Q104H <= cpu_read_word_Q103H;
    end
`endif

    always_comb begin
        if (rst_25MHz) pixel_char_code = '0;
        else           pixel_char_code = pixel_read_byte;
    end

    `FROG_ASSERT(vga_text_cpu_word_idx_in_range, clk, rst,
                 (cpu_rd_en_Q103H || cpu_wr_en_Q103H) |->
                     (cpu_word_idx_Q103H < rv_pkg::FROG_VGA_TEXT_SIZE_WORDS))
    `FROG_ASSERT_NEVER(vga_text_write_without_lanes, clk, rst,
                       cpu_wr_en_Q103H && (cpu_lane_wr_en_Q103H == rv_pkg::MEM_BYTE_EN_NONE))
    `FROG_ASSERT(vga_text_pixel_addr_in_range, clk_25MHz, rst_25MHz,
                 pixel_byte_addr < rv_pkg::FROG_VGA_TEXT_SIZE_BYTES)

endmodule
