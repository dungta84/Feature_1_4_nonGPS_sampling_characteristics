# tau_s=60 px, R=60 px

Cached no-EDT numerical candidates: 171 raw -> 41 CC medoids.
Four rings [0,15,30,45,60] px, 16 sectors; raw 64D + 64D = 128D.
Computed: 41; failed: 0; boundary clipped: 14.
Total execution: 4.486255 s (includes repeated computation, audit and plots).

Validation PASS: saved mapping, finite dimensions, concatenation, bitwise repeated arrays,
full-image interval sums (rtol=1e-12, atol=1e-9), partition membership and source hashes.

Boundary policy: disk intersect image, pixel-center sums; all candidates retained.
Pixel y points up; CSV additionally supplies image-row coordinates.

Candidate filtering is reused from the audited cache; it was not rerun.
Direct filtering import has a pre-existing missing experiments.overlap_resolution dependency.
The numerical candidate search is not a certified complete CGAL GVD.
Integrals use pixel-center quadrature rather than exact continuous integration.

Command: `.venv312/Scripts/python.exe -B -m experiments.algorithm_1.phase_06_descriptor.code.run_tau60_R60`

![Candidates and R60 disks](candidate_visualization.png)
![Actual partition and blocks](descriptor_visualization.png)
