package soc_software_tb_pkg;
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;

    localparam int SOC_SOFTWARE_TIMEOUT_CYCLES = 12000;

    class soc_software_scoreboard extends rv_cpu_scoreboard;
        logic [RV_ADDR_W-1:0] signature_address;
        logic [RV_XLEN-1:0] signature_value;
        bit signature_seen;
        int unsigned trap_count;
        string selector;
        string image_sha256;

        function new(
            mailbox committed_events,
            rv_cpu_reference_model_hook reference_model,
            logic [RV_ADDR_W-1:0] signature_address,
            logic [RV_XLEN-1:0] signature_value,
            string selector,
            string image_sha256
        );
            super.new(committed_events, reference_model);
            this.signature_address = signature_address;
            this.signature_value = signature_value;
            this.selector = selector;
            this.image_sha256 = image_sha256;
            signature_seen = 1'b0;
            trap_count = 0;
        endfunction

        task run();
            forever begin
                rv_cpu_retire_event retire_event;
                t_rv_cpu_expect expected;
                bit supported;
                int errors_before;

                committed_events.get(retire_event);
                supported = reference_model.predict_commit(retire_event, expected);
                if (!supported) begin
                    error_count++;
                    $display("FAIL selector=%s image_sha256=%s time=%0t oracle=retire-model retire_index=%0d kind=%s unsupported_instruction=0x%08x expected_pc=0x%08x observed_instruction=0x%08x observed_pc=0x%08x next_debug_surface=retire-model-decode",
                             selector, image_sha256, $time,
                             retire_event.commit_index, expected.instruction_kind, expected.instruction,
                             expected.pc, retire_event.retire.instruction, retire_event.retire.pc);
                end else begin
                    errors_before = error_count;
                    check_event(retire_event, expected);
                    if (error_count != errors_before)
                        $display("FAIL selector=%s image_sha256=%s time=%0t oracle=retire-model retire_index=%0d expected_pc=0x%08x observed_pc=0x%08x expected_instruction=0x%08x observed_instruction=0x%08x field_mismatches=%0d",
                                 selector, image_sha256, $time,
                                 retire_event.commit_index, expected.pc,
                                 retire_event.retire.pc, expected.instruction,
                                 retire_event.retire.instruction, error_count - errors_before);
                end
                checked_count++;
                if (retire_event.retire.trap) begin
                    trap_count++;
                    $display("TRAP selector=%s retire_index=%0d trap_index=%0d pc=0x%08x instruction=0x%08x cause=0x%08x",
                             selector, retire_event.commit_index, trap_count,
                             retire_event.retire.pc, retire_event.retire.instruction,
                             retire_event.retire.trap_cause);
                end

                if (retire_event.retire.mem_valid &&
                    retire_event.retire.mem_write &&
                    retire_event.retire.mem_addr == signature_address) begin
                    signature_seen = 1'b1;
                    errors_before = error_count;
                    check_field(
                        "soc-signature",
                        "value",
                        retire_event.commit_index,
                        retire_event.retire.mem_wdata,
                        signature_value
                    );
                    if (error_count != errors_before)
                        $display("FAIL selector=%s image_sha256=%s time=%0t oracle=completion-signature retire_index=%0d address=0x%08x expected=0x%08x observed=0x%08x",
                                 selector, image_sha256, $time,
                                 retire_event.commit_index, signature_address,
                                 signature_value, retire_event.retire.mem_wdata);
                    expected_complete = 1'b1;
                end
            end
        endtask

        function void finalize();
            if (!signature_seen) begin
                error_count++;
                $display("FAIL selector=%s image_sha256=%s time=%0t oracle=completion-signature retire_index=%0d address=0x%08x was_never_written=1",
                         selector, image_sha256, $time, checked_count, signature_address);
            end
            if (checked_count == 0) begin
                error_count++;
                $display("FAIL selector=%s image_sha256=%s time=%0t oracle=retire-model retire_index=0 no_committed_instructions=1",
                         selector, image_sha256, $time);
            end
        endfunction

        function void timeout_with_context(int unsigned timeout_cycles);
            error_count++;
            $display("FAIL selector=%s image_sha256=%s time=%0t oracle=completion-timeout cycles=%0d retires=%0d",
                     selector, image_sha256, $time, timeout_cycles, checked_count);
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
        int unsigned timeout_cycles;

        function new(
            virtual rv_cpu_tb_if vif,
            rv_cpu_tb_config tb_config,
            logic [RV_ADDR_W-1:0] signature_address,
            logic [RV_XLEN-1:0] signature_value,
            string selector,
            string image_sha256,
            int unsigned timeout_cycles = SOC_SOFTWARE_TIMEOUT_CYCLES
        );
            this.vif = vif;
            this.tb_config = tb_config;
            this.timeout_cycles = timeout_cycles;
            observations = new();
            committed_events = new();
            reference_model = new();
            agent = new(vif, observations, 1'b1);
            tracker = new(observations, committed_events);
            scoreboard = new(
                committed_events,
                reference_model,
                signature_address,
                signature_value,
                selector,
                image_sha256
            );
            passed = 1'b0;
        endfunction

        task run();
            bit timed_out = 1'b0;

            scoreboard.run_decoder_legality_checks();
            reference_model.load_program(tb_config.program_path);
            reference_model.load_platform_images(
                "dmem.hex", "vga_text.hex", "vga_font.hex"
            );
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
                    repeat (timeout_cycles) @(posedge vif.clk);
                    timed_out = 1'b1;
                    scoreboard.timeout_with_context(timeout_cycles);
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
