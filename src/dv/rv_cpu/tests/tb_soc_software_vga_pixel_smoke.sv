// Executable SoC integration test for the VGA text/custom-glyph demo.

`timescale 1ns / 1ps

module tb_soc_software_vga_pixel_smoke
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "vga-pixel-smoke";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h5647_4150;

    soc_software_harness u_harness();

    initial begin
        rv_cpu_tb_config tb_config = new();
        soc_software_env env;
        string image_sha256;
        int unsigned timeout_cycles;
        int unsigned image_checks = 0;
        int unsigned image_errors = 0;
        int unsigned memory_checks = 0;
        int unsigned memory_errors = 0;
        int unsigned pixel_checks = 0;
        int unsigned pixel_errors = 0;
        int unsigned sync_checks = 0;
        int unsigned sync_errors = 0;
        int unsigned status_checks = 0;
        int unsigned status_errors = 0;

        image_sha256 = "unreported";
        timeout_cycles = SOC_SOFTWARE_TIMEOUT_CYCLES;
        void'($value$plusargs("IMAGE_SHA256=%s", image_sha256));
        void'($value$plusargs("TIMEOUT_CYCLES=%d", timeout_cycles));

        u_harness.prepare_image(
            SELECTOR, image_sha256, image_checks, image_errors
        );
        if (image_errors != 0) begin
            $display("SoC software TB summary: selector=%s image_sha256=%s retires=0 reference_checks=0 image_load_checks=%0d memory_checks=0 pixel_checks=0 sync_checks=0 status_checks=0 errors=%0d",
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
            SELECTOR, image_sha256, memory_checks, memory_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "completion-signature",
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            32'hffff_ffff, memory_checks, memory_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 0, 0, "FROG VGA PIXEL SMOKE",
            memory_checks, memory_errors
        );
        u_harness.expect_debug_byte(
            SELECTOR, image_sha256, "vga-custom-glyph-cell",
            FROG_VGA_TEXT_BASE_ADDR + 2 * FROG_VGA_TEXT_COLS,
            8'h01, memory_checks, memory_errors
        );
        u_harness.expect_font_row(
            SELECTOR, image_sha256, 8'h01, 0, 8'hff,
            memory_checks, memory_errors
        );
        u_harness.expect_font_row(
            SELECTOR, image_sha256, 8'h01, 1, 8'h81,
            memory_checks, memory_errors
        );
        u_harness.expect_font_row(
            SELECTOR, image_sha256, 8'h01, 2, 8'hbd,
            memory_checks, memory_errors
        );
        u_harness.expect_font_row(
            SELECTOR, image_sha256, 8'h01, 3, 8'ha5,
            memory_checks, memory_errors
        );
        u_harness.expect_font_row(
            SELECTOR, image_sha256, 8'h01, 7, 8'hff,
            memory_checks, memory_errors
        );
        u_harness.expect_font_row(
            SELECTOR, image_sha256, 8'h01, 15, 8'hff,
            memory_checks, memory_errors
        );
        u_harness.check_word_value(
            SELECTOR, image_sha256, "vga-global-color",
            u_harness.mmio_regs.vga_text_color, 32'h0000_00f1,
            memory_checks, memory_errors
        );

        fork
            u_harness.expect_vga_pixels(
                SELECTOR, image_sha256, pixel_checks, pixel_errors
            );
            u_harness.expect_vga_sync_and_blanking(
                SELECTOR, image_sha256, sync_checks, sync_errors
            );
            u_harness.expect_cpu_vga_status(
                SELECTOR, image_sha256, status_checks, status_errors
            );
        join

        $display("SoC software TB summary: selector=%s image_sha256=%s retires=%0d reference_checks=%0d image_load_checks=%0d memory_checks=%0d pixel_checks=%0d sync_checks=%0d status_checks=%0d errors=%0d",
                 SELECTOR, image_sha256, env.scoreboard.checked_count,
                 env.reference_model.observed_commits, image_checks,
                 memory_checks, pixel_checks, sync_checks, status_checks,
                 env.scoreboard.error_count + image_errors + memory_errors +
                 pixel_errors + sync_errors + status_errors);
        if (env.passed && image_errors == 0 && memory_errors == 0 &&
            pixel_errors == 0 && sync_errors == 0 && status_errors == 0) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
