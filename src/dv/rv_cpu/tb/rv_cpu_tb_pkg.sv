package rv_cpu_tb_pkg;
    import rv_pkg::*;

    localparam int RV_CPU_TB_IMEM_WORDS = 96;
    localparam int RV_CPU_TB_EXPECTED_RETIRES = 36;
    localparam int RV_CPU_TB_TIMEOUT_CYCLES = 4000;
    localparam logic [RV_INSN_W-1:0] RV_CPU_TB_NOP = 32'h0000_0013;

    typedef struct {
        string                category;
        logic [RV_ADDR_W-1:0] pc;
        logic                 rf_write_en;
        logic [4:0]           rf_rd;
        logic [RV_XLEN-1:0]   rf_data;
        logic                 mem_valid;
        logic                 mem_write;
        logic [RV_ADDR_W-1:0] mem_addr;
        logic [RV_XLEN-1:0]   mem_wdata;
        logic [RV_XLEN-1:0]   mem_rdata;
    } t_rv_cpu_expect;

    class rv_cpu_observation;
        logic    commit_valid;
        t_retire retire;
    endclass

    class rv_cpu_retire_event;
        int unsigned commit_index;
        t_retire     retire;
    endclass

    class rv_cpu_tb_config;
        bit active_agent;
        string program_path;

        function new();
            active_agent = 1'b1;
            program_path = "program.hex";
        endfunction
    endclass

    // Issue #17 extends this hook with architectural prediction. It already
    // consumes exactly the same completed, non-speculative stream as checking.
    class rv_cpu_reference_model_hook;
        int unsigned observed_commits;

        function new();
            observed_commits = 0;
        endfunction

        virtual function void observe_commit(rv_cpu_retire_event retire_event);
            observed_commits++;
        endfunction

        virtual function bit predicts_architecture();
            return 1'b0;
        endfunction
    endclass

    class rv_cpu_bfm;
        virtual rv_cpu_tb_if vif;
        logic [RV_INSN_W-1:0] program_words [RV_CPU_TB_IMEM_WORDS];

        function new(virtual rv_cpu_tb_if vif);
            this.vif = vif;
        endfunction

        task initialize();
            vif.run_phase     = 1'b0;
            vif.debug_pc_rst  = 1'b0;
            vif.debug_mem_req = '0;
            vif.rst           = 1'b1;
        endtask

        task load_program(string path);
            for (int i = 0; i < RV_CPU_TB_IMEM_WORDS; i++)
                program_words[i] = RV_CPU_TB_NOP;
            $readmemh(path, program_words);

            repeat (4) @(posedge vif.clk);
            vif.rst = 1'b0;
            @(posedge vif.clk);

            for (int i = 0; i < RV_CPU_TB_IMEM_WORDS; i++) begin
                vif.debug_mem_req.cmd     = MEM_CMD_WRITE;
                vif.debug_mem_req.address = FROG_IMEM_BASE_ADDR + (i * 4);
                vif.debug_mem_req.wr_data = program_words[i];
                vif.debug_mem_req.byte_en = MEM_BYTE_EN_WORD;
                @(posedge vif.clk);
            end
            vif.debug_mem_req = '0;
            @(posedge vif.clk);
        endtask

        task start_cpu();
            vif.run_phase = 1'b1;
        endtask
    endclass

    class rv_cpu_driver;
        rv_cpu_bfm bfm;

        function new(rv_cpu_bfm bfm);
            this.bfm = bfm;
        endfunction

        task run_smoke(string program_path);
            bfm.initialize();
            bfm.load_program(program_path);
            bfm.start_cpu();
        endtask
    endclass

    class rv_cpu_monitor;
        virtual rv_cpu_tb_if vif;
        mailbox observations;
        int unsigned load_use_stall_cycles;

        function new(virtual rv_cpu_tb_if vif, mailbox observations);
            this.vif = vif;
            this.observations = observations;
            load_use_stall_cycles = 0;
        endfunction

        task run();
            forever begin
                rv_cpu_observation observation = new();
                @(posedge vif.clk);
                observation.commit_valid = !vif.rst && vif.retire_valid_Q104H;
                observation.retire = vif.retire_Q104H;
                observations.put(observation);
                if (!vif.rst && vif.load_use_hazard_Q102H)
                    load_use_stall_cycles++;
            end
        endtask
    endclass

    class rv_cpu_retirement_tracker;
        mailbox observations;
        mailbox committed_events;
        rv_cpu_reference_model_hook reference_model;
        int unsigned committed_count;

        function new(mailbox observations, mailbox committed_events,
                     rv_cpu_reference_model_hook reference_model);
            this.observations = observations;
            this.committed_events = committed_events;
            this.reference_model = reference_model;
            committed_count = 0;
        endfunction

        task run();
            forever begin
                rv_cpu_observation observation;
                observations.get(observation);
                if (observation.commit_valid) begin
                    rv_cpu_retire_event retire_event = new();
                    retire_event.commit_index = committed_count;
                    retire_event.retire = observation.retire;
                    committed_count++;
                    reference_model.observe_commit(retire_event);
                    committed_events.put(retire_event);
                end
            end
        endtask
    endclass

    class rv_cpu_scoreboard;
        mailbox committed_events;
        t_rv_cpu_expect expected [RV_CPU_TB_EXPECTED_RETIRES];
        int unsigned checked_count;
        int unsigned drain_retires;
        int unsigned error_count;
        bit expected_complete;

        function new(mailbox committed_events);
            this.committed_events = committed_events;
            checked_count = 0;
            drain_retires = 0;
            error_count = 0;
            expected_complete = 1'b0;
            build_expectations();
        endfunction

        function automatic t_rv_cpu_expect exp_alu(string category, int index,
                                                    logic [4:0] rd, logic [31:0] data);
            t_rv_cpu_expect item = '{default: '0};
            item.category = category;
            item.pc = index * 4;
            item.rf_write_en = 1'b1;
            item.rf_rd = rd;
            item.rf_data = data;
            return item;
        endfunction

        function automatic t_rv_cpu_expect exp_branch(string category, int index);
            t_rv_cpu_expect item = '{default: '0};
            item.category = category;
            item.pc = index * 4;
            return item;
        endfunction

        function automatic t_rv_cpu_expect exp_store(string category, int index,
                                                      logic [31:0] address,
                                                      logic [31:0] data);
            t_rv_cpu_expect item = '{default: '0};
            item.category = category;
            item.pc = index * 4;
            item.mem_valid = 1'b1;
            item.mem_write = 1'b1;
            item.mem_addr = address;
            item.mem_wdata = data;
            return item;
        endfunction

        function automatic t_rv_cpu_expect exp_load(string category, int index,
                                                     logic [4:0] rd, logic [31:0] data,
                                                     logic [31:0] address);
            t_rv_cpu_expect item = exp_alu(category, index, rd, data);
            item.mem_valid = 1'b1;
            item.mem_addr = address;
            item.mem_rdata = data;
            return item;
        endfunction

        function void build_expectations();
            expected[0]  = exp_alu("arith", 0, 5'd1, 32'h0000_1000);
            expected[1]  = exp_alu("arith", 1, 5'd1, 32'h0000_1005);
            expected[2]  = exp_alu("arith", 2, 5'd2, 32'h0000_0003);
            expected[3]  = exp_alu("arith", 3, 5'd3, 32'h0000_1008);
            expected[4]  = exp_alu("arith", 4, 5'd4, 32'h0000_1005);
            expected[5]  = exp_alu("arith", 5, 5'd5, 32'h0000_100a);
            expected[6]  = exp_alu("arith", 6, 5'd6, 32'h0000_100b);
            expected[7]  = exp_alu("arith", 7, 5'd7, 32'h0000_000b);
            expected[8]  = exp_alu("arith", 8, 5'd8, 32'h0000_00b0);
            expected[9]  = exp_alu("arith", 9, 5'd9, 32'h0000_002c);
            expected[10] = exp_alu("arith", 10, 5'd10, 32'hffff_fff8);
            expected[11] = exp_alu("arith", 11, 5'd11, 32'hffff_fffe);
            expected[12] = exp_alu("arith", 12, 5'd12, 32'h0000_0030);
            expected[13] = exp_branch("branch", 13);
            expected[14] = exp_alu("branch", 15, 5'd13, 32'h0000_0022);
            expected[15] = exp_branch("branch", 16);
            expected[16] = exp_alu("branch", 17, 5'd14, 32'h0000_0033);
            expected[17] = exp_alu("branch", 18, 5'd15, 32'h0000_0001);
            expected[18] = exp_alu("branch", 19, 5'd16, 32'h0000_0002);
            expected[19] = exp_branch("branch", 20);
            expected[20] = exp_alu("branch", 22, 5'd17, 32'h0000_0055);
            expected[21] = exp_branch("branch", 23);
            expected[22] = exp_alu("branch", 25, 5'd18, 32'h0000_0077);
            expected[23] = exp_alu("jump", 26, 5'd19, 32'h0000_006c);
            expected[24] = exp_alu("jump", 28, 5'd20, 32'h0000_0099);
            expected[25] = exp_alu("jump", 29, 5'd22, 32'h0000_0080);
            expected[26] = exp_alu("jump", 30, 5'd21, 32'h0000_007c);
            expected[27] = exp_alu("jump", 32, 5'd23, 32'h0000_00bb);
            expected[28] = exp_alu("load_store", 33, 5'd24, 32'h1000_0000);
            expected[29] = exp_alu("load_store", 34, 5'd25, 32'h0000_0123);
            expected[30] = exp_store("load_store", 35, 32'h1000_0000, 32'h0000_0123);
            expected[31] = exp_load("load_store", 36, 5'd26, 32'h0000_0123,
                                    32'h1000_0000);
            expected[32] = exp_alu("load_store", 37, 5'd27, 32'h0000_0124);
            expected[33] = exp_load("load_store", 38, 5'd28, 32'h0000_0023,
                                    32'h1000_0000);
            expected[34] = exp_load("load_store", 39, 5'd29, 32'h0000_0001,
                                    32'h1000_0001);
            expected[35] = exp_alu("load_store", 40, 5'd30, 32'h0000_0055);
        endfunction

        function void check_field(string category, string name, int index,
                                  logic [31:0] actual, logic [31:0] expected_value);
            if (actual !== expected_value) begin
                error_count++;
                $display("FAIL category=%s retire[%0d] %-12s expected 0x%08x actual 0x%08x",
                         category, index, name, expected_value, actual);
            end
        endfunction

        task run();
            forever begin
                rv_cpu_retire_event retire_event;
                committed_events.get(retire_event);
                if (checked_count >= RV_CPU_TB_EXPECTED_RETIRES) begin
                    drain_retires++;
                    if (retire_event.retire.instruction !== RV_CPU_TB_NOP) begin
                        error_count++;
                        $display("FAIL category=drain retire past program at pc 0x%08x",
                                 retire_event.retire.pc);
                    end
                end else begin
                    check_event(retire_event, expected[checked_count]);
                end
                checked_count++;
                if (checked_count == RV_CPU_TB_EXPECTED_RETIRES)
                    expected_complete = 1'b1;
            end
        endtask

        function void check_event(rv_cpu_retire_event retire_event, t_rv_cpu_expect item);
            int index = retire_event.commit_index;
            check_field(item.category, "pc", index, retire_event.retire.pc, item.pc);
            check_field(item.category, "rf_write_en", index,
                        {31'b0, retire_event.retire.rf_write_en}, {31'b0, item.rf_write_en});
            check_field(item.category, "rf_rd", index,
                        {27'b0, retire_event.retire.rf_rd}, {27'b0, item.rf_rd});
            if (item.rf_write_en)
                check_field(item.category, "rf_data", index, retire_event.retire.rf_data,
                            item.rf_data);
            check_field(item.category, "mem_valid", index,
                        {31'b0, retire_event.retire.mem_valid}, {31'b0, item.mem_valid});
            check_field(item.category, "mem_write", index,
                        {31'b0, retire_event.retire.mem_write}, {31'b0, item.mem_write});
            check_field(item.category, "mem_addr", index, retire_event.retire.mem_addr,
                        item.mem_addr);
            check_field(item.category, "mem_wdata", index, retire_event.retire.mem_wdata,
                        item.mem_wdata);
            check_field(item.category, "mem_rdata", index, retire_event.retire.mem_rdata,
                        item.mem_rdata);
        endfunction

        function void timeout();
            error_count++;
            $display("FAIL category=timeout after %0d cycles with %0d retires",
                     RV_CPU_TB_TIMEOUT_CYCLES, checked_count);
        endfunction

        function void finalize(int unsigned load_use_stall_cycles);
            if (load_use_stall_cycles == 0) begin
                error_count++;
                $display("FAIL category=load_store load-use stall never fired");
            end
            if (checked_count < RV_CPU_TB_EXPECTED_RETIRES) begin
                error_count++;
                $display("FAIL category=summary expected %0d retires got %0d",
                         RV_CPU_TB_EXPECTED_RETIRES, checked_count);
            end
        endfunction
    endclass

    class rv_cpu_agent;
        rv_cpu_bfm bfm;
        rv_cpu_driver driver;
        rv_cpu_monitor monitor;

        function new(virtual rv_cpu_tb_if vif, mailbox observations, bit active_agent);
            bfm = new(vif);
            if (active_agent)
                driver = new(bfm);
            monitor = new(vif, observations);
        endfunction
    endclass

    class rv_cpu_env;
        virtual rv_cpu_tb_if vif;
        rv_cpu_tb_config tb_config;
        mailbox observations;
        mailbox committed_events;
        rv_cpu_agent agent;
        rv_cpu_reference_model_hook reference_model;
        rv_cpu_retirement_tracker tracker;
        rv_cpu_scoreboard scoreboard;

        function new(virtual rv_cpu_tb_if vif, rv_cpu_tb_config tb_config);
            this.vif = vif;
            this.tb_config = tb_config;
            observations = new();
            committed_events = new();
            reference_model = new();
            agent = new(vif, observations, tb_config.active_agent);
            tracker = new(observations, committed_events, reference_model);
            scoreboard = new(committed_events);
        endfunction

        task run();
            bit timed_out = 1'b0;
            if (!tb_config.active_agent || agent.driver == null) begin
                $display("RESULT: FAIL");
                $fatal(1, "rv_cpu_env smoke requires an active CPU agent");
            end
            fork
                agent.monitor.run();
                tracker.run();
                scoreboard.run();
                begin
                    agent.driver.run_smoke(tb_config.program_path);
                    wait (scoreboard.expected_complete);
                    repeat (10) @(posedge vif.clk);
                end
                begin
                    repeat (RV_CPU_TB_TIMEOUT_CYCLES) @(posedge vif.clk);
                    timed_out = 1'b1;
                    scoreboard.timeout();
                end
            join_any
            disable fork;

            scoreboard.finalize(agent.monitor.load_use_stall_cycles);
            $display("TB summary: retires=%0d drain=%0d load_use_stall_cycles=%0d errors=%0d",
                     scoreboard.checked_count, scoreboard.drain_retires,
                     agent.monitor.load_use_stall_cycles, scoreboard.error_count);
            if (!timed_out && scoreboard.error_count == 0 &&
                reference_model.observed_commits >= RV_CPU_TB_EXPECTED_RETIRES) begin
                $display("RESULT: PASS");
                $finish;
            end
            $display("RESULT: FAIL");
            $fatal(1);
        endtask
    endclass
endpackage
