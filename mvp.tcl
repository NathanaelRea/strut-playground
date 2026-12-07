# The smallest useful model: a 2D cantilever column with a lateral load at the top.
#
#   strut mvp.tcl        # Strut (install it with: uv tool install strut-fea)
#   OpenSees mvp.tcl     # OpenSees, same script, same output
#
# Expected tip displacement: P L^3 / (3 E I) = 100 * 120^3 / (3 * 29000 * 1000) = 1.98621

wipe
model basic -ndm 2 -ndf 3

# Units: kip, inch. Column 120 in tall, fixed at the base.
node 1 0.0 0.0
node 2 0.0 120.0
fix 1 1 1 1

geomTransf Linear 1
#                     tag  i  j   A     E      I    transf
element elasticBeamColumn 1  1  2  20.0 29000.0 1000.0  1

# 100 kip pushing sideways at the top, applied in 10 steps.
timeSeries Linear 1
pattern Plain 1 1 {
    load 2 100.0 0.0 0.0
}

# Load factor and the top's sideways displacement at every step.
recorder Node -file mvp.out -time -node 2 -dof 1 disp

system BandGeneral
numberer RCM
constraints Plain
test NormDispIncr 1.0e-8 10
algorithm Newton
integrator LoadControl 0.1
analysis Static
analyze 10

puts "tip displacement: [nodeDisp 2 1] in (expected 1.98621)"
