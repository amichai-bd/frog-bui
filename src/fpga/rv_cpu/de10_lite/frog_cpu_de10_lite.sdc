# Timing constraints for the FROG DE10-Lite 50 MHz reference and 25 MHz SoC clock.
# Reset, UART, and PS/2 enter asynchronously and are handled by owning RTL.

# Primary board clock
create_clock -name max10_clk1_50 -period 20.000 [get_ports {MAX10_CLK1_50}]

# Portable divide-by-two SoC and VGA clock
create_generated_clock -name vga_clk_25 -source [get_ports {MAX10_CLK1_50}] \
    -divide_by 2 \
    [get_registers {*u_frog_de10_25mhz_pll|u_frog_clock_divider|clk_out}]

# KEY, UART, and PS/2 are asynchronous board inputs. Their destination logic
# owns synchronization or protocol sampling; no synchronous input delay applies.
set_false_path -from [get_ports {KEY[*] UART_RXD PS2_CLK PS2_DAT}]

# Apply Quartus device/model clock uncertainty.
derive_clock_uncertainty
