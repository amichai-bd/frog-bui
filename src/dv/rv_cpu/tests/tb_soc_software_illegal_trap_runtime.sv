// Software-driven SoC integration test for illegal traps and mret recovery.

`timescale 1ns / 1ps

module tb_soc_software_illegal_trap_runtime
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "illegal-trap-runtime";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h5452_4150;

    soc_software_harness u_harness();

    initial begin
        rv_cpu_tb_config tb_config = new();
        soc_software_env env;
        string image_sha256;
        int unsigned timeout_cycles;
        int unsigned image_checks = 0;
        int unsigned image_errors = 0;
        int unsigned oracle_checks = 0;
        int unsigned oracle_errors = 0;

        image_sha256 = "unreported";
        timeout_cycles = SOC_SOFTWARE_TIMEOUT_CYCLES;
        void'($value$plusargs("IMAGE_SHA256=%s", image_sha256));
        void'($value$plusargs("TIMEOUT_CYCLES=%d", timeout_cycles));

        u_harness.prepare_image(
            SELECTOR, image_sha256, image_checks, image_errors
        );
        if (image_errors != 0) begin
            $display("SoC software TB summary: selector=%s image_sha256=%s retires=0 reference_checks=0 image_load_checks=%0d oracle_checks=0 errors=%0d",
                     SELECTOR, image_sha256, image_checks, image_errors);
            $display("RESULT: FAIL");
            $fatal(1);
        end

        tb_config.program_path = "imem.hex";
        env = new(
            u_harness.tb_if,
            tb_config,
            EXPECTED_SIGNATURE_ADDRESS,
            EXPECTED_SIGNATURE_VALUE,
            SELECTOR,
            image_sha256,
            timeout_cycles
        );
        env.run();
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
        u_harness.check_word_value(
            SELECTOR, image_sha256, "ledr-register",
            u_harness.mmio_regs.ledr, 32'h0000_0003,
            oracle_checks, oracle_errors
        );
        u_harness.check_word_value(
            SELECTOR, image_sha256, "ledr-output",
            {22'b0, u_harness.fpga_outputs.ledr}, 32'h0000_0003,
            oracle_checks, oracle_errors
        );
        u_harness.check_word_value(
            SELECTOR, image_sha256, "exactly-three-trap-retires",
            env.scoreboard.trap_count, 32'd3,
            oracle_checks, oracle_errors
        );

        $display("SoC software TB summary: selector=%s image_sha256=%s retires=%0d reference_checks=%0d image_load_checks=%0d oracle_checks=%0d errors=%0d",
                 SELECTOR, image_sha256, env.scoreboard.checked_count,
                 env.reference_model.observed_commits, image_checks,
                 oracle_checks,
                 env.scoreboard.error_count + image_errors + oracle_errors);
        if (env.passed && image_errors == 0 && oracle_errors == 0) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
