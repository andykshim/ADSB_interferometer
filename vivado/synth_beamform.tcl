# Out-of-context synth + place & route of the pipelined 24-decoder core on the U55C part.
# Usage: vivado -mode batch -source synth_beamform.tcl -tclargs PERIOD_NS     (10.0 = 100 MHz, 3.333 = 300 MHz)
# The clock is defined before synthesis, so synthesis is timing-driven too. I/O paths are not constrained.
set period [lindex $argv 0]
set tag "p[string map {. _} $period]"
set f [open clk_$tag.xdc w]; puts $f "create_clock -name clk -period $period \[get_ports clk\]"; close $f
read_verilog adsb_beamform_pipe.v
read_xdc -mode out_of_context clk_$tag.xdc
synth_design -top adsb_beamform_pipe -part xcu55c-fsvh2892-2L-e -mode out_of_context
report_utilization -file util_synth_$tag.rpt
opt_design
place_design
phys_opt_design
route_design
report_utilization -file util_impl_$tag.rpt
report_timing_summary -file timing_impl_$tag.rpt
report_timing -max_paths 5 -file paths_impl_$tag.rpt
puts "RESULT period $period WNS [get_property SLACK [get_timing_paths -max_paths 1 -setup]] WHS [get_property SLACK [get_timing_paths -max_paths 1 -hold]]"
