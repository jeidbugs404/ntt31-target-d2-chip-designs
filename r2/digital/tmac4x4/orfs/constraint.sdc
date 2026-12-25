# SPEC-tmac4x4 physical top (tmac4x4_top): single clock 'clk', every input and PE output registered.
# Relaxed 20.0 ns period measures natural post-route area and delay apples-to-apples across IHP SG13G2 and SKY130HD:
#   fmax = 1 / (period - worst setup slack).
set clk_name core_clock
set clk_port_name clk
set clk_period 20.0
set clk_io_pct 0.2

set clk_port [get_ports $clk_port_name]

create_clock -name $clk_name -period $clk_period $clk_port
set clk_io_name vclk_$clk_name
create_clock -name $clk_io_name -period $clk_period
set_clock_latency 0.185 [get_clocks $clk_name]
set_clock_latency 0.185 [get_clocks $clk_io_name]

set non_clock_inputs [all_inputs -no_clocks]

set_input_delay [expr { $clk_period * $clk_io_pct }] -clock $clk_io_name $non_clock_inputs
set_output_delay [expr { $clk_period * $clk_io_pct }] -clock $clk_io_name [all_outputs]
