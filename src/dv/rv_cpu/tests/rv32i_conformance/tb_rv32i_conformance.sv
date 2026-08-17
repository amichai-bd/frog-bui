// Generic executable harness for one focused RV32I conformance program.

`timescale 1ns / 1ps

module tb_rv32i_conformance
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    soc_software_harness u_harness();

    initial begin
        rv_cpu_tb_config tb_config;
        soc_software_env env;
        string selector;
        string image_sha256;
        int unsigned timeout_cycles;
        int unsigned expected_signature;
        int unsigned expected_traps;
        int unsigned image_checks;
        int unsigned image_errors;
        int unsigned oracle_checks;
        int unsigned oracle_errors;

        tb_config = new();
        image_checks = 0;
        image_errors = 0;
        oracle_checks = 0;
        oracle_errors = 0;
        selector = "missing-selector";
        image_sha256 = "unreported";
        timeout_cycles = SOC_SOFTWARE_TIMEOUT_CYCLES;
        expected_signature = 0;
        expected_traps = 0;
        if (!$value$plusargs("SELECTOR=%s", selector))
            $fatal(1, "SELECTOR plusarg is required");
        if (!$value$plusargs("EXPECTED_SIGNATURE=%h", expected_signature))
            $fatal(1, "EXPECTED_SIGNATURE plusarg is required");
        void'($value$plusargs("EXPECTED_TRAPS=%d", expected_traps));
        void'($value$plusargs("IMAGE_SHA256=%s", image_sha256));
        void'($value$plusargs("TIMEOUT_CYCLES=%d", timeout_cycles));

        u_harness.prepare_image(
            selector, image_sha256, image_checks, image_errors
        );
        if (image_errors != 0) begin
            $display("RV32I conformance summary: selector=%s image_sha256=%s retires=0 reference_checks=0 traps=0 expected_traps=%0d image_load_checks=%0d oracle_checks=0 errors=%0d",
                     selector, image_sha256, expected_traps,
                     image_checks, image_errors);
            $display("RESULT: FAIL");
            $fatal(1);
        end

        tb_config.program_path = "imem.hex";
        env = new(
            u_harness.tb_if,
            tb_config,
            FROG_DMEM_BASE_ADDR,
            expected_signature,
            selector,
            image_sha256,
            timeout_cycles
        );
        env.run();
        u_harness.verify_imem_image(
            selector, image_sha256, image_checks, image_errors
        );
        u_harness.halt_for_observation(
            selector, image_sha256, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            selector, image_sha256, "completion-signature",
            FROG_DMEM_BASE_ADDR, expected_signature, 32'hffff_ffff,
            oracle_checks, oracle_errors
        );
        u_harness.check_word_value(
            selector, image_sha256, "exact-trap-count",
            env.scoreboard.trap_count, expected_traps,
            oracle_checks, oracle_errors
        );

        $display("RV32I conformance summary: selector=%s image_sha256=%s retires=%0d reference_checks=%0d traps=%0d expected_traps=%0d image_load_checks=%0d oracle_checks=%0d errors=%0d",
                 selector, image_sha256, env.scoreboard.checked_count,
                 env.reference_model.observed_commits,
                 env.scoreboard.trap_count, expected_traps,
                 image_checks, oracle_checks,
                 env.scoreboard.error_count + image_errors + oracle_errors);
        if (env.passed && image_errors == 0 && oracle_errors == 0 &&
            env.scoreboard.trap_count == expected_traps) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
