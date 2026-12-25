# SPEC-ntt31 physical tops (mont_mul_top, ntt_bfly_top): one clock port 'clk'; every input and output is registered.
# The 25 ns period is relaxed on purpose, above every predicted critical path (longest: BabyBear generic, 22.217 ns
# plus 0.481 ns flip-flop overhead), so the flow does not trade area for speed and the run measures the block's
# natural post-route area and delay: fmax = 1 / (period - worst setup slack). Structure as in the platform's gcd example.
set clk_name core_clock
set clk_port_name clk
set clk_period 25.0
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
