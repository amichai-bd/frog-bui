/* Generated from cfg/memory_map.yaml; do not edit.
 * Canonical model SHA-256: 3b2d7f73d657e5ddc2b052ece93454eedc4fc0637291ef0bf51bf618218d5d0c
 * Regenerate with: python tools/build/frog_builder.py -memory_map_generate -json
 */

#ifndef FROG_MEMORY_MAP_H
#define FROG_MEMORY_MAP_H

#define FROG_IMEM_BASE 0x00000000u /* cfg: regions.imem.base */
#define FROG_IMEM_SIZE 0x00010000u /* cfg: regions.imem.size */

#define FROG_DMEM_BASE 0x10000000u /* cfg: regions.dmem.base */
#define FROG_DMEM_SIZE 0x00010000u /* cfg: regions.dmem.size */

#define FROG_MMIO_BASE 0x20000000u /* cfg: regions.mmio.base */
#define FROG_MMIO_SIZE 0x00010000u /* cfg: regions.mmio.size */

#define FROG_UART_CTRL_BASE 0x20000000u /* cfg: regions.uart_ctrl.base */
#define FROG_UART_CTRL_SIZE 0x00000100u /* cfg: regions.uart_ctrl.size */

#define FROG_VGA_TEXT_BASE 0x20001000u /* cfg: regions.vga_text.base */
#define FROG_VGA_TEXT_SIZE 0x00001000u /* cfg: regions.vga_text.size */

#define FROG_VGA_FONT_BASE 0x20002000u /* cfg: regions.vga_font.base */
#define FROG_VGA_FONT_SIZE 0x00001000u /* cfg: regions.vga_font.size */

/* Device-register offsets are relative to FROG_MMIO_BASE. */
#define FROG_MMIO_STATUS_OFFSET 0x00000000u /* cfg: registers.uart_ctrl.offsets.status */
#define FROG_MMIO_CONTROL_OFFSET 0x00000004u /* cfg: registers.uart_ctrl.offsets.control */
#define FROG_MMIO_RX_DATA_OFFSET 0x00000008u /* cfg: registers.uart_ctrl.offsets.rx_data */
#define FROG_MMIO_TX_DATA_OFFSET 0x0000000cu /* cfg: registers.uart_ctrl.offsets.tx_data */
#define FROG_MMIO_DEBUG_ADDR_OFFSET 0x00000010u /* cfg: registers.uart_ctrl.offsets.debug_addr */
#define FROG_MMIO_DEBUG_DATA_OFFSET 0x00000014u /* cfg: registers.uart_ctrl.offsets.debug_data */
#define FROG_MMIO_HEX0_OFFSET 0x00000020u /* cfg: registers.board.offsets.hex0 */
#define FROG_MMIO_HEX1_OFFSET 0x00000024u /* cfg: registers.board.offsets.hex1 */
#define FROG_MMIO_HEX2_OFFSET 0x00000028u /* cfg: registers.board.offsets.hex2 */
#define FROG_MMIO_HEX3_OFFSET 0x0000002cu /* cfg: registers.board.offsets.hex3 */
#define FROG_MMIO_HEX4_OFFSET 0x00000030u /* cfg: registers.board.offsets.hex4 */
#define FROG_MMIO_HEX5_OFFSET 0x00000034u /* cfg: registers.board.offsets.hex5 */
#define FROG_MMIO_LEDR_OFFSET 0x00000038u /* cfg: registers.board.offsets.ledr */
#define FROG_MMIO_SW_OFFSET 0x0000003cu /* cfg: registers.board.offsets.switches */
#define FROG_MMIO_JOYSTICK_X_OFFSET 0x00000058u /* cfg: registers.board.offsets.joystick_x */
#define FROG_MMIO_JOYSTICK_Y_OFFSET 0x0000005cu /* cfg: registers.board.offsets.joystick_y */
#define FROG_MMIO_JOYSTICK_STATUS_OFFSET 0x00000060u /* cfg: registers.board.offsets.joystick_status */
#define FROG_MMIO_KEY_OFFSET 0x00000040u /* cfg: registers.board.offsets.keys */
#define FROG_MMIO_VGA_TEXT_COLOR_OFFSET 0x00000044u /* cfg: registers.board.offsets.vga_text_color */
#define FROG_MMIO_VGA_STATUS_OFFSET 0x00000048u /* cfg: registers.board.offsets.vga_status */
#define FROG_MMIO_PS2_DATA_OFFSET 0x0000004cu /* cfg: registers.board.offsets.ps2_data */
#define FROG_MMIO_PS2_STATUS_OFFSET 0x00000050u /* cfg: registers.board.offsets.ps2_status */
#define FROG_MMIO_PS2_CONTROL_OFFSET 0x00000054u /* cfg: registers.board.offsets.ps2_control */

/* Public masks exclude reserved bits, which hardware reads as zero. */
#define FROG_MMIO_UART_STATUS_INPUT_READY_MASK 0x00000001u
#define FROG_MMIO_UART_STATUS_INPUT_FULL_MASK 0x00000004u
#define FROG_MMIO_UART_STATUS_INPUT_COUNT_MASK 0x000001f0u
#define FROG_MMIO_UART_STATUS_INPUT_COUNT_SHIFT 4u
#define FROG_MMIO_UART_STATUS_INPUT_OVERFLOW_MASK 0x00000200u
#define FROG_MMIO_UART_STATUS_MASK 0x000003f5u
#define FROG_MMIO_UART_RX_DATA_MASK 0x000000ffu
#define FROG_MMIO_UART_CONTROL_CLEAR_RX_MASK 0x00000001u
#define FROG_MMIO_UART_CONTROL_CLEAR_ERRORS_MASK 0x00000002u
#define FROG_MMIO_UART_CONTROL_WR_MASK 0x00000003u
#define FROG_UART_APPLICATION_INPUT_FIFO_DEPTH 16u
#define FROG_MMIO_HEX_MASK 0x000000ffu
#define FROG_MMIO_LEDR_MASK 0x000003ffu
#define FROG_MMIO_SWITCHES_MASK 0x000003ffu
#define FROG_MMIO_JOYSTICK_X_MASK 0x00000fffu
#define FROG_MMIO_JOYSTICK_Y_MASK 0x00000fffu
#define FROG_MMIO_JOYSTICK_STATUS_MASK 0x00000001u
#define FROG_MMIO_KEYS_MASK 0x00000003u
#define FROG_MMIO_VGA_TEXT_COLOR_MASK 0x000000ffu
#define FROG_MMIO_VGA_STATUS_MASK 0x00000007u
#define FROG_MMIO_VGA_STATUS_VISIBLE_MASK 0x00000001u
#define FROG_MMIO_VGA_STATUS_HBLANK_MASK 0x00000002u
#define FROG_MMIO_VGA_STATUS_VBLANK_MASK 0x00000004u
#define FROG_MMIO_PS2_DATA_SCAN_CODE_MASK 0x000000ffu
#define FROG_MMIO_PS2_DATA_PARITY_MASK 0x00000100u
#define FROG_MMIO_PS2_DATA_FRAME_MASK 0x00000200u
#define FROG_MMIO_PS2_DATA_MASK 0x000003ffu
#define FROG_MMIO_PS2_STATUS_VALID_MASK 0x00000001u
#define FROG_MMIO_PS2_STATUS_EMPTY_MASK 0x00000002u
#define FROG_MMIO_PS2_STATUS_FULL_MASK 0x00000004u
#define FROG_MMIO_PS2_STATUS_COUNT_MASK 0x00000078u
#define FROG_MMIO_PS2_STATUS_COUNT_SHIFT 3u
#define FROG_MMIO_PS2_STATUS_OVERFLOW_MASK 0x00000080u
#define FROG_MMIO_PS2_STATUS_PARITY_MASK 0x00000100u
#define FROG_MMIO_PS2_STATUS_FRAME_MASK 0x00000200u
#define FROG_MMIO_PS2_STATUS_ERROR_MASK 0x00000400u
#define FROG_MMIO_PS2_STATUS_CLOCK_ACTIVITY_MASK 0x00000800u
#define FROG_MMIO_PS2_STATUS_MASK 0x00000fffu
#define FROG_MMIO_PS2_CONTROL_ENABLE_MASK 0x00000001u
#define FROG_MMIO_PS2_CONTROL_CLEAR_FIFO_MASK 0x00000002u
#define FROG_MMIO_PS2_CONTROL_CLEAR_ERRORS_MASK 0x00000004u
#define FROG_MMIO_PS2_CONTROL_RD_MASK 0x00000001u
#define FROG_MMIO_PS2_CONTROL_WR_MASK 0x00000007u
#define FROG_PS2_FIFO_DEPTH 8u

#define FROG_VGA_TEXT_COLUMNS 80u
#define FROG_VGA_TEXT_ROWS 30u
#define FROG_VGA_TEXT_CELL_BYTES 1u
#define FROG_VGA_GLYPH_WIDTH 8u
#define FROG_VGA_GLYPH_HEIGHT 16u
#define FROG_VGA_GLYPH_COUNT 256u

#endif /* FROG_MEMORY_MAP_H */
