# Timing constraints for the 50 MHz board reference and 25 MHz SoC clock.
# Reset, UART, and PS/2 enter asynchronously and are handled by owning RTL.

# Primary board clock
create_clock -name max10_clk1_50 -period 20.000 [get_ports {MAX10_CLK1_50}]

# Portable divide-by-two SoC clock
create_generated_clock -name soc_clk_25 -source [get_ports {MAX10_CLK1_50}] \
    -divide_by 2 \
    [get_registers {*u_frog_de10_25mhz_pll|u_frog_clock_divider|clk_out}]

# KEY, UART, and PS/2 are asynchronous board inputs. Their destination logic
# owns synchronization or protocol sampling; no synchronous input delay applies.
set_false_path -from [get_ports {KEY[*] UART_RXD PS2_CLK PS2_DAT}]

# Derive the dedicated ADC PLL C0 clock (10 MHz).
derive_pll_clocks

# Apply Quartus device/model clock uncertainty.
derive_clock_uncertainty

# Only the asynchronous switch-to-first-stage path is excepted.
# The two synchronizer stages and debounce logic retain normal timing checks.
set_false_path -from [get_ports {JOYSTICK_SW_N}] \
    -to [get_registers {*u_frog_joystick_button|button_meta_Q1H}]
