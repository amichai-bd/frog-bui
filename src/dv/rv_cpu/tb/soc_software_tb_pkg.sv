package soc_software_tb_pkg;
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;

    localparam int SOC_SOFTWARE_TIMEOUT_CYCLES = 12000;

    class soc_software_scoreboard extends rv_cpu_scoreboard;
        logic [RV_ADDR_W-1:0] signature_address;
        logic [RV_XLEN-1:0] signature_value;
        bit signature_seen;
        int unsigned trap_count;

        function new(
            mailbox committed_events,
            rv_cpu_reference_model_hook reference_model,
            logic [RV_ADDR_W-1:0] signature_address,
            logic [RV_XLEN-1:0] signature_value
        );
            super.new(committed_events, reference_model);
            this.signature_address = signature_address;
            this.signature_value = signature_value;
            signature_seen = 1'b0;
            trap_count = 0;
        endfunction

        task run();
            forever begin
                rv_cpu_retire_event retire_event;
                t_rv_cpu_expect expected;
                bit supported;

                committed_events.get(retire_event);
                supported = reference_model.predict_commit(retire_event, expected);
                if (!supported) begin
                    error_count++;
                    $display("FAIL category=soc-model retire[%0d] unsupported instruction 0x%08x at pc 0x%08x",
                             retire_event.commit_index, expected.instruction,
                             expected.pc);
                end else begin
                    check_event(retire_event, expected);
                end
                checked_count++;
                if (retire_event.retire.trap)
                    trap_count++;

                if (retire_event.retire.mem_valid &&
                    retire_event.retire.mem_write &&
                    retire_event.retire.mem_addr == signature_address) begin
                    signature_seen = 1'b1;
                    check_field(
                        "soc-signature",
                        "value",
                        retire_event.commit_index,
                        retire_event.retire.mem_wdata,
                        signature_value
                    );
                    expected_complete = 1'b1;
                end
            end
        endtask

        function void finalize();
            if (!signature_seen) begin
                error_count++;
                $display("FAIL category=soc-signature address 0x%08x was never written",
                         signature_address);
            end
            if (checked_count == 0) begin
                error_count++;
                $display("FAIL category=soc-model no committed instructions checked");
            end
        endfunction
    endclass

    class soc_software_env;
        virtual rv_cpu_tb_if vif;
        rv_cpu_tb_config tb_config;
        mailbox observations;
        mailbox committed_events;
        rv_cpu_agent agent;
        rv_cpu_reference_model_hook reference_model;
        rv_cpu_retirement_tracker tracker;
        soc_software_scoreboard scoreboard;
        bit passed;

        function new(
            virtual rv_cpu_tb_if vif,
            rv_cpu_tb_config tb_config,
            logic [RV_ADDR_W-1:0] signature_address,
            logic [RV_XLEN-1:0] signature_value
        );
            this.vif = vif;
            this.tb_config = tb_config;
            observations = new();
            committed_events = new();
            reference_model = new();
            agent = new(vif, observations, 1'b1);
            tracker = new(observations, committed_events);
            scoreboard = new(
                committed_events,
                reference_model,
                signature_address,
                signature_value
            );
            passed = 1'b0;
        endfunction

        task run();
            bit timed_out = 1'b0;

            scoreboard.run_decoder_legality_checks();
            reference_model.load_program(tb_config.program_path);
            scoreboard.run_mismatch_probe();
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
                    repeat (SOC_SOFTWARE_TIMEOUT_CYCLES) @(posedge vif.clk);
                    timed_out = 1'b1;
                    scoreboard.timeout();
                end
            join_any
            disable fork;

            scoreboard.check_suppressed_retires(
                agent.monitor.reset_retire_violations,
                agent.monitor.debug_hold_retire_violations
            );
            scoreboard.finalize();
            passed = !timed_out && scoreboard.error_count == 0 &&
                     scoreboard.signature_seen &&
                     reference_model.observed_commits == scoreboard.checked_count;
        endtask
    endclass
endpackage
