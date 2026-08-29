`timescale 1ns/1ps

module tb_vga_smoke;
    import rv_pkg::*;

    logic clk = 1'b0;
    logic clk_25MHz = 1'b0;
    logic rst = 1'b1;

    logic [RV_ADDR_W-1:0] imem_word_addr_Q100H = '0;
    logic                 imem_rd_en_Q100H = 1'b0;
    t_core2mem_req        core2dmem_req_Q103H = '0;
    logic                 core2dmem_req_valid_Q103H = 1'b0;
    logic                 core2dmem_ready_Q103H = 1'b1;
    t_host_mem_req       host_mem_req = '0;
    t_fpga_inputs         fpga_inputs = '0;

    logic [RV_INSN_W-1:0] imem_instruction_Q101H;
    logic [RV_XLEN-1:0]   dmem_rd_data_Q104H;
    logic                 host_mem_req_ready;
    t_host_mem_resp      host_mem_resp;
    t_fpga_outputs        fpga_outputs;
    t_mmio_regs           mmio_regs;
    t_vga_outputs         vga_outputs;
    t_vga_status          vga_status;

    int unsigned memory_checks = 0;
    int unsigned pixel_checks = 0;
    int unsigned timing_checks = 0;

    always #5 clk = ~clk;
    always #20 clk_25MHz = ~clk_25MHz;

    rv_memory_subsystem dut (
        .clk                        (clk),
        .clk_25MHz                  (clk_25MHz),
        .rst                        (rst),
        .rst_25MHz                  (rst),
        .imem_word_addr_Q100H       (imem_word_addr_Q100H),
        .imem_rd_en_Q100H           (imem_rd_en_Q100H),
        .core2dmem_req_Q103H        (core2dmem_req_Q103H),
        .core2dmem_req_valid_Q103H  (core2dmem_req_valid_Q103H),
        .core2dmem_ready_Q103H      (core2dmem_ready_Q103H),
        .host_mem_req              (host_mem_req),
        .fpga_inputs                (fpga_inputs),
        .application_input_host_req       ('0),
        .application_input_host_req_valid (1'b0),
        .imem_instruction_Q101H     (imem_instruction_Q101H),
        .dmem_rd_data_Q104H         (dmem_rd_data_Q104H),
        .host_mem_req_ready         (host_mem_req_ready),
        .host_mem_resp             (host_mem_resp),
        .fpga_outputs               (fpga_outputs),
        .mmio_regs                  (mmio_regs),
        .vga_outputs                (vga_outputs),
        .vga_status                 (vga_status),
        .application_input_host_resp ()
    );

    task automatic host_idle;
        @(negedge clk);
        host_mem_req = '0;
    endtask

    task automatic host_write(input logic [31:0] address,
                               input logic [31:0] value,
                               input logic [3:0] byte_en);
        @(negedge clk);
        host_mem_req = '{cmd: MEM_CMD_WRITE, address: address,
                          wr_data: value, byte_en: byte_en};
        while (!host_mem_req_ready) @(negedge clk);
        @(posedge clk);
        #1;
        if (host_mem_resp.status !== HOST_MEM_STATUS_DONE)
            $fatal(1, "VGA write failed address=%08x status=%02x",
                   address, host_mem_resp.status);
        memory_checks++;
        host_idle();
    endtask

    task automatic host_read(input logic [31:0] address,
                              input logic [31:0] expected);
        @(negedge clk);
        host_mem_req = '{cmd: MEM_CMD_READ, address: address,
                          wr_data: '0, byte_en: MEM_BYTE_EN_WORD};
        while (!host_mem_req_ready) @(negedge clk);
        @(posedge clk);
        #1;
        if (host_mem_resp.status !== HOST_MEM_STATUS_DONE)
            $fatal(1, "VGA read failed address=%08x status=%02x",
                   address, host_mem_resp.status);
        if (host_mem_resp.rd_data !== expected)
            $fatal(1, "VGA read mismatch address=%08x expected=%08x actual=%08x",
                   address, expected, host_mem_resp.rd_data);
        memory_checks++;
        host_idle();
    endtask

    task automatic check_live_cpu_host_access;
        // Independent DMEM words complete in the same cycle on separate ports.
        @(negedge clk);
        core2dmem_req_Q103H = '{cmd: MEM_CMD_WRITE,
            address: FROG_DMEM_BASE_ADDR + 32'h10,
            wr_data: 32'hc001_cafe, byte_en: MEM_BYTE_EN_WORD, is_signed: 1'b0};
        core2dmem_req_valid_Q103H = 1'b1;
        host_mem_req = '{cmd: MEM_CMD_WRITE,
            address: FROG_DMEM_BASE_ADDR + 32'h14,
            wr_data: 32'hb057_f00d, byte_en: MEM_BYTE_EN_WORD};
        #1;
        if (!host_mem_req_ready) $fatal(1, "parallel DMEM words were backpressured");
        @(posedge clk);
        #1;
        if (host_mem_resp.status !== HOST_MEM_STATUS_DONE)
            $fatal(1, "parallel DMEM host write did not complete");
        @(negedge clk);
        core2dmem_req_Q103H = '0;
        core2dmem_req_valid_Q103H = 1'b0;
        host_mem_req = '0;
        host_read(FROG_DMEM_BASE_ADDR + 32'h10, 32'hc001_cafe);
        host_read(FROG_DMEM_BASE_ADDR + 32'h14, 32'hb057_f00d);

        // A same-word host poke waits; the CPU store commits first and is not dropped.
        @(negedge clk);
        core2dmem_req_Q103H = '{cmd: MEM_CMD_WRITE,
            address: FROG_DMEM_BASE_ADDR + 32'h18,
            wr_data: 32'h1111_2222, byte_en: MEM_BYTE_EN_WORD, is_signed: 1'b0};
        core2dmem_req_valid_Q103H = 1'b1;
        host_mem_req = '{cmd: MEM_CMD_WRITE,
            address: FROG_DMEM_BASE_ADDR + 32'h18,
            wr_data: 32'h3333_4444, byte_en: MEM_BYTE_EN_WORD};
        #1;
        if (host_mem_req_ready) $fatal(1, "same-word DMEM collision was accepted");
        @(posedge clk);
        @(negedge clk);
        core2dmem_req_Q103H = '0;
        core2dmem_req_valid_Q103H = 1'b0;
        #1;
        if (!host_mem_req_ready) $fatal(1, "same-word DMEM host request stayed blocked");
        @(posedge clk);
        #1;
        if (host_mem_resp.status !== HOST_MEM_STATUS_DONE)
            $fatal(1, "deferred DMEM host poke did not complete");
        host_idle();
        host_read(FROG_DMEM_BASE_ADDR + 32'h18, 32'h3333_4444);

        // Distinct MMIO registers update together through CPU and host paths.
        @(negedge clk);
        core2dmem_req_Q103H = '{cmd: MEM_CMD_WRITE,
            address: FROG_MMIO_BASE_ADDR + MMIO_LEDR_OFFSET,
            wr_data: 32'h0000_0155, byte_en: MEM_BYTE_EN_WORD, is_signed: 1'b0};
        core2dmem_req_valid_Q103H = 1'b1;
        host_mem_req = '{cmd: MEM_CMD_WRITE,
            address: FROG_MMIO_BASE_ADDR + MMIO_HEX0_OFFSET,
            wr_data: 32'h0000_003f, byte_en: MEM_BYTE_EN_WORD};
        #1;
        if (!host_mem_req_ready) $fatal(1, "parallel MMIO registers were backpressured");
        @(posedge clk);
        @(negedge clk);
        core2dmem_req_Q103H = '0;
        core2dmem_req_valid_Q103H = 1'b0;
        host_mem_req = '0;
        host_read(FROG_MMIO_BASE_ADDR + MMIO_LEDR_OFFSET, 32'h0000_0155);
        host_read(FROG_MMIO_BASE_ADDR + MMIO_HEX0_OFFSET, 32'h0000_003f);

        // VGA keeps scanout independent and serializes its single CPU/host port.
        @(negedge clk);
        core2dmem_req_Q103H = '{cmd: MEM_CMD_WRITE,
            address: FROG_VGA_TEXT_BASE_ADDR,
            wr_data: 32'h4141_4141, byte_en: MEM_BYTE_EN_WORD, is_signed: 1'b0};
        core2dmem_req_valid_Q103H = 1'b1;
        host_mem_req = '{cmd: MEM_CMD_WRITE,
            address: FROG_VGA_TEXT_BASE_ADDR + 4,
            wr_data: 32'h4242_4242, byte_en: MEM_BYTE_EN_WORD};
        #1;
        if (host_mem_req_ready) $fatal(1, "shared VGA CPU/host port did not backpressure");
        @(posedge clk);
        @(negedge clk);
        core2dmem_req_Q103H = '0;
        core2dmem_req_valid_Q103H = 1'b0;
        @(posedge clk);
        #1;
        if (host_mem_resp.status !== HOST_MEM_STATUS_DONE)
            $fatal(1, "deferred VGA host poke did not complete");
        host_idle();
        host_read(FROG_VGA_TEXT_BASE_ADDR, 32'h4141_4141);
        host_read(FROG_VGA_TEXT_BASE_ADDR + 4, 32'h4242_4242);
    endtask

    task automatic initialize_vga_memories;
        // The testbench, rather than synthesizable RTL, owns deterministic
        // simulation contents for every scanout-visible text/font location.
        for (int unsigned byte_addr = 0;
             byte_addr < FROG_VGA_TEXT_SIZE_BYTES;
             byte_addr += 4) begin
            host_write(FROG_VGA_TEXT_BASE_ADDR + byte_addr, '0, MEM_BYTE_EN_WORD);
        end
        for (int unsigned byte_addr = 0;
             byte_addr < FROG_VGA_FONT_SIZE_BYTES;
             byte_addr += 4) begin
            host_write(FROG_VGA_FONT_BASE_ADDR + byte_addr, '0, MEM_BYTE_EN_WORD);
        end
    endtask

    task automatic wait_pixel(input int unsigned expected_x,
                              input int unsigned expected_y);
        do begin
            @(posedge clk_25MHz);
            #1;
        end while ((dut.u_rv_vga_subsystem.u_rv_vga_sync_gen.pixel_x != expected_x) ||
                   (dut.u_rv_vga_subsystem.u_rv_vga_sync_gen.pixel_y != expected_y));
    endtask

    task automatic check_pixel_pipeline;
        // Reset timing/pipeline state without clearing the inferred memories.
        @(negedge clk_25MHz);
        rst = 1'b1;
        repeat (3) @(posedge clk_25MHz);
        repeat (3) @(posedge clk);
        @(negedge clk_25MHz);
        rst = 1'b0;

        // Exercise a non-reset global palette and wait until it is applied at
        // the next frame boundary.
        host_write(FROG_MMIO_BASE_ADDR + MMIO_VGA_TEXT_COLOR_OFFSET,
                    32'h0000_002e, MEM_BYTE_EN_WORD);
        host_read(FROG_MMIO_BASE_ADDR + MMIO_VGA_TEXT_COLOR_OFFSET, 32'h0000_002e);
        wait_pixel(0, 0);

        // Two synchronous memory reads delay pixel (0,0) by two pixel clocks.
        repeat (2) @(posedge clk_25MHz);
        #1;
        if (!vga_status.visible || vga_outputs.r !== 4'h0 ||
            vga_outputs.g !== 4'ha || vga_outputs.b !== 4'h0)
            $fatal(1, "foreground pixel mismatch rgb=%x%x%x visible=%0b",
                   vga_outputs.r, vga_outputs.g, vga_outputs.b, vga_status.visible);
        pixel_checks++;

        @(posedge clk_25MHz);
        #1;
        if (!vga_status.visible || vga_outputs.r !== 4'hf ||
            vga_outputs.g !== 4'hf || vga_outputs.b !== 4'h5)
            $fatal(1, "background pixel mismatch rgb=%x%x%x visible=%0b",
                   vga_outputs.r, vga_outputs.g, vga_outputs.b, vga_status.visible);
        pixel_checks++;

        repeat (8) @(posedge clk);
        host_read(FROG_MMIO_BASE_ADDR + MMIO_VGA_STATUS_OFFSET, 32'h0000_0001);
        timing_checks++;
    endtask

    task automatic check_scanout_known;
        // Cover a complete raster after testbench-owned memory initialization,
        // including every visible text cell and the generated blanking interval.
        for (int unsigned pixel = 0;
             pixel < FROG_VGA_H_TOTAL * FROG_VGA_V_TOTAL;
             pixel++) begin
            @(posedge clk_25MHz);
            #1;
            if ($isunknown(vga_outputs) || $isunknown(vga_status))
                $fatal(1, "VGA scanout has unknown output at pixel=%0d", pixel);
        end
        pixel_checks++;
    endtask

    task automatic check_timing;
        wait_pixel(FROG_VGA_H_VISIBLE, 0);
        repeat (12) @(posedge clk);
        host_read(FROG_MMIO_BASE_ADDR + MMIO_VGA_STATUS_OFFSET, 32'h0000_0002);
        timing_checks++;

        wait_pixel(FROG_VGA_H_VISIBLE + FROG_VGA_H_FRONT_PORCH, 0);
        if (dut.u_rv_vga_subsystem.u_rv_vga_sync_gen.sync_outputs.hs !== 1'b0)
            $fatal(1, "HS did not assert at pixel %0d", FROG_VGA_H_VISIBLE + FROG_VGA_H_FRONT_PORCH);
        timing_checks++;

        wait_pixel(FROG_VGA_H_VISIBLE + FROG_VGA_H_FRONT_PORCH + FROG_VGA_H_SYNC, 0);
        if (dut.u_rv_vga_subsystem.u_rv_vga_sync_gen.sync_outputs.hs !== 1'b1)
            $fatal(1, "HS did not deassert after %0d clocks", FROG_VGA_H_SYNC);
        timing_checks++;

        wait_pixel(0, FROG_VGA_V_VISIBLE);
        // Allow the two-pixel graphics pipeline plus the two-flop CPU-domain
        // status synchronizer to settle after the vertical boundary.
        repeat (16) @(posedge clk);
        host_read(FROG_MMIO_BASE_ADDR + MMIO_VGA_STATUS_OFFSET, 32'h0000_0004);
        timing_checks++;

        wait_pixel(0, FROG_VGA_V_VISIBLE + FROG_VGA_V_FRONT_PORCH);
        if (dut.u_rv_vga_subsystem.u_rv_vga_sync_gen.sync_outputs.vs !== 1'b0)
            $fatal(1, "VS did not assert at line %0d", FROG_VGA_V_VISIBLE + FROG_VGA_V_FRONT_PORCH);
        timing_checks++;

        wait_pixel(0, FROG_VGA_V_VISIBLE + FROG_VGA_V_FRONT_PORCH + FROG_VGA_V_SYNC);
        if (dut.u_rv_vga_subsystem.u_rv_vga_sync_gen.sync_outputs.vs !== 1'b1)
            $fatal(1, "VS did not deassert after %0d lines", FROG_VGA_V_SYNC);
        timing_checks++;
    endtask

    initial begin
        repeat (4) @(posedge clk);
        repeat (2) @(posedge clk_25MHz);
        @(negedge clk);
        rst = 1'b0;

        check_live_cpu_host_access();
        initialize_vga_memories();

        host_write(FROG_VGA_TEXT_BASE_ADDR, 32'h4142_4344, MEM_BYTE_EN_WORD);
        host_read(FROG_VGA_TEXT_BASE_ADDR, 32'h4142_4344);
        host_write(FROG_VGA_TEXT_BASE_ADDR + 1, 32'h0000_005a, MEM_BYTE_EN_BYTE);
        host_read(FROG_VGA_TEXT_BASE_ADDR, 32'h4142_5a44);
        host_write(FROG_VGA_TEXT_BASE_ADDR + FROG_VGA_TEXT_SIZE_BYTES - 4,
                    32'hdead_beef, MEM_BYTE_EN_WORD);
        host_read(FROG_VGA_TEXT_BASE_ADDR + FROG_VGA_TEXT_SIZE_BYTES - 4,
                   32'hdead_beef);
        host_write(FROG_VGA_FONT_BASE_ADDR + 4, 32'h1020_3040, MEM_BYTE_EN_WORD);
        host_read(FROG_VGA_FONT_BASE_ADDR + 4, 32'h1020_3040);
        host_write(FROG_VGA_FONT_BASE_ADDR + 6, 32'h0000_005a, MEM_BYTE_EN_BYTE);
        host_read(FROG_VGA_FONT_BASE_ADDR + 4, 32'h105a_3040);
        host_write(FROG_VGA_FONT_BASE_ADDR + FROG_VGA_FONT_SIZE_BYTES - 4,
                    32'h0123_4567, MEM_BYTE_EN_WORD);
        host_read(FROG_VGA_FONT_BASE_ADDR + FROG_VGA_FONT_SIZE_BYTES - 4,
                   32'h0123_4567);

        // Cell zero contains 'A'; bit 0 sets only the leftmost pixel.
        host_write(FROG_VGA_TEXT_BASE_ADDR, 32'h0000_0041, MEM_BYTE_EN_WORD);
        host_write(FROG_VGA_FONT_BASE_ADDR + (8'h41 * FROG_VGA_GLYPH_HEIGHT),
                    32'h0000_0001, MEM_BYTE_EN_WORD);
        host_read(FROG_VGA_FONT_BASE_ADDR + (8'h41 * FROG_VGA_GLYPH_HEIGHT),
                   32'h0000_0001);

        check_pixel_pipeline();
        check_scanout_known();
        check_timing();

        $display("VGA TB summary: memory=%0d pixel=%0d timing=%0d",
                 memory_checks, pixel_checks, timing_checks);
        $display("RESULT: PASS");
        $finish;
    end

    initial begin
        // The full-raster known-output check adds one 16.8 ms VGA frame.
        #70ms;
        $fatal(1, "VGA smoke timeout");
    end

endmodule
