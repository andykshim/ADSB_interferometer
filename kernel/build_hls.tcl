# Test, synthesize and package the two memory kernels: vitis_hls -f build_hls.tcl   -> adsb_read.xo, adsb_write.xo
foreach k {adsb_read adsb_write} {
    open_project -reset prj_$k
    set_top $k
    add_files adsb_read.cpp
    add_files adsb_write.cpp
    add_files -tb tb/tb_mem.cpp
    open_solution -reset sol -flow_target vitis
    set_part xcu55c-fsvh2892-2L-e
    create_clock -period 3.333
    csim_design
    csynth_design
    cosim_design
    export_design -format xo -output $k.xo
    close_project
}
exit
