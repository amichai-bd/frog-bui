create_clock -name max10_clk1_50 -period 20.000 [get_ports {MAX10_CLK1_50}]

create_generated_clock -name vga_clk_25 -source [get_ports {MAX10_CLK1_50}] \
    -divide_by 2 \
    [get_registers {*u_frog_de10_25mhz_pll|u_frog_clock_divider|clk_out}]

# KEY, UART, and PS/2 are asynchronous board inputs. Their destination logic
# owns synchronization or protocol sampling; no synchronous input delay applies.
set_false_path -from [get_ports {KEY[*] UART_RXD PS2_CLK PS2_DAT}]

derive_clock_uncertainty
