# Task02 - Deliverable 2: Algorithm 1 integration (placeholder)

Status: deferred, high-level specification only. No Algorithm 1 implementation or change to existing Voronoi behavior is authorized by repository preparation.

## Authority and scope

Use the latest primary manuscript [primary manuscript](../../../Feature4_leaf_tree_non_GPS-2026100615h.pdf), Section 2 (pp. 3-8), Algorithm 1 in Section 3 (pp. 8-10), Section 4.2 (pp. 12-15) and Appendix 7.1 (pp. 17-18). The supporting [supporting paper](../../../main.pdf) explains the legacy CGAL prototype; it cannot override the primary paper. See [PAPER_NOTES.md](../PAPER_NOTES.md) for discrepancies.

## Intended pipeline

1. Supply original compact regions `C_k`, occupancy `Phi` in [0,1], and nonnegative appearance `g` from query/reference images.
2. Compute nearest-set distances and generalized Voronoi ownership. If Task02 deliverable 1 pieces are used, distance is to their union under the original parent ID.
3. Extract interior nearest-distance ties of three distinct original IDs, outside the regions, with a strict fourth-nearest margin. Boundary candidates lie on prescribed Gamma and have a nearest-distance pairwise tie; they are a distinct type.
4. Construct common radial-angular bins on `B(x*,R) intersect Omega`; compute `W_geom = integral Phi` and `W_app = integral g*Phi`, then concatenate. The paper example uses 4 rings by 16 sectors, producing 128 values.
5. Store reference descriptor, image candidate coordinate and independently justified map coordinate `p*=T_j(x*)`.
6. Match using positive weights fixed before evaluation: `sqrt(lambda_g*||delta W_geom||^2 + lambda_a*||delta W_app||^2)`. Return the matched reference candidate's map position.

## Decisions to resolve before implementation

- Original region definition and dataset provenance; holes/multi-component support and how existing engine preconditions constrain the primary model.
- Field definitions, coordinate units, radius, bin ordering, pixel-area weights and clipped-border policy.
- Candidate tolerance/deduplication, degenerate ties, prescribed riverbank and distance residual checks.
- Migration/versioning of the existing normalized 64D database and legacy river-interface candidates.
- Reference georeferencing and whether image-center pose estimation is an explicitly separate extension.

Can Gio's raw-channel ExG thresholds, grayscale appearance and 160-pixel radius reproduce that example only. Its disk sites and 2048x1536 image differ from the legacy experiment; do not treat the older experiment as reproduction evidence.

## Later validation targets

Synthetic nearest-set/candidate checks, unchanged ownership for exact parent-piece unions, finite nonnegative 128D descriptors, analytic/simple pixel-sum checks, identity zero-distance matching, explicit empty/ambiguous outcomes, and reproducible reference/query experiments. Report pixel errors for crop coordinates unless independent scale/georeference justifies other units. Same-image crops do not validate real-flight accuracy.

Before changing geometry algorithms to reconcile discrepancies, present the proposed change and obtain approval. Task02 deliverable 1 remains the immediate priority.
