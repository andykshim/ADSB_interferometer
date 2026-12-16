# Out-of-context synth + place & route of the HDL Coder core on the real U55C part, 100 MHz target (single-stage design closes ~100 MHz).
read_verilog adsb_pipeline_hdl.v
synth_design -top adsb_pipeline_hdl -part xcu55c-fsvh2892-2L-e -mode out_of_context
create_clock -name clk -period 10.0 [get_ports clk]
report_utilization -file util_synth.rpt
opt_design
place_design
route_design
report_utilization -file util_impl.rpt
report_timing_summary -file timing_impl.rpt
report_timing -max_paths 3 -file paths_impl.rpt
puts "WNS: [get_property SLACK [get_timing_paths -max_paths 1 -setup]]"
