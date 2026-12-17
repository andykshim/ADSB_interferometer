# Package the core + shell as a Vitis kernel: vivado -mode batch -source package_core.tcl   -> adsb_core_axis.xo
# Needs adsb_core_axis.v and the generated adsb_beamform_pipe.v in the current folder.
# The kernel has no control registers (ap_ctrl_none): it runs whenever samples arrive.
set name adsb_core_axis
file delete -force pkg_prj ip_$name $name.xo
create_project -force pkg_prj pkg_prj -part xcu55c-fsvh2892-2L-e
add_files {adsb_core_axis.v adsb_beamform_pipe.v}
set_property top $name [current_fileset]
update_compile_order -fileset sources_1
ipx::package_project -root_dir ip_$name -vendor ie497 -library kernel -taxonomy /KernelIP -import_files -set_current true
set core [ipx::current_core]
foreach b {s_axis m_axis} { ipx::associate_bus_interfaces -busif $b -clock ap_clk $core }
set_property sdx_kernel true $core
set_property sdx_kernel_type rtl $core
set_property vitis_drc {ctrl_protocol ap_ctrl_none} $core
set_property ipi_drc {ignore_freq_hz true} $core
set_property supported_families {} $core
set_property auto_family_support_level level_2 $core
ipx::update_checksums $core
ipx::check_integrity -kernel -xrt $core
ipx::save_core $core
package_xo -xo_path $name.xo -kernel_name $name -ip_directory ip_$name -ctrl_protocol ap_ctrl_none
puts "PACKAGED [file size $name.xo] bytes"
