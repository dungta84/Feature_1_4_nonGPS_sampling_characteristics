# Paper hierarchy and implementation notes

Reviewed 2026-10-08 by text extraction and rendered-page inspection. Page numbers below are physical PDF pages. Paths in the hierarchy are **relative to the repository root**; links in this document resolve from `docs/`.

## Document hierarchy

1. **Primary paper:** `../Feature4_leaf_tree_non_GPS-2026100615h.pdf` - latest authoritative supervisor manuscript, *Generalized Voronoi-Integral Descriptors for GNSS-Denied UAV Localization from a Single Aerial Image*, 18 pages. [Open primary paper](../../Feature4_leaf_tree_non_GPS-2026100615h.pdf).
2. **Supporting paper:** `../main.pdf` - *Numerical experiments for the SABD reference-point construction with a CGAL generalized Voronoi implementation*, 9 pages. [Open supporting paper](../../main.pdf).
3. **Additional references:** `../References/`. [Open reference folder](../../References/). These include Voronoi construction/generalization, Euclidean distance transforms and segment Voronoi implementation materials. Filenames alone do not establish their assumptions or authority.

The repository also contains an identical copy of the primary PDF (SHA-256 `F489D4F2F07C23B5273F35CF4FBD2B753E2CC99EF6C728B8ED0A6FE542F43C39`). Neither copy has been changed. `tex-examples/main.pdf` is another existing artifact, not the designated supporting path. The outer workspace README concerns an older building-polygon project. The repository README/code references an earlier SABD manuscript that is currently absent at its tracked path; this hierarchy supersedes it for future Algorithm 1 work.

## Primary paper: relevant sections and assumptions

- Section 2, pp. 3-6: bounded Borel observation domain; nonempty compact input sets, without a convexity or connectedness requirement. Distances are to sets, not centroids. Nonconvex sites may have nonunique nearest points. `V_k` denotes nearest-set Voronoi cells, while `A_i` denotes local integration bins.
- Definition 2.8, p. 6: an interior order-three candidate is outside the union and has three distinct nearest sites, strictly closer than all remaining sites. Degenerate multi-way ties need separate handling. Distance-function perturbation bounds do not imply topology stability near degeneracies.
- Definitions 2.10-2.13, pp. 6-8: geometry integrals of Phi and appearance integrals of g*Phi; concatenate into 2N dimensions. Finiteness/integrability and consistent measurable partitions are required. Descriptor stability is for a fixed candidate/partition, not an assertion of candidate repeatability.
- Section 3, pp. 8-10: Algorithm 1 builds regions/fields, GVD, candidates, descriptors and weighted matching, then returns the matched reference candidate's map coordinate. Positive weights are fixed before evaluation; normalization is absent from the defined metric. Reference transformations must be independently established; no query-side image-to-map transformation is needed.
- Theorem 3.1/Corollary 3.2, pp. 8-9: exact retrieval requires a unique zero-distance reference entry; localization correctness additionally depends on descriptor injectivity. These are conditional claims, not a guarantee in repetitive real imagery. Operational handling of an empty candidate set/database still needs specification.
- Boundary construction, pp. 9-10 and 14-15: candidates on prescribed Gamma satisfy a nearest-distance pairwise tie. They are not ordinary interior order-three vertices. Spatial clustering tolerance is an implementation choice.
- Section 4.2, pp. 12-15: 2048x1536 Can Gio image, ten manually selected closed disk canopy cores, seven interior and four riverbank candidates. This demonstrates geometry and integration, not an automatic semantic-segmentation/localization benchmark. Phi uses raw-channel `E=2G-R-B` and `clip((E-5)/87,0,1)`; g uses normalized grayscale. Radii 0/40/80/120/160 px and 16 sectors give N=64 and 128D; pixel area is 1.
- Section 5 and Appendix 7.1, pp. 15 and 17-18: same-image examples are reproducibility evidence. Field evaluation needs independent ground truth/georeferencing, repeated flights, median/P90 error, failure rate and runtime. Area/appearance units, scaling and weights must be declared; validation/test sets must remain separate.

## Supporting paper: CGAL and numerical evidence

- Section 1.1, pp. 1-2: closed polygonal regions from label contours, including holes/components, after symmetric one-pixel separation. The implementation assumes pairwise disjoint sites and K>=3. Exterior distances equal distances to boundaries, permitting labelled segment Delaunay/Voronoi computation. Same-parent edges are discarded.
- Vertices are constructed in double precision, checked against a `1e-6 * domain diameter` distance tolerance, and recomputed using CORE::Expr when needed. This is important near collinear border segments. The report also uses label-invariant maximum conditioning over triple orderings and snaps near-bin pixel angles/radii at 1e-9. These are legacy implementation decisions, not instructions to change the current engine.
- Section 1.2, pp. 2-3: Table 1 reports 106 watershed crowns versus 39 connected components, 180 versus 64 order-three vertices, and 103 versus 51 retained stable points. Independent nearest-set checks report 0/2994 and 0/2996 misassignments, excluding near-ties within 1 cm. These are reported historical measurements, not rerun results for repository preparation.
- Sections 1.3-1.4, pp. 3-4: worked single-block SABD example and 16-query synthetic tile test. Returned tile centers differ from candidate-centric map positions in the new manuscript.
- Sections 1.5-1.7, pp. 4-9: an un-georeferenced 876x1095 image with estimated 0.10 m/px scale; normalized chromatic ExG appearance, Lab/Otsu logistic occupancy, watershed or connected-component regions, and canopy-river band samples. Rotation/scale/photometric crop tests reuse one image. Equation (2) estimates the image center from a matched pair, explicitly as an extension. Entropy filtering and unknown-scale search are extensions; the thresholds were fixed before runs. Closed-canopy watershed boundaries cause poor repeatability.

## Discrepancies affecting implementation

| Topic | Primary specification | Supporting paper/current prototype | Required treatment |
|---|---|---|---|
| Region family | Arbitrary compact, potentially disconnected/nonconvex sets | Polygon contours, pairwise disjoint; wrapper rejects crossing/touching rings | State supported input subset; preserve labels; no geometry changes without approval |
| Convex partition | Not required by Algorithm 1 | No dedicated implementation exists | Task02 deliverable 1 is a separate supervisor-requested investigation |
| Descriptor/matching | Two raw blocks, 2N dimensions, weighted Euclidean | One g*Phi block, N dimensions, L1 normalization followed by L2 | Do not claim new-paper compliance or silently reinterpret stored vectors |
| Appearance/occupancy | Example: raw ExG threshold occupancy and grayscale appearance | Chromatic ExG appearance and Lab/HSV occupancy | Keep example/dataset choices explicit; no automatic parameter migration |
| Riverbank candidates | Nearest-distance pairwise ties on Gamma | Dilated canopy-water band, saliency and NMS | Existing interface samples do not establish pairwise tie conditions |
| Returned position | Matched reference candidate's justified map coordinate | Tile center or image-center pose derived from matched pair | Preserve legacy behavior; define a future separate output contract |
| Geometry regularity | C1 distances/nonsingular Jacobian only for continuous refinement | Conditioning and margin filters from the older manuscript | Document differences; do not transplant old theorem numbering/filters as new requirements |
| Border handling | Descriptor domain is disk intersect Omega | Default full-disk/core-margin filtering | Document policy and candidate recall implications before integration |
| Can Gio evidence | Ten disk sites, 2048x1536, 160-px radius, 128D | 106/39 polygon sites, 876x1095, 5/6-m radius, normalized 64D | Different experiments; old results cannot reproduce the new tables |

Task02's [English plan](Task02_Convex_and_Algo1/UAV_Feature4_Task_Plan_English_2026-10-08.md) occasionally names older section locations: Algorithm 1 is actually in Section 3 on p. 8, and the discussion is Section 5 on p. 15. Its main technical distinctions agree with the primary text; use physical page/definition references above.

## Decisions and approval boundary

Preserve all current geometry algorithms and experiment inputs. Before future changes, resolve region topology/holes, stable parent labels, coordinate scale/axes, riverbank representation, two-block database versioning, field definitions and clipped-border policy. An exact union partition preserves distance to the original set; shared internal piece edges must not be fed as independent sites to a wrapper that rejects intersecting rings. Task02 deliverable 1 should export grouped pieces without modifying Voronoi behavior.

The additional references were inventoried and their first pages inspected: Maurer/R. Qi/Raghavan on exact Euclidean distance transforms (6 pages), Yap on simple curve-segment Voronoi diagrams (`BF02187890.pdf`, 29 pages), Fortune's sweep-line construction (22 pages), Lee/Drysdale's generalization (16 pages), Hoff et al.'s graphics-hardware method (10 pages), and Karavelas's robust segment Voronoi implementation (`svd-impl.pdf`, 12 pages). The last filename means segment Voronoi diagram here, not singular-value decomposition. Their detailed applicability/complexity assumptions were not revalidated in this preparation task.

The primary example credits Prof. N. K. Hieu's 2023 DJI FC2204 photograph (p. 12 footnote). Existing top-level example images are 876x1095 (`rung-ngap-man-can-gio-viviu-14.jpg`) and 2000x1125 (`z3.avif`, `z5.avif`); none has the primary example's 2048x1536 dimensions. Exact primary-image provenance/reproduction therefore remains unresolved. Its example tolerances are tau_d=1 px, 8-neighbour grouping and tau_s=120 px; these are example-specific, not universal defaults.

Supervisor-provided preprocessed polygon provenance and any independent georeference remain to be confirmed for production experiments. Preparation is not evidence that either deliverable has been implemented.
