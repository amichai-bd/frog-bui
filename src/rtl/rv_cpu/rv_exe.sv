// Execute stage (Q102H to Q103H)
//----------------------------------------------------------
// 1. Forward newer Q103H/Q104H results over the staged register operands.
// 2. Select ALU operands from register, immediate, PC, or zero sources.
// 3. Compute the ALU result and branch condition.
// 4. Register execute payloads for the memory/writeback side.
//----------------------------------------------------------

`include "../common/macros.svh"

module rv_exe
(
    input  logic                 clk,
    input  logic                 rst,
    input  rv_pkg::t_exe_ctrl            ctrl,
    input  logic [rv_pkg::RV_ADDR_W-1:0] pc_Q102H,
    input  logic [rv_pkg::RV_XLEN-1:0]   rs1_data_Q102H,
    input  logic [rv_pkg::RV_XLEN-1:0]   rs2_data_Q102H,
    input  logic [rv_pkg::RV_XLEN-1:0]   imm_Q102H,
    input  logic [rv_pkg::RV_INSN_W-1:0] instruction_Q102H,
    input  logic [rv_pkg::RV_XLEN-1:0]   wb_data_Q103H,
    input  logic [rv_pkg::RV_XLEN-1:0]   wb_data_Q104H,
    input  rv_pkg::t_csr_resp            csr_resp_Q102H,

    output logic                 branch_cond_met_Q102H,
    output logic [rv_pkg::RV_ADDR_W-1:0] branch_target_Q102H,
    output logic [rv_pkg::RV_ADDR_W-1:0] pc_Q103H,
    output logic [rv_pkg::RV_INSN_W-1:0] instruction_Q103H,
    output logic [rv_pkg::RV_ADDR_W-1:0] pc_plus4_Q103H,
    output logic [rv_pkg::RV_XLEN-1:0]   alu_out_Q103H,
    output rv_pkg::t_csr_req            csr_req_Q102H,
    output rv_pkg::t_csr_trap_req       csr_trap_req_Q102H,
    output logic [rv_pkg::RV_XLEN-1:0]   csr_wr_data_Q102H,
    output rv_pkg::t_csr_trace          csr_trace_Q103H,
    output logic [rv_pkg::RV_XLEN-1:0]   csr_rd_data_Q103H,
    output logic [rv_pkg::RV_XLEN-1:0]   dmem_wr_data_Q103H
);

    //----------------------------------------------------------
    // Internal signals
    //----------------------------------------------------------

    localparam logic [rv_pkg::RV_ADDR_W-1:0] PC_INCREMENT =
        {{(rv_pkg::RV_ADDR_W-3){1'b0}}, 3'b100};
    localparam logic [rv_pkg::RV_XLEN-1:0] ALU_TRUE_VALUE =
        {{(rv_pkg::RV_XLEN-1){1'b0}}, 1'b1};

    logic [rv_pkg::RV_XLEN-1:0]   alu_in1_Q102H;
    logic [rv_pkg::RV_XLEN-1:0]   alu_in2_Q102H;
    logic [rv_pkg::RV_XLEN-1:0]   alu_out_Q102H;
    logic [rv_pkg::RV_ADDR_W-1:0] pc_plus4_Q102H;
    logic [rv_pkg::RV_XLEN-1:0]   csr_imm_data_Q102H;

    logic                         branch_target_misaligned_Q102H;
    logic                         memory_address_misaligned_Q102H;
    logic [rv_pkg::RV_XLEN-1:0]   memory_misaligned_cause_Q102H;
    logic               fwd_rs1_from_Q103H;
    rv_pkg::t_csr_trace              csr_trace_Q102H;
    logic               fwd_rs1_from_Q104H;
    logic               fwd_rs2_from_Q103H;
    logic               fwd_rs2_from_Q104H;
    logic [rv_pkg::RV_XLEN-1:0] fwd_rs1_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] fwd_rs2_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] held_rs1_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] held_rs2_data_Q102H;
    logic               held_operand_valid_Q102H;
    logic               next_held_operand_valid_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] base_rs1_data_Q102H;
    logic [rv_pkg::RV_XLEN-1:0] base_rs2_data_Q102H;

    //----------------------------------------------------------
    // Forwarding unit
    //----------------------------------------------------------
    // Operand addresses are captured at the Q101H/Q102H boundary. A producer
    // still in Q103H/Q104H has not reached the register file yet.

    // Data hazard detection for the forwarding unit (exclude x0 - hardwired to zero)
    assign fwd_rs1_from_Q103H = ctrl.reg_write_en_Q103H && (ctrl.rd_Q103H == ctrl.rs1_Q102H) && (ctrl.rs1_Q102H != rv_pkg::RV_REG_ZERO);
    assign fwd_rs1_from_Q104H = ctrl.reg_write_en_Q104H && (ctrl.rd_Q104H == ctrl.rs1_Q102H) && (ctrl.rs1_Q102H != rv_pkg::RV_REG_ZERO);
    assign fwd_rs2_from_Q103H = ctrl.reg_write_en_Q103H && (ctrl.rd_Q103H == ctrl.rs2_Q102H) && (ctrl.rs2_Q102H != rv_pkg::RV_REG_ZERO);
    assign fwd_rs2_from_Q104H = ctrl.reg_write_en_Q104H && (ctrl.rd_Q104H == ctrl.rs2_Q102H) && (ctrl.rs2_Q102H != rv_pkg::RV_REG_ZERO);

    // Mux for the forwarding unit in-case of DATA HAZARD (Q103H is the newer producer, so it wins)
    assign base_rs1_data_Q102H = held_operand_valid_Q102H
                               ? held_rs1_data_Q102H : rs1_data_Q102H;
    assign base_rs2_data_Q102H = held_operand_valid_Q102H
                               ? held_rs2_data_Q102H : rs2_data_Q102H;

    assign fwd_rs1_data_Q102H = fwd_rs1_from_Q103H ? wb_data_Q103H :
                                fwd_rs1_from_Q104H ? wb_data_Q104H :
                                                     base_rs1_data_Q102H;

    assign fwd_rs2_data_Q102H = fwd_rs2_from_Q103H ? wb_data_Q103H :
                                fwd_rs2_from_Q104H ? wb_data_Q104H :
                                                     base_rs2_data_Q102H;

    // A load-use stall holds the Q102H consumer while older producers may
    // retire and disappear from the forwarding window. Preserve the currently
    // resolved operands as its fallback; the completing Q104H load still has
    // priority on the following cycle for the dependent source.
    assign next_held_operand_valid_Q102H = ctrl.load_use_stall_Q102H ? 1'b1 :
                                           ctrl.ready_Q102H ? 1'b0 :
                                                              held_operand_valid_Q102H;
    `DFF_RST_EN(held_rs1_data_Q102H, fwd_rs1_data_Q102H, clk,
                ctrl.load_use_stall_Q102H, rst, '0)
    `DFF_RST_EN(held_rs2_data_Q102H, fwd_rs2_data_Q102H, clk,
                ctrl.load_use_stall_Q102H, rst, '0)
    `DFF_RST(held_operand_valid_Q102H, next_held_operand_valid_Q102H, clk, rst)

    //----------------------------------------------------------
    // ALU logic
    //----------------------------------------------------------

    // Mux for the ALU inputs
    assign alu_in1_Q102H = (ctrl.sel_alu_in1_Q102H == rv_pkg::ALU_SEL_PC)   ? pc_Q102H :
                           (ctrl.sel_alu_in1_Q102H == rv_pkg::ALU_SEL_ZERO) ? '0 :
                                                                      fwd_rs1_data_Q102H;

    assign alu_in2_Q102H = (ctrl.sel_alu_in2_Q102H == rv_pkg::ALU_SEL_IMM)  ? imm_Q102H :
                           (ctrl.sel_alu_in2_Q102H == rv_pkg::ALU_SEL_ZERO) ? '0 :
                                                                      fwd_rs2_data_Q102H;

    // ALU operation
    always_comb begin
        unique case (ctrl.alu_op_Q102H)
            rv_pkg::ALU_ADD:    alu_out_Q102H = alu_in1_Q102H + alu_in2_Q102H;
            rv_pkg::ALU_SUB:    alu_out_Q102H = alu_in1_Q102H - alu_in2_Q102H;
            rv_pkg::ALU_SLL:    alu_out_Q102H = alu_in1_Q102H << alu_in2_Q102H[4:0];
            rv_pkg::ALU_SLT:    alu_out_Q102H = ($signed(alu_in1_Q102H) < $signed(alu_in2_Q102H)) ? ALU_TRUE_VALUE : '0;
            rv_pkg::ALU_SLTU:   alu_out_Q102H = (alu_in1_Q102H < alu_in2_Q102H) ? ALU_TRUE_VALUE : '0;
            rv_pkg::ALU_XOR:    alu_out_Q102H = alu_in1_Q102H ^ alu_in2_Q102H;
            rv_pkg::ALU_SRL:    alu_out_Q102H = alu_in1_Q102H >> alu_in2_Q102H[4:0];
            rv_pkg::ALU_SRA:    alu_out_Q102H = $signed(alu_in1_Q102H) >>> alu_in2_Q102H[4:0];
            rv_pkg::ALU_OR:     alu_out_Q102H = alu_in1_Q102H | alu_in2_Q102H;
            rv_pkg::ALU_AND:    alu_out_Q102H = alu_in1_Q102H & alu_in2_Q102H;
            rv_pkg::ALU_PASS_A: alu_out_Q102H = alu_in1_Q102H;
            rv_pkg::ALU_PASS_B: alu_out_Q102H = alu_in2_Q102H;
            default:    alu_out_Q102H = alu_in1_Q102H + alu_in2_Q102H;
        endcase
    end

    //----------------------------------------------------------
    // Branch and CSR logic
    //----------------------------------------------------------

    // Branch condition
    always_comb begin
        unique case (ctrl.branch_kind_Q102H)
            rv_pkg::BRANCH_BEQ:    branch_cond_met_Q102H = (fwd_rs1_data_Q102H == fwd_rs2_data_Q102H);
            rv_pkg::BRANCH_BNE:    branch_cond_met_Q102H = (fwd_rs1_data_Q102H != fwd_rs2_data_Q102H);
            rv_pkg::BRANCH_BLT:    branch_cond_met_Q102H = ($signed(fwd_rs1_data_Q102H) < $signed(fwd_rs2_data_Q102H));
            rv_pkg::BRANCH_BGE:    branch_cond_met_Q102H = ($signed(fwd_rs1_data_Q102H) >= $signed(fwd_rs2_data_Q102H));
            rv_pkg::BRANCH_BLTU:   branch_cond_met_Q102H = (fwd_rs1_data_Q102H < fwd_rs2_data_Q102H);
            rv_pkg::BRANCH_BGEU:   branch_cond_met_Q102H = (fwd_rs1_data_Q102H >= fwd_rs2_data_Q102H);
            rv_pkg::BRANCH_ALWAYS: branch_cond_met_Q102H = 1'b1;  // JAL/JALR - always taken
            default:       branch_cond_met_Q102H = 1'b0;  // no branch
        endcase
    end

    // Branch/JAL use PC+imm; JALR uses (rs1+imm) with bit0 cleared per the ISA
    assign branch_target_Q102H = ctrl.is_jalr_Q102H
        ? ((fwd_rs1_data_Q102H + imm_Q102H) & {{(rv_pkg::RV_ADDR_W-1){1'b1}}, 1'b0})
        : (pc_Q102H + imm_Q102H);
    assign pc_plus4_Q102H      = pc_Q102H + PC_INCREMENT;
    // RV32I without the compressed extension requires four-byte instruction
    // alignment. Data alignment follows the decoded access width.
    assign branch_target_misaligned_Q102H = ctrl.valid_Q102H &&
        ctrl.ready_Q102H && !ctrl.load_use_stall_Q102H &&
        (ctrl.branch_kind_Q102H != rv_pkg::BRANCH_NONE) &&
        branch_cond_met_Q102H && (branch_target_Q102H[1:0] != 2'b00);
    assign memory_address_misaligned_Q102H = ctrl.valid_Q102H &&
        ctrl.ready_Q102H && !ctrl.load_use_stall_Q102H &&
        (ctrl.mem_cmd_Q102H != rv_pkg::MEM_CMD_NONE) &&
        (((ctrl.mem_width_Q102H == rv_pkg::MEM_ACCESS_HALF) ||
          (ctrl.mem_width_Q102H == rv_pkg::MEM_ACCESS_HALF_U))
             ? alu_out_Q102H[0]
             : ((ctrl.mem_width_Q102H == rv_pkg::MEM_ACCESS_WORD) &&
                (alu_out_Q102H[1:0] != 2'b00)));
    assign memory_misaligned_cause_Q102H =
        (ctrl.mem_cmd_Q102H == rv_pkg::MEM_CMD_WRITE)
            ? rv_pkg::CSR_MCAUSE_STORE_ADDR_MISALIGNED
            : rv_pkg::CSR_MCAUSE_LOAD_ADDR_MISALIGNED;


    // CSR request data uses the forwarded register value or zero-extended
    // immediate. SET/CLEAR with a zero source is a read with no write effect.
    assign csr_imm_data_Q102H = {{(rv_pkg::RV_XLEN-5){1'b0}}, ctrl.csr_imm_Q102H};
    assign csr_wr_data_Q102H  = ctrl.csr_imm_en_Q102H ? csr_imm_data_Q102H : fwd_rs1_data_Q102H;
    assign csr_req_Q102H.op = ctrl.csr_op_Q102H;
    assign csr_req_Q102H.addr = ctrl.csr_addr_Q102H;
    assign csr_req_Q102H.wr_data = csr_wr_data_Q102H;
    assign csr_req_Q102H.write_en = ctrl.csr_en_Q102H &&
        ((ctrl.csr_op_Q102H == rv_pkg::CSR_OP_WRITE) ||
         (ctrl.csr_imm_en_Q102H ? (ctrl.csr_imm_Q102H != '0) :
                                  (ctrl.rs1_Q102H != rv_pkg::RV_REG_ZERO)));

    assign csr_trap_req_Q102H.illegal_instruction =
        ctrl.valid_Q102H && ctrl.ready_Q102H &&
        !ctrl.load_use_stall_Q102H && ctrl.illegal_instruction_Q102H;
    assign csr_trap_req_Q102H.exception = ctrl.valid_Q102H &&
        ctrl.ready_Q102H && !ctrl.load_use_stall_Q102H &&
        !ctrl.illegal_instruction_Q102H &&
        (branch_target_misaligned_Q102H || memory_address_misaligned_Q102H);
    assign csr_trap_req_Q102H.exception_cause = branch_target_misaligned_Q102H
        ? rv_pkg::CSR_MCAUSE_INSTRUCTION_ADDR_MISALIGNED
        : memory_misaligned_cause_Q102H;
    assign csr_trap_req_Q102H.exception_value = branch_target_misaligned_Q102H
        ? branch_target_Q102H : alu_out_Q102H;
    assign csr_trap_req_Q102H.mret = ctrl.valid_Q102H &&
        ctrl.ready_Q102H && !ctrl.load_use_stall_Q102H && ctrl.is_mret_Q102H;
    assign csr_trace_Q102H.valid = ctrl.valid_Q102H && ctrl.ready_Q102H &&
        !ctrl.load_use_stall_Q102H && ctrl.csr_en_Q102H;
    assign csr_trace_Q102H.write = csr_trace_Q102H.valid &&
                                   csr_req_Q102H.write_en && !csr_resp_Q102H.illegal;
    assign csr_trace_Q102H.addr = ctrl.csr_addr_Q102H;
    assign csr_trace_Q102H.rd_data = csr_resp_Q102H.rd_data;
    assign csr_trace_Q102H.wr_data = csr_resp_Q102H.wr_data;
    assign csr_trap_req_Q102H.pc = pc_Q102H;
    assign csr_trap_req_Q102H.instruction = instruction_Q102H;

    //----------------------------------------------------------
    // Pipeline registers
    //----------------------------------------------------------

    `DFF_RST_EN(pc_Q103H, pc_Q102H, clk, ctrl.ready_Q102H, rst, '0)
    `DFF_RST_EN(instruction_Q103H, instruction_Q102H, clk, ctrl.ready_Q102H, rst, '0)
    `DFF_RST_EN(pc_plus4_Q103H, pc_plus4_Q102H, clk, ctrl.ready_Q102H, rst, '0)
    `DFF_RST_EN(alu_out_Q103H, alu_out_Q102H, clk, ctrl.ready_Q102H, rst, '0)
    `DFF_RST_EN(csr_trace_Q103H, csr_trace_Q102H, clk, ctrl.ready_Q102H, rst, '0)
    `DFF_RST_EN(csr_rd_data_Q103H, csr_resp_Q102H.rd_data, clk, ctrl.ready_Q102H, rst, '0)
    `DFF_RST_EN(dmem_wr_data_Q103H, fwd_rs2_data_Q102H, clk, ctrl.ready_Q102H, rst, '0)

    //----------------------------------------------------------
    // Assertions
    //----------------------------------------------------------

    `FROG_ASSERT_KNOWN(exe_alu_op_known, clk, rst, ctrl.alu_op_Q102H)
    `FROG_ASSERT_KNOWN(exe_alu_out_known, clk, rst, alu_out_Q102H)
    `FROG_ASSERT_KNOWN(exe_fwd_rs1_data_known, clk, rst, fwd_rs1_data_Q102H)
    `FROG_ASSERT_KNOWN(exe_fwd_rs2_data_known, clk, rst, fwd_rs2_data_Q102H)
    `FROG_ASSERT_KNOWN(exe_held_operand_valid_known, clk, rst,
                       held_operand_valid_Q102H)
    `FROG_ASSERT_STABLE_WHEN(exe_alu_out_stable_when_held, clk, rst,
                             !ctrl.ready_Q102H, alu_out_Q103H)
    `FROG_ASSERT(exe_misaligned_branch_traps, clk, rst,
                 branch_target_misaligned_Q102H |->
                    (csr_trap_req_Q102H.exception &&
                     (csr_trap_req_Q102H.exception_cause ==
                      rv_pkg::CSR_MCAUSE_INSTRUCTION_ADDR_MISALIGNED) &&
                     (csr_trap_req_Q102H.exception_value == branch_target_Q102H)))
    `FROG_ASSERT(exe_misaligned_memory_traps, clk, rst,
                 memory_address_misaligned_Q102H |->
                    (csr_trap_req_Q102H.exception &&
                     (csr_trap_req_Q102H.exception_cause == memory_misaligned_cause_Q102H) &&
                     (csr_trap_req_Q102H.exception_value == alu_out_Q102H)))

endmodule
