`timescale 1ns/1ps

module tb_mmio_smoke;
    import rv_pkg::*;

    logic clk = 1'b0;
    logic rst = 1'b1;
    logic ready_Q103H = 1'b1;
    t_mem_word_req req_Q103H = '0;
    t_mem_word_req host_req = '0;
    logic [31:0] host_rd_word;
    logic command_valid;
    logic command_ready = 1'b0;
    logic [4:0] command_channel;
    logic response_valid = 1'b0;
    logic [4:0] response_channel = '0;
    logic [11:0] response_data = '0;
    logic [11:0] joystick_x, joystick_y;
    t_fpga_inputs fpga_inputs = '0;
    t_fpga_inputs mmio_fpga_inputs;
    logic button_n = 1'b1;
    logic button_pressed;
    logic default_button_n = 1'b1;
    logic default_pressed;
    localparam int BUTTON_CYCLES = 8;
    t_vga_status vga_status = '0;
    t_mmio_ps2_status ps2_status = '0;
    t_uart_application_input_status application_input_status = '0;
    t_uart_application_input_req application_input_req;
    logic [RV_XLEN-1:0] rd_word_Q104H;
    t_fpga_outputs fpga_outputs;
    t_mmio_regs mmio_regs;
    t_mmio_ps2_pulses ps2_pulses;
    logic ps2_pop;
    t_mmio_regs saved_mmio_regs;
    int unsigned cycle_count = 0;

    always #5 clk = ~clk;
    always @(posedge clk) cycle_count <= cycle_count + 1;

    always_comb begin
        mmio_fpga_inputs = fpga_inputs;
        mmio_fpga_inputs.joystick_pressed = button_pressed;
    end
    rv_mmio dut (.fpga_inputs(mmio_fpga_inputs), .*);
    frog_joystick_button #(.DEBOUNCE_CYCLES(BUTTON_CYCLES)) u_frog_joystick_button (
        .clk(clk), .rst(rst), .button_n(button_n), .pressed(button_pressed)
    );
    frog_joystick_button u_frog_joystick_button_default (
        .clk(clk), .rst(rst), .button_n(default_button_n), .pressed(default_pressed)
    );
    frog_joystick_sampler sampler (.*);

    function automatic logic [7:0] fpga_hex(input int unsigned display);
        unique case (display)
            0:       return fpga_outputs.hex0;
            1:       return fpga_outputs.hex1;
            2:       return fpga_outputs.hex2;
            3:       return fpga_outputs.hex3;
            4:       return fpga_outputs.hex4;
            5:       return fpga_outputs.hex5;
            default: return 'x;
        endcase
    endfunction

    task automatic drive_idle;
        @(negedge clk);
        req_Q103H = '0;
    endtask

    task automatic drive_read(input logic [31:0] offset,
                              input logic [31:0] expected);
        @(negedge clk);
        req_Q103H = '{rd_en: 1'b1, wr_en: 1'b0, word_idx: offset >> 2,
                      lane_wr_en: MEM_BYTE_EN_NONE, wr_word: '0};
        @(posedge clk);
        #1;
        if (rd_word_Q104H !== expected) begin
            $fatal(1, "MMIO read offset=%08x expected=%08x actual=%08x",
                   offset, expected, rd_word_Q104H);
        end
        drive_idle();
    endtask

    task automatic drive_write(input logic [31:0] offset,
                               input logic [31:0] value,
                               input logic [3:0] lanes);
        @(negedge clk);
        req_Q103H = '{rd_en: 1'b0, wr_en: 1'b1, word_idx: offset >> 2,
                      lane_wr_en: lanes, wr_word: value};
        @(posedge clk);
        #1;
        drive_idle();
    endtask

    task automatic check_reset_values;
        if (mmio_regs.ledr !== 32'h0000_0000)
            $fatal(1, "LEDR reset mismatch actual=%08x", mmio_regs.ledr);
        if (fpga_outputs.ledr !== 10'h000)
            $fatal(1, "LEDR output reset mismatch actual=%03x", fpga_outputs.ledr);
        if (mmio_regs.vga_text_color !== FROG_VGA_TEXT_COLOR_RESET)
            $fatal(1, "VGA color reset mismatch actual=%08x", mmio_regs.vga_text_color);
        if (mmio_regs.ps2_enable !== 1'b0)
            $fatal(1, "PS2 enable reset mismatch actual=%0b", mmio_regs.ps2_enable);
        for (int unsigned display = 0; display < 6; display++) begin
            if (mmio_regs.hex[display] !== 32'h0000_0000)
                $fatal(1, "HEX%0d reset mismatch actual=%08x",
                       display, mmio_regs.hex[display]);
            if (fpga_hex(display) !== 8'h00)
                $fatal(1, "HEX%0d output reset mismatch actual=%02x",
                       display, fpga_hex(display));
        end
    endtask

    task automatic check_vga_registers;
        vga_status = '{visible: 1'b1, hblank: 1'b0, vblank: 1'b1};
        repeat (3) @(posedge clk);
        drive_read(MMIO_VGA_STATUS_OFFSET, 32'h0000_0005);

        saved_mmio_regs = mmio_regs;
        drive_write(MMIO_VGA_STATUS_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        if (mmio_regs !== saved_mmio_regs)
            $fatal(1, "VGA_STATUS write modified MMIO state");

        drive_write(MMIO_VGA_TEXT_COLOR_OFFSET, 32'h0000_002e, 4'b0001);
        drive_read(MMIO_VGA_TEXT_COLOR_OFFSET, 32'h0000_002e);
        drive_write(MMIO_VGA_TEXT_COLOR_OFFSET, 32'hffff_0000, 4'b1100);
        drive_read(MMIO_VGA_TEXT_COLOR_OFFSET, 32'h0000_002e);
    endtask

    task automatic check_hex_registers;
        logic [31:0] offset;
        logic [7:0] expected;
        for (int unsigned display = 0; display < 6; display++) begin
            offset = MMIO_HEX0_OFFSET + (display * 4);
            expected = 8'h21 + display;
            drive_write(offset, 32'hffff_0000 | expected, MEM_BYTE_EN_WORD);
            drive_read(offset, {24'b0, expected});
            if (fpga_hex(display) !== expected)
                $fatal(1, "HEX%0d output mismatch expected=%02x actual=%02x",
                       display, expected, fpga_hex(display));
        end

        drive_write(MMIO_HEX0_OFFSET, 32'h0000_003c, 4'b0001);
        drive_read(MMIO_HEX0_OFFSET, 32'h0000_003c);
        drive_write(MMIO_HEX0_OFFSET, 32'hffff_0000, 4'b1100);
        drive_read(MMIO_HEX0_OFFSET, 32'h0000_003c);
        drive_write(MMIO_HEX1_OFFSET, 32'h0000_ff00, 4'b0010);
        drive_read(MMIO_HEX1_OFFSET, 32'h0000_0022);
    endtask

    task automatic check_ledr_register;
        drive_write(MMIO_LEDR_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        drive_read(MMIO_LEDR_OFFSET, 32'h0000_03ff);
        if (fpga_outputs.ledr !== 10'h3ff)
            $fatal(1, "LEDR output mask mismatch actual=%03x", fpga_outputs.ledr);

        drive_write(MMIO_LEDR_OFFSET, 32'h0000_005a, 4'b0001);
        drive_read(MMIO_LEDR_OFFSET, 32'h0000_035a);
        drive_write(MMIO_LEDR_OFFSET, 32'h0000_0200, 4'b0010);
        drive_read(MMIO_LEDR_OFFSET, 32'h0000_025a);
        drive_write(MMIO_LEDR_OFFSET, 32'hffff_0000, 4'b1100);
        drive_read(MMIO_LEDR_OFFSET, 32'h0000_025a);
    endtask

    task automatic check_read_only_inputs;
        fpga_inputs.sw = 10'h2a5;
        fpga_inputs.key = 2'b10;
        drive_read(MMIO_SW_OFFSET, 32'h0000_02a5);
        drive_read(MMIO_KEY_OFFSET, 32'h0000_0002);

        saved_mmio_regs = mmio_regs;
        drive_write(MMIO_SW_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        if (mmio_regs !== saved_mmio_regs)
            $fatal(1, "SW write modified MMIO state");
        drive_read(MMIO_SW_OFFSET, 32'h0000_02a5);

        drive_write(MMIO_KEY_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        if (mmio_regs !== saved_mmio_regs)
            $fatal(1, "KEY write modified MMIO state");
        drive_read(MMIO_KEY_OFFSET, 32'h0000_0002);
    endtask

    task automatic check_joystick;
        logic [31:0] expected_x, expected_y;
        // Digital ADC response injection avoids vendor analog simulation.
        if (joystick_x !== 0 || joystick_y !== 0 || command_channel !== 1)
            $fatal(1, "joystick reset mismatch");
        repeat (3) begin
            @(negedge clk);
            if (!command_valid || command_channel !== 1)
                $fatal(1, "ADC command changed under backpressure");
        end
        command_ready = 1'b1;
        @(negedge clk);
        if (command_channel !== 2) $fatal(1, "ADC did not select Y");
        @(negedge clk);
        if (command_channel !== 1) $fatal(1, "ADC did not select X");
        command_ready = 1'b0;
        for (int sample = 0; sample < 5; sample++) begin
            case (sample)
                0: begin expected_x = 0; expected_y = 4095; end
                1: begin expected_x = 4095; expected_y = 0; end
                2: begin expected_x = 2048; expected_y = 2047; end
                3: begin expected_x = 1365; expected_y = 2730; end
                4: begin expected_x = 2730; expected_y = 1365; end
            endcase
            @(negedge clk);
            response_valid = 1'b1;
            response_channel = 1;
            response_data = expected_x[11:0];
            @(negedge clk);
            response_channel = 2;
            response_data = expected_y[11:0];
            @(negedge clk);
            response_valid = 1'b0;
            fpga_inputs.joystick_x = joystick_x;
            fpga_inputs.joystick_y = joystick_y;
            drive_read(MMIO_JOYSTICK_X_OFFSET, expected_x);
            drive_read(MMIO_JOYSTICK_Y_OFFSET, expected_y);
            // Simultaneous CPU X and host Y reads retain independent data.
            @(negedge clk);
            req_Q103H = '{rd_en:1'b1, wr_en:1'b0,
                word_idx:MMIO_JOYSTICK_X_OFFSET >> 2, lane_wr_en:'0, wr_word:'0};
            host_req = '{rd_en:1'b1, wr_en:1'b0,
                word_idx:MMIO_JOYSTICK_Y_OFFSET >> 2, lane_wr_en:'0, wr_word:'0};
            @(posedge clk); #1;
            if (rd_word_Q104H !== expected_x || host_rd_word !== expected_y)
                $fatal(1, "joystick simultaneous CPU/host mismatch");
            @(negedge clk);
            req_Q103H = '0;
            host_req.word_idx = MMIO_JOYSTICK_X_OFFSET >> 2;
            @(posedge clk); #1;
            if (host_rd_word !== expected_x) $fatal(1, "host X mismatch");
            @(negedge clk);
            host_req = '0;
            // All byte-lane combinations must leave read-only samples intact.
            saved_mmio_regs = mmio_regs;
            for (int lanes = 1; lanes < 16; lanes++) begin
                drive_write(MMIO_JOYSTICK_X_OFFSET, '1, lanes[3:0]);
                drive_write(MMIO_JOYSTICK_Y_OFFSET, '1, lanes[3:0]);
                for (int axis = 0; axis < 2; axis++) begin
                    @(negedge clk);
                    host_req = '{rd_en:1'b0, wr_en:1'b1,
                        word_idx:(axis ? MMIO_JOYSTICK_Y_OFFSET : MMIO_JOYSTICK_X_OFFSET) >> 2,
                        lane_wr_en:lanes[3:0], wr_word:'1};
                    @(negedge clk);
                    host_req = '0;
                end
            end
            if (mmio_regs !== saved_mmio_regs)
                $fatal(1, "joystick writes changed peripheral state");
            drive_read(MMIO_JOYSTICK_X_OFFSET, expected_x);
            drive_read(MMIO_JOYSTICK_Y_OFFSET, expected_y);
            ready_Q103H = 1'b0;
            fpga_inputs.joystick_y = ~joystick_y;
            repeat (3) begin
                @(posedge clk); #1;
                if (rd_word_Q104H !== expected_y)
                    $fatal(1, "joystick held response changed");
            end
            @(negedge clk);
            ready_Q103H = 1'b1;
            fpga_inputs.joystick_y = joystick_y;
        end
        @(negedge clk);
        rst = 1'b1;
        @(negedge clk);
        if (joystick_x !== 0 || joystick_y !== 0 || command_valid !== 0)
            $fatal(1, "joystick reset did not clear samples/commands");
        rst = 1'b0;
        fpga_inputs.joystick_x = 0;
        fpga_inputs.joystick_y = 0;
        $display("Joystick checks: sampler/backpressure/reset/CPU/host/read-only/hold passed");
    endtask

    task automatic check_button;
        // Drive off-clock; the public output must wait two CDC stages plus N samples.
        for (int state_value = 1; state_value >= 0; state_value--) begin
            @(negedge clk); #2;
            button_n = !state_value[0];
            repeat (BUTTON_CYCLES + 1) begin
                @(posedge clk); #1;
                if (button_pressed !== !state_value[0])
                    $fatal(1, "button changed before qualification");
            end
            @(posedge clk); #1;
            if (button_pressed !== state_value[0])
                $fatal(1, "button did not change at qualification");
            drive_read(MMIO_JOYSTICK_STATUS_OFFSET, state_value);
            @(negedge clk);
            host_req = '{rd_en:1'b1, wr_en:1'b0,
                word_idx:MMIO_JOYSTICK_STATUS_OFFSET >> 2, lane_wr_en:'0, wr_word:'0};
            @(posedge clk); #1;
            if (host_rd_word !== state_value) $fatal(1, "host button mismatch");
            @(negedge clk); host_req = '0;
            saved_mmio_regs = mmio_regs;
            for (int lanes = 1; lanes < 16; lanes++) begin
                drive_write(MMIO_JOYSTICK_STATUS_OFFSET, '1, lanes[3:0]);
                @(negedge clk);
                host_req = '{rd_en:1'b0, wr_en:1'b1,
                    word_idx:MMIO_JOYSTICK_STATUS_OFFSET >> 2,
                    lane_wr_en:lanes[3:0], wr_word:'1};
                @(negedge clk); host_req = '0;
            end
            if (mmio_regs !== saved_mmio_regs) $fatal(1, "button write changed MMIO state");
            drive_read(MMIO_JOYSTICK_STATUS_OFFSET, state_value);
            // Repeated short opposite pulses cannot accumulate into an edge.
            repeat (3) begin
                @(negedge clk); #2; button_n = state_value[0];
                repeat (BUTTON_CYCLES - 1) begin
                    @(posedge clk); #1;
                    if (button_pressed !== state_value[0]) $fatal(1, "button bounce leaked");
                end
                @(negedge clk); #2; button_n = !state_value[0];
                repeat (BUTTON_CYCLES + 3) begin
                    @(posedge clk); #1;
                    if (button_pressed !== state_value[0]) $fatal(1, "button bounce accumulated");
                end
            end
        end
        // A live transition cannot change a CPU response held by ready.
        drive_read(MMIO_JOYSTICK_STATUS_OFFSET, 0);
        ready_Q103H = 0;
        button_n = 0;
        repeat (BUTTON_CYCLES + 4) begin
            @(posedge clk); #1;
            if (rd_word_Q104H !== 0) $fatal(1, "held button read changed");
        end
        @(negedge clk); ready_Q103H = 1;
        drive_read(MMIO_JOYSTICK_STATUS_OFFSET, 1);
        // Reset while held clears pressed; the held input must qualify again.
        @(negedge clk); rst = 1;
        @(negedge clk);
        if (button_pressed !== 0) $fatal(1, "button reset mismatch");
        rst = 0;
        repeat (BUTTON_CYCLES + 1) begin
            @(posedge clk); #1;
            if (button_pressed !== 0) $fatal(1, "held-at-reset button qualified early");
        end
        @(posedge clk); #1;
        if (button_pressed !== 1) $fatal(1, "held-at-reset button missing");
        @(negedge clk); button_n = 1;
        repeat (BUTTON_CYCLES + 3) @(negedge clk);
        drive_read(MMIO_JOYSTICK_STATUS_OFFSET, 0);
        // Exercise the actual board default as well as the accelerated bounce test.
        for (int state_value = 1; state_value >= 0; state_value--) begin
            @(negedge clk); #2; default_button_n = !state_value[0];
            repeat (250001) begin
                @(posedge clk); #1;
                if (default_pressed !== !state_value[0]) $fatal(1, "default debounce early");
            end
            @(posedge clk); #1;
            if (default_pressed !== state_value[0]) $fatal(1, "default debounce late");
        end
        $display("Joystick button checks: CDC/debounce/bounce/reset/CPU/host/read-only/hold/default-250000 passed");
    endtask

    task automatic check_unmapped_access;
        saved_mmio_regs = mmio_regs;
        drive_read(32'h0000_0064, 32'h0000_0000);
        drive_write(32'h0000_0064, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        if (mmio_regs !== saved_mmio_regs)
            $fatal(1, "unmapped write modified MMIO state");
        drive_read(32'h0000_fffc, 32'h0000_0000);
    endtask

    task automatic check_uart_registers;
        application_input_status = '{
            data:                8'h35,
            ready:               1'b1,
            count:               1,
            default:             '0
        };
        drive_read(MMIO_STATUS_OFFSET, 32'h0000_0011);

        @(negedge clk);
        ready_Q103H = 1'b0;
        req_Q103H = '{rd_en: 1'b1, wr_en: 1'b0,
                      word_idx: MMIO_RX_DATA_OFFSET >> 2,
                      lane_wr_en: MEM_BYTE_EN_NONE, wr_word: '0};
        @(posedge clk);
        #1;
        if (application_input_req.pop)
            $fatal(1, "UART RX popped while MMIO stage was held");
        @(negedge clk);
        ready_Q103H = 1'b1;
        @(posedge clk);
        #1;
        if (!application_input_req.pop || (rd_word_Q104H !== 32'h0000_0035))
            $fatal(1, "UART RX accepted-read mismatch pop=%0b data=%08x",
                   application_input_req.pop, rd_word_Q104H);
        drive_idle();

        @(negedge clk);
        req_Q103H = '{rd_en: 1'b0, wr_en: 1'b1,
                      word_idx: MMIO_TX_DATA_OFFSET >> 2,
                      lane_wr_en: 4'b0001, wr_word: 32'h0000_0041};
        @(posedge clk);
        #1;
        if (application_input_req != '0)
            $fatal(1, "reserved UART TX write produced input side effect request=%p",
                   application_input_req);
        drive_idle();

        @(negedge clk);
        req_Q103H = '{rd_en: 1'b0, wr_en: 1'b1,
                      word_idx: MMIO_TX_DATA_OFFSET >> 2,
                      lane_wr_en: 4'b0010, wr_word: 32'h0000_4100};
        @(posedge clk);
        #1;
        if (application_input_req != '0)
            $fatal(1, "reserved UART TX lane write produced input side effect");
        drive_idle();

        @(negedge clk);
        req_Q103H = '{rd_en: 1'b0, wr_en: 1'b1,
                      word_idx: MMIO_CONTROL_OFFSET >> 2,
                      lane_wr_en: 4'b0001, wr_word: 32'h0000_0003};
        @(posedge clk);
        #1;
        if (!application_input_req.clear || !application_input_req.clear_errors)
            $fatal(1, "UART control W1P decode mismatch request=%p",
                   application_input_req);
        drive_idle();

        saved_mmio_regs = mmio_regs;
        drive_write(MMIO_STATUS_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        drive_write(MMIO_RX_DATA_OFFSET, 32'hffff_ffff, MEM_BYTE_EN_WORD);
        if (mmio_regs !== saved_mmio_regs)
            $fatal(1, "UART read-only write modified board MMIO state");
    endtask

    task automatic check_ready_hold;
        drive_read(MMIO_HEX0_OFFSET, 32'h0000_003c);
        // drive_read returns on the safe negedge after clearing the request.
        // Assert hold here so no ready-high idle edge can advance Q104H first.
        ready_Q103H = 1'b0;
        req_Q103H = '{rd_en: 1'b1, wr_en: 1'b0,
                      word_idx: MMIO_KEY_OFFSET >> 2,
                      lane_wr_en: MEM_BYTE_EN_NONE, wr_word: '0};
        repeat (2) begin
            @(posedge clk);
            #1;
            if (rd_word_Q104H !== 32'h0000_003c) begin
                $fatal(1, {"held MMIO response changed: cycle=%0d expected=%08x ",
                           "actual=%08x ready=%0b rd_en=%0b wr_en=%0b ",
                           "word_idx=%08x lanes=%04b wr_word=%08x"},
                       cycle_count, 32'h0000_003c, rd_word_Q104H,
                       ready_Q103H, req_Q103H.rd_en, req_Q103H.wr_en,
                       req_Q103H.word_idx, req_Q103H.lane_wr_en,
                       req_Q103H.wr_word);
            end
        end
        @(negedge clk);
        ready_Q103H = 1'b1;
        @(posedge clk);
        #1;
        if (rd_word_Q104H !== 32'h0000_0002) begin
            $fatal(1, {"MMIO response did not advance: cycle=%0d expected=%08x ",
                       "actual=%08x ready=%0b rd_en=%0b wr_en=%0b ",
                       "word_idx=%08x lanes=%04b wr_word=%08x"},
                   cycle_count, 32'h0000_0002, rd_word_Q104H,
                   ready_Q103H, req_Q103H.rd_en, req_Q103H.wr_en,
                   req_Q103H.word_idx, req_Q103H.lane_wr_en,
                   req_Q103H.wr_word);
        end
        drive_idle();
    endtask

    initial begin
        req_Q103H = '0;
        fpga_inputs = '0;
        vga_status = '0;
        ps2_status = '0;
        ps2_status.fifo_empty = 1'b1;
        ready_Q103H = 1'b1;
        rst = 1'b1;

        repeat (2) @(posedge clk);
        @(negedge clk);
        #1;
        check_reset_values();
        rst = 1'b0;
        @(posedge clk);
        #1;

        check_joystick();
        check_button();
        check_hex_registers();
        check_ledr_register();
        check_vga_registers();
        check_read_only_inputs();
        check_uart_registers();
        check_unmapped_access();
        check_ready_hold();

        $display("MMIO TB summary: reset/read/write/mask/partial/read-only/UART/VGA/unmapped/ready checks passed");
        $display("RESULT: PASS");
        $finish;
    end
endmodule
