`timescale 1ns/1ps

module tb_ps2_keyboard_smoke;
    import rv_pkg::*;

    logic clk = 1'b0;
    logic rst = 1'b1;
    logic ready_Q103H = 1'b1;
    t_mem_word_req req_Q103H = '0;
    t_fpga_inputs fpga_inputs = '0;
    t_vga_status vga_status = '0;
    logic [RV_XLEN-1:0] rd_word_Q104H;
    t_fpga_outputs fpga_outputs;
    t_mmio_regs mmio_regs;
    t_mmio_ps2_pulses ps2_pulses;
    logic ps2_pop;
    t_mmio_ps2_status ps2_status;
    t_uart_application_input_status application_input_status = '0;
    t_uart_application_input_req application_input_req;
    t_ps2_fifo_entry debug_rx_entry;
    logic debug_rx_valid;
    logic [3:0] debug_rx_bit_count;
    uart_ctrl_pkg::t_uart_ctrl_application_input_req inject_req = '0;
    logic inject_req_valid = 1'b0;
    uart_ctrl_pkg::t_uart_ctrl_application_input_resp inject_resp;
    int unsigned frame_checks = 0;
    int unsigned mmio_checks = 0;
    int unsigned negative_checks = 0;
    int unsigned injection_checks = 0;

    always #5 clk = ~clk;

    rv_mmio u_rv_mmio (
        .clk            (clk),
        .rst            (rst),
        .ready_Q103H    (ready_Q103H),
        .req_Q103H      (req_Q103H),
        .fpga_inputs    (fpga_inputs),
        .vga_status     (vga_status),
        .ps2_status     (ps2_status),
        .application_input_status (application_input_status),
        .rd_word_Q104H  (rd_word_Q104H),
        .fpga_outputs   (fpga_outputs),
        .mmio_regs      (mmio_regs),
        .ps2_pulses     (ps2_pulses),
        .ps2_pop        (ps2_pop),
        .application_input_req (application_input_req)
    );

    ps2_keyboard u_ps2_keyboard (
        .clk                 (clk),
        .rst                 (rst),
        .enable              (mmio_regs.ps2_enable),
        .ps2_clk             (fpga_inputs.ps2_clk),
        .ps2_data            (fpga_inputs.ps2_data),
        .pop_entry           (ps2_pop),
        .control_pulses      (ps2_pulses),
        .inject_req          (inject_req),
        .inject_req_valid    (inject_req_valid),
        .status              (ps2_status),
        .inject_resp         (inject_resp),
        .debug_rx_entry      (debug_rx_entry),
        .debug_rx_valid      (debug_rx_valid),
        .debug_rx_bit_count  (debug_rx_bit_count)
    );

    task automatic drive_idle;
        @(negedge clk);
        req_Q103H = '0;
    endtask

    task automatic mmio_write(
        input logic [31:0] offset,
        input logic [31:0] value
    );
        @(negedge clk);
        req_Q103H = '{
            rd_en:      1'b0,
            wr_en:      1'b1,
            word_idx:   offset >> 2,
            lane_wr_en: MEM_BYTE_EN_WORD,
            wr_word:    value
        };
        @(posedge clk);
        #1;
        drive_idle();
    endtask

    task automatic mmio_read(
        input  logic [31:0] offset,
        output logic [31:0] value
    );
        @(negedge clk);
        req_Q103H = '{
            rd_en:      1'b1,
            wr_en:      1'b0,
            word_idx:   offset >> 2,
            lane_wr_en: MEM_BYTE_EN_NONE,
            wr_word:    '0
        };
        @(posedge clk);
        #1;
        value = rd_word_Q104H;
        drive_idle();
    endtask

    task automatic mmio_write_lanes(
        input logic [31:0] offset,
        input logic [31:0] value,
        input logic [3:0]  lanes
    );
        @(negedge clk);
        req_Q103H = '{
            rd_en:      1'b0,
            wr_en:      1'b1,
            word_idx:   offset >> 2,
            lane_wr_en: lanes,
            wr_word:    value
        };
        @(posedge clk);
        #1;
        drive_idle();
    endtask

    task automatic expect_read(
        input logic [31:0] offset,
        input logic [31:0] expected,
        input string case_name
    );
        logic [31:0] actual;
        mmio_read(offset, actual);
        if (actual !== expected) begin
            $fatal(1, "%s offset=%08x expected=%08x actual=%08x",
                   case_name, offset, expected, actual);
        end
        mmio_checks++;
    endtask

    task automatic inject_bytes(
        input logic [31:0] data,
        input logic [3:0] byte_en,
        input uart_ctrl_pkg::t_uart_ctrl_status expected_status
    );
        @(negedge clk);
        inject_req.data = data;
        inject_req.byte_en = byte_en;
        inject_req_valid = 1'b1;
        @(posedge clk);
        if (!inject_resp.ready || inject_resp.status !== expected_status) begin
            $fatal(1, "PS2 injection response data=%08x enable=%0b count=%0d ready=%0b expected_status=%02x actual=%02x",
                   data, mmio_regs.ps2_enable, ps2_status.fifo_count,
                   inject_resp.ready, expected_status, inject_resp.status);
        end
        @(negedge clk);
        inject_req = '0;
        inject_req_valid = 1'b0;
        injection_checks++;
    endtask

    task automatic check_uart_injection_path;
        clear_fifo_and_errors();
        inject_bytes(
            32'h00f0_1c12, 4'b0111,
            uart_ctrl_pkg::UART_CTRL_STATUS_OK
        );
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0019,
                    "three injected entries");
        drive_ps2_frame(8'h23, 1'b0, 1'b0);
        inject_bytes(
            32'h0000_001c, 4'b0001,
            uart_ctrl_pkg::UART_CTRL_STATUS_OK
        );
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0012,
                    "injected Shift first");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_001c,
                    "injected make second");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_00f0,
                    "injected break prefix third");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0023,
                    "physical event shares FIFO order");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_001c,
                    "later injection reaches FIFO tail");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "mixed-source FIFO drains empty");

        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000);
        inject_bytes(
            32'h0000_0032, 4'b0001,
            uart_ctrl_pkg::UART_CTRL_STATUS_BUSY
        );
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "disabled injection is not retained");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001);

        inject_bytes(
            32'h2321_321c, 4'b1111,
            uart_ctrl_pkg::UART_CTRL_STATUS_OK
        );
        inject_bytes(
            32'h3334_2b24, 4'b1111,
            uart_ctrl_pkg::UART_CTRL_STATUS_OK
        );
        inject_bytes(
            32'h0000_0043, 4'b0001,
            uart_ctrl_pkg::UART_CTRL_STATUS_BUSY
        );
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_04c5,
                    "injection overflow uses PS2 diagnostics");
        clear_fifo_and_errors();
    endtask

    task automatic drive_ps2_bit(input logic bit_value);
        // Deliberately avoid clk-aligned pin transitions. The 97 ns bit period
        // walks through the 10 ns system-clock phase while keeping each PS/2
        // phase long enough for the two-stage synchronizers.
        fpga_inputs.ps2_data = bit_value;
        #17;
        fpga_inputs.ps2_clk = 1'b0;
        #43;
        fpga_inputs.ps2_clk = 1'b1;
        #37;
    endtask

    task automatic drive_ps2_frame_until_stop(
        input logic [7:0] scan_code,
        input logic       inject_parity_error
    );
        logic odd_parity;

        odd_parity = ~^scan_code;
        drive_ps2_bit(1'b0);
        for (int bit_index = 0; bit_index < 8; bit_index++) begin
            drive_ps2_bit(scan_code[bit_index]);
        end
        drive_ps2_bit(odd_parity ^ inject_parity_error);
    endtask

    task automatic drive_ps2_frame(
        input logic [7:0] scan_code,
        input logic       inject_parity_error,
        input logic       inject_frame_error
    );
        drive_ps2_frame_until_stop(scan_code, inject_parity_error);
        drive_ps2_bit(!inject_frame_error);
        repeat (4) @(posedge clk);
        frame_checks++;
    endtask

    task automatic complete_frame_while_disabling(
        input logic [7:0] scan_code
    );
        drive_ps2_frame_until_stop(scan_code, 1'b0);

        @(negedge clk);
        fpga_inputs.ps2_data = 1'b1;
        repeat (3) @(posedge clk);
        @(negedge clk);
        fpga_inputs.ps2_clk = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk);
        req_Q103H = '{
            rd_en:      1'b0,
            wr_en:      1'b1,
            word_idx:   MMIO_PS2_CONTROL_OFFSET >> 2,
            lane_wr_en: MEM_BYTE_EN_WORD,
            wr_word:    32'h0000_0000
        };
        @(posedge clk);
        #1;
        if (!debug_rx_valid || mmio_regs.ps2_enable !== 1'b0) begin
            $fatal(1, "frame/disable boundary valid=%0b enable=%0b",
                   debug_rx_valid, mmio_regs.ps2_enable);
        end
        @(negedge clk);
        req_Q103H = '0;
        fpga_inputs.ps2_clk = 1'b1;
        repeat (4) @(posedge clk);
        frame_checks++;
    endtask

    task automatic clear_fifo_and_errors;
        mmio_write(
            MMIO_PS2_CONTROL_OFFSET,
            32'h0000_0001 |
            (32'h1 << MMIO_PS2_CONTROL_CLEAR_FIFO_BIT) |
            (32'h1 << MMIO_PS2_CONTROL_CLEAR_ERRORS_BIT)
        );
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "clear FIFO/errors");
    endtask

    task automatic check_good_frame_and_pop;
        drive_ps2_frame(8'h1c, 1'b0, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "one valid entry");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_001c,
                    "good scan code");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "pop empties FIFO");
    endtask

    task automatic check_empty_reads_and_invalid_start;
        logic [31:0] held_data;

        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0000,
                    "accepted empty data read");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "accepted empty read is inert");

        @(negedge clk);
        ready_Q103H = 1'b0;
        req_Q103H = '{
            rd_en:      1'b1,
            wr_en:      1'b0,
            word_idx:   MMIO_PS2_DATA_OFFSET >> 2,
            lane_wr_en: MEM_BYTE_EN_NONE,
            wr_word:    '0
        };
        repeat (2) begin
            @(posedge clk);
            #1;
            if (ps2_pop !== 1'b0 || ps2_status.fifo_count !== 4'd0) begin
                $fatal(1, "held empty read pop=%0b count=%0d",
                       ps2_pop, ps2_status.fifo_count);
            end
        end
        @(negedge clk);
        ready_Q103H = 1'b1;
        @(posedge clk);
        #1;
        held_data = rd_word_Q104H;
        if (held_data !== 32'h0000_0000 ||
            ps2_status.fifo_count !== 4'd0) begin
            $fatal(1, "accepted held-empty read data=%08x count=%0d",
                   held_data, ps2_status.fifo_count);
        end
        drive_idle();
        mmio_checks += 3;

        drive_ps2_bit(1'b1);
        repeat (4) @(posedge clk);
        if (debug_rx_valid !== 1'b0) begin
            $fatal(1, "invalid start produced a receive event");
        end
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0602,
                    "invalid start records frame history only");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0005);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "invalid-start history clears");
        negative_checks += 2;
    endtask

    task automatic check_order_and_accepted_pop;
        logic [31:0] held_data;

        drive_ps2_frame(8'hf0, 1'b0, 1'b0);
        drive_ps2_frame(8'h1c, 1'b0, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0011,
                    "two ordered entries");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_00f0,
                    "first ordered entry");

        @(negedge clk);
        ready_Q103H = 1'b0;
        req_Q103H = '{
            rd_en:      1'b1,
            wr_en:      1'b0,
            word_idx:   MMIO_PS2_DATA_OFFSET >> 2,
            lane_wr_en: MEM_BYTE_EN_NONE,
            wr_word:    '0
        };
        repeat (2) begin
            @(posedge clk);
            #1;
            if (ps2_status.fifo_count !== 4'd1 || ps2_pop !== 1'b0) begin
                $fatal(1, "held PS2_DATA read changed FIFO count=%0d pop=%0b",
                       ps2_status.fifo_count, ps2_pop);
            end
        end
        @(negedge clk);
        ready_Q103H = 1'b1;
        @(posedge clk);
        #1;
        held_data = rd_word_Q104H;
        if (held_data !== 32'h0000_001c || ps2_status.fifo_count !== 4'd0) begin
            $fatal(1, "accepted PS2_DATA read data=%08x count=%0d",
                   held_data, ps2_status.fifo_count);
        end
        drive_idle();
        mmio_checks += 3;
    endtask

    task automatic check_error_entries;
        drive_ps2_frame(8'h75, 1'b1, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0509,
                    "parity sticky status");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0175,
                    "parity entry flag");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0502,
                    "parity sticky after pop");
        negative_checks++;

        drive_ps2_frame(8'h72, 1'b0, 1'b1);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0709,
                    "frame sticky status");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0272,
                    "frame entry flag");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0005);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "clear sticky errors");
        negative_checks++;
    endtask

    task automatic check_independent_clears;
        clear_fifo_and_errors();
        drive_ps2_frame(8'h75, 1'b1, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0509,
                    "error clear setup");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0005);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "clear errors preserves FIFO");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0175,
                    "clear errors preserves entry flags");

        drive_ps2_frame(8'h72, 1'b0, 1'b1);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0609,
                    "FIFO clear setup");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0003);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0602,
                    "clear FIFO preserves errors");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0005);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "independent errors clear");
        negative_checks += 2;
    endtask

    task automatic check_read_only_and_clear_hold;
        drive_ps2_frame(8'h29, 1'b0, 1'b0);
        mmio_write(MMIO_PS2_DATA_OFFSET, 32'hffff_ffff);
        mmio_write(MMIO_PS2_STATUS_OFFSET, 32'hffff_ffff);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "data/status writes ignored");
        mmio_write_lanes(MMIO_PS2_CONTROL_OFFSET, 32'hffff_ffff, 4'b0010);
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001,
                    "upper-byte control write ignored");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "upper-byte write does not clear FIFO");

        mmio_write_lanes(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000, 4'b0001);
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000,
                    "low-byte disable accepted");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "low-byte disable preserves queued entry");
        mmio_write_lanes(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001, 4'b0011);
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001,
                    "low-halfword enable accepted");
        mmio_write_lanes(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0003, 4'b0001);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "low-byte clear FIFO pulse accepted");

        drive_ps2_frame(8'h75, 1'b1, 1'b0);
        mmio_write_lanes(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0005, 4'b0011);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "low-halfword clear-errors pulse accepted");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0175,
                    "error clear preserves entry flags");

        drive_ps2_frame(8'h29, 1'b0, 1'b0);

        @(negedge clk);
        ready_Q103H = 1'b0;
        req_Q103H = '{
            rd_en:      1'b0,
            wr_en:      1'b1,
            word_idx:   MMIO_PS2_CONTROL_OFFSET >> 2,
            lane_wr_en: MEM_BYTE_EN_WORD,
            wr_word:    32'h0000_0003
        };
        repeat (2) begin
            @(posedge clk);
            #1;
            if (ps2_status.fifo_count !== 4'd1 ||
                ps2_pulses.clear_fifo !== 1'b0) begin
                $fatal(1, "held PS2 clear changed FIFO count=%0d pulse=%0b",
                       ps2_status.fifo_count, ps2_pulses.clear_fifo);
            end
        end
        @(negedge clk);
        ready_Q103H = 1'b1;
        @(posedge clk);
        #1;
        if (!ps2_status.fifo_empty) begin
            $fatal(1, "accepted PS2 clear did not empty FIFO count=%0d",
                   ps2_status.fifo_count);
        end
        drive_idle();
        negative_checks += 7;
    endtask

    task automatic check_overflow_and_disable;
        clear_fifo_and_errors();
        for (int entry = 0; entry < PS2_FIFO_DEPTH; entry++) begin
            drive_ps2_frame(8'h10 + entry[7:0], 1'b0, 1'b0);
            expect_read(
                MMIO_PS2_STATUS_OFFSET,
                32'h0000_0001 | ((entry + 1) << 3) |
                    ((entry + 1 == PS2_FIFO_DEPTH) ? 32'h0000_0004 : 32'h0),
                "FIFO fill count"
            );
        end
        drive_ps2_frame(8'h18, 1'b0, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_04c5,
                    "full FIFO overflow");
        for (int entry = 0; entry < PS2_FIFO_DEPTH; entry++) begin
            expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0010 + entry,
                        "overflow preserves retained order");
            expect_read(
                MMIO_PS2_STATUS_OFFSET,
                32'h0000_0480 |
                    ((PS2_FIFO_DEPTH - entry - 1) == 0 ?
                        32'h0000_0002 :
                        (32'h0000_0001 |
                         ((PS2_FIFO_DEPTH - entry - 1) << 3))),
                "FIFO drain count"
            );
        end
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0482,
                    "overflow drops ninth entry");
        negative_checks++;

        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0007);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "overflow clear");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000);
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000,
                    "receiver disabled");
        drive_ps2_frame(8'h1d, 1'b0, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "disabled frame ignored");
        negative_checks++;
    endtask

    task automatic check_disable_preserves_fifo_and_history;
        clear_fifo_and_errors();
        drive_ps2_frame(8'h75, 1'b1, 1'b0);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0509,
                    "disable-preservation setup");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000);
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000,
                    "disable-preservation control");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0509,
                    "disable preserves FIFO and sticky history");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0175,
                    "disabled receiver retains queued entry");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0502,
                    "disabled pop retains sticky history");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0005);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "disable-preservation cleanup");
        negative_checks++;
    endtask

    task automatic check_simultaneous_clear_priorities;
        clear_fifo_and_errors();
        fork
            drive_ps2_frame(8'h31, 1'b0, 1'b0);
            begin
                @(posedge debug_rx_valid);
                @(negedge clk);
                req_Q103H = '{
                    rd_en:      1'b0,
                    wr_en:      1'b1,
                    word_idx:   MMIO_PS2_CONTROL_OFFSET >> 2,
                    lane_wr_en: MEM_BYTE_EN_WORD,
                    wr_word:    32'h0000_0003
                };
                @(posedge clk);
                #1;
                drive_idle();
            end
        join
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "clear FIFO dominates same-edge receive");

        fork
            drive_ps2_frame(8'h75, 1'b1, 1'b0);
            begin
                @(posedge debug_rx_valid);
                @(negedge clk);
                req_Q103H = '{
                    rd_en:      1'b0,
                    wr_en:      1'b1,
                    word_idx:   MMIO_PS2_CONTROL_OFFSET >> 2,
                    lane_wr_en: MEM_BYTE_EN_WORD,
                    wr_word:    32'h0000_0005
                };
                @(posedge clk);
                #1;
                drive_idle();
            end
        join
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0509,
                    "same-edge new error survives clear-errors");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0175,
                    "same-edge error entry retained");
        clear_fifo_and_errors();
        negative_checks += 2;
    endtask

    task automatic check_full_pop_and_receive;
        logic [31:0] accepted_data;

        clear_fifo_and_errors();
        for (int entry = 0; entry < PS2_FIFO_DEPTH; entry++) begin
            drive_ps2_frame(8'h20 + entry[7:0], 1'b0, 1'b0);
        end

        fork
            drive_ps2_frame(8'h2f, 1'b0, 1'b0);
            begin
                @(posedge debug_rx_valid);
                @(negedge clk);
                req_Q103H = '{
                    rd_en:      1'b1,
                    wr_en:      1'b0,
                    word_idx:   MMIO_PS2_DATA_OFFSET >> 2,
                    lane_wr_en: MEM_BYTE_EN_NONE,
                    wr_word:    '0
                };
                @(posedge clk);
                #1;
                accepted_data = rd_word_Q104H;
                drive_idle();
            end
        join

        if (accepted_data !== 32'h0000_0020) begin
            $fatal(1, "full simultaneous pop returned=%08x", accepted_data);
        end
        mmio_checks++;
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0045,
                    "full simultaneous pop/receive status");
        for (int entry = 1; entry < PS2_FIFO_DEPTH; entry++) begin
            expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_0020 + entry,
                        "simultaneous pop preserves order");
        end
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_002f,
                    "simultaneous receive reaches tail");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "simultaneous case drains empty");
        negative_checks++;
    endtask

    task automatic check_held_control_and_disable_boundary;
        clear_fifo_and_errors();
        drive_ps2_bit(1'b0);
        drive_ps2_bit(1'b1);
        if (debug_rx_bit_count !== 4'd2) begin
            $fatal(1, "partial frame setup count=%0d", debug_rx_bit_count);
        end

        @(negedge clk);
        ready_Q103H = 1'b0;
        req_Q103H = '{
            rd_en:      1'b0,
            wr_en:      1'b1,
            word_idx:   MMIO_PS2_CONTROL_OFFSET >> 2,
            lane_wr_en: MEM_BYTE_EN_WORD,
            wr_word:    32'h0000_0000
        };
        repeat (2) begin
            @(posedge clk);
            #1;
            if (mmio_regs.ps2_enable !== 1'b1 ||
                debug_rx_bit_count !== 4'd2) begin
                $fatal(1, "held disable enable=%0b bit_count=%0d",
                       mmio_regs.ps2_enable, debug_rx_bit_count);
            end
        end
        @(negedge clk);
        ready_Q103H = 1'b1;
        @(posedge clk);
        #1;
        if (mmio_regs.ps2_enable !== 1'b0) begin
            $fatal(1, "accepted disable did not update control");
        end
        @(negedge clk);
        req_Q103H = '0;
        fpga_inputs.ps2_clk = 1'b1;
        fpga_inputs.ps2_data = 1'b1;
        @(posedge clk);
        #1;
        if (debug_rx_bit_count !== 4'd0) begin
            $fatal(1, "accepted disable retained partial frame count=%0d",
                   debug_rx_bit_count);
        end

        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001);
        complete_frame_while_disabling(8'h2a);
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0009,
                    "completed frame retained across disable");
        expect_read(MMIO_PS2_DATA_OFFSET, 32'h0000_002a,
                    "completed boundary frame data");
        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "completed boundary frame popped");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001);
        negative_checks += 2;
    endtask

    initial begin
        req_Q103H = '0;
        fpga_inputs = '0;
        fpga_inputs.ps2_clk = 1'b1;
        fpga_inputs.ps2_data = 1'b1;
        vga_status = '0;
        ready_Q103H = 1'b1;
        rst = 1'b1;

        repeat (4) @(posedge clk);
        @(negedge clk);
        rst = 1'b0;
        repeat (2) @(posedge clk);

        expect_read(MMIO_PS2_STATUS_OFFSET, 32'h0000_0002,
                    "reset status");
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0000,
                    "reset control");
        mmio_write(MMIO_PS2_CONTROL_OFFSET, 32'hffff_ffff);
        expect_read(MMIO_PS2_CONTROL_OFFSET, 32'h0000_0001,
                    "control reserved-bit mask");
        clear_fifo_and_errors();

        check_empty_reads_and_invalid_start();
        check_good_frame_and_pop();
        check_order_and_accepted_pop();
        check_error_entries();
        check_independent_clears();
        check_read_only_and_clear_hold();
        check_overflow_and_disable();
        check_disable_preserves_fifo_and_history();
        check_full_pop_and_receive();
        check_simultaneous_clear_priorities();
        check_held_control_and_disable_boundary();
        check_uart_injection_path();

        $display("PS2 TB summary: frame_checks=%0d mmio_checks=%0d negative_checks=%0d injection_checks=%0d",
                 frame_checks, mmio_checks, negative_checks, injection_checks);
        $display("RESULT: PASS");
        $finish;
    end
endmodule
