<a id="readme-top"></a>

<!-- PROJECT SHIELDS -->
<div align="center">

[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![License: MIT][license-shield]][license-url]
[![LinkedIn][linkedin-shield]][linkedin-url]

</div>

<!-- PROJECT HEADER -->
<br />
<div align="center">
  <h1>Spot Spraying Polygons</h1>

  <p>
    <strong>Adaptive Minimum Rotated Rectangle (MRR) decomposition and geospatial post-processing pipeline converting raw weed detections into UAV-routable GeoJSON spraying polygons.</strong>
  </p>

  <p>
    <a href="https://doi.org/10.1109/sibgrapi72550.2026.11799183">Paper (IEEE &middot; SIBGRAPI 2026)</a>
    &middot;
    <a href="#about-the-project">About</a>
    &middot;
    <a href="#built-with">Tech Stack</a>
    &middot;
    <a href="#algorithmic-foundations-mrr">Algorithm &amp; Complexity</a>
    &middot;
    <a href="#experimental-results">Results</a>
    &middot;
    <a href="#getting-started">Getting Started</a>
    &middot;
    <a href="#usage">Usage</a>
    &middot;
    <a href="#project-structure">Project Structure</a>
  </p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary><strong>Table of Contents</strong></summary>
  <ol>
    <li>
      <a href="#about-the-project">About The Project</a>
      <ul>
        <li><a href="#built-with">Built With</a></li>
      </ul>
    </li>
    <li>
      <a href="#algorithmic-foundations-mrr">Algorithmic Foundations (MRR)</a>
      <ul>
        <li><a href="#1-rotating-calipers--the-dominant-void-criterion">Rotating Calipers &amp; Dominant Void Criterion</a></li>
        <li><a href="#2-formal-algorithm--pseudocode">Formal Algorithm &amp; Pseudocode</a></li>
        <li><a href="#3-computational-complexity-big-o-analysis">Computational Complexity</a></li>
      </ul>
    </li>
    <li><a href="#coverage-algorithms">Coverage Algorithms</a></li>
    <li><a href="#experimental-results">Experimental Results</a></li>
    <li><a href="#metric-suite">Metric Suite</a></li>
    <li>
      <a href="#getting-started">Getting Started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li>
      <a href="#usage">Usage</a>
      <ul>
        <li><a href="#interactive-dashboard-streamlit">Interactive Dashboard</a></li>
        <li><a href="#command-line-interface-cli">Command-Line Interface</a></li>
      </ul>
    </li>
    <li><a href="#configuration">Configuration</a></li>
    <li><a href="#project-structure">Project Structure</a></li>
    <li><a href="#citation">Citation</a></li>
    <li><a href="#contributing">Contributing</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
  </ol>
</details>

---

## About The Project

Spot Spraying Polygons bridges computer vision weed detections (e.g., YOLO) and UAV spray execution. Standard wrapping or fixed-grid partitioning produces fragmented edges and acute angles that force frequent drone deceleration and turning maneuvers. This pipeline acts as a **tactical profile translator**, converting irregular GeoJSON detections into orthogonal, flight-ready spraying polygons parameterized by a minimum density threshold ($\rho_{\min}$).

The geospatial pipeline reprojects WGS84 inputs into an auto-selected metric UTM CRS, clips against field boundaries, subtracts buffered obstacles, dilates target contours by a safety margin, clusters adjacent foci via `STRtree` spatial indexing, applies one of nine coverage strategies, repairs invalid geometries with `make_valid`, generates zigzag spraying lines with Dijkstra connectors, and exports WGS84 GeoJSON `FeatureCollection` files.

![System Architecture](architecture.png)

### Built With

- [![Python][python-shield]][python-url]
- [![Shapely][shapely-shield]][shapely-url]
- [![GeoPandas][geopandas-shield]][geopandas-url]
- [![PyProj][pyproj-shield]][pyproj-url]
- [![Streamlit][streamlit-shield]][streamlit-url]
- [![Ruff][ruff-shield]][ruff-url]

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Algorithmic Foundations (MRR)

This section documents the formal specification, geometric split criterion, and asymptotic complexity of the recursive **Minimum Rotated Rectangle (MRR)** decomposition referenced in the [SIBGRAPI 2026 paper](https://doi.org/10.1109/sibgrapi72550.2026.11799183).

<div align="center">
  <table>
    <tr>
      <td align="center"><img src="assets/figures/mrr_step1.png" width="260" alt="Step 1: Buffered weed foci" /><br /><sub>(a) Buffered weed foci</sub></td>
      <td align="center"><img src="assets/figures/mrr_step2.png" width="260" alt="Step 2: Initial MRR rejected" /><br /><sub>(b) Initial MRR (&rho; &lt; &rho;<sub>min</sub>)</sub></td>
      <td align="center"><img src="assets/figures/mrr_step3.png" width="260" alt="Step 3: Dominant void split" /><br /><sub>(c) Bipartition at dominant void</sub></td>
      <td align="center"><img src="assets/figures/mrr_step4.png" width="260" alt="Step 4: Setback and fusion" /><br /><sub>(d) Setback &amp; clean polygons</sub></td>
    </tr>
  </table>
</div>

### 1. Rotating Calipers & The Dominant Void Criterion

For each spatial cluster $W$ (grouped via `STRtree` within `merge_distance_m`), the algorithm computes the convex hull $H_W$ and extracts the minimum-area enclosing rectangle $R_{\text{current}}$ using Toussaint's **Rotating Calipers** algorithm (via GEOS/Shapely `minimum_rotated_rectangle`).

If the fill ratio $\rho = A(H_W) / A(R_{\text{current}})$ falls below $\rho_{\min}$, the cluster is bipartitioned along its **dominant void**:

1. **Candidate Axes Selection:** Extract the two orthogonal unit axes $A_1, A_2$ defined by the edges of $R_{\text{current}}$.
2. **1D Centroid Projection:** Project the centroids of all internal weed polygons onto $A_1$ and $A_2$ as scalar coordinates.
3. **Gap Detection:** Sort the projected coordinates along each axis and compute Euclidean distances between consecutive points. The largest contiguous gap $V_{\max}$ across both axes is selected as the dominant void.
4. **Significance & Split Execution:** If $V_{\max} \ge \tau_{\text{gap}} \cdot L_{\text{axis}}$ (default $\tau_{\text{gap}} = 0.10$, i.e., $>10\%$ of the projection range along that axis), a split line perpendicular to the axis is placed at the midpoint of $V_{\max}$, partitioning $W$ into two disjoint sub-clusters $W_{\text{left}}$ and $W_{\text{right}}$.

<div align="center">
  <table>
    <tr>
      <td align="center"><img src="assets/figures/rotating_calipers.png" width="400" alt="Rotating Calipers MRR" /><br /><sub>Minimum-area oriented bounding box via Rotating Calipers</sub></td>
      <td align="center"><img src="assets/figures/dominant_void_split.png" width="400" alt="Dominant Void Bipartition" /><br /><sub>1D centroid projection and bipartition at the largest contiguous void</sub></td>
    </tr>
  </table>
</div>

### 2. Formal Algorithm & Pseudocode

Recursion terminates when the fill ratio satisfies $\rho \ge \rho_{\min}$, the rectangle area drops below $A_{\min}$, the maximum tree depth $d_{\max}$ is reached, or no void exceeds $\tau_{\text{gap}}$. Afterwards, a negative setback (`negative_buffer_m`, default $0.5\,\text{m}$) is applied, rectangles that still overlap are merged into a single one (or into their union, when the joint rectangle would be more than 10% empty), and polygons exceeding `max_polygon_sides` are simplified.

```text
Algorithm: Recursive MRR Decomposition
Implementation: src/algorithms/coverage/mrr.py -> MrrCoverageStrategy._split_recursive
                src/algorithms/decomposition.py -> find_dominant_void_split

Input:
  W       : Weed cluster (set of polygons)
  ρ_min   : Minimum fill ratio threshold (default 0.45)
  d_max   : Maximum recursion depth (default 6)
  A_min   : Minimum viable polygon area (default 1000.0 m²)
  τ_gap   : Minimum relative void ratio (0.10)
Output:
  Set of spraying rectangles

Function Decompose(W, depth):
    H_W       ← ConvexHull(W)
    R_current ← RotatingCalipers(H_W)

    if depth >= d_max or Area(R_current) < A_min:
        return { R_current }

    if (Area(H_W) / Area(R_current)) >= ρ_min:
        return { R_current }

    Let A_1, A_2 be the orthogonal edge axes of R_current
    V_max ← null
    for A in {A_1, A_2}:
        P_A    ← Sort(ProjectCentroids(W, A))
        gaps_A ← ConsecutiveDifferences(P_A)
        if Max(gaps_A) > V_max:
            V_max ← Max(gaps_A)
            axis_best ← A

    range_len ← ProjectionSpan(R_current, axis_best)
    if V_max < (τ_gap * range_len):
        return { R_current }

    split_line ← OrthogonalLine(Midpoint(V_max), axis_best)
    W_left, W_right ← SplitCluster(W, split_line)

    return Decompose(W_left, depth + 1) ∪ Decompose(W_right, depth + 1)
```

### 3. Computational Complexity (Big-O Analysis)

For a cluster of $n$ input detection polygons with total bounding area $A$:

- **Spatial Indexing & Clustering:** Building and querying the `STRtree` index to group adjacent detections within `merge_distance_m` takes $\mathcal{O}(n \log n)$.
- **Convex Hull & Rotating Calipers:** Computing $H_W$ and finding the minimum rotated rectangle takes $\mathcal{O}(n \log n)$ per recursive node.
- **1D Projection & Void Search:** Projecting $n$ centroids onto two axes takes $\mathcal{O}(n)$, and sorting the projections to find the largest contiguous gap takes $\mathcal{O}(n \log n)$.
- **Recursion Depth:** Each split strictly partitions the cluster and reduces the bounding area toward $A_{\min}$, bounding the tree depth by $\mathcal{O}(\log(A / A_{\min}))$ and enforced by the hard cap $d_{\max}$.

Assuming balanced geometric splits, the worst-case time complexity is bounded by:

$$\mathcal{O}\!\left(n \log n \cdot \min\!\left(d_{\max},\, \log\frac{A}{A_{\min}}\right)\right)$$

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Coverage Algorithms

Nine coverage strategies are implemented under `src/algorithms/coverage/`:

| Key | Name | Mechanism |
| :--- | :--- | :--- |
| `mrr` | **Minimum Rotated Rectangle** | Fits oriented rectangles via Rotating Calipers and recursively splits at the dominant void when $\rho < \rho_{\min}$. |
| `bcd` | **Boustrophedon Cellular Decomp.** | Slices patches into axis-aligned cells for back-and-forth sweeps. |
| `fixed-grid` | **Fixed Grid** | Overlays a uniform grid and retains cells exceeding `grid_fill_threshold`. |
| `quadtree` | **Quadtree** | Recursively subdivides bounding boxes down to `quadtree_min_cell_size_m`. |
| `strip-based` | **Strip-Based** | Aligns parallel spraying bands along the main patch axis. |
| `convex-hull` | **Convex Hull** | Single convex polygon enclosing each cluster. |
| `concave-hull` | **Concave Hull (Alpha Shape)** | Concave boundary controlled by `alpha_shape_radius_m`. |
| `aabb` | **Axis-Aligned Bounding Box** | Axis-aligned rectangular bound per cluster. |
| `morph-closing` | **Morphological Closing** | Dilation followed by erosion to smooth boundaries and bridge small gaps. |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Experimental Results

In the evaluated weed-infestation scenario against eight computational baselines and manual GIS delineations from four experts:

- **Inter-Expert Variability:** Manual tracings diverged substantially across operators (pairwise IoU between **41.58%** and **73.63%**, areas from **12.93 ha** to **29.79 ha**), confirming that prescription generation is a parametric trade-off between chemical economy and flight continuity rather than a single static ground truth.
- **Kinematic Efficiency:** `MRR Exp. 1` produced **60.06 m** mean straight passes with **34.92 turns/ha** across **17.29 ha**, reducing return maneuver density by ~**50%** compared to `Fixed-grid` (**65.62 turns/ha**, **37.28 m** mean straight path) and over **60%** compared to `BCD` (**91.94 turns/ha**) and `Concave-hull` (**90.54 turns/ha**).
- **Exploratory Blind Evaluation:** Across Likert-scale (1–5) blind ratings with 10,000-sample bootstrap CIs, parameterized `MRR` variants achieved Operability $\ge 4.00$ and occupied the top ranks alongside manual tracings (`MRR Exp. 2` tied `Manual Exp. 4` at Mean Rank **2.33**), whereas computational baselines scored $\le 2.50$ in Operability.

### Spatial Comparison Mosaic (Experts & Baselines)

Top row overlays manual expert tracings (purple), parameterized `MRR` outputs (orange), and weed foci (green). Bottom rows show the eight computational baselines on the same field.

<div align="center">
  <table>
    <tr>
      <td align="center"><img src="assets/figures/qgis_1_and_mrr.png" width="260" alt="Expert 1 Manual and MRR" /><br /><sub>Exp. 1 (Manual / MRR)</sub></td>
      <td align="center"><img src="assets/figures/qgis_2_and_mrr.png" width="260" alt="Expert 2 Manual and MRR" /><br /><sub>Exp. 2 (Manual / MRR)</sub></td>
      <td align="center"><img src="assets/figures/qgis_3_and_mrr.png" width="260" alt="Expert 3 Manual and MRR" /><br /><sub>Exp. 3 (Manual / MRR)</sub></td>
      <td align="center"><img src="assets/figures/qgis_4_and_mrr.png" width="260" alt="Expert 4 Manual and MRR" /><br /><sub>Exp. 4 (Manual / MRR)</sub></td>
    </tr>
    <tr>
      <td align="center"><img src="assets/figures/qgis_AABB.png" width="260" alt="AABB" /><br /><sub>AABB</sub></td>
      <td align="center"><img src="assets/figures/qgis_morph_closing.png" width="260" alt="Morphological Closing" /><br /><sub>Morph-Closing</sub></td>
      <td align="center"><img src="assets/figures/qgis_convex_hull.png" width="260" alt="Convex Hull" /><br /><sub>Convex-Hull</sub></td>
      <td align="center"><img src="assets/figures/qgis_concave_hull.png" width="260" alt="Concave Hull" /><br /><sub>Concave-Hull</sub></td>
    </tr>
    <tr>
      <td align="center"><img src="assets/figures/qgis_fixed_grid.png" width="260" alt="Fixed Grid" /><br /><sub>Fixed-Grid</sub></td>
      <td align="center"><img src="assets/figures/qgis_quadtree.png" width="260" alt="Quadtree" /><br /><sub>Quadtree</sub></td>
      <td align="center"><img src="assets/figures/qgis_strip_based.png" width="260" alt="Strip Based" /><br /><sub>Strip-Based</sub></td>
      <td align="center"><img src="assets/figures/qgis_BCD.png" width="260" alt="BCD" /><br /><sub>BCD</sub></td>
    </tr>
  </table>
</div>

### Paired Blind-Test Matchups (Likert 1–5)

<div align="center">
  <img src="assets/figures/heatmap.png" width="100%" alt="Paired Matchups Heatmap" />
  <br /><sub>Paired Likert score differences (Mean Difference and Wins / Draws / Losses) across evaluated methods</sub>
</div>

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Metric Suite

Four analysis modules under `src/utils/metrics/` and `src/cli/tasks.py` reproduce all benchmark tables and plots:

- `geometric-metrics`: Area (ha), A/P compactness ratio, mean/std straight-line segment length, total turns, turns/ha, and overspray waste (%).
- `iou-analysis`: Pairwise IoU, target capture (%), and overlap matrix exported as CSV and Markdown.
- `sensitivity-analysis`: Sweeps `rectangle_min_fill_ratio` from `0.00` to `0.50` (step `0.01`) across recursion depths `2`, `4`, and `8`.
- `likert-stats`: Non-parametric bootstrap CIs, mean rankings, and paired matchup summaries.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Getting Started

### Prerequisites

- Python 3.11+ and `uv`

### Installation

```bash
git clone https://github.com/alissonpef/spot_spraying_polygons.git
cd spot_spraying_polygons

# Install dependencies
uv sync
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Usage

### Interactive Dashboard (Streamlit)

```bash
uv run ui
# or directly:
uv run streamlit run src/ui/app.py
```

The Streamlit UI supports uploading weed/field/obstacle GeoJSON files, switching between all nine coverage algorithms, tuning parameters interactively, inspecting Folium maps, deleting individual polygons, and downloading the exported GeoJSON.

### Command-Line Interface (CLI)

```bash
# Generate spraying polygons
uv run spot-spray \
  --weeds data/input/weed1.geojson data/input/weed2.geojson \
  --fields data/input/fields.geojson \
  --output data/output/spraying-mrr.geojson \
  --coverage_method mrr \
  --weed_buffer_m 1.5 \
  --merge_distance_m 8.0 \
  --obstacle_safety_buffer_m 3.0 \
  --min_polygon_area_m2 500

# Generate zigzag spraying lines from polygons
uv run spraying-lines data/output/spraying-mrr.geojson 2.0 0.0 --output-dir data/output/lines
uv run spraying-lines-batch data/output/polygons 2.0 0.0 --output-dir data/output/lines --recursive

# Run all 9 methods and compute benchmark metrics
uv run dev
uv run process-method mrr 1.0 5.0 3.0 --negative-buffer-m 0.3
uv run metrics

# Lint and format check
uv run ruff check .
uv run ruff format . --check
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Configuration

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `weed_buffer_m` | `1.0` | Dilation radius applied to each weed detection (m) |
| `merge_distance_m` | `5.0` | Maximum gap for clustering nearby patches (m) |
| `obstacle_safety_buffer_m` | `3.0` | Safety buffer around obstacles before subtraction (m) |
| `negative_buffer_m` | `0.5` | Inward setback applied to final polygons (m) |
| `min_polygon_area_m2` | `1000.0` | Minimum polygon area threshold (m²) |
| `rectangle_min_fill_ratio` | `0.45` | Minimum fill ratio ($\rho_{\min}$) before MRR bipartition |
| `rectangle_max_depth` | `6` | Maximum MRR recursion depth ($d_{\max}$) |
| `overlap_resolution` | `merge` | What to do when MRR rectangles overlap: `merge` them into one polygon, or `trim` the smaller one (behavior of the SIBGRAPI 2026 paper) |
| `max_polygon_sides` | `16` | Buffer arc resolution / vertex simplification limit |
| `coverage_method` | `mrr` | Active coverage strategy |
| `grid_cell_size_m` / `grid_fill_threshold` | `2.0` / `0.35` | Fixed-grid cell size (m) and fill threshold |
| `quadtree_min_cell_size_m` / `quadtree_fill_threshold` | `1.0` / `0.35` | Quadtree minimum cell size (m) and fill threshold |
| `alpha_shape_radius_m` | `20.0` | Alpha radius for concave hull (m) |
| `strip_width_m` / `strip_fill_threshold` | `3.0` / `0.30` | Strip width (m) and fill threshold |
| `working_crs` | `None` | Projected CRS override (auto-selected UTM if `None`) |
| `fix_invalid_geometries` | `True` | Repair invalid geometries using Shapely `make_valid` |

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Project Structure

```text
├── assets/
│   ├── figures/            # Paper & TCC algorithm, mosaic, routing, and heatmap figures
│   └── logo.png            # Project logo
├── data/
│   └── input/              # Sample fields and weed detection GeoJSONs (weed1–weed3)
├── src/
│   ├── algorithms/
│   │   ├── coverage/       # Nine coverage strategy implementations (mrr, bcd, quadtree, etc.)
│   │   ├── clustering.py   # STRtree proximity-based patch grouping
│   │   ├── decomposition.py# Dominant void 1D projection and bipartition
│   │   ├── engine.py       # Main geometry processing engine
│   │   └── factory.py      # Coverage context builder
│   ├── cli/                # spot-spray, spraying-lines, dev, and metrics entrypoints
│   ├── core/               # AlgorithmConfig dataclass and parameter validation
│   ├── geo/                # UTM projection, spatial indexing, and geometry repair
│   ├── io/                 # GeoJSON reader/writer
│   ├── pipeline/           # Field-by-field orchestration
│   ├── ui/                 # Streamlit dashboard and Folium map renderer
│   └── utils/
│       ├── metrics/        # Geometric, IoU, sensitivity, and Likert statistical modules
│       └── pulverization_lines.py # Zigzag flight-line generator with Dijkstra routing
├── architecture.png        # Pipeline architecture diagram
├── LICENSE                 # MIT License
├── pyproject.toml          # Dependencies, CLI scripts, and Ruff configuration
└── README.md               # Project documentation
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Citation

This repository is the official implementation of the paper published at **SIBGRAPI 2026** (IEEE). If you use this code, please cite:

> A. P. Ferreira, A. L. Daleffe, R. F. Souza, S. Mirachi, J. L. Bordignon and A. C. Sobieranski, "Optimizing UAV Spot Spraying via Adaptive Rectangular Decomposition," *2026 39th SIBGRAPI Conference on Graphics, Patterns and Images (SIBGRAPI)*, IEEE, 2026, pp. 1–6. DOI: [10.1109/SIBGRAPI72550.2026.11799183](https://doi.org/10.1109/sibgrapi72550.2026.11799183)

```bibtex
@inproceedings{Ferreira_2026,
  title     = {Optimizing UAV Spot Spraying via Adaptive Rectangular Decomposition},
  author    = {Ferreira, Alisson Pereira and Daleffe, Augusto Liska and Souza, Rodrigo Ferraz and Mirachi, Samoel and Bordignon, Jos{\'e} Luiz and Sobieranski, Antonio Carlos},
  booktitle = {2026 39th SIBGRAPI Conference on Graphics, Patterns and Images (SIBGRAPI)},
  publisher = {IEEE},
  year      = {2026},
  month     = sep,
  pages     = {1--6},
  doi       = {10.1109/SIBGRAPI72550.2026.11799183},
  url       = {https://doi.org/10.1109/sibgrapi72550.2026.11799183}
}
```

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Contributing

Contributions are welcome. Follow the workflow below:

1. Fork the project
2. Create your feature branch (`git checkout -b feature/your-feature`)
3. Run tests and linter checks to ensure everything passes
4. Commit your changes (`git commit -m 'feat: add xyz support'`)
5. Push to the branch (`git push origin feature/your-feature`)
6. Open a **Pull Request**

### Contributors

<a href="https://github.com/alissonpef/spot_spraying_polygons/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=alissonpef/spot_spraying_polygons" alt="Project Contributors" />
</a>

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## License

Distributed under the **MIT** License. See [`LICENSE`](LICENSE) for more information.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

## Contact

**Alisson Pereira Ferreira**

- Email: [alissonpef@gmail.com](mailto:alissonpef@gmail.com)
- LinkedIn: [linkedin.com/in/alisson-pereira-ferreira](https://www.linkedin.com/in/alisson-pereira-ferreira/)
- GitHub: [@alissonpef](https://github.com/alissonpef)

Repository: [https://github.com/alissonpef/spot_spraying_polygons](https://github.com/alissonpef/spot_spraying_polygons)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

---

Made with ❤️ by **Alisson Pereira**.

<!-- MARKDOWN SHIELDS & URL REFERENCES -->

[contributors-shield]: https://img.shields.io/github/contributors/alissonpef/spot_spraying_polygons.svg?style=for-the-badge
[contributors-url]: https://github.com/alissonpef/spot_spraying_polygons/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/alissonpef/spot_spraying_polygons.svg?style=for-the-badge
[forks-url]: https://github.com/alissonpef/spot_spraying_polygons/network/members
[stars-shield]: https://img.shields.io/github/stars/alissonpef/spot_spraying_polygons.svg?style=for-the-badge
[stars-url]: https://github.com/alissonpef/spot_spraying_polygons/stargazers
[issues-shield]: https://img.shields.io/github/issues/alissonpef/spot_spraying_polygons.svg?style=for-the-badge
[issues-url]: https://github.com/alissonpef/spot_spraying_polygons/issues
[license-shield]: https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge
[license-url]: LICENSE
[linkedin-shield]: https://img.shields.io/badge/-LinkedIn-black.svg?style=for-the-badge&logo=linkedin&colorB=555
[linkedin-url]: https://www.linkedin.com/in/alisson-pereira-ferreira/
[python-shield]: https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white
[python-url]: https://www.python.org/
[shapely-shield]: https://img.shields.io/badge/Shapely-2.0+-2E8B57?style=for-the-badge
[shapely-url]: https://shapely.readthedocs.io/
[geopandas-shield]: https://img.shields.io/badge/GeoPandas-1.0+-139C5A?style=for-the-badge
[geopandas-url]: https://geopandas.org/
[pyproj-shield]: https://img.shields.io/badge/PyProj-3.7+-1F6FEB?style=for-the-badge
[pyproj-url]: https://pyproj4.github.io/pyproj/stable/
[streamlit-shield]: https://img.shields.io/badge/Streamlit-1.30+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white
[streamlit-url]: https://streamlit.io/
[ruff-shield]: https://img.shields.io/badge/Linter-Ruff-D7FF64?style=for-the-badge&logo=ruff&logoColor=black
[ruff-url]: https://docs.astral.sh/ruff/
