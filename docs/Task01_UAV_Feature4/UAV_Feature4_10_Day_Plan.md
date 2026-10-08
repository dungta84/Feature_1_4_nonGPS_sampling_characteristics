# Feature 4 — GNSS-Denied UAV Localization Prototype
## 10-Day Implementation Plan

**Project:** UAV - IVS  
**Feature:** Feature 4 — Forest Canopy / GNSS-Denied UAV Localization  
**Target duration:** 10 days  
**Target completion:** 11/10/2026  
**Prototype owner:** Trần Tuấn Nghĩa  

---

## 1. Task Summary

The goal is to build an **end-to-end prototype** that can localize a synthetic UAV image inside a larger forest reference map.

### Input

- A large aerial forest image used as the **reference map**
- A smaller crop taken from that reference map, used as the **synthetic UAV query image**

### Output

The prototype must return:

1. The predicted position of the UAV query image on the reference map
2. The selected reference point \(x_q^*\) in the query image
3. Candidate matching points \(x_{ref}^*\) on the reference map
4. The Top-K candidate matches and their descriptor distances
5. The estimated query position \(\hat{p}_q\)
6. Ground-truth crop position for evaluation
7. Localization error
8. Visualization of the result on the reference map

---

## 2. Main Goal

The final prototype should answer the following question:

> Given `reference.jpg` and a crop `query.jpg`, can the GNSS-Denied UAV Localization Pipeline correctly recover where the query came from on the reference image?

The core workflow is:

```text
Reference Map
    │
    ├── Canopy segmentation
    ├── River segmentation
    ├── Canopy region construction
    ├── Generalized Voronoi
    ├── Canopy–river interface candidates
    ├── Candidate reference points x*
    ├── SABD descriptor extraction
    └── Reference descriptor database
                 │
                 │ matching
                 ▼
Synthetic UAV Query
    │
    ├── Independent segmentation
    ├── Candidate construction
    ├── Candidate ranking
    ├── SABD computation
    └── Descriptor normalization
                 │
                 ▼
         Reference matching
                 │
                 ▼
        Predicted UAV location
```

---

# 3. Pipeline to Implement

The implementation follows the GNSS-Denied UAV Localization Pipeline described in the Feature 4 manuscript.

## 3.1 Reference Map Preprocessing

For the reference image:

```text
Reference image
      ↓
Photometric / vegetation field g
      ↓
Canopy occupancy / regions φ
      ↓
River mask R
      ↓
Reference-point candidates
      ↓
Candidate filtering + ranking
      ↓
SABD descriptors
      ↓
Normalized descriptor database
```

The reference database should contain approximately:

```python
{
    "candidate_id": ...,
    "x": ...,
    "y": ...,
    "candidate_type": "voronoi" | "canopy_river",
    "descriptor": [...],
    "normalized_descriptor": [...]
}
```

---

## 3.2 Query Processing

The synthetic UAV query must be processed **independently**.

Do not reuse the segmentation mask from the reference image.

```text
Query image
     ↓
Step 1: Compute gq
     ↓
Step 2: Estimate occupancy φq
     ↓
Step 3: Construct candidate points
     ↓
Step 4: Rank candidates
     ↓
Step 5: Compute and normalize SABD
     ↓
Step 6: Match against reference database
```

---

# 4. Segmentation Strategy

## 4.1 Canopy

Initial baseline should follow the current Feature 4 numerical implementation as closely as possible.

Preferred baseline:

```text
RGB image
   ↓
CIELAB conversion
   ↓
Use -a* channel
   ↓
Otsu threshold
   ↓
Vegetation mask
   ↓
Distance transform
   ↓
Marker-controlled watershed
   ↓
Individual canopy regions
```

ExG can still be tested as a photometric / vegetation field, but it should not be assumed to perfectly separate all canopy and water regions.

---

## 4.2 River

Baseline river detection:

```text
RGB
 ↓
ExG + saturation
 ↓
Low-ExG / low-saturation mask
 ↓
Connected component analysis
 ↓
Select largest suitable connected component
 ↓
River mask
```

Possible spatial constraints:

- Prefer large connected components
- Prefer elongated regions
- Use approximate lower-image / scene-position priors only if necessary
- Remove obviously vegetation-like dark components

---

# 5. Candidate Point Construction

Two types of candidate reference points should be supported.

## 5.1 Generalized Voronoi Candidates

Input:

```text
Segmented canopy instances
```

Process:

```text
Canopy regions
     ↓
Convert regions to polygons
     ↓
CGAL generalized Voronoi
     ↓
Order-3 Voronoi vertices
     ↓
Candidate x*
```

The CGAL implementation already available in the Feature 4 work should be reused instead of rewriting Voronoi logic from scratch.

---

## 5.2 Canopy–River Interface Candidates

Input:

```text
Canopy mask + river mask
```

Process:

```text
Canopy boundary
      +
River boundary
      ↓
Canopy–river interface
      ↓
Spatial sampling
      ↓
Non-maximum suppression
      ↓
Interface candidates
```

Candidate types should be stored explicitly:

```text
voronoi
canopy_river
```

---

# 6. SABD Descriptor

Use the Feature 4 SABD configuration as the initial baseline.

## Baseline parameters

```text
Number of radial rings     Nr = 4
Number of angular sectors  Nθ = 16

Descriptor dimension:
4 × 16 = 64
```

At candidate \(x^*\):

```text
Image
  ↓
g(x) × φ(x)
  ↓
Radial-angular cells around x*
  ↓
Accumulate values per cell
  ↓
W(x*)
  ↓
L1 normalization
  ↓
Ŵ(x*)
```

Descriptor storage:

```python
descriptor.shape == (64,)
```

---

# 7. Matching

For each query candidate descriptor:

```text
Ŵq
 │
 ├── distance to Ŵref_1
 ├── distance to Ŵref_2
 ├── distance to Ŵref_3
 │
 └── ...
```

Initial distance metric:

```python
D = ||W_query - W_reference||_2
```

Sort reference candidates by ascending distance:

```text
Rank 1 → best candidate
Rank 2
Rank 3
...
```

At minimum, retain:

```text
Top-5 candidate matches
```

---

# 8. Localization Output

It is important to distinguish three quantities.

## Query reference point

```text
xq*
```

Selected candidate inside the query image.

## Matched reference candidate

```text
xref*
```

Candidate on the reference map that best matches \(x_q^*\).

## Estimated UAV/query position

```text
p_hat_q
```

Estimated location of the UAV query image on the reference map.

The final demo should display all three concepts clearly.

---

# 9. Ground Truth

Because the UAV image is created by cropping from the reference image, the true crop position is known exactly.

When generating a crop:

```python
crop = reference[y0:y0+h, x0:x0+w]
```

Save metadata:

```json
{
  "x0": 100,
  "y0": 250,
  "width": 300,
  "height": 300,
  "center_x": 250,
  "center_y": 400
}
```

This is used **only for evaluation**, not matching.

---

# 10. Evaluation Metrics

For the first prototype, report at least:

## Position error

```text
error = distance(predicted_position, ground_truth_position)
```

Report in:

- pixels
- metres, if image scale / GSD is known

## Candidate retrieval

Record:

```text
Top-1 correct?
Top-3 contains correct region?
Top-5 contains correct region?
```

## Runtime

Optional but useful:

```text
segmentation time
candidate construction time
descriptor time
matching time
total query time
```

---

# 11. 10-Day Implementation Schedule

---

## Day 1 — Pipeline Understanding and Repository Setup
### Date: 02/10

### Objectives

- Read the relevant sections of Feature 4 carefully
- Understand the relationship between:
  - segmentation
  - Voronoi
  - candidate \(x^*\)
  - SABD
  - descriptor matching
  - final UAV position
- Inspect existing Feature 1_4 / Feature 4 code
- Identify reusable CGAL implementation
- Create a new working branch

### Tasks

- [ ] Create working branch
- [ ] Confirm project dependencies
- [ ] Run any existing Feature 4 numerical example
- [ ] Locate the existing CGAL Voronoi wrapper
- [ ] Identify existing SABD implementation
- [ ] Identify existing segmentation code, if any
- [ ] Write `PIPELINE.md`
- [ ] Define expected input/output formats

### Output

```text
repo runs
+
pipeline documented
+
existing code mapped
```

### Definition of Done

You can explain exactly:

```text
reference image
→ segmentation
→ x*
→ descriptor
→ matching
→ UAV location
```

---

# Day 2 — Reference Image and Synthetic Query Generator
### Date: 03/10

### Objectives

Create the experimental data pipeline.

### Tasks

- [ ] Select a large forest / canopy-rich reference region
- [ ] Store as `reference.jpg`
- [ ] Implement crop generator
- [ ] Generate query crops automatically
- [ ] Save crop metadata
- [ ] Draw crop footprint on reference map
- [ ] Test multiple crop locations

Suggested API:

```python
generate_query(
    reference_path,
    center_x,
    center_y,
    crop_size
)
```

### Output

```text
reference.jpg
query_001.jpg
query_001.json
reference_with_gt.png
```

### Definition of Done

Given a query image, you know its exact ground-truth location but the localization algorithm itself does not use that information.

---

# Day 3 — Canopy and River Segmentation
### Date: 04/10

### Objectives

Produce meaningful semantic geometry.

### Tasks

#### Canopy

- [ ] Convert RGB → CIELAB
- [ ] Test \(-a^*\)
- [ ] Apply Otsu threshold
- [ ] Clean mask using morphology
- [ ] Compute distance transform
- [ ] Run marker-controlled watershed
- [ ] Produce individual canopy instances

#### River

- [ ] Compute ExG
- [ ] Compute HSV saturation
- [ ] Build low-ExG / low-saturation mask
- [ ] Connected-component analysis
- [ ] Select river component
- [ ] Clean river mask

#### Query

- [ ] Run segmentation independently on query crop

### Output

```text
reference_canopy_mask.png
reference_canopy_instances.png
reference_river_mask.png

query_canopy_mask.png
query_canopy_instances.png
query_river_mask.png
```

### Definition of Done

The major canopy regions and river are visually reasonable.

---

# Milestone A

By the end of Day 3:

```text
Reference / Query
       ↓
Canopy mask
River mask
Canopy instances
```

If segmentation is not sufficiently usable, fix this before moving deeper into SABD.

---

# Day 4 — Candidate Construction
### Date: 05/10

### Objectives

Generate geometrically meaningful candidate points.

### Tasks

- [ ] Convert canopy instances into polygon regions
- [ ] Validate polygons
- [ ] Remove tiny or invalid regions
- [ ] Pass canopy boundaries into CGAL
- [ ] Compute generalized Voronoi structure
- [ ] Extract order-3 Voronoi vertices
- [ ] Extract canopy–river interface
- [ ] Sample interface candidates
- [ ] Apply non-maximum suppression
- [ ] Visualize all candidate points

### Output

```text
reference_candidates.json
reference_candidates.png
```

Example structure:

```json
[
  {
    "id": 0,
    "x": 325.4,
    "y": 781.2,
    "type": "voronoi"
  },
  {
    "id": 1,
    "x": 451.0,
    "y": 690.3,
    "type": "canopy_river"
  }
]
```

### Definition of Done

Reference image contains visible candidate points generated from scene geometry.

---

# Day 5 — SABD Reference Database
### Date: 06/10

### Objectives

Build descriptors for reference candidates.

### Tasks

- [ ] Implement radial-angular partition
- [ ] Use baseline \(Nr=4\), \(Nθ=16\)
- [ ] Compute \(g\)
- [ ] Compute \(\phi\)
- [ ] Compute \(Q=g\phi\)
- [ ] Accumulate values in 64 spatial cells
- [ ] Construct \(W(x^*)\)
- [ ] L1 normalize descriptor
- [ ] Save descriptor for each reference candidate
- [ ] Plot one example SABD ring/sector visualization

### Output

```text
reference_features.npz
reference_features.csv
descriptor_example.png
```

### Definition of Done

Each reference candidate has:

```text
(x, y)
candidate type
64-D SABD
normalized SABD
```

---

# Day 6 — Query Candidate Processing
### Date: 07/10

### Objectives

Run the same processing independently on query crops.

### Tasks

- [ ] Segment query
- [ ] Create query canopy regions
- [ ] Build query candidate points
- [ ] Rank / filter candidates
- [ ] Compute SABD for candidates
- [ ] Normalize query descriptors
- [ ] Save query features

### Output

```text
query_candidates.json
query_features.npz
query_debug.png
```

### Important Constraint

Do not copy:

```text
reference segmentation
reference canopy labels
reference candidates
```

into the query pipeline.

The query must behave like a separate UAV observation.

---

# Milestone B

By the end of Day 6:

```text
REFERENCE
   ↓
[x1*, x2*, ..., xn*]
   ↓
[Ŵ1, Ŵ2, ..., Ŵn]


QUERY
   ↓
[xq1*, xq2*, ..., xqm*]
   ↓
[Ŵq1, Ŵq2, ..., Ŵqm]
```

At this point both sides should be ready for matching.

---

# Day 7 — Descriptor Matching
### Date: 08/10

### Objectives

Match the query candidates to reference candidates.

### Tasks

- [ ] Compute L2 descriptor distance
- [ ] Build query-reference distance matrix
- [ ] Sort candidate matches
- [ ] Return Top-5
- [ ] Display candidate distances
- [ ] Plot Top-K candidate positions on reference map

Example output:

```text
Query candidate x*q = (124, 95)

Top matches:

1. reference x* = (521, 702), D = 0.014
2. reference x* = (305, 312), D = 0.043
3. reference x* = (812, 420), D = 0.058
4. ...
5. ...
```

### Output

```text
matching_results.json
matching_visualization.png
```

### Definition of Done

At least one query crop produces a sensible best match near its true reference location.

---

# Day 8 — End-to-End Localization
### Date: 09/10

### Objectives

Convert candidate matching into an estimated query/UAV position.

### Tasks

- [ ] Determine \(x_q^*\)
- [ ] Determine matched \(x_{ref}^*\)
- [ ] Transform relative query coordinates into reference coordinates
- [ ] Estimate query center / footprint
- [ ] Compare against ground truth
- [ ] Compute localization error
- [ ] Run on approximately 10–20 query crops
- [ ] Save results table

### Output

```text
Ground truth center : (x_gt, y_gt)
Predicted center    : (x_pred, y_pred)
Error               : ...
```

Example result file:

```csv
query_id,x_gt,y_gt,x_pred,y_pred,error_px,top1_distance
001,520,640,518,645,5.38,0.014
002,...
```

### Definition of Done

The full pipeline works:

```text
reference + query
        ↓
automatic localization
        ↓
predicted position
```

---

# Milestone C

By the end of Day 8:

```text
query
 ↓
xq*
 ↓
SABDq
 ↓
reference comparison
 ↓
Top-K candidates
 ↓
xref*
 ↓
predicted UAV position
 ↓
localization error
```

Core prototype is complete.

Days 9–10 should focus on robustness, debugging and presentation.

---

# Day 9 — Robustness and Testing
### Date: 10/10

### Objectives

Test whether the prototype survives simple image perturbations.

### First-level perturbations

- [ ] brightness
- [ ] contrast
- [ ] Gaussian noise
- [ ] blur
- [ ] JPEG compression

Only after the core pipeline is stable:

- [ ] rotation
- [ ] resizing / scale changes

### Tests

For each query:

```text
original
brightness+
brightness-
blur
noise
compression
```

Record:

```text
Top-1 result
Top-5 result
position error
descriptor distance
```

### Output

```text
robustness_results.csv
failure_cases/
```

### Definition of Done

You know:

- where the pipeline works
- where it fails
- which stage causes the failure

---

# Day 10 — Final Cleanup and Deliverable
### Date: 11/10

### Objectives

Prepare something that another team member can run and understand quickly.

### Tasks

- [ ] Clean code
- [ ] Remove temporary scripts
- [ ] Add configuration file
- [ ] Add requirements
- [ ] Add README
- [ ] Add one-command demo
- [ ] Add example result
- [ ] Add architecture diagram
- [ ] Add final result table
- [ ] Push branch
- [ ] Prepare short report for anh Dũng

### Final command target

```bash
python run_localization.py \
    --reference data/reference.jpg \
    --query data/query_001.jpg
```

### Expected output

```text
Selected query candidate : (xq, yq)

Top candidate matches:
1. (x1, y1) D = ...
2. (x2, y2) D = ...
3. (x3, y3) D = ...
4. (x4, y4) D = ...
5. (x5, y5) D = ...

Ground truth center : (...)
Predicted center    : (...)
Localization error : ...
```

And:

```text
results/query_001_localization.png
```

---

# 12. Suggested Repository Structure

```text
feature4_localization/
│
├── README.md
├── PIPELINE.md
├── requirements.txt
├── config.yaml
│
├── data/
│   ├── reference/
│   │   └── reference.jpg
│   └── queries/
│       ├── query_001.jpg
│       ├── query_001.json
│       └── ...
│
├── segmentation/
│   ├── canopy.py
│   ├── river.py
│   └── watershed.py
│
├── geometry/
│   ├── polygons.py
│   ├── voronoi.py
│   └── interface_candidates.py
│
├── descriptors/
│   ├── sabd.py
│   ├── partition.py
│   └── normalize.py
│
├── localization/
│   ├── database.py
│   ├── matching.py
│   └── estimate_position.py
│
├── visualization/
│   ├── segmentation.py
│   ├── candidates.py
│   └── localization.py
│
├── scripts/
│   ├── generate_query.py
│   ├── build_reference_database.py
│   └── evaluate_queries.py
│
├── run_localization.py
│
└── results/
```

The exact structure may be adapted to the existing Feature 1_4 repository instead of creating unnecessary duplication.

---

# 13. Minimum Viable Prototype

The minimum acceptable prototype is:

```text
ONE reference image
+
ONE crop query
+
automatic segmentation
+
candidate extraction
+
SABD computation
+
reference matching
+
correct approximate query location
```

If this works reliably, the prototype has achieved its core purpose.

---

# 14. Stretch Goals

Only attempt these after the MVP works.

## Priority 1

- Multiple random query crops
- Top-K retrieval statistics
- Brightness perturbation
- Blur
- Noise
- JPEG compression

## Priority 2

- Rotation search
- Known scale / GSD changes
- Query resizing

## Priority 3

- Unknown scale search
- Better candidate ranking
- Hyperparameter sweep
- Runtime optimization
- Learned matching baselines

---

# 15. Out of Scope for the 10-Day Prototype

Do **not** spend the first 10 days on:

- Training a new segmentation network
- Collecting new UAV flight data
- Full real-world field validation
- SIFT / ORB / SuperGlue comparison
- Real-time onboard optimization
- Unknown-altitude localization
- Large hyperparameter sweeps
- Statistical paper-level evaluation
- Building a production system

These can be added after the basic pipeline has been demonstrated.

---

# 16. Main Risks

## Risk 1 — Segmentation instability

### Problem

Query segmentation may differ too much from the reference segmentation.

### Mitigation

- Start with clean crops
- Avoid aggressive perturbation initially
- Tune morphology / watershed parameters
- Visualize segmentation at every run

---

## Risk 2 — Too few useful candidates

### Problem

Dense closed canopy may not generate distinctive Voronoi candidates.

### Mitigation

Use both:

```text
Voronoi candidates
+
canopy–river candidates
```

---

## Risk 3 — Candidate descriptors are not distinctive

### Problem

Different regions may have similar SABD vectors.

### Mitigation

- Inspect Top-K instead of only Top-1
- Visualize descriptors
- Use areas containing varied canopy / river geometry
- Avoid initially selecting a completely homogeneous forest area

---

## Risk 4 — CGAL integration delays development

### Mitigation

Reuse the existing implementation from the Feature 4 work.

Do not rewrite generalized Voronoi computation unless absolutely necessary.

---

## Risk 5 — Scope expansion

### Problem

Rotation, scale, real flights and robustness tests can consume the whole schedule.

### Mitigation

Enforce this order:

```text
translation-only crop localization
        ↓
working end-to-end prototype
        ↓
robustness
        ↓
rotation / scale
```

---

# 17. Daily Working Rule

At the end of every day:

1. Commit working code
2. Save at least one debug image
3. Write what currently works
4. Write what currently fails
5. Keep the main branch runnable

Suggested commit style:

```text
feat: add synthetic crop generator
feat: implement canopy segmentation
feat: integrate CGAL candidate extraction
feat: compute SABD descriptors
feat: add query-reference matching
feat: estimate query position
test: evaluate synthetic crops
docs: add localization pipeline usage
```

---

# 18. Final Definition of Done

The task is considered completed when all conditions below are satisfied.

## Functional

- [ ] Reference map can be loaded
- [ ] Query crop can be generated
- [ ] Canopy can be segmented
- [ ] River can be segmented
- [ ] Candidate points can be generated
- [ ] SABD descriptors can be computed
- [ ] Reference database can be constructed
- [ ] Query can be processed independently
- [ ] Query descriptor can be matched
- [ ] Top-K candidates can be returned
- [ ] Estimated UAV/query position can be produced
- [ ] Localization error can be computed

## Visualization

- [ ] Ground-truth crop is shown
- [ ] Predicted position is shown
- [ ] Top candidate matches are shown
- [ ] Selected \(x_q^*\) and \(x_{ref}^*\) are visible

## Reproducibility

- [ ] `requirements.txt`
- [ ] README
- [ ] Configuration documented
- [ ] One-command demo
- [ ] Example result included

---

# 19. Final Target

The most important success criterion for this 10-day sprint is:

> **Build a reproducible prototype that takes a large forest reference image and a synthetic UAV crop, then returns the crop's predicted position on the reference map using the Feature 4 GNSS-Denied UAV Localization Pipeline.**

Everything else should be considered secondary until this end-to-end path works.

---

## Source Basis

This implementation plan is based on:

- *Soft Area–Brightness Descriptors for Forest Canopy Characterization and GNSS-Denied UAV Localization* — Feature 4 manuscript
- *Numerical experiments for the SABD reference-point construction with a CGAL generalized Voronoi implementation*
- Current team discussion defining the prototype input as a reference map plus a synthetic aerial crop, and the output as the aerial-image location on the reference map
