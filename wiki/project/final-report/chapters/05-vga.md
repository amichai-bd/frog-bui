# 5 Text display and VGA scanout

## 5.1 Why Text Memory and Font Memory are separate

FROG's display is text-mode VGA. Software selects a character code and its cell; hardware continuously creates pixels. This avoids requiring the CPU to refresh a full pixel framebuffer. The visible screen contains 80 columns by 30 rows, with an 8-by-16-pixel glyph per cell, giving 640 by 480 visible pixels. Text Memory is a 4,096-byte mapped window, of which 2,400 bytes are scanned. Font Memory is another 4,096-byte window holding 256 glyphs, each with sixteen eight-bit rows. [2], [11]

For cell row r and column c, the text byte address is the Text base plus 80r+c. Writing 0x41 there selects the glyph indexed by uppercase A. This code agrees with ASCII in the ordinary Latin character range of the project's CP437-indexed table. The complete table also contains extended shapes and symbols; calling all 256 entries ASCII would be incorrect. The table is a curated project asset, not a newly designed typeface attributed to the report authors.

:::figure text_font

Figure 11 follows one character from a software store to a pixel. For raster position (x,y), hardware selects cell (x/8,y/16), using integer division. The cell's byte and the low four bits of y form a font address: character_code×16+glyph_row. The font row's bit indexed by x mod 8 selects foreground or background color. In this table bit zero is the leftmost pixel. Assuming the opposite bit order would mirror the glyph even if every address calculation were correct. [11]

The software font asset packs four successive glyph rows into each little-endian 32-bit word. The renderer reads individual row bytes. These representations agree because byte ordering is defined, not because C source constants visually resemble the glyph. Text and font access APIs impose bounds; their mapped storage can also be initialized through software images and reached through the host path.

## 5.2 A and B are drawn a scanline at a time

The display does not finish drawing the whole A before starting B. It scans one horizontal pixel row across the screen. Figure 12 expands the actual A and B row data from the maintained font. On scanline zero it visits row zero of A, then row zero of B, and continues through the remaining cells. On scanline one it visits row one of each. After sixteen scanlines it advances to the next text row. The initial blank glyph rows are part of the real shapes and are preserved in the drawing.

:::figure glyph_scan

This static sequence replaces the presentation's interactive glyph stepper. It distinguishes the text-grid coordinate, the glyph-row coordinate and the horizontal bit index. A character update changes a byte that later scanout reads; it does not invoke a special “draw A” instruction. Altering a font row can change every visible instance of that character, because each instance selects the same glyph storage. That is a useful consequence of indirection and also a reason to coordinate font updates carefully.

Text and font RAM reads are synchronous in the display path. The graphics engine pipelines the glyph column and row, then delays visibility and horizontal/vertical synchronization to align with the two memory reads. Correct character data with incorrectly delayed blanking would still produce a bad image. The RTL explicitly carries those timing signals alongside the data rather than assuming all paths have zero latency. [11]

## 5.3 Pixel timing, refresh and software updates

The horizontal schedule contains 640 visible pixel periods, 16 front-porch periods, 96 active-low synchronization periods and 48 back-porch periods: 800 in total. Vertically, 480 visible lines, 10 front-porch lines, 2 synchronization lines and 33 back-porch lines give 525. RGB is driven black outside the delayed visible region. Figure 13 presents the complete schedule; blanking is required time, not a region omitted from the calculation. [2], [11]

:::figure vga_timing

At the source-defined 25 MHz pixel clock, one pixel period is 40 ns. A complete line takes 800/25,000,000 = 32 µs. A complete frame takes 800×525/25,000,000 = 16.8 ms, corresponding to approximately 59.5238 Hz. These are calculations from the clock wiring and timing constants. They are not oscilloscope measurements, a measured frame rate or evidence of acceptance by every monitor. [1], [17]

Three rates must remain separate. Pixel clock counts individual pixel periods. Frame refresh counts complete raster scans. Application update rate describes how often software changes the contents, such as a Snake move every 250 or 500 ms. A host screenshot read taking roughly 150 ms is a fourth quantity: serial observation latency. None is a substitute for another. The VGA circuit continues scanning even when the CPU is waiting for input or the application has not changed a character.

## 5.4 Color, concurrency and verification limits

One eight-bit color register contains foreground and background intensity/red/green/blue indexes. The graphics engine samples it through two stages and commits the active value at frame start. Color is global to the frame, not separately stored in every text cell. The approach reduces storage and update complexity but limits visual styling. Display memory writes are also not double-buffered atomic frame swaps. A write concurrent with scanout can expose mixed content or device-dependent same-address behavior. [11]

Component tests can initialize known Text/Font contents, check mapped reads and partial writes, and compare expected scanout behavior. Integration tests add CPU-generated console content and serialized input. UART readback observes character memory, not the analog RGB waveform or monitor pixels. The genuine recordings in this report therefore retain their “text-memory readback” attribution. The later recorded VGA-oracle failures discussed in Chapter 8 are not concealed by a correct timing calculation or a visually plausible application capture.
