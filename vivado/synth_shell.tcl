# Out-of-context P&R of the core inside its AXI-Stream shell (kernel/adsb_core_axis.v) on the U55C part, then package it as a Vitis kernel.
# Usage: vivado -mode batch -source synth_shell.tcl -tclargs PERIOD_NS
set period [lindex $argv 0]
set f [open clk_shell.xdc w]; puts $f "create_clock -name ap_clk -period $period \[get_ports ap_clk\]"; close $f
read_verilog {adsb_beamform_pipe.v adsb_core_axis.v}
read_xdc -mode out_of_context clk_shell.xdc
synth_design -top adsb_core_axis -part xcu55c-fsvh2892-2L-e -mode out_of_context
opt_design
place_design
phys_opt_design
route_design
report_utilization -file util_shell.rpt
report_timing_summary -file timing_shell.rpt
report_timing -max_paths 5 -file paths_shell.rpt
puts "RESULT shell period $period WNS [get_property SLACK [get_timing_paths -max_paths 1 -setup]] WHS [get_property SLACK [get_timing_paths -max_paths 1 -hold]]"
