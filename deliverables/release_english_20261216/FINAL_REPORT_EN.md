# Procedural Tree Generation in Constrained Gardens

Computer Graphics Final Project | Asymmetric layouts and wall-occlusion supplement | 2026-12-16

Zhang Peng, Liu Weihan and Xu Shiwen

![Figure 1. M0, M1 and M2 with identical inputs and viewpoint; narrow scene, seed 42, final round.](../release_occlusion_20261216/assets/garden.png)

Abstract. We implement three-dimensional space colonization (SCA) with walls represented by axis-aligned bounding boxes (AABBs). We compare unconstrained growth, collision rejection and local redirection. Across 30 paired seeds per original scene, none of the 180 M1/M2 outputs had added centerlines intersecting obstacles. Mean M2 minus M1 coverage differences were +0.539 and +0.281 percentage points in the one-wall and narrow scenes; both 95% paired bootstrap intervals included zero.

A prespecified width study found a +24.164 percentage-point mean difference at width 0.60, with interval [+14.103, +34.562]. Post hoc diagnostics show early stagnation of rejection for some seeds. Gains depend on layout, random input and evaluation distance and carry additional computation cost.

Three asymmetric layouts and an open control added 360 runs with seeds 200–229. Their primary intervals all included zero; M1/M2 had no added centerline intersections in 240 constrained runs. A post hoc wall-occlusion analysis alters some coverage conclusions. We retain M2 and explain both successful and failed decisions in a one-minute guided tour.

Keywords: procedural modeling, SCA, segment–AABB, local redirection, paired experiments.

# 1  Research question and generation methods

Under the same collision-free constraint, can a limited local direction search use the target crown more fully than direct rejection? The deliverables are reproducible three-dimensional skeletons and controlled comparisons.

| Method | Original proposal clear | Original proposal collides |
|---|---|---|
| M0: basic SCA | Add segment | Still add segment |
| M1: collision rejection | Add segment | Reject proposal |
| M2: local redirection | Add segment | Try first feasible direction |

Growth assigns active attraction points to the nearest node within the influence radius. For each influenced node, sum and normalize the unit directions to its assigned points, then propose a fixed-length segment. After a batch, retire attraction points within the removal distance of accepted nodes. Stop when no segments are added or the iteration limit is reached. All methods use the same duplicate-endpoint filter.

Collision uses the complete closed segment against every AABB; boundary contact counts. Checking endpoints alone would miss segments crossing a wall. M1/M2 only accept added centerlines that pass this test.

M2 builds a local orthogonal frame around the original direction and tries 15°, 30°, 45° and 60° deflections, with eight azimuths each: 32 candidates of length 0.22. It accepts the first collision-free candidate, then applies duplicate filtering; if all are blocked, it rejects the proposal. It does not optimize future coverage or read the independent evaluation points.

Scope: branch segments are straight centerlines for computation. Tapered branches and procedural leaves are display geometry; they do not enter collision or coverage metrics. Plant physiology and mechanics are not simulated.

# 2  Experimental protocol and metrics

| Setting | Fixed value / rule |
|---|---|
| Seeds | 42 and 0–28; 30 paired seeds per scene |
| Inputs | 600 attraction points; shared 9-node trunk, z = 0–1.76 |
| Growth | Step 0.22; influence 1.12; removal 0.38; up to 120 rounds |
| Crown | Ellipsoid center (0, 0, 3.65), radii (1.65, 1.30, 1.70) |
| Evaluation | 5,000 independent points in the crown and outside obstacles |
| Coverage distance | Primary 0.30; sensitivity checks 0.20 and 0.40 |
| Timing | Tree construction only; one warm-up and median of three runs |

The main experiment has open, one-wall and two-wall narrow scenes: 3 × 30 × 3 = 270 runs. The narrow scene has clear width 0.84, wall thickness 0.15, height 4.5 and y range ±1.55. Full coordinates are in protocol.json. The prespecified width study changes only wall positions to widths 0.60 / 0.84 / 1.20, producing 270 runs. The 90 width-0.84 runs repeat the original narrow scene and are not new independent seeds.

Coverage is the fraction of 5,000 evaluation points within the threshold of an output finite segment, including the initial trunk. Evaluation and attraction points are independently generated; evaluation points are used only after growth. Intersection rate is intersecting added segments divided by all added segments, with the count also reported; it is undefined for a run with no added segments.

Statistics use the seed as a paired unit and calculate M2−M1 coverage and timing differences. We resample 30 differences 20,000 times using percentile bootstrap and PCG64 seed 20261209. Intervals describe seed variation within a fixed scene, not uncertainty over layouts or evaluation scales. Timing is on one computer, excluding display, screenshots, metrics and decision capture. Environment: Python 3.12.16, NumPy 2.3.5, Matplotlib 3.10.8 and Polyscope 2.6.1 in Conda cg_tree.

# 3  Original scenes: collision control and limited coverage gains

| Scene / method | Coverage %<br>mean ± SD | Intersecting<br>segments | Mean hit<br>rate % | Mean time<br>ms |
|---|---|---|---|---|
| Open / M0 | 71.911 ± 1.698 | 0 | 0.000 | 6.05 |
| Open / M1 | 71.911 ± 1.698 | 0 | 0.000 | 5.71 |
| Open / M2 | 71.911 ± 1.698 | 0 | 0.000 | 5.71 |
| One wall / M0 | 71.701 ± 1.794 | 437 | 6.592 | 5.81 |
| One wall / M1 | 71.108 ± 1.682 | 0 | 0.000 | 8.83 |
| One wall / M2 | 71.647 ± 1.922 | 0 | 0.000 | 38.56 |
| Narrow / M0 | 71.897 ± 1.845 | 1140 | 17.161 | 5.82 |
| Narrow / M1 | 69.317 ± 1.982 | 0 | 0.000 | 14.11 |
| Narrow / M2 | 69.597 ± 1.870 | 0 | 0.000 | 169.86 |

Table 1. Each scene/method has 30 seeds. Intersection counts are summed over runs; rates are means of run-level rates. Times are means of the per-run medians of three measurements.

| Scene | M2−M1 (pp) | 95% paired interval | Better / worse |
|---|---|---|---|
| Open | +0.000 | [+0.000, +0.000] | 0 / 0 |
| One wall | +0.539 | [-0.230, +1.263] | 19 / 11 |
| Narrow | +0.281 | [-0.601, +1.150] | 14 / 16 |

Table 2. All 30 open seeds tie. None of the 180 M1/M2 results has an added centerline intersection; all three open-scene outputs match. M0 produces 437 and 1,140 intersecting segments in the one-wall and narrow scenes, respectively. Both constrained-scene intervals include zero, so stable average coverage gains are not established. Zero intersections do not themselves imply higher coverage. Sources: main summary and paired intervals.

# 4  Local gains, losses and evaluation scale

![Figure 2. Narrow scene, seed 2: +3.36 percentage-point difference.](../release_occlusion_20261216/assets/positive.png)

![Figure 3. One-wall scene, seed 5: −5.04 percentage-point difference.](../release_occlusion_20261216/assets/negative.png)

The spatial difference plots retain points covered only by M2 or only by M1. Redirection changes subsequent node positions and competition for attraction points; additional local growth does not guarantee higher overall crown coverage. The examples explain spatial changes; the overall result uses all 30 seeds.

| Evaluation distance | One-wall difference (pp) | Narrow difference (pp) |
|---|---|---|
| 0.20 | −0.324 | −0.711 |
| 0.30 | +0.539 | +0.281 |
| 0.40 | +0.337 | +0.567 |

Table 3. The same skeletons are evaluated at different distances. Both means turn negative at 0.20. The trees are not regenerated and the evaluation distance does not determine growth direction.

# 5  A narrower corridor reveals a useful condition

| Width | M1 / M2 coverage % | Difference (pp) | 95% paired interval |
|---|---|---|---|
| 0.60 | 44.963 / 69.127 | +24.164 | [+14.103, +34.562] |
| 0.84 | 69.317 / 69.597 | +0.281 | [-0.601, +1.150] |
| 1.20 | 70.706 / 71.279 | +0.573 | [-0.679, +1.717] |

Table 4. Thirty paired seeds per width. Improvements / declines: 23 / 7, 14 / 16 and 19 / 11, respectively. All 180 M1/M2 runs have no added centerline intersections.

![Figure 4. All 30 seeds at width 0.60, including declines.](../release_occlusion_20261216/assets/all_seeds.png)

The mean difference at width 0.60 is positive and its interval excludes zero; the 0.84 and 1.20 intervals include zero. This supports value in some more constrained layouts, not a guarantee for all gardens or seeds. Separate width intervals are not a direct test of differences between widths.

Post hoc, using a 20% threshold chosen after inspection, 12/30 M1 seeds have coverage 5.22%–16.66%. Nine still have nonzero original proposals at termination, all blocked by walls. Full checks for 90 scene/seed pairs are in diagnostics/terminal_proposals.csv. The width-0.84 rerun matches all 1,020 arrays in the original 30 narrow archives; it adds no independent sample size.

# 6  An interpretable stagnation case and single decision

![Figure 5. Width 0.60, seed 12: M1 stops early; M2 continues.](../release_occlusion_20261216/assets/tight_garden.png)

Seed 12 is the lowest-M1-coverage case selected after inspection. M1 coverage is 5.22%; it stops after 12 rounds with 19 added segments, maximum z = 3.020, and 539 remaining attraction points. All eight final nonzero original proposals hit walls. M2 on the same input reaches 67.76%, adds 219 segments and stops after 32 rounds. This illustrates a mechanism, not the mean effect.

![Figure 6. Narrow / seed 42, first redirection event, showing 28 candidates.](../release_occlusion_20261216/assets/decision.png)

At round 6, parent 15: candidates 1–27 are blocked; candidate 28 (60° deflection, 135° azimuth) is first feasible and accepted as node 20. At event 5, parent 20 in round 8, all candidates are blocked. The interface distinguishes geometric feasibility from acceptance after duplicate filtering.

Across 90 main scene/seed pairs, 24,542 redirection events were verified: 3,269 accepted, 21,271 entirely blocked, and 2 rejected as duplicate endpoints. Candidates were checked with independent scalar intersection tests; replayed skeletons matched the archives.

# 7  Cost, validation and presentation

| Scene | M1 time (ms) | M2 time (ms) | M2 / M1 |
|---|---|---|---|
| One wall | 8.83 | 38.56 | 4.4× |
| Narrow | 14.11 | 169.86 | 12.0× |

Table 5. Main 30-seed method comparison: candidate search adds overhead. Interpret coverage and time together.

| Scene | M2 before (ms) | M2 after (ms) | Mean time ratio |
|---|---|---|---|
| Open | 5.50 | 5.51 | 1.00× |
| One wall | 77.09 | 33.63 | 2.29× |
| Narrow | 317.00 | 149.15 | 2.13× |

Table 6. A separate 10-seed optimization benchmark uses batched candidate and slab tests; 750 output arrays matched the previous implementation. This compares implementations of the same method, unlike Table 5. The batches are different.

Validation: 32 tests at that release covered algorithm, collision, statistics, replay, M2+, foliage geometry and smooth transitions. Main and width metrics were recalculated for 270 runs each, plus 240 M2+ comparisons. Checks cover open-scene consistency, wall crossings, boundary contact, all-blocked candidates and duplicate rejection.

The viewer retains skeleton analysis and offers tapered branches, ground and translucent walls. Display radii derive from currently visible descendants and do not change nodes, topology or metrics. Playback, coverage differences and individual decision inspection are available. The 60-second guided tour has 1,800 frames at 1600 × 900 and 30 fps; full decoding and 5,400 completed-node checks passed. FFmpeg from imageio-ffmpeg 0.8.2 is optional; tree generation uses the original Conda environment.

# 8  M2+: attraction-distance scoring did not yield stable gains

M2+ chooses a feasible endpoint minimizing its mean Euclidean distance to the active attraction points assigned to the parent in the current round. Exact ties preserve candidate order. The 32 candidates, step, collision and duplicate rules are unchanged; independent evaluation points do not guide growth.

The experiment ran December 9–10 with unseen seeds 100–129, four layouts and two methods: 240 runs. Primary distance 0.30, secondary 0.20 / 0.40, 20,000 paired bootstraps. Differences below are M2+−M2.

| Scene | Coverage diff. (pp) | 95% paired interval | Time diff. (ms) |
|---|---|---|---|
| One wall | +0.317 | [-0.206, +0.844] | +0.82 |
| Width 0.84 | −0.141 | [-0.863, +0.563] | +11.54 |
| Width 0.60 | +0.050 | [-0.569, +0.666] | +11.78 |

Table 7. All intervals contain zero. Improvement / decline counts are 17 / 13, 18 / 12 and 17 / 13. A few larger declines make the mean negative at width 0.84 despite more improved seeds. Secondary scales also show no stable gain. Intervals are exploratory and not corrected for multiple comparisons.

The two narrow layouts add about 11–12 ms on average, with paired time intervals [+5.12, +17.64] and [+4.61, +18.46] ms. These include scoring and downstream growth changes; open-scene timing differences do not isolate scoring cost. All 240 runs had no added centerline intersections, including 180 with obstacles. Open outputs matched in 30 pairs, and 90 historical M2 outputs replayed consistently. Of 46,910 verified M2+ decisions, 5,628 were accepted and 41,282 entirely blocked. Keep M2 as default; lack of stable gain is not proof of equivalence. Source: M2PLUS_PROTOCOL.md and m2plus_20261209.

# 9  Procedural leaves and the garden view

![Figure 7. Open scene, seed 42, M2, natural density; actual OpenGL render.](../release_occlusion_20261216/assets/foliage.png)

Leaves are generated from currently visible terminal geometry. Each uses 11 vertices and 12 triangles, including a folded blade and petiole. The same directed segment receives identical decoration; open-scene leaf vertices and colors match across methods. The initial trunk has no leaves; future nodes and evaluation points do not determine foliage.

Garden view supports Sparse, Natural and Lush density, single-tree or three-method views, natural wood and a planting base. Hide Leaves to inspect branches or disable Garden view for the original colored skeleton. Leaves close to walls are conservatively omitted using a combined bounding box.

Leaves and display thickness do not enter centerline metrics. Visual density does not imply increased coverage. Round-by-round and smooth playback read saved data; the archived integer-round skeleton remains the quantitative evidence.

Batched mesh generation and in-place vertex updates reduced sampled whole-frame medians from 99.43 to 39.00 ms for three trees and from 44.09 to 6.84 ms for one tree. This display benchmark is separate from growth timing and is not a stable frame-rate promise. Meshes matched before/after, and six incremental versus full rebuild frames were pixel-identical. Studio soft-shadow mode draws walls as outlines.

# 10  Asymmetric layouts: prespecified scenes and seeds

To test beyond symmetric walls, three asymmetric layouts and an open control were fixed in advance. Seeds 200–229 had not been used for method development. Four layouts × 30 seeds × three methods give 360 runs; M0/M1/M2, crown, trunk, 600 attraction points and growth settings remain unchanged.

![Figure 8. Prespecified seed 200; M1 green, M2 purple. Top views above, side views below.](../release_occlusion_20261216/assets/asymmetric_layouts.png)

| Layout | Closed AABB: lower to upper |
|---|---|
| Offset walls | (-0.45,-1.50,0) to (-0.30,0.65,4.50)<br>(0.55,-0.65,0) to (0.70,1.50,4.50) |
| L-shaped corner | (0.42,-1.00,0) to (0.57,1.10,4.20)<br>(-0.95,0.95,0) to (0.57,1.10,4.20) |
| Partial screen | (-0.75,0.35,2.30) to (0.90,0.50,4.20) |

Rectangles show wall projections; the partial screen begins at z = 2.30. Initial trunks are outside walls. Attraction points follow the original protocol and may be inside walls. Each scene independently samples 5,000 evaluation points outside obstacles, shared across the methods; they do not guide growth. Points differ across layouts, so absolute coverage is not a same-point-set comparison.

Primary distance 0.30; secondary 0.20 / 0.40. Following warm-up, three measurements rotate method order and use the median. Twenty thousand bootstrap resamples are paired by seed. See ASYMMETRIC_PROTOCOL.md and run_outputs/asymmetric_20261210 for coordinates and source snapshot.

# 11  New layouts do not show stable mean coverage gains

| Layout | Coverage diff.<br>(pp) | 95% paired interval | Better /<br>worse | Time diff.<br>(ms) |
|---|---|---|---|---|
| Offset walls | +0.359 | [-0.405, +1.088] | 17 / 13 | +73.53 |
| L-shaped corner | +0.219 | [-0.491, +0.959] | 16 / 14 | +58.91 |
| Partial screen | +0.386 | [-0.359, +1.126] | 17 / 13 | +12.28 |

Table 8. Differences are M2−M1. All three primary coverage intervals contain zero; each layout has 13–14 declining seeds. Open-scene geometry matches across methods for all 30 seeds.

M0 produces 1,030, 716 and 448 intersecting added segments in the respective constrained layouts; all 240 M1/M2 outputs have no added centerline intersections. No run reaches the iteration limit. Mean M2 time increases are 73.53, 58.91 and 12.28 ms, with paired intervals [69.88, 77.26], [54.02, 65.79] and [9.92, 14.81] ms. These are full build times, including search and later growth changes.

At secondary distance 0.40, the offset-wall difference is +0.485 [0.020, 0.925] pp; at 0.20 it is −0.533 [−1.109, 0.039]. Intervals are not corrected for multiple comparisons and the secondary result does not replace the primary judgment.

All 360 coverage/collision metrics were recomputed and deterministic replays matched saved nodes, parents, batches and remaining points. All 120 inputs matched protocol; evaluation points were outside walls. The three prespecified seed-200 examples were rendered in the real viewer. The results do not establish a universal benefit across gardens. Seeds 200–229 have been observed and should not be reused as unseen validation for tuning.

# 12  Supplement: walls change some coverage conclusions

Original coverage checks distance to any branch but ignores a wall between them. The supplementary metric also requires the segment from an evaluation point to a branch’s closest point to avoid wall contact; any qualifying branch may provide coverage. Both measures use the same saved trees and points with distance 0.30.

| Layout | Original diff. | Occlusion diff. | Occlusion 95% interval |
|---|---|---|---|
| One wall | +0.539 | -0.545 | [-1.346, +0.213] |
| Width 0.84 | +0.281 | -3.461 | [-4.373, -2.529] |
| Width 0.60 | +24.164 | +19.844 | [+9.989, +30.003] |
| Width 1.20 | +0.573 | -2.976 | [-4.244, -1.817] |
| Offset walls | +0.359 | -2.680 | [-3.449, -1.939] |
| L-shaped corner | +0.219 | -1.645 | [-2.337, -0.903] |
| Partial screen | +0.386 | -0.433 | [-1.173, +0.299] |

Table 9. Each row uses 30 paired seeds; differences are M2−M1 in percentage points. Intervals are paired bootstrap intervals for the occlusion metric. Width 0.84 repeats the original narrow scene and does not increase the independent sample size.

Width 0.60 retains a positive occlusion difference, +19.844 [9.989, 30.003]; width 0.84 is −3.461 [−4.373, −2.529]. Other layouts also show that the metric affects the direction and size of differences. These results do not establish that M2 is universally better.

This analysis was added after inspecting results and has no multiple-comparison correction; it does not replace the prespecified primary metric. It checks each segment’s closest point rather than searching farther visible points on that same segment, making it a conservative approximation. Recalculation of 900 runs reuses archives; these are not new independent growth experiments. Source: run_outputs/review_20261214/README.md and per-study CSVs.

# 13  Conclusions, limitations and reproduction

Segment constraints eliminate added centerline crossings in the tested runs. Local redirection gives small, unstable mean coverage changes in the original one-wall and narrow scenes, but alleviates some low-coverage stagnation at fixed width 0.60 at additional build cost. The question is when redirection is worthwhile.

Limits: the tested layouts use axis-aligned boxes, a fixed ellipsoid and limited settings. Confidence intervals describe seed variation only. First-feasible search does not evaluate future gain. Segment-neighborhood coverage is not leaf area, actual crown volume or visual naturalness. Display radius is excluded from collision tests; zero intersections apply only to centerlines.

Occlusion supplement: the mean difference stays positive at width 0.60 and turns negative in the original narrow layout. This post hoc analysis does not replace the primary metric. M2+ does not establish a stable gain and the asymmetric primary intervals contain zero. Retain M2 and negative outcomes. Future work can define branch-radius collision rules and use new seeds.

| Item | Workspace-relative path |
|---|---|
| Main / width studies | run_outputs/final_20261209<br>run_outputs/width_study_20261209 |
| Protocols and per-run data | protocol.json, runs.csv, skeletons/ in each result directory |
| Statistics / diagnostics | statistics/ and width-study diagnostics/ |
| Code and instructions | code/README.md, code/EXPERIMENT.md, code/DEMO.md |
| Checks and development | run_outputs/followup_20261209/; EXPERIMENT_LOG.md |
| Report / slides / video | deliverables/; PDF in output/pdf/ |

Activate cg_tree and enter code. Run python -m cg_tree.demo_tour for the one-minute tour, or start_asymmetric_viewer.cmd for the new layouts. For a fresh asymmetric run: python -m cg_tree.asymmetric_study --output ../run_outputs/asymmetric_repeat. Sources: the local proposal, project CSV/NPZ and verification logs. Background: A. Runions, B. Lane and P. Prusinkiewicz, Modeling Trees with a Space Colonization Algorithm, Eurographics Workshop on Natural Phenomena, 2007, pp. 63–70; Polyscope for Python, Curve Networks.
