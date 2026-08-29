// Executes one unchanged hello-name image through physical PS/2 and UART input.

`timescale 1ns / 1ps

module tb_soc_software_hello_name
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    string active_selector;
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h4845_4c4f;

    soc_software_harness u_ps2_harness();
    soc_software_harness u_uart_harness();

    task automatic wait_for_ps2_stdio(
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit initialized;

        initialized = 1'b0;
        for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
            @(posedge u_ps2_harness.clk);
            if (u_ps2_harness.tb_if.rst === 1'b0 &&
                u_ps2_harness.uart_status_retire_count != 0) begin
                initialized = 1'b1;
                break;
            end
        end
        checks++;
        if (!initialized)
            u_ps2_harness.fail_oracle(
                active_selector, image_sha256, "ps2-stdio-polling",
                "software never reached the post-initialization input poll",
                errors
            );
    endtask

    task automatic wait_for_uart_stdio(
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit initialized;

        initialized = 1'b0;
        for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
            @(posedge u_uart_harness.clk);
            if (u_uart_harness.tb_if.rst === 1'b0 &&
                u_uart_harness.uart_status_retire_count != 0) begin
                initialized = 1'b1;
                break;
            end
        end
        checks++;
        if (!initialized)
            u_uart_harness.fail_oracle(
                active_selector, image_sha256, "uart-stdio-polling",
                "software never reached the post-initialization input poll",
                errors
            );
    endtask

    task automatic drive_ps2_name(
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        static logic [7:0] set2 [0:12] = '{
            8'h12, 8'h1c, 8'hf0, 8'h1c, 8'hf0, 8'h12,
            8'h23, 8'hf0, 8'h23, 8'h1c, 8'hf0, 8'h1c, 8'h5a
        };

        wait_for_ps2_stdio(
            image_sha256, timeout_cycles, checks, errors
        );
        if (errors != 0)
            return;
        for (int index = 0; index < 13; index++)
            u_ps2_harness.drive_ps2_frame(set2[index], 1'b0, 1'b0);
        checks += 13;
    endtask

    task automatic drive_uart_name(
        input string image_sha256,
        input int unsigned timeout_cycles,
        inout int unsigned checks,
        inout int unsigned errors
    );
        static logic [7:0] set2 [0:12] = '{
            8'h12, 8'h1c, 8'hf0, 8'h1c, 8'hf0, 8'h12,
            8'h23, 8'hf0, 8'h23, 8'h1c, 8'hf0, 8'h1c, 8'h5a
        };

        wait_for_uart_stdio(
            image_sha256, timeout_cycles, checks, errors
        );
        if (errors != 0)
            return;
        for (int index = 0; index < 13; index++)
            u_uart_harness.drive_uart_application_input_byte(
                active_selector, image_sha256, set2[index], checks, errors
            );
        checks++;
        if (u_uart_harness.uart_application_request_count != 13)
            u_uart_harness.fail_oracle(
                active_selector, image_sha256, "uart-input-request-count",
                $sformatf("expected=13 observed=%0d",
                          u_uart_harness.uart_application_request_count),
                errors
            );
        checks++;
        if (u_uart_harness.fpga_inputs.ps2_clk !== 1'b1 ||
            u_uart_harness.fpga_inputs.ps2_data !== 1'b1)
            u_uart_harness.fail_oracle(
                active_selector, image_sha256, "uart-keeps-ps2-idle",
                "UART input changed physical PS/2 pins", errors
            );
    endtask

    initial begin
        rv_cpu_tb_config ps2_config = new();
        rv_cpu_tb_config uart_config = new();
        soc_software_env ps2_env;
        soc_software_env uart_env;
        string image_sha256;
        int unsigned timeout_cycles;
        int unsigned image_checks = 0;
        int unsigned image_errors = 0;
        int unsigned ps2_input_checks = 0;
        int unsigned ps2_input_errors = 0;
        int unsigned uart_input_checks = 0;
        int unsigned uart_input_errors = 0;
        int unsigned oracle_checks = 0;
        int unsigned oracle_errors = 0;

        image_sha256 = "unreported";
        active_selector = "hello-name";
        timeout_cycles = 250000;
        void'($value$plusargs("IMAGE_SHA256=%s", image_sha256));
        void'($value$plusargs("SELECTOR=%s", active_selector));
        void'($value$plusargs("TIMEOUT_CYCLES=%d", timeout_cycles));

        u_ps2_harness.prepare_image(
            active_selector, image_sha256, image_checks, image_errors
        );
        u_uart_harness.prepare_image(
            active_selector, image_sha256, image_checks, image_errors
        );
        if (image_errors != 0) begin
            $display("SoC software TB summary: selector=%s errors=%0d",
                     active_selector, image_errors);
            $display("RESULT: FAIL");
            $fatal(1);
        end

        ps2_config.program_path = "imem.hex";
        uart_config.program_path = "imem.hex";
        ps2_env = new(
            u_ps2_harness.tb_if, ps2_config,
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            active_selector, image_sha256, timeout_cycles
        );
        uart_env = new(
            u_uart_harness.tb_if, uart_config,
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            active_selector, image_sha256, timeout_cycles
        );

        fork
            ps2_env.run();
            uart_env.run();
            drive_ps2_name(
                image_sha256, timeout_cycles,
                ps2_input_checks, ps2_input_errors
            );
            drive_uart_name(
                image_sha256, timeout_cycles,
                uart_input_checks, uart_input_errors
            );
        join

        u_ps2_harness.verify_imem_image(
            active_selector, image_sha256, image_checks, image_errors
        );
        u_uart_harness.verify_imem_image(
            active_selector, image_sha256, image_checks, image_errors
        );
        u_ps2_harness.halt_for_observation(
            active_selector, image_sha256, oracle_checks, oracle_errors
        );
        u_uart_harness.halt_for_observation(
            active_selector, image_sha256, oracle_checks, oracle_errors
        );

        u_ps2_harness.expect_debug_word(
            active_selector, image_sha256, "ps2-completion-signature",
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_uart_harness.expect_debug_word(
            active_selector, image_sha256, "uart-completion-signature",
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_ps2_harness.expect_text_string(
            active_selector, image_sha256, 0, 0, "What is your name? Ada",
            oracle_checks, oracle_errors
        );
        u_uart_harness.expect_text_string(
            active_selector, image_sha256, 0, 0, "What is your name? Ada",
            oracle_checks, oracle_errors
        );
        u_ps2_harness.expect_text_string(
            active_selector, image_sha256, 1, 0, "Hello Ada!",
            oracle_checks, oracle_errors
        );
        u_uart_harness.expect_text_string(
            active_selector, image_sha256, 1, 0, "Hello Ada!",
            oracle_checks, oracle_errors
        );

        $display("Hello-name input evidence: ps2=serialized-set2 uart=application-input-set2 expected_name=Ada expected_greeting=Hello_Ada");
        $display("SoC software TB summary: selector=%s image_sha256=%s ps2_retires=%0d uart_retires=%0d reference_checks=%0d image_load_checks=%0d input_checks=%0d oracle_checks=%0d errors=%0d",
                 active_selector, image_sha256,
                 ps2_env.scoreboard.checked_count,
                 uart_env.scoreboard.checked_count,
                 ps2_env.reference_model.observed_commits +
                    uart_env.reference_model.observed_commits,
                 image_checks, ps2_input_checks + uart_input_checks,
                 oracle_checks,
                 ps2_env.scoreboard.error_count +
                    uart_env.scoreboard.error_count + image_errors +
                    ps2_input_errors + uart_input_errors + oracle_errors);
        if (ps2_env.passed && uart_env.passed && image_errors == 0 &&
            ps2_input_errors == 0 && uart_input_errors == 0 &&
            oracle_errors == 0) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
