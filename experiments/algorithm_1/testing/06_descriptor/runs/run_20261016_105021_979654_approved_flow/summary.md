# Approved flow — Phase 06

Can Gio -> Lab/Otsu crowns -> 106 original convex hulls -> 171 no-EDT candidates -> CC medoid tau_s=80 px -> 21 centers -> W_geom + W_app -> S (128D), R=80 px.

R=80 only; edges [0,20,40,60,80], 16 sectors. W_geom/W_app each 21x64; S 21x128. Phi=clip((2G-R-B-5)/87,0,1); g=(.299R+.587G+.114B)/255. Pixel area=1 px^2; no normalization; CCW from +x, y up; cell=ring*16+sector.

See metrics/summary.json and manifest.json for selected metadata and source hashes. Copied saved outputs; no algorithm rerun. Older runs are preserved in trials.
