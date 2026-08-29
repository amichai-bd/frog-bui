// Local executable SoC test for the polling-only PS/2 scanf experiment.

`timescale 1ns / 1ps

module tb_soc_software_ps2_scanf
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "ps2-scanf";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h5053_3253;

    soc_software_harness u_harness();

    task automatic wait_ps2_enable(
        input logic expected,
        input string label_name,
        input int unsigned timeout_cycles,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit observed;

        observed = 1'b0;
        for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
            @(posedge u_harness.clk);
            if (u_harness.tb_if.rst === 1'b0 &&
                u_harness.mmio_regs.ps2_enable === expected) begin
                observed = 1'b1;
                break;
            end
        end
        checks++;
        if (!observed)
            u_harness.fail_oracle(
                SELECTOR, image_sha256, label_name,
                $sformatf("PS/2 enable never became %0b", expected), errors
            );
    endtask

    task automatic frame(
        input logic [7:0] scan_code,
        input logic parity_error,
        input logic frame_error,
        inout int unsigned checks
    );
        u_harness.drive_ps2_frame(scan_code, parity_error, frame_error);
        checks++;
    endtask

    task automatic wait_fifo_empty(
        input int unsigned timeout_cycles,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit observed;

        observed = 1'b0;
        u_harness.wait_ps2_fifo_empty(timeout_cycles, observed);
        checks++;
        if (!observed)
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "overflow-drain",
                "software did not drain the full FIFO", errors
            );
    endtask

    task automatic finish_session(
        input int unsigned timeout_cycles,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        wait_ps2_enable(
            1'b0, "session-disabled", timeout_cycles, image_sha256,
            checks, errors
        );
    endtask

    task automatic start_session(
        input int unsigned timeout_cycles,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        wait_ps2_enable(
            1'b1, "session-enabled", timeout_cycles, image_sha256,
            checks, errors
        );
    endtask

    task automatic drive_sessions(
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        wait (u_harness.tb_if.rst === 1'b0);

        // Receiver-disabled input must never reach the FIFO.
        frame(8'h46, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        u_harness.fpga_inputs.sw[0] = 1'b1;

        $display("PS2 session 1: ordinary numeric scan");
        // 1: ordinary scanf("%d") -> 123.
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h16, 1'b0, 1'b0, checks);
        frame(8'h1e, 1'b0, 1'b0, checks);
        frame(8'h26, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 session 2: numeric Backspace editing");
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h16, 1'b0, 1'b0, checks);
        frame(8'h1e, 1'b0, 1'b0, checks);
        frame(8'h66, 1'b0, 1'b0, checks);
        frame(8'h26, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 session 3: translated line editing");
        // 2: Shift/release, Caps Lock, Shift+Caps, Backspace -> "AAB".
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h12, 1'b0, 1'b0, checks);
        frame(8'h1c, 1'b0, 1'b0, checks);
        frame(8'hf0, 1'b0, 1'b0, checks);
        frame(8'h1c, 1'b0, 1'b0, checks);
        frame(8'hf0, 1'b0, 1'b0, checks);
        frame(8'h12, 1'b0, 1'b0, checks);
        frame(8'h58, 1'b0, 1'b0, checks);
        frame(8'h1c, 1'b0, 1'b0, checks);
        frame(8'h12, 1'b0, 1'b0, checks);
        frame(8'h1c, 1'b0, 1'b0, checks);
        frame(8'hf0, 1'b0, 1'b0, checks);
        frame(8'h12, 1'b0, 1'b0, checks);
        frame(8'h66, 1'b0, 1'b0, checks);
        frame(8'h32, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 sessions 4-5: translation-state reset");
        // 3 and 4: an unmatched Shift cannot leak into the next session.
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h12, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h45, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 sessions 6-7: parity recovery");
        // 5 and 6: parity invalidates one line; the next session reads 42.
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h16, 1'b0, 1'b0, checks);
        frame(8'h1e, 1'b1, 1'b0, checks);
        frame(8'h26, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h16, 1'b0, 1'b0, checks);
        frame(8'h1e, 1'b0, 1'b0, checks);
        frame(8'h26, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 sessions 8-9: frame recovery");
        // 7 and 8: frame error invalidates one line; restart reads 81.
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h16, 1'b0, 1'b0, checks);
        frame(8'h1e, 1'b0, 1'b1, checks);
        frame(8'h26, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h3e, 1'b0, 1'b0, checks);
        frame(8'h16, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 session 10: FIFO overflow recovery");
        // 9: hold software, overfill the 8-entry FIFO, then terminate the line.
        start_session(timeout_cycles, image_sha256, checks, errors);
        repeat (9) frame(8'h16, 1'b0, 1'b0, checks);
        u_harness.fpga_inputs.sw[1] = 1'b1;
        wait_fifo_empty(
            timeout_cycles, image_sha256, checks, errors
        );
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 session 11: clean restart after overflow");
        // 10: begin clears overflow diagnostics; restart reads 64.
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h36, 1'b0, 1'b0, checks);
        frame(8'h25, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);

        $display("PS2 sessions 12-13: stale FIFO lifecycle");
        // 11 and 12: end preserves pending FIFO; next begin clears it.
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h2e, 1'b0, 1'b0, checks);
        frame(8'h36, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        u_harness.fpga_inputs.sw[2] = 1'b1;
        finish_session(timeout_cycles, image_sha256, checks, errors);
        start_session(timeout_cycles, image_sha256, checks, errors);
        frame(8'h3d, 1'b0, 1'b0, checks);
        frame(8'h5a, 1'b0, 1'b0, checks);
        finish_session(timeout_cycles, image_sha256, checks, errors);
    endtask

    initial begin
        rv_cpu_tb_config tb_config = new();
        soc_software_env env;
        string image_sha256 = "unreported";
        int unsigned timeout_cycles = 150000;
        int unsigned image_checks = 0;
        int unsigned image_errors = 0;
        int unsigned input_checks = 0;
        int unsigned input_errors = 0;
        int unsigned oracle_checks = 0;
        int unsigned oracle_errors = 0;

        void'($value$plusargs("IMAGE_SHA256=%s", image_sha256));
        void'($value$plusargs("TIMEOUT_CYCLES=%d", timeout_cycles));
        u_harness.prepare_image(
            SELECTOR, image_sha256, image_checks, image_errors
        );
        if (image_errors != 0) begin
            $display("SoC software TB summary: selector=%s errors=%0d",
                     SELECTOR, image_errors);
            $display("RESULT: FAIL");
            $fatal(1);
        end

        tb_config.program_path = "imem.hex";
        env = new(
            u_harness.tb_if, tb_config,
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            SELECTOR, image_sha256, timeout_cycles
        );
        fork
            env.run();
            drive_sessions(
                image_sha256, timeout_cycles, input_checks, input_errors
            );
        join

        u_harness.verify_imem_image(
            SELECTOR, image_sha256, image_checks, image_errors
        );
        u_harness.halt_for_observation(
            SELECTOR, image_sha256, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "completion-signature",
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "first-scan-assignments",
            EXPECTED_SIGNATURE_ADDRESS + 32'd4, 32'd1,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "first-scan-value",
            EXPECTED_SIGNATURE_ADDRESS + 32'd8, 32'd123,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "software-error-count",
            EXPECTED_SIGNATURE_ADDRESS + 32'd12, 32'd0,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "ps2-final-control",
            FROG_MMIO_BASE_ADDR + MMIO_PS2_CONTROL_OFFSET,
            32'h0, MMIO_PS2_CONTROL_RD_MASK, oracle_checks, oracle_errors
        );

        $display("SoC software TB summary: selector=%s image_sha256=%s retires=%0d reference_checks=%0d image_load_checks=%0d input_checks=%0d oracle_checks=%0d errors=%0d",
                 SELECTOR, image_sha256, env.scoreboard.checked_count,
                 env.reference_model.observed_commits, image_checks,
                 input_checks, oracle_checks,
                 env.scoreboard.error_count + image_errors + input_errors +
                 oracle_errors);
        if (env.passed && image_errors == 0 && input_errors == 0 &&
            oracle_errors == 0) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
