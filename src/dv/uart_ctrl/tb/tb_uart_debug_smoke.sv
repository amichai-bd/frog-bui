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
    logic check_en;
    t_uart_ctrl_opcode expected_opcode;
    logic [7:0] expected_seq;
    logic [31:0] expected_address;
    logic [31:0] expected_data;
    logic [3:0] expected_byte_en;
    logic [7:0] expected_burst_len;
    t_uart_ctrl_status expected_status;
    logic [31:0] observed_count;
    t_uart_ctrl_cmd last_cmd;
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
    logic [15:0] integration_crc_errors;
    logic [15:0] integration_frame_errors;
    int integration_req_count;
    int integration_fail_count;

    always #5 clk = ~clk;

    initial begin
        repeat (20000) @(posedge clk);
        $display("UART debug TB summary: timeout");
        $display("RESULT: FAIL");
        $finish;
    end

    uart_ctrl_packet_rx u_uart_ctrl_packet_rx (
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
        .cmd_valid       (cmd_valid),
        .cmd             (cmd),
        .observed_count  (observed_count),
        .last_cmd        (last_cmd)
    );

    uart_ctrl_checker u_uart_ctrl_checker (
        .clk                 (clk),
        .rst                 (rst),
        .check_en            (check_en),
        .expected_opcode     (expected_opcode),
        .expected_seq        (expected_seq),
        .expected_address    (expected_address),
        .expected_data       (expected_data),
        .expected_byte_en    (expected_byte_en),
        .expected_burst_len  (expected_burst_len),
        .expected_status     (expected_status),
        .cmd_valid           (cmd_valid),
        .cmd                 (cmd),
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
        .crc_error_count    (integration_crc_errors),
        .frame_error_count  (integration_frame_errors)
    );

    always_ff @(posedge clk) begin
        if (rst) begin
            integration_req_count <= 0;
            integration_fail_count <= 0;
        end else if (integration_debug_req_valid) begin
            if (integration_debug_req.address !=
                (32'h1000_0100 + (integration_req_count * 4))) begin
                integration_fail_count <= integration_fail_count + 1;
                $error("UART burst address mismatch beat=%0d address=%08h",
                       integration_req_count, integration_debug_req.address);
            end
            integration_req_count <= integration_req_count + 1;
        end
    end

    task automatic send_byte(input logic [7:0] value);
        @(negedge clk);
        rx_data = value;
        rx_valid = 1'b1;
        @(negedge clk);
        rx_valid = 1'b0;
    endtask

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
            crc = uart_ctrl_crc16_byte(crc, bytes[byte_idx]);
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
        expected_opcode = opcode;
        expected_seq = seq;
        expected_address = address;
        expected_data = data;
        expected_byte_en = byte_en;
        expected_burst_len = burst_len;
        expected_status = status;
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
            crc = uart_ctrl_crc16_byte(crc, bytes[byte_idx]);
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

    initial begin
        rx_valid = 1'b0;
        rx_data = '0;
        rx_frame_error = 1'b0;
        check_en = 1'b1;
        bridge_req = '0;
        bridge_req_valid = 1'b0;
        debug_mem_resp = '0;
        debug_halt_ack = 1'b0;
        bridge_pass_count = 0;
        serial_rx = 1'b1;
        repeat (3) @(posedge clk);
        @(negedge clk);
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
        expect_packet(UART_CTRL_CMD_HALT, 8'h06, 32'h0, 32'h0,
                      4'hf, 8'd1, UART_CTRL_STATUS_CRC_ERROR, 1'b1);

        issue_bridge_req(UART_CTRL_CMD_HALT, 32'h0, 32'h0, 4'hf, 8'd1);
        wait (debug_halt_req);
        debug_halt_ack = 1'b1;
        wait (bridge_resp.ready);
        bridge_pass_count++;

        issue_bridge_req(UART_CTRL_CMD_READ, 32'h1000_0010, 32'h0, 4'hf, 8'd1);
        complete_memory(MEM_CMD_READ, 32'h1000_0010, 32'h0, 32'hcafe_f00d);

        issue_bridge_req(UART_CTRL_CMD_WRITE, 32'h1000_0014, 32'h1234_5678, 4'hf, 8'd1);
        complete_memory(MEM_CMD_WRITE, 32'h1000_0014, 32'h1234_5678, 32'h0);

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

        send_serial_burst_read();
        wait (integration_req_count == 3);
        repeat (20) @(posedge clk);

        repeat (2) @(posedge clk);
        $display("UART debug TB summary: observed=%0d pass=%0d fail=%0d bridge_pass=%0d burst_beats=%0d burst_fail=%0d crc_errors=%0d frame_errors=%0d",
                 observed_count, pass_count, fail_count,
                 bridge_pass_count, integration_req_count,
                 integration_fail_count, crc_error_count, frame_error_count);
        if ((observed_count == 6) && (pass_count == 6) &&
            (fail_count == 0) && (bridge_pass_count == 6) &&
            (integration_req_count == 3) && (integration_fail_count == 0) &&
            (crc_error_count == 1) &&
            (frame_error_count == 0)) begin
            $display("RESULT: PASS");
        end else begin
            $display("RESULT: FAIL");
        end
        $finish;
    end

endmodule
