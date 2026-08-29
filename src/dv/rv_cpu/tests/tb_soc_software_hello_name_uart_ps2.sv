// Runs the unchanged explicit PS/2 program with Set-2 bytes injected by UART.

`timescale 1ns / 1ps

module tb_soc_software_hello_name_uart_ps2
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "hello-name-uart-ps2";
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

        // Exact packets emitted by host `ps2-type Ada --enter`.
        u_harness.drive_uart_ps2_input(
            SELECTOR, image_sha256, 32'h1cf0_1c12, 4'hf, 8'h00,
            checks, errors
        );
        u_harness.drive_uart_ps2_input(
            SELECTOR, image_sha256, 32'hf023_12f0, 4'hf, 8'h01,
            checks, errors
        );
        u_harness.drive_uart_ps2_input(
            SELECTOR, image_sha256, 32'h1cf0_1c23, 4'hf, 8'h02,
            checks, errors
        );
        u_harness.drive_uart_ps2_input(
            SELECTOR, image_sha256, 32'h005a_f05a, 4'h7, 8'h03,
            checks, errors
        );

        checks++;
        if ((u_harness.fpga_inputs.ps2_clk !== 1'b1) ||
            (u_harness.fpga_inputs.ps2_data !== 1'b1))
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "physical-ps2-idle",
                "physical PS/2 pins changed during UART injection", errors
            );
        checks++;
        if (u_harness.uart_ps2_input_request_count != 4)
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "uart-ps2-request-count",
                $sformatf("expected=4 observed=%0d",
                          u_harness.uart_ps2_input_request_count), errors
            );
        checks++;
        if ((u_harness.uart_application_request_count != 0) ||
            (u_harness.uart_debug_request_count != 0))
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "uart-route-isolation",
                "PS/2 packets reached another UART backend", errors
            );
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
        // scanf stops at Enter make; its F0 5A release remains queued.
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "ps2-enter-break-prefix",
            FROG_MMIO_BASE_ADDR + MMIO_PS2_DATA_OFFSET,
            32'hf0, MMIO_PS2_DATA_RD_MASK, oracle_checks, oracle_errors
        );
        u_harness.expect_debug_word(
            SELECTOR, image_sha256, "ps2-enter-break-code",
            FROG_MMIO_BASE_ADDR + MMIO_PS2_DATA_OFFSET,
            32'h5a, MMIO_PS2_DATA_RD_MASK, oracle_checks, oracle_errors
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
