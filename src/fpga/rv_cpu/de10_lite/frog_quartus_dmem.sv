// MAX 10 data-memory primitive used only by the Quartus board build.

module frog_quartus_dmem
#(
    parameter string INIT_FILE = "UNUSED"
) (
    input  logic                              clk,
    input  logic [rv_pkg::FROG_DMEM_WORD_IDX_W-1:0]  word_idx_Q103H,
    input  logic                              ready_Q103H,
    input  logic                              wr_en_Q103H,
    input  logic [3:0]                        lane_wr_en_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]                wr_word_Q103H,
    input  logic [rv_pkg::FROG_DMEM_WORD_IDX_W-1:0]  host_word_idx,
    input  logic                              host_wr_en,
    input  logic [3:0]                        host_lane_wr_en,
    input  logic [rv_pkg::RV_XLEN-1:0]        host_wr_word,
    output logic [rv_pkg::RV_XLEN-1:0]        read_word_Q103H,
    output logic [rv_pkg::RV_XLEN-1:0]        host_read_word
);

    altsyncram #(
        .operation_mode                 ("BIDIR_DUAL_PORT"),
        .intended_device_family         ("MAX 10"),
        .width_a                        (rv_pkg::RV_XLEN),
        .widthad_a                      (rv_pkg::FROG_DMEM_WORD_IDX_W),
        .numwords_a                     (rv_pkg::FROG_DMEM_SIZE_WORDS),
        .width_byteena_a                (4),
        .width_b                        (rv_pkg::RV_XLEN),
        .widthad_b                      (rv_pkg::FROG_DMEM_WORD_IDX_W),
        .numwords_b                     (rv_pkg::FROG_DMEM_SIZE_WORDS),
        .width_byteena_b                (4),
        .outdata_reg_a                  ("UNREGISTERED"),
        .outdata_reg_b                  ("UNREGISTERED"),
        .read_during_write_mode_port_a  ("OLD_DATA"),
        .read_during_write_mode_mixed_ports ("OLD_DATA"),
        .init_file                      (INIT_FILE),
        .init_file_layout               ("PORT_A"),
        .power_up_uninitialized         ("FALSE")
    ) u_altsyncram (
        .clock0          (clk),
        .clock1          (clk),
        .address_a       (word_idx_Q103H),
        .address_b       (host_word_idx),
        .data_a          (wr_word_Q103H),
        .data_b          (host_wr_word),
        .wren_a          (wr_en_Q103H),
        .wren_b          (host_wr_en),
        .rden_a          (1'b1),
        .rden_b          (1'b1),
        .byteena_a       (lane_wr_en_Q103H),
        .byteena_b       (host_lane_wr_en),
        .clocken0        (1'b1),
        .clocken1        (1'b1),
        .clocken2        (1'b1),
        .clocken3        (1'b1),
        .aclr0           (1'b0),
        .aclr1           (1'b0),
        .addressstall_a  (!ready_Q103H),
        .addressstall_b  (1'b0),
        .q_a             (read_word_Q103H),
        .q_b             (host_read_word)
    );

endmodule
