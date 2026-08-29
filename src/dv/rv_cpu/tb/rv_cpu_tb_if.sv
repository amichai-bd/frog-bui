interface rv_cpu_tb_if
    import rv_pkg::*;
(
    input logic clk
);
    logic           rst;
    logic           run_phase;
    logic           debug_pc_rst;
    t_host_mem_req host_mem_req;
    t_host_mem_resp host_mem_resp;
    logic           debug_halt_ack;
    t_retire        retire_Q104H;
    logic           retire_valid_Q104H;
    logic           load_use_hazard_Q102H;
endinterface
