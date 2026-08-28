// Connected SoC test for live packetized UART input while the CPU keeps running.

`timescale 1ns / 1ps

module tb_soc_software_uart_application_input
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "uart-application-input";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h5541_494e;
    localparam logic [7:0] EXPECTED_INPUT = 8'ha5;
    localparam int MIN_RETIRES_BEFORE_INPUT = 16;
    localparam int MIN_RETIRES_DURING_INPUT = 16;
    localparam int MIN_RETIRES_AFTER_INPUT = 8;

    soc_software_harness u_harness();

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
        timeout_cycles = SOC_SOFTWARE_TIMEOUT_CYCLES;
        void'($value$plusargs("IMAGE_SHA256=%s", image_sha256));
        void'($value$plusargs("TIMEOUT_CYCLES=%d", timeout_cycles));

        u_harness.prepare_image(
            SELECTOR, image_sha256, image_checks, image_errors
        );
        if (image_errors != 0) begin
            $display("SoC software TB summary: selector=%s image_sha256=%s retires=0 reference_checks=0 image_load_checks=%0d input_checks=0 oracle_checks=0 errors=%0d",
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
        fork
            env.run();
            begin : drive_live_uart_input
                bit polling_seen;
                bit rx_data_seen;
                int unsigned retires_before_input;
                int unsigned retires_during_before;
                int unsigned retires_after_input;

                polling_seen = 1'b0;
                for (int cycle = 0; cycle < timeout_cycles; cycle++) begin
                    @(posedge u_harness.clk);
                    #1;
                    if (u_harness.tb_if.run_phase &&
                        (u_harness.uart_status_retire_count != 0) &&
                        (u_harness.retire_count >= MIN_RETIRES_BEFORE_INPUT)) begin
                        polling_seen = 1'b1;
                        break;
                    end
                end
                input_checks++;
                if (!polling_seen)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "retirement-before-input",
                        "CPU did not retire a UART status poll before host input",
                        input_errors
                    );

                retires_before_input = u_harness.retire_count;
                retires_during_before =
                    u_harness.retire_count_during_uart_transaction;
                u_harness.drive_uart_application_input_byte(
                    SELECTOR, image_sha256, EXPECTED_INPUT,
                    input_checks, input_errors
                );

                input_checks++;
                if ((u_harness.retire_count_during_uart_transaction -
                     retires_during_before) < MIN_RETIRES_DURING_INPUT)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "retirement-during-input",
                        $sformatf("minimum=%0d observed=%0d",
                                  MIN_RETIRES_DURING_INPUT,
                                  u_harness.retire_count_during_uart_transaction -
                                  retires_during_before),
                        input_errors
                    );
                input_checks++;
                if (u_harness.retire_count <= retires_before_input)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "cpu-progress-during-input",
                        "retire count did not advance during UART transaction",
                        input_errors
                    );

                rx_data_seen = u_harness.uart_rx_data_retire_count != 0;
                for (int cycle = 0;
                     !rx_data_seen && cycle < timeout_cycles;
                     cycle++) begin
                    @(posedge u_harness.clk);
                    #1;
                    rx_data_seen = u_harness.uart_rx_data_retire_count != 0;
                end
                input_checks++;
                if (!rx_data_seen)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "uart-rx-data-retire",
                        "CPU never retired the UART RX_DATA MMIO read",
                        input_errors
                    );
                input_checks++;
                if (u_harness.uart_rx_data_retired !== EXPECTED_INPUT ||
                    u_harness.uart_rx_data_retired_byte_en !== MEM_BYTE_EN_WORD)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "uart-rx-data-value",
                        $sformatf("expected=0x%02x/0x%x observed=0x%02x/0x%x",
                                  EXPECTED_INPUT, MEM_BYTE_EN_WORD,
                                  u_harness.uart_rx_data_retired,
                                  u_harness.uart_rx_data_retired_byte_en),
                        input_errors
                    );
                input_checks++;
                if (u_harness.uart_rx_data_retire_count != 1)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "uart-rx-data-atomicity",
                        $sformatf("expected one retired pop, observed=%0d",
                                  u_harness.uart_rx_data_retire_count),
                        input_errors
                    );

                input_checks++;
                if (u_harness.uart_application_request_count != 1)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "application-request-count",
                        $sformatf("expected=1 observed=%0d",
                                  u_harness.uart_application_request_count),
                        input_errors
                    );
                input_checks++;
                if (u_harness.uart_debug_request_count != 0 ||
                    u_harness.uart_mmio_request_count != 0 ||
                    u_harness.uart_debug_memory_request_count != 0)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "application-backend-isolation",
                        $sformatf("debug=%0d mmio=%0d debug_memory=%0d",
                                  u_harness.uart_debug_request_count,
                                  u_harness.uart_mmio_request_count,
                                  u_harness.uart_debug_memory_request_count),
                        input_errors
                    );
                input_checks++;
                if (u_harness.uart_debug_halt_cycle_count != 0 ||
                    u_harness.uart_debug_pc_reset_count != 0 ||
                    u_harness.cpu_halt_during_uart_transaction_count != 0)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "application-control-isolation",
                        $sformatf("halt=%0d reset_pc=%0d cpu_halt_during=%0d",
                                  u_harness.uart_debug_halt_cycle_count,
                                  u_harness.uart_debug_pc_reset_count,
                                  u_harness.cpu_halt_during_uart_transaction_count),
                        input_errors
                    );
                input_checks++;
                if (u_harness.uart_crc_error_count != 0 ||
                    u_harness.uart_frame_error_count != 0)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "uart-packet-integrity",
                        $sformatf("crc_errors=%0d frame_errors=%0d",
                                  u_harness.uart_crc_error_count,
                                  u_harness.uart_frame_error_count),
                        input_errors
                    );

                retires_after_input = u_harness.retire_count;
                repeat (64) @(posedge u_harness.clk);
                #1;
                input_checks++;
                if ((u_harness.retire_count - retires_after_input) <
                    MIN_RETIRES_AFTER_INPUT)
                    u_harness.fail_oracle(
                        SELECTOR, image_sha256, "retirement-after-input",
                        $sformatf("minimum=%0d observed=%0d",
                                  MIN_RETIRES_AFTER_INPUT,
                                  u_harness.retire_count - retires_after_input),
                        input_errors
                    );
            end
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

        $display("SoC software TB summary: selector=%s image_sha256=%s retires=%0d reference_checks=%0d image_load_checks=%0d input_checks=%0d oracle_checks=%0d errors=%0d",
                 SELECTOR, image_sha256, env.scoreboard.checked_count,
                 env.reference_model.observed_commits, image_checks,
                 input_checks, oracle_checks,
                 env.scoreboard.error_count + image_errors + input_errors +
                 oracle_errors);
        $display("UART application-input evidence: retires_total=%0d retires_during=%0d status_reads=%0d rx_data_reads=%0d app_requests=%0d debug_requests=%0d debug_memory_requests=%0d halt_cycles=%0d reset_pc_cycles=%0d",
                 u_harness.retire_count,
                 u_harness.retire_count_during_uart_transaction,
                 u_harness.uart_status_retire_count,
                 u_harness.uart_rx_data_retire_count,
                 u_harness.uart_application_request_count,
                 u_harness.uart_debug_request_count,
                 u_harness.uart_debug_memory_request_count,
                 u_harness.uart_debug_halt_cycle_count,
                 u_harness.uart_debug_pc_reset_count);
        if (env.passed && image_errors == 0 && input_errors == 0 &&
            oracle_errors == 0) begin
            $display("RESULT: PASS");
            $finish;
        end
        $display("RESULT: FAIL");
        $fatal(1);
    end
endmodule
