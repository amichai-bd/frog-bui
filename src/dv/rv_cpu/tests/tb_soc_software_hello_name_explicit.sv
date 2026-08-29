// Loads the explicit hello-name image and types "Ada" at the public PS/2 pins.

`timescale 1ns / 1ps

module tb_soc_software_hello_name_explicit
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "hello-name-explicit";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h4845_4c4f;

    soc_software_harness u_harness();

    task automatic drive_name(
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit enabled;

        enabled = 1'b0;
        for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
            @(posedge u_harness.clk);
            if (u_harness.tb_if.rst === 1'b0 &&
                u_harness.mmio_regs.ps2_enable === 1'b1) begin
                enabled = 1'b1;
                break;
            end
        end
        checks++;
        if (!enabled) begin
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "ps2-enable",
                "software never enabled PS/2 reception", errors
            );
            return;
        end

        // Shift+A, releases, d, release, a, release, Enter -> "Ada".
        u_harness.drive_ps2_frame(8'h12, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h1c, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'hf0, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h1c, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'hf0, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h12, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h23, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'hf0, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h23, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h1c, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'hf0, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h1c, 1'b0, 1'b0);
        u_harness.drive_ps2_frame(8'h5a, 1'b0, 1'b0);
        checks += 13;
    endtask

    initial begin
        rv_cpu_tb_config tb_config = new();
        soc_software_env env;
        string image_sha256;
        int unsigned timeout_cycles;
        int unsigned image_checks = 0;
        int unsigned image_errors = 0;
        int unsigned input_checks = 0;
        int unsigned input_errors = 0;
        int unsigned oracle_checks = 0;
        int unsigned oracle_errors = 0;

        image_sha256 = "unreported";
        timeout_cycles = 150000;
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
            drive_name(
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
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 0, 0, "What is your name? ",
            oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 1, 0, "Hello Ada!",
            oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "ps2-final-control",
            FROG_MMIO_BASE_ADDR + MMIO_PS2_CONTROL_OFFSET,
            32'h0, MMIO_PS2_CONTROL_RD_MASK, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "ps2-final-status",
            FROG_MMIO_BASE_ADDR + MMIO_PS2_STATUS_OFFSET,
            32'h2, MMIO_PS2_STATUS_RD_MASK, oracle_checks, oracle_errors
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
