// MAX 10 instruction-memory primitive used only by the Quartus board build.

module frog_quartus_imem
#(
    parameter string INIT_FILE = "UNUSED"
) (
    input  logic                              clk,
    input  logic [rv_pkg::FROG_IMEM_WORD_IDX_W-1:0]  fetch_word_idx_Q100H,
    input  logic [rv_pkg::FROG_IMEM_WORD_IDX_W-1:0]  data_word_idx_Q103H,
    input  logic                              data_ready_Q103H,
    input  logic                              data_wr_en_Q103H,
    input  logic [3:0]                        data_lane_wr_en_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]                data_wr_word_Q103H,
    output logic [rv_pkg::RV_INSN_W-1:0]              fetch_read_word_Q101H,
    output logic [rv_pkg::RV_XLEN-1:0]                data_read_word_Q103H
);

    altsyncram #(
        .operation_mode                       ("BIDIR_DUAL_PORT"),
        .intended_device_family               ("MAX 10"),
        .width_a                              (rv_pkg::RV_INSN_W),
        .widthad_a                            (rv_pkg::FROG_IMEM_WORD_IDX_W),
        .numwords_a                           (rv_pkg::FROG_IMEM_SIZE_WORDS),
        .width_byteena_a                      (4),
        .width_b                              (rv_pkg::RV_XLEN),
        .widthad_b                            (rv_pkg::FROG_IMEM_WORD_IDX_W),
        .numwords_b                           (rv_pkg::FROG_IMEM_SIZE_WORDS),
        .width_byteena_b                      (4),
        .address_reg_b                        ("CLOCK1"),
        .byteena_reg_b                        ("CLOCK1"),
        .indata_reg_b                         ("CLOCK1"),
        .wrcontrol_wraddress_reg_b            ("CLOCK1"),
        .outdata_reg_a                        ("UNREGISTERED"),
        .outdata_reg_b                        ("UNREGISTERED"),
        .read_during_write_mode_mixed_ports   ("DONT_CARE"),
        .read_during_write_mode_port_b        ("OLD_DATA"),
        .init_file                            (INIT_FILE),
        .init_file_layout                     ("PORT_A"),
        .power_up_uninitialized               ("FALSE")
    ) u_altsyncram (
        .clock0          (!clk),
        .clock1          (clk),
        .address_a       (fetch_word_idx_Q100H),
        .address_b       (data_word_idx_Q103H),
        .data_a          ({rv_pkg::RV_INSN_W{1'b0}}),
        .data_b          (data_wr_word_Q103H),
        .wren_a          (1'b0),
        .wren_b          (data_wr_en_Q103H),
        .rden_a          (1'b1),
        .rden_b          (1'b1),
        .byteena_a       (4'b1111),
        .byteena_b       (data_lane_wr_en_Q103H),
        .clocken0        (1'b1),
        .clocken1        (1'b1),
        .clocken2        (1'b1),
        .clocken3        (1'b1),
        .aclr0           (1'b0),
        .aclr1           (1'b0),
        .addressstall_a  (1'b0),
        .addressstall_b  (!data_ready_Q103H),
        .q_a             (fetch_read_word_Q101H),
        .q_b             (data_read_word_Q103H)
    );

endmodule
