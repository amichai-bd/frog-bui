// Machine CSR, synchronous trap, and mret owner.
//----------------------------------------------------------
// 1. Read and update the bounded package-owned CSR set.
// 2. Capture illegal-instruction trap context in Q102H.
// 3. Return direct mtvec/mepc redirect targets to rv_ctrl.
// 4. Count cycles and successfully retired non-trap instructions.
//----------------------------------------------------------
// rv_ctrl remains the sole owner of valid, stall, flush, redirect
// qualification, and retire-valid policy. This module owns only values.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_csr
(
    input  logic          clk,
    input  logic          rst,
    input  rv_pkg::t_csr_req      csr_req_Q102H,
    input  logic          csr_req_valid_Q102H,
    input  rv_pkg::t_csr_trap_req csr_trap_req_Q102H,
    input  rv_pkg::t_retire       retire_Q104H,
    input  logic          retire_valid_Q104H,

    output rv_pkg::t_csr_resp     csr_resp_Q102H
);

    rv_pkg::t_csr_state csr_state;
    rv_pkg::t_csr_state next_csr_state;

    logic [63:0] mcycle;
    logic [63:0] next_mcycle;
    logic [63:0] minstret;
    logic [63:0] next_minstret;
    logic [rv_pkg::RV_XLEN-1:0] csr_rd_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] csr_write_value_Q102H;
    logic csr_addr_implemented_Q102H;
    logic csr_addr_writable_Q102H;
    logic csr_access_illegal_Q102H;
    logic illegal_trap_Q102H;
    logic lfsr_feedback;
    logic synchronous_trap_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] trap_cause_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] trap_value_Q102H;

    assign mcycle = {csr_state.mcycleh, csr_state.mcycle};
    assign minstret = {csr_state.minstreth, csr_state.minstret};

    //----------------------------------------------------------
    // Read and legality decode
    //----------------------------------------------------------

    always_comb begin
        csr_rd_data_Q102H = '0;
        csr_addr_implemented_Q102H = 1'b1;
        csr_addr_writable_Q102H = 1'b0;

        unique case (csr_req_Q102H.addr)
            rv_pkg::CSR_MVENDORID: csr_rd_data_Q102H = rv_pkg::CSR_MVENDORID_VALUE;
            rv_pkg::CSR_MARCHID:   csr_rd_data_Q102H = rv_pkg::CSR_MARCHID_VALUE;
            rv_pkg::CSR_MIMPID:    csr_rd_data_Q102H = rv_pkg::CSR_MIMPID_VALUE;
            rv_pkg::CSR_MHARTID:   csr_rd_data_Q102H = rv_pkg::CSR_MHARTID_VALUE;
            rv_pkg::CSR_MISA:      csr_rd_data_Q102H = rv_pkg::CSR_MISA_VALUE;

            rv_pkg::CSR_MTVEC: begin
                csr_rd_data_Q102H = csr_state.mtvec;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MCOUNTINHIBIT: begin
                csr_rd_data_Q102H = csr_state.mcountinhibit;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MSCRATCH: begin
                csr_rd_data_Q102H = csr_state.mscratch;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MEPC: begin
                csr_rd_data_Q102H = csr_state.mepc;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MCAUSE: begin
                csr_rd_data_Q102H = csr_state.mcause;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MTVAL: begin
                csr_rd_data_Q102H = csr_state.mtval;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MCYCLE: begin
                csr_rd_data_Q102H = csr_state.mcycle;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MCYCLEH: begin
                csr_rd_data_Q102H = csr_state.mcycleh;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MINSTRET: begin
                csr_rd_data_Q102H = csr_state.minstret;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_MINSTRETH: begin
                csr_rd_data_Q102H = csr_state.minstreth;
                csr_addr_writable_Q102H = 1'b1;
            end
            rv_pkg::CSR_FROG_LFSR: begin
                csr_rd_data_Q102H = csr_state.frog_lfsr;
                csr_addr_writable_Q102H = 1'b1;
            end

            // Unprivileged aliases are read-only views of the machine counters.
            rv_pkg::CSR_CYCLE, rv_pkg::CSR_TIME:       csr_rd_data_Q102H = csr_state.mcycle;
            rv_pkg::CSR_CYCLEH, rv_pkg::CSR_TIMEH:     csr_rd_data_Q102H = csr_state.mcycleh;
            rv_pkg::CSR_INSTRET:               csr_rd_data_Q102H = csr_state.minstret;
            rv_pkg::CSR_INSTRETH:              csr_rd_data_Q102H = csr_state.minstreth;
            default: begin
                csr_addr_implemented_Q102H = 1'b0;
                csr_rd_data_Q102H = '0;
            end
        endcase
    end

    always_comb begin
        unique case (csr_req_Q102H.op)
            rv_pkg::CSR_OP_WRITE: csr_write_value_Q102H = csr_req_Q102H.wr_data;
            rv_pkg::CSR_OP_SET:   csr_write_value_Q102H = csr_rd_data_Q102H |
                                                  csr_req_Q102H.wr_data;
            rv_pkg::CSR_OP_CLEAR: csr_write_value_Q102H = csr_rd_data_Q102H &
                                                  ~csr_req_Q102H.wr_data;
            default:      csr_write_value_Q102H = csr_rd_data_Q102H;
        endcase
    end

    assign csr_access_illegal_Q102H =
        csr_req_valid_Q102H &&
        (!csr_addr_implemented_Q102H ||
         (csr_req_Q102H.write_en && !csr_addr_writable_Q102H));
    assign illegal_trap_Q102H = csr_trap_req_Q102H.illegal_instruction ||
                                 csr_access_illegal_Q102H;
    assign synchronous_trap_Q102H = illegal_trap_Q102H ||
                                    csr_trap_req_Q102H.exception;
    assign trap_cause_Q102H = illegal_trap_Q102H
        ? rv_pkg::CSR_MCAUSE_ILLEGAL_INSTRUCTION
        : csr_trap_req_Q102H.exception_cause;
    assign trap_value_Q102H = illegal_trap_Q102H
        ? csr_trap_req_Q102H.instruction
        : csr_trap_req_Q102H.exception_value;


    assign csr_resp_Q102H.rd_data = csr_rd_data_Q102H;
    assign csr_resp_Q102H.wr_data = csr_write_value_Q102H;
    assign csr_resp_Q102H.illegal = csr_access_illegal_Q102H;
    assign csr_resp_Q102H.trap = synchronous_trap_Q102H;
    assign csr_resp_Q102H.trap_cause = synchronous_trap_Q102H ? trap_cause_Q102H : '0;
    assign csr_resp_Q102H.redirect = synchronous_trap_Q102H ||
                                     csr_trap_req_Q102H.mret;
    assign csr_resp_Q102H.redirect_pc = synchronous_trap_Q102H
        ? {csr_state.mtvec[rv_pkg::RV_ADDR_W-1:2], 2'b00}
        : {csr_state.mepc[rv_pkg::RV_ADDR_W-1:2], 2'b00};

    //----------------------------------------------------------
    // State updates
    //----------------------------------------------------------

    assign lfsr_feedback = csr_state.frog_lfsr[rv_pkg::CSR_FROG_LFSR_TAP_31] ^
                           csr_state.frog_lfsr[rv_pkg::CSR_FROG_LFSR_TAP_21] ^
                           csr_state.frog_lfsr[rv_pkg::CSR_FROG_LFSR_TAP_1] ^
                           csr_state.frog_lfsr[rv_pkg::CSR_FROG_LFSR_TAP_0];

    always_comb begin
        next_csr_state = csr_state;

        // Cycle counting continues during stalls and debug hold. Retired
        // instruction counting advances only for non-trap commit events.
        next_mcycle = mcycle;
        if (!csr_state.mcountinhibit[rv_pkg::CSR_MCOUNTINHIBIT_CY_BIT])
            next_mcycle = mcycle + 64'd1;
        next_minstret = minstret;
        if (!csr_state.mcountinhibit[rv_pkg::CSR_MCOUNTINHIBIT_IR_BIT] &&
            retire_valid_Q104H && !retire_Q104H.trap)
            next_minstret = minstret + 64'd1;

        next_csr_state.mcycle = next_mcycle[31:0];
        next_csr_state.mcycleh = next_mcycle[63:32];
        next_csr_state.minstret = next_minstret[31:0];
        next_csr_state.minstreth = next_minstret[63:32];
        next_csr_state.frog_lfsr = {csr_state.frog_lfsr[30:0], lfsr_feedback};

        // Accepted software writes win over automatic counter/LFSR updates.
        if (csr_req_valid_Q102H && csr_req_Q102H.write_en &&
            !csr_access_illegal_Q102H) begin
            unique case (csr_req_Q102H.addr)
                rv_pkg::CSR_MTVEC:
                    next_csr_state.mtvec = {csr_write_value_Q102H[31:2], 2'b00};
                rv_pkg::CSR_MCOUNTINHIBIT:
                    next_csr_state.mcountinhibit = csr_write_value_Q102H &
                                                   rv_pkg::CSR_MCOUNTINHIBIT_WR_MASK;
                rv_pkg::CSR_MSCRATCH:
                    next_csr_state.mscratch = csr_write_value_Q102H &
                                              rv_pkg::CSR_MSCRATCH_WR_MASK;
                rv_pkg::CSR_MEPC:
                    next_csr_state.mepc = {csr_write_value_Q102H[31:2], 2'b00};
                rv_pkg::CSR_MCAUSE:   next_csr_state.mcause = csr_write_value_Q102H;
                rv_pkg::CSR_MTVAL:    next_csr_state.mtval = csr_write_value_Q102H;
                rv_pkg::CSR_MCYCLE:   next_csr_state.mcycle = csr_write_value_Q102H;
                rv_pkg::CSR_MCYCLEH:  next_csr_state.mcycleh = csr_write_value_Q102H;
                rv_pkg::CSR_MINSTRET: next_csr_state.minstret = csr_write_value_Q102H;
                rv_pkg::CSR_MINSTRETH: next_csr_state.minstreth = csr_write_value_Q102H;
                rv_pkg::CSR_FROG_LFSR:
                    next_csr_state.frog_lfsr = (csr_write_value_Q102H == '0)
                        ? rv_pkg::CSR_FROG_LFSR_RESET : csr_write_value_Q102H;
                default: begin end
            endcase
        end

        // A synchronous trap has final priority over an instruction-local CSR
        // effect and captures the exact fault context.
        if (synchronous_trap_Q102H) begin
            next_csr_state.mepc = {csr_trap_req_Q102H.pc[31:2], 2'b00};
            next_csr_state.mcause = trap_cause_Q102H;
            next_csr_state.mtval = trap_value_Q102H;
        end
    end

    `DFF_RST_VAL(csr_state, next_csr_state, clk, rst, rv_pkg::CSR_STATE_RESET_VALUE)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT(csr_request_known_when_valid, clk, rst,
                 csr_req_valid_Q102H |-> !$isunknown(csr_req_Q102H))
    `FROG_ASSERT(csr_redirect_target_known, clk, rst,
                 csr_resp_Q102H.redirect |->
                     !$isunknown(csr_resp_Q102H.redirect_pc))
    `FROG_ASSERT(csr_redirect_target_aligned, clk, rst,
                 csr_resp_Q102H.redirect |->
                     (csr_resp_Q102H.redirect_pc[1:0] == 2'b00))
    `FROG_ASSERT(csr_mcountinhibit_masked, clk, rst,
                 (csr_state.mcountinhibit & ~rv_pkg::CSR_MCOUNTINHIBIT_WR_MASK) == '0)

endmodule
