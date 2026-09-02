// Deterministic SoC integration test for UART-controlled Tetris and VGA state.

`timescale 1ns / 1ps

module tb_soc_software_tetris_game
    import rv_pkg::*;
    import rv_cpu_tb_pkg::*;
    import soc_software_tb_pkg::*;
();
    localparam string SELECTOR = "tetris-game";
    localparam logic [31:0] EXPECTED_SIGNATURE_ADDRESS = FROG_DMEM_BASE_ADDR;
    localparam logic [31:0] EXPECTED_SIGNATURE_VALUE = 32'h5445_5452;
    localparam int unsigned TETRIS_STAGE_TIMEOUT_CYCLES = 100000;
    localparam logic [7:0] SET2_BREAK = 8'hf0;
    localparam logic [7:0] SET2_A = 8'h1c;
    localparam logic [7:0] SET2_D = 8'h23;
    localparam logic [7:0] SET2_SPACE = 8'h29;
    localparam logic [7:0] SET2_ENTER = 8'h5a;

    soc_software_harness u_harness();

    task automatic wait_input_drained(
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        bit input_drained = 1'b0;

        for (int cycle = 0;
             cycle < TETRIS_STAGE_TIMEOUT_CYCLES;
             ++cycle) begin
            @(posedge u_harness.clk);
            #1;
            if (u_harness.u_rv_memory_subsystem.application_input_status.count ==
                0) begin
                input_drained = 1'b1;
                break;
            end
        end
        checks++;
        if (!input_drained)
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "uart-application-consumption",
                "target did not consume the acknowledged Set-2 event",
                errors
            );
    endtask

    task automatic send_key(
        input logic [7:0] scan_code,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        u_harness.drive_uart_application_input_byte(
            SELECTOR, image_sha256, scan_code, checks, errors
        );
        wait_input_drained(image_sha256, checks, errors);
    endtask

    task automatic send_release(
        input logic [7:0] scan_code,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        u_harness.drive_uart_application_input_event(
            SELECTOR, image_sha256,
            {16'h0000, scan_code, SET2_BREAK}, 4'b0011,
            checks, errors
        );
        wait_input_drained(image_sha256, checks, errors);
    endtask

    task automatic place_opening_o(
        input logic [7:0] move_scan_code,
        input int unsigned move_count,
        input int unsigned score_column,
        input logic [7:0] expected_score_digit,
        input string image_sha256,
        inout int unsigned checks,
        inout int unsigned errors
    );
        for (int unsigned move = 0; move < move_count; ++move)
            send_key(move_scan_code, image_sha256, checks, errors);
        send_key(SET2_SPACE, image_sha256, checks, errors);
        u_harness.wait_for_text_byte(
            SELECTOR, image_sha256, 2, score_column, expected_score_digit,
            TETRIS_STAGE_TIMEOUT_CYCLES, checks, errors
        );
        send_release(SET2_SPACE, image_sha256, checks, errors);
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
        int unsigned retires_before_input;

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
        env.run();
        u_harness.verify_imem_image(
            SELECTOR, image_sha256, image_checks, image_errors
        );
        retires_before_input = u_harness.retire_count;

        u_harness.wait_for_text_byte(
            SELECTOR, image_sha256, 12, 15, "R",
            TETRIS_STAGE_TIMEOUT_CYCLES, oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 2, 14, "000000",
            oracle_checks, oracle_errors
        );
        send_key(SET2_ENTER, image_sha256, input_checks, input_errors);
        u_harness.wait_for_text_byte(
            SELECTOR, image_sha256, 11, 38, "R",
            TETRIS_STAGE_TIMEOUT_CYCLES, oracle_checks, oracle_errors
        );

        // Horizontal movement and hard drop precede every lock. Exact +4
        // transitions prove these input actions do not add their own points;
        // hosted execution separately covers rotation and soft drop at zero.
        place_opening_o(SET2_A, 4, 19, "4", image_sha256,
                        input_checks, input_errors);
        u_harness.expect_host_byte(
            SELECTOR, image_sha256, "far-left-locked-block-row20-column9",
            FROG_VGA_TEXT_BASE_ADDR + 20 * FROG_VGA_TEXT_COLS + 9,
            8'h01, oracle_checks, oracle_errors
        );
        u_harness.expect_host_byte(
            SELECTOR, image_sha256, "far-left-locked-block-row20-column10",
            FROG_VGA_TEXT_BASE_ADDR + 20 * FROG_VGA_TEXT_COLS + 10,
            8'h02, oracle_checks, oracle_errors
        );
        place_opening_o(SET2_A, 2, 19, "8", image_sha256,
                        input_checks, input_errors);
        place_opening_o(SET2_A, 0, 19, "2", image_sha256,
                        input_checks, input_errors);
        place_opening_o(SET2_D, 2, 19, "6", image_sha256,
                        input_checks, input_errors);
        place_opening_o(SET2_D, 4, 18, "2", image_sha256,
                        input_checks, input_errors);
        u_harness.wait_for_text_byte(
            SELECTOR, image_sha256, 2, 19, "0",
            TETRIS_STAGE_TIMEOUT_CYCLES, oracle_checks, oracle_errors
        );
        // The preview is rendered after the HUD, so this also waits for the
        // completed post-clear frame rather than sampling a partial repaint.
        u_harness.wait_for_text_byte(
            SELECTOR, image_sha256, 5, 40, 8'h01,
            TETRIS_STAGE_TIMEOUT_CYCLES, oracle_checks, oracle_errors
        );

        if (u_harness.retire_count <= retires_before_input) begin
            u_harness.fail_oracle(
                SELECTOR, image_sha256, "cpu-progress-during-input",
                "CPU retirement did not advance after UART input",
                oracle_errors
            );
        end else begin
            oracle_checks++;
        end

        u_harness.expect_host_word(
            SELECTOR, image_sha256, "initialized-signature",
            EXPECTED_SIGNATURE_ADDRESS, EXPECTED_SIGNATURE_VALUE,
            32'hffff_ffff, oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 0, 33, "FROG TETRIS",
            oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 2, 14, "000020",
            oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 2, 28, "002",
            oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 2, 39, "02",
            oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 2, 49, "350",
            oracle_checks, oracle_errors
        );
        u_harness.expect_text_string(
            SELECTOR, image_sha256, 23, 51, "10",
            oracle_checks, oracle_errors
        );
        for (int column = 9; column <= 28; ++column)
            u_harness.expect_host_byte(
                SELECTOR, image_sha256,
                $sformatf("grid-row20-column%0d", column),
                FROG_VGA_TEXT_BASE_ADDR + 20 * FROG_VGA_TEXT_COLS + column,
                (column & 1) == 1 ? 8'h03 : 8'h04,
                oracle_checks, oracle_errors
            );
        for (int column = 9; column <= 14; ++column)
            u_harness.expect_host_byte(
                SELECTOR, image_sha256,
                $sformatf("grid-row21-left-column%0d", column),
                FROG_VGA_TEXT_BASE_ADDR + 21 * FROG_VGA_TEXT_COLS + column,
                (column & 1) == 1 ? 8'h03 : 8'h04,
                oracle_checks, oracle_errors
            );
        for (int column = 23; column <= 28; ++column)
            u_harness.expect_host_byte(
                SELECTOR, image_sha256,
                $sformatf("grid-row21-right-column%0d", column),
                FROG_VGA_TEXT_BASE_ADDR + 21 * FROG_VGA_TEXT_COLS + column,
                (column & 1) == 1 ? 8'h03 : 8'h04,
                oracle_checks, oracle_errors
            );
        for (int column = 15; column <= 22; ++column)
            u_harness.expect_host_byte(
                SELECTOR, image_sha256,
                $sformatf("next-ghost-i-row21-column%0d", column),
                FROG_VGA_TEXT_BASE_ADDR + 21 * FROG_VGA_TEXT_COLS + column,
                (column & 1) == 1 ? 8'h05 : 8'h06,
                oracle_checks, oracle_errors
            );
        for (int column = 15; column <= 22; ++column)
            u_harness.expect_host_byte(
                SELECTOR, image_sha256,
                $sformatf("next-active-i-row5-column%0d", column),
                FROG_VGA_TEXT_BASE_ADDR + 5 * FROG_VGA_TEXT_COLS + column,
                (column & 1) == 1 ? 8'h01 : 8'h02,
                oracle_checks, oracle_errors
            );

        // NEXT is the exact T that follows the active I in the deterministic bag.
        u_harness.expect_host_byte(
            SELECTOR, image_sha256, "next-t-top-left",
            FROG_VGA_TEXT_BASE_ADDR + 5 * FROG_VGA_TEXT_COLS + 40,
            8'h01, oracle_checks, oracle_errors
        );
        for (int column = 38; column <= 43; ++column)
            u_harness.expect_host_byte(
                SELECTOR, image_sha256,
                $sformatf("next-t-base-column%0d", column),
                FROG_VGA_TEXT_BASE_ADDR + 6 * FROG_VGA_TEXT_COLS + column,
                (column & 1) == 0 ? 8'h01 : 8'h02,
                oracle_checks, oracle_errors
            );

        $display("Tetris input evidence: start-gated pieces=5 lines=2 level=2 lock_score=20 input_score=0 next=T uart_requests=%0d retires_after_input=%0d",
                 u_harness.uart_application_request_count,
                 u_harness.retire_count - retires_before_input);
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
