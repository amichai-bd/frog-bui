// Software-driven SoC integration test for the c-smoke platform self-check.

`timescale 1ns / 1ps

module tb_soc_software_c_smoke
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "c-smoke";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h4652_4f47;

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

        u_harness.fpga_inputs.joystick_x = 12'ha5a;
        u_harness.fpga_inputs.joystick_y = 12'h5a5;
        u_harness.fpga_inputs.joystick_pressed = 1'b1;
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
        u_harness.expect_host_word(
            SELECTOR, image_sha256, "completion-signature",
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        // CPU-executed public C accessors must echo both complete raw samples.
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-x-low",
            FROG_MMIO_BASE_ADDR + MMIO_HEX1_OFFSET, 32'h5a,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-x-high",
            FROG_MMIO_BASE_ADDR + MMIO_HEX2_OFFSET, 32'ha,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-y-low",
            FROG_MMIO_BASE_ADDR + MMIO_HEX3_OFFSET, 32'ha5,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-y-high",
            FROG_MMIO_BASE_ADDR + MMIO_HEX4_OFFSET, 32'h5,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-host-x",
            FROG_MMIO_BASE_ADDR + MMIO_JOYSTICK_X_OFFSET, 32'ha5a,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-host-y",
            FROG_MMIO_BASE_ADDR + MMIO_JOYSTICK_Y_OFFSET, 32'h5a5,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_byte(SELECTOR, image_sha256, "joystick-host-x-byte1",
            FROG_MMIO_BASE_ADDR + MMIO_JOYSTICK_X_OFFSET + 1, 8'ha,
            oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-button-api",
            FROG_MMIO_BASE_ADDR + MMIO_HEX5_OFFSET, 1,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-button-pressed",
            FROG_MMIO_BASE_ADDR + MMIO_JOYSTICK_STATUS_OFFSET, 1,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_host_byte(SELECTOR, image_sha256, "joystick-button-reserved-byte",
            FROG_MMIO_BASE_ADDR + MMIO_JOYSTICK_STATUS_OFFSET + 1, 0,
            oracle_checks, oracle_errors);
        u_harness.fpga_inputs.joystick_pressed = 1'b0;
        u_harness.expect_host_word(SELECTOR, image_sha256, "joystick-button-released",
            FROG_MMIO_BASE_ADDR + MMIO_JOYSTICK_STATUS_OFFSET, 0,
            '1, oracle_checks, oracle_errors);
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 6, 1, "=0",
            oracle_checks, oracle_errors
        );
        u_harness.expect_host_byte(
            SELECTOR, image_sha256, "vga-final-cell-clipped-safe",
            FROG_VGA_TEXT_BASE_ADDR + FROG_VGA_TEXT_ROWS *
                FROG_VGA_TEXT_COLS - 1,
            8'h20, oracle_checks, oracle_errors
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
