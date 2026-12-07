# Inline "Series ..." for UniformExcitation -accel. OpenSees 3.8.0 rejects it
# ("expected integer but got -dt"); wiki Example 2b's earthquake script uses it.
set f [open accel.txt w]
puts $f "0.0 0.1 0.2 0.1 0.0 -0.1 -0.2 -0.1 0.0"
close $f
model BasicBuilder -ndm 2 -ndf 3
node 1 0 0
node 2 0 100
fix 1 1 1 1
mass 2 1.0 0.0 0.0
geomTransf Linear 1
element elasticBeamColumn 1 1 2 10.0 1000.0 1000.0 1
recorder Node -file disp.out -time -node 2 -dof 1 disp
set AccelSeries "Series -dt 0.01 -filePath accel.txt -factor 1.0"
pattern UniformExcitation 2 1 -accel $AccelSeries
system BandGeneral
numberer Plain
constraints Plain
algorithm Linear
integrator Newmark 0.5 0.25
analysis Transient
analyze 8 0.01
puts "done"
