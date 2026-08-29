// Directed UART/debug smoke test. It independently packetizes raw bytes,
// checks parser recovery and bridge handshakes, and exercises a complete
// serial burst-read path through uart_ctrl with delayed debug responses.
module tb_uart_debug_smoke;
    import uart_ctrl_pkg::*;
    import rv_pkg::*;

    logic clk = 1'b0;
    logic rst = 1'b1;
    logic rx_valid;
    logic [7:0] rx_data;
    logic rx_frame_error;
    logic cmd_valid;
    t_uart_ctrl_cmd cmd;
    logic [15:0] crc_error_count;
    logic [15:0] frame_error_count;
    logic expected_valid;
    t_uart_ctrl_cmd expected_cmd;
    logic [31:0] observed_count;
    logic [31:0] pass_count;
    logic [31:0] fail_count;
    t_uart_ctrl_debug_req bridge_req;
    logic bridge_req_valid;
    t_uart_ctrl_debug_resp bridge_resp;
    t_debug_mem_req debug_mem_req;
    logic debug_mem_req_valid;
    t_debug_mem_resp debug_mem_resp;
    logic debug_halt_ack;
    logic debug_halt_req;
    logic debug_pc_rst;
    int bridge_pass_count;
    logic serial_rx;
    logic serial_tx;
    t_uart_ctrl_mmio_req integration_mmio_req;
    logic integration_mmio_req_valid;
    t_uart_ctrl_mmio_resp integration_mmio_resp;
    t_uart_ctrl_debug_req integration_debug_req;
    logic integration_debug_req_valid;
    t_uart_ctrl_debug_resp integration_debug_resp;
    t_uart_ctrl_application_input_req integration_application_input_req;
    logic integration_application_input_req_valid;
    t_uart_ctrl_application_input_resp integration_application_input_resp;
    t_uart_ctrl_application_input_req integration_ps2_input_req;
    logic integration_ps2_input_req_valid;
    t_uart_ctrl_application_input_resp integration_ps2_input_resp;
    logic [15:0] integration_crc_errors;
    logic [15:0] integration_frame_errors;
    int integration_req_count;
    int integration_fail_count;
    t_uart_application_input_req application_input_cpu_req;
    t_uart_application_input_status application_input_cpu_status;
    int application_input_pass_count;
    int ps2_input_request_count;
    t_uart_ctrl_application_input_req captured_ps2_input_req;

    always #5 clk = ~clk;

    initial begin
        repeat (20000) @(posedge clk);
        $display("UART debug TB summary: timeout integration_req_count=%0d crc=%0d frame=%0d",
                 integration_req_count, integration_crc_errors,
                 integration_frame_errors);
        $display("RESULT: FAIL");
        $finish;
    end

    uart_ctrl_packet_rx #(.PACKET_TIMEOUT_CLKS(64)) u_uart_ctrl_packet_rx (
        .clk                (clk),
        .rst                (rst),
        .rx_valid           (rx_valid),
        .rx_data            (rx_data),
        .rx_frame_error     (rx_frame_error),
        .cmd_valid          (cmd_valid),
        .cmd                (cmd),
        .crc_error_count    (crc_error_count),
        .frame_error_count  (frame_error_count)
    );

    uart_ctrl_monitor u_uart_ctrl_monitor (
        .clk             (clk),
        .rst             (rst),
        .rx_valid        (rx_valid),
        .rx_data         (rx_data),
        .rx_frame_error  (rx_frame_error),
        .expected_valid  (expected_valid),
        .expected_cmd    (expected_cmd),
        .observed_count  (observed_count)
    );

    uart_ctrl_checker u_uart_ctrl_checker (
        .clk                 (clk),
        .rst                 (rst),
        .expected_valid      (expected_valid),
        .expected_cmd        (expected_cmd),
        .actual_valid        (cmd_valid),
        .actual_cmd          (cmd),
        .pass_count          (pass_count),
        .fail_count          (fail_count)
    );

    rv_uart_debug_ctrl u_rv_uart_debug_ctrl (
        .clk                  (clk),
        .rst                  (rst),
        .uart_req             (bridge_req),
        .uart_req_valid       (bridge_req_valid),
        .uart_resp            (bridge_resp),
        .debug_mem_req        (debug_mem_req),
        .debug_mem_req_valid  (debug_mem_req_valid),
        .debug_mem_resp       (debug_mem_resp),
        .debug_halt_ack       (debug_halt_ack),
        .debug_halt_req       (debug_halt_req),
        .debug_pc_rst         (debug_pc_rst)
    );

    assign integration_mmio_resp = '0;
    assign integration_debug_resp.ready = integration_debug_req_valid;
    assign integration_debug_resp.status = UART_CTRL_STATUS_OK;
    assign integration_debug_resp.data = integration_debug_req.address;
    assign integration_ps2_input_resp.ready = integration_ps2_input_req_valid;
    assign integration_ps2_input_resp.status = UART_CTRL_STATUS_OK;
    assign integration_ps2_input_resp.data = 32'h0000_0001;

    uart_ctrl #(.CLKS_PER_BIT(4)) u_uart_ctrl (
        .clk                (clk),
        .rst                (rst),
        .uart_rx            (serial_rx),
        .uart_tx            (serial_tx),
        .mmio_req           (integration_mmio_req),
        .mmio_req_valid     (integration_mmio_req_valid),
        .mmio_resp          (integration_mmio_resp),
        .debug_req          (integration_debug_req),
        .debug_req_valid    (integration_debug_req_valid),
        .debug_resp         (integration_debug_resp),
        .application_input_req       (integration_application_input_req),
        .application_input_req_valid (integration_application_input_req_valid),
        .application_input_resp      (integration_application_input_resp),
        .ps2_input_req               (integration_ps2_input_req),
        .ps2_input_req_valid         (integration_ps2_input_req_valid),
        .ps2_input_resp              (integration_ps2_input_resp),
        .crc_error_count    (integration_crc_errors),
        .frame_error_count  (integration_frame_errors)
    );

    uart_application_input u_uart_application_input (
        .clk             (clk),
        .rst             (rst),
        .host_req        (integration_application_input_req),
        .host_req_valid  (integration_application_input_req_valid),
        .host_resp       (integration_application_input_resp),
        .cpu_req         (application_input_cpu_req),
        .cpu_status      (application_input_cpu_status)
    );

    always_ff @(posedge clk) begin
        if (rst) begin
            integration_req_count <= 0;
            integration_fail_count <= 0;
            ps2_input_request_count <= 0;
            captured_ps2_input_req <= '0;
        end else if (integration_debug_req_valid) begin
            if (integration_debug_req.address !=
                (32'h1000_0100 + (integration_req_count * 4))) begin
                integration_fail_count <= integration_fail_count + 1;
                $error("UART burst address mismatch beat=%0d address=%08h",
                       integration_req_count, integration_debug_req.address);
            end
            integration_req_count <= integration_req_count + 1;
        end
        if (!rst && integration_ps2_input_req_valid) begin
            ps2_input_request_count <= ps2_input_request_count + 1;
            captured_ps2_input_req <= integration_ps2_input_req;
        end
    end

    task automatic send_byte(input logic [7:0] value);
        @(negedge clk);
        rx_data = value;
        rx_valid = 1'b1;
        @(negedge clk);
        rx_valid = 1'b0;
    endtask

    task automatic check_ps2_input_dispatch;
        int debug_count_before;
        int application_count_before;

        debug_count_before = integration_req_count;
        application_count_before = application_input_cpu_status.count;
        send_serial_packet(UART_CTRL_CMD_PS2_INPUT, 8'h60, 32'h0,
                           32'hf01c_1c12, 4'hf, 8'd1,
                           UART_CTRL_STATUS_OK);
        if ((ps2_input_request_count != 1) ||
            (captured_ps2_input_req.data !== 32'hf01c_1c12) ||
            (captured_ps2_input_req.byte_en !== 4'hf) ||
            (integration_req_count != debug_count_before) ||
            (application_input_cpu_status.count != application_count_before) ||
            debug_halt_req)
            $fatal(1, "PS/2 input dispatch mismatch count=%0d req=%p debug=%0d/%0d application=%0d/%0d halt=%0b",
                   ps2_input_request_count, captured_ps2_input_req,
                   integration_req_count, debug_count_before,
                   application_input_cpu_status.count,
                   application_count_before, debug_halt_req);
    endtask

    function automatic logic [15:0] dv_stim_crc16_byte(
        input logic [15:0] current_crc,
        input logic [7:0] value
    );
        logic [15:0] next_crc;
        next_crc = current_crc ^ {value, 8'h00};
        for (int bit_idx = 0; bit_idx < 8; bit_idx++)
            next_crc = next_crc[15] ?
                       (next_crc << 1) ^ 16'h1021 : (next_crc << 1);
        return next_crc;
    endfunction

    task automatic send_packet(
        input t_uart_ctrl_opcode opcode,
        input logic [7:0] seq,
        input logic [31:0] address,
        input logic [31:0] data,
        input logic [3:0] byte_en,
        input logic [7:0] burst_len,
        input logic corrupt_crc
    );
        logic [15:0] crc;
        logic [13:0][7:0] bytes;
        bytes[0] = UART_CTRL_REQ_SOF;
        bytes[1] = UART_CTRL_VERSION;
        bytes[2] = opcode;
        bytes[3] = seq;
        bytes[4] = address[7:0];
        bytes[5] = address[15:8];
        bytes[6] = address[23:16];
        bytes[7] = address[31:24];
        bytes[8] = data[7:0];
        bytes[9] = data[15:8];
        bytes[10] = data[23:16];
        bytes[11] = data[31:24];
        bytes[12] = {4'h0, byte_en};
        bytes[13] = burst_len;
        crc = UART_CTRL_CRC16_INIT;
        for (int byte_idx = 0; byte_idx < UART_CTRL_CRC_BYTES; byte_idx++) begin
            crc = dv_stim_crc16_byte(crc, bytes[byte_idx]);
            send_byte(bytes[byte_idx]);
        end
        send_byte(crc[7:0] ^ {7'h0, corrupt_crc});
        send_byte(crc[15:8]);
        wait (cmd_valid);
        @(negedge clk);
    endtask

    task automatic expect_packet(
        input t_uart_ctrl_opcode opcode,
        input logic [7:0] seq,
        input logic [31:0] address,
        input logic [31:0] data,
        input logic [3:0] byte_en,
        input logic [7:0] burst_len,
        input t_uart_ctrl_status status,
        input logic corrupt_crc
    );
        send_packet(opcode, seq, address, data, byte_en, burst_len, corrupt_crc);
    endtask

    task automatic issue_bridge_req(
        input t_uart_ctrl_opcode opcode,
        input logic [31:0] address,
        input logic [31:0] data,
        input logic [3:0] byte_en,
        input logic [7:0] burst_len
    );
        @(negedge clk);
        bridge_req.opcode = opcode;
        bridge_req.address = address;
        bridge_req.data = data;
        bridge_req.byte_en = byte_en;
        bridge_req.burst_len = burst_len;
        bridge_req_valid = 1'b1;
        @(negedge clk);
        bridge_req_valid = 1'b0;
    endtask

    task automatic send_serial_byte(input logic [7:0] value);
        serial_rx = 1'b0;
        repeat (4) @(negedge clk);
        for (int bit_idx = 0; bit_idx < 8; bit_idx++) begin
            serial_rx = value[bit_idx];
            repeat (4) @(negedge clk);
        end
        serial_rx = 1'b1;
        repeat (4) @(negedge clk);
    endtask

    task automatic application_input_pop(input logic [7:0] expected);
        if (!application_input_cpu_status.ready ||
            (application_input_cpu_status.data !== expected))
            $fatal(1, "UART application input mismatch ready=%0b expected=%02x actual=%02x",
                   application_input_cpu_status.ready, expected,
                   application_input_cpu_status.data);
        @(negedge clk);
        application_input_cpu_req.pop = 1'b1;
        @(negedge clk);
        application_input_cpu_req.pop = 1'b0;
    endtask

    task automatic send_serial_packet(
        input t_uart_ctrl_opcode opcode,
        input logic [7:0] seq,
        input logic [31:0] address,
        input logic [31:0] data,
        input logic [3:0] byte_en,
        input logic [7:0] burst_len,
        input t_uart_ctrl_status expected_status
    );
        logic [13:0][7:0] bytes;
        logic [15:0] crc;
        bytes = '0;
        bytes[0] = UART_CTRL_REQ_SOF;
        bytes[1] = UART_CTRL_VERSION;
        bytes[2] = opcode;
        bytes[3] = seq;
        bytes[4] = address[7:0];
        bytes[5] = address[15:8];
        bytes[6] = address[23:16];
        bytes[7] = address[31:24];
        bytes[8] = data[7:0];
        bytes[9] = data[15:8];
        bytes[10] = data[23:16];
        bytes[11] = data[31:24];
        bytes[12] = {4'h0, byte_en};
        bytes[13] = burst_len;
        crc = UART_CTRL_CRC16_INIT;
        for (int byte_idx = 0; byte_idx < UART_CTRL_CRC_BYTES; byte_idx++) begin
            crc = dv_stim_crc16_byte(crc, bytes[byte_idx]);
            send_serial_byte(bytes[byte_idx]);
        end
        send_serial_byte(crc[7:0]);
        send_serial_byte(crc[15:8]);
        wait (u_uart_ctrl.state == UART_CTRL_SEND_RESPONSE);
        if (u_uart_ctrl.response_status !== expected_status)
            $fatal(1, "serial response status mismatch opcode=%02x expected=%0d actual=%0d",
                   opcode, expected_status, u_uart_ctrl.response_status);
        wait (u_uart_ctrl.state == UART_CTRL_IDLE);
    endtask

    task automatic check_application_input_path;
        int debug_count_before;

        debug_count_before = integration_req_count;
        send_serial_packet(UART_CTRL_CMD_APPLICATION_INPUT, 8'h41, 32'h0,
                           32'h000d_6261, 4'h7, 8'd1, UART_CTRL_STATUS_OK);
        if ((application_input_cpu_status.count !== 3) ||
            (integration_req_count != debug_count_before) || debug_halt_req)
            $fatal(1, "application input confused with debug or halted CPU count=%0d debug=%0d/%0d halt=%0b",
                   application_input_cpu_status.count, integration_req_count,
                   debug_count_before, debug_halt_req);
        application_input_pop(8'h61);
        application_input_pop(8'h62);
        application_input_pop(8'h0d);
        application_input_pass_count++;

        send_serial_packet(UART_CTRL_CMD_APPLICATION_INPUT, 8'h42, 32'h4,
                           32'h0000_0078, 4'h1, 8'd1,
                           UART_CTRL_STATUS_MALFORMED);
        send_serial_packet(UART_CTRL_CMD_PING, 8'h43, 32'h0, 32'h0, 4'hf,
                           8'd1, UART_CTRL_STATUS_OK);
        if (application_input_cpu_status.ready)
            $fatal(1, "malformed/debug packet modified application input FIFO");
        application_input_pass_count++;

        for (int packet_idx = 0; packet_idx < 4; packet_idx++) begin
            send_serial_packet(UART_CTRL_CMD_APPLICATION_INPUT,
                               8'h50 + packet_idx, 32'h0,
                               32'h0302_0100 + (packet_idx * 32'h0404_0404),
                               4'hf, 8'd1, UART_CTRL_STATUS_OK);
        end
        send_serial_packet(UART_CTRL_CMD_APPLICATION_INPUT, 8'h54, 32'h0,
                           32'hdead_beef, 4'hf, 8'd1,
                           UART_CTRL_STATUS_BUSY);
        if ((application_input_cpu_status.count !==
             UART_APPLICATION_INPUT_FIFO_DEPTH) ||
            !application_input_cpu_status.full ||
            !application_input_cpu_status.overflow_seen)
            $fatal(1, "application input atomic overflow mismatch status=%p",
                   application_input_cpu_status);

        fork
            send_serial_packet(UART_CTRL_CMD_APPLICATION_INPUT, 8'h55, 32'h0,
                               32'h1234_5678, 4'hf, 8'd1,
                               UART_CTRL_STATUS_BUSY);
            begin
                wait (integration_application_input_req_valid);
                @(negedge clk);
                application_input_cpu_req.clear_errors = 1'b1;
                @(negedge clk);
                application_input_cpu_req.clear_errors = 1'b0;
            end
        join
        if ((application_input_cpu_status.count !==
             UART_APPLICATION_INPUT_FIFO_DEPTH) ||
            !application_input_cpu_status.full ||
            !application_input_cpu_status.overflow_seen)
            $fatal(1, "new application input overflow did not dominate simultaneous clear status=%p",
                   application_input_cpu_status);
        application_input_pass_count++;

        for (int byte_idx = 0; byte_idx < UART_APPLICATION_INPUT_FIFO_DEPTH;
             byte_idx++)
            application_input_pop(byte_idx[7:0]);
        if (application_input_cpu_status.ready)
            $fatal(1, "busy application input packet was partially enqueued");
        application_input_pass_count++;

        @(negedge clk);
        application_input_cpu_req.clear_errors = 1'b1;
        @(negedge clk);
        application_input_cpu_req = '0;
        if (application_input_cpu_status.overflow_seen)
            $fatal(1, "application input clear-errors failed");
        application_input_pass_count++;
    endtask

    task automatic send_serial_burst_read;
        logic [13:0][7:0] bytes;
        logic [15:0] crc;
        bytes = '0;
        bytes[0] = UART_CTRL_REQ_SOF;
        bytes[1] = UART_CTRL_VERSION;
        bytes[2] = UART_CTRL_CMD_READ_BURST;
        bytes[3] = 8'h40;
        bytes[4] = 8'h00;
        bytes[5] = 8'h01;
        bytes[6] = 8'h00;
        bytes[7] = 8'h10;
        bytes[12] = 8'h0f;
        bytes[13] = 8'd3;
        crc = UART_CTRL_CRC16_INIT;
        for (int byte_idx = 0; byte_idx < UART_CTRL_CRC_BYTES; byte_idx++) begin
            crc = dv_stim_crc16_byte(crc, bytes[byte_idx]);
            send_serial_byte(bytes[byte_idx]);
        end
        send_serial_byte(crc[7:0]);
        send_serial_byte(crc[15:8]);
    endtask

    task automatic complete_memory(
        input t_mem_cmd expected_cmd,
        input logic [31:0] expected_address,
        input logic [31:0] expected_data,
        input logic [31:0] read_data
    );
        wait (debug_mem_req_valid);
        if ((debug_mem_req.cmd != expected_cmd) ||
            (debug_mem_req.address != expected_address) ||
            (debug_mem_req.wr_data != expected_data)) begin
            $error("UART debug bridge request mismatch cmd=%0d/%0d addr=%08h/%08h data=%08h/%08h",
                   debug_mem_req.cmd, expected_cmd, debug_mem_req.address,
                   expected_address, debug_mem_req.wr_data, expected_data);
        end else bridge_pass_count++;
        @(negedge clk);
        if (debug_mem_req_valid)
            $error("UART debug bridge duplicated a memory request");
        debug_mem_resp.status = DEBUG_MEM_STATUS_DONE;
        debug_mem_resp.rd_data = read_data;
        @(negedge clk);
        debug_mem_resp = '0;
        wait (bridge_resp.ready);
        if ((bridge_resp.status != UART_CTRL_STATUS_OK) ||
            (bridge_resp.data != read_data))
            $error("UART debug bridge response mismatch status=%02h data=%08h",
                   bridge_resp.status, bridge_resp.data);
    endtask

    task automatic wait_for_serial_burst;
        for (int wait_cycle = 0; wait_cycle < 5000; wait_cycle++) begin
            if (integration_req_count == 3) return;
            @(posedge clk);
        end
        $fatal(1, "UART serial burst timed out requests=%0d crc_errors=%0d frame_errors=%0d",
               integration_req_count, integration_crc_errors,
               integration_frame_errors);
    endtask

    initial begin
        rx_valid = 1'b0;
        rx_data = '0;
        rx_frame_error = 1'b0;
        bridge_req = '0;
        bridge_req_valid = 1'b0;
        debug_mem_resp = '0;
        debug_halt_ack = 1'b0;
        bridge_pass_count = 0;
        serial_rx = 1'b1;
        application_input_cpu_req = '0;
        application_input_pass_count = 0;
        repeat (3) @(posedge clk);
        @(negedge clk);
        rst = 1'b0;

        // A reset discards a partial packet without publishing a command.
        send_byte(UART_CTRL_REQ_SOF);
        send_byte(UART_CTRL_VERSION);
        @(negedge clk);
        rst = 1'b1;
        repeat (2) @(negedge clk);
        rst = 1'b0;

        expect_packet(UART_CTRL_CMD_PING, 8'h01, 32'h0, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_READ, 8'h02, 32'h1000_0000, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_WRITE, 8'h03, 32'h1000_0004, 32'h1234_5678,
                      4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_READ_BURST, 8'h04, 32'h1000_0010, 32'h0,
                      4'hf, 8'd4, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_WRITE_BURST, 8'h05, 32'h1000_0020, 32'ha5a5_5a5a,
                      4'hf, 8'd2, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_APPLICATION_INPUT, 8'h0c, 32'h0,
                      32'h000d_6261, 4'h7, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_PS2_INPUT, 8'h0d, 32'h0,
                      32'hf01c_1c12, 4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_HALT, 8'h06, 32'h0, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_CRC_ERROR, 1'b1);
        // Recovery after a bad CRC, an unsupported opcode, and malformed len.
        expect_packet(UART_CTRL_CMD_PING, 8'h07, 32'h0, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_RESERVED, 8'h08, 32'h0, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        expect_packet(UART_CTRL_CMD_READ, 8'h09, 32'h1000_0000, 32'h0,
                      4'hf, 8'd0, UART_CTRL_STATUS_MALFORMED, 1'b0);

        // A truncated packet times out as malformed, then the parser recovers.
        send_byte(UART_CTRL_REQ_SOF);
        send_byte(UART_CTRL_VERSION);
        send_byte(UART_CTRL_CMD_WRITE);
        send_byte(8'h0a);
        wait (cmd_valid);
        @(negedge clk);
        expect_packet(UART_CTRL_CMD_PING, 8'h0b, 32'h0, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_OK, 1'b0);
        $display("UART debug TB progress: parser cases complete");

        // Memory and PC control are rejected until halt is confirmed.
        issue_bridge_req(UART_CTRL_CMD_READ, 32'h1000_0000, 32'h0, 4'hf, 8'd1);
        wait (bridge_resp.ready);
        if (bridge_resp.status != UART_CTRL_STATUS_HALT_REQUIRED)
            $error("UART debug bridge allowed memory before halt");
        else bridge_pass_count++;
        $display("UART debug TB progress: halt-required complete");

        issue_bridge_req(UART_CTRL_CMD_HALT, 32'h0, 32'h0, 4'hf, 8'd1);
        wait (debug_halt_req);
        debug_halt_ack = 1'b1;
        wait (bridge_resp.ready);
        bridge_pass_count++;
        $display("UART debug TB progress: halt complete");

        issue_bridge_req(UART_CTRL_CMD_READ, 32'h1000_0010, 32'h0, 4'hf, 8'd1);
        complete_memory(MEM_CMD_READ, 32'h1000_0010, 32'h0, 32'hcafe_f00d);

        issue_bridge_req(UART_CTRL_CMD_WRITE, 32'h1000_0014, 32'h1234_5678, 4'hf, 8'd1);
        complete_memory(MEM_CMD_WRITE, 32'h1000_0014, 32'h1234_5678, 32'h0);

        issue_bridge_req(UART_CTRL_CMD_LOAD_IMAGE, 32'h0000_0040,
                         32'h0000_0013, 4'hf, 8'd1);
        complete_memory(MEM_CMD_WRITE, 32'h0000_0040, 32'h0000_0013, 32'h0);
        $display("UART debug TB progress: memory cases complete");

        issue_bridge_req(UART_CTRL_CMD_READ_BURST, 32'h1000_0020, 32'h0, 4'hf, 8'd4);
        complete_memory(MEM_CMD_READ, 32'h1000_0020, 32'h0, 32'hfeed_beef);

        issue_bridge_req(UART_CTRL_CMD_RESET_PC, 32'h0, 32'h0, 4'hf, 8'd1);
        wait (debug_pc_rst);
        wait (bridge_resp.ready);
        bridge_pass_count++;

        issue_bridge_req(UART_CTRL_CMD_RESUME, 32'h0, 32'h0, 4'hf, 8'd1);
        wait (bridge_resp.ready);
        if (debug_halt_req) $error("UART debug resume did not clear halt request");
        else bridge_pass_count++;
        $display("UART debug TB progress: control cases complete");

        send_serial_burst_read();
        $display("UART debug TB progress: serial request sent");
        wait_for_serial_burst();
        repeat (20) @(posedge clk);
        wait (u_uart_ctrl.state == UART_CTRL_IDLE);
        check_application_input_path();
        check_ps2_input_dispatch();

        repeat (2) @(posedge clk);
        $display("UART debug TB summary: observed=%0d pass=%0d fail=%0d bridge_pass=%0d burst_beats=%0d burst_fail=%0d application_input_pass=%0d crc_errors=%0d frame_errors=%0d",
                 observed_count, pass_count, fail_count,
                 bridge_pass_count, integration_req_count,
                 integration_fail_count, application_input_pass_count,
                 crc_error_count, frame_error_count);
        if ((observed_count == 13) && (pass_count == 13) &&
            (fail_count == 0) && (bridge_pass_count == 8) &&
            (integration_req_count == 3) && (integration_fail_count == 0) &&
            (application_input_pass_count == 5) &&
            (ps2_input_request_count == 1) &&
            (crc_error_count == 1) &&
            (frame_error_count == 0)) begin
            $display("RESULT: PASS");
        end else begin
            $display("RESULT: FAIL");
        end
        $finish;
    end

endmodule
