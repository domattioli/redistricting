# Sources of the mesh size study

"Opened" means that the text itself was read for the point named here. "Abstract only" means that no claim in
[theory.md](theory.md) rests on it. All were read on 2026-12-24.

## Opened

| Source | Used for |
| --- | --- |
| Hardin, Saff, Vlasiuk 2021, [arXiv 2010.11937](https://arxiv.org/abs/2010.11937), Theorem 1.3 | The density law of centroidal cells: the centres of the best `N` cells for a weight `w` spread like `w^(d/(p+d))`, so like `w^(1/2)` in the plane with squared distance. |
| Yang, Gunzburger, Ju 2017, [arXiv 1709.06924](https://arxiv.org/abs/1709.06924) | The same law as mesh generators use it: `h_i / h_j = (w_j / w_i)^(1/4)`. |
| Bunin 2006, [arXiv cs/0609078](https://arxiv.org/abs/cs/0609078) | Size and direction of an isotropic mesh are linked: the logarithm of the size obeys a Poisson equation whose charges are the irregular nodes. |
| Bawin, Henrotte, Remacle 2020, [arXiv 2009.03984](https://arxiv.org/abs/2009.03984) | A modern size field: curvature, feature size, smallest size, bound on the gradient. |
| Xie, Yin 2012, [arXiv 1201.1632](https://arxiv.org/abs/1201.1632) | An anisotropic mesh is an even mesh in a metric tensor. |
| ADMESH, Python package [admesh2D 1.2.0](https://pypi.org/project/admesh2D/) (Apache-2.0 and MIT), source code | How ADMESH builds its size function: the smallest of several wishes (curvature, medial axis, depth, tide, boundary), then an iteration that bounds the gradient. No code was copied. |
| Cohen-Addad, Klein, Young 2018, [arXiv 1710.03358](https://arxiv.org/abs/1710.03358) | Balanced power diagrams for districts: equal people with straight borders. Describes Hess and others 1965. |
| Brieden, Gritzmann, Klemm 2017, [arXiv 1703.02867](https://arxiv.org/abs/1703.02867) | Balanced diagrams for districts, with a metric tensor per district taken from the present districts to get similar ones. |
| Jacobs, Walch 2018, [arXiv 1806.07725](https://arxiv.org/abs/1806.07725) | Districts by a flow that shortens borders at fixed people, without any mesh. |
| Autry, Carter, Herschlag, Hunter, Mattingly 2020, [arXiv 2008.08054](https://arxiv.org/abs/2008.08054) | Districts on a hierarchy of counties and precincts; only the counties that are cut are opened. |
| Gastner, Newman 2004, [arXiv physics/0401102](https://arxiv.org/abs/physics/0401102) | Density-equalising maps, and why such a map cannot also keep all shapes. |
| Gastner, Seguy, More 2018, [arXiv 1802.07625](https://arxiv.org/abs/1802.07625) | The flow form of that map, used in the test. Names Tobler 1973 for districts. |

## Abstract or search result only

| Source | Why it is named |
| --- | --- |
| Persson 2006, Mesh size functions for implicit geometries and PDE-based gradient limiting, [doi 10.1007/s00366-006-0014-1](https://doi.org/10.1007/s00366-006-0014-1) | Origin of the gradient limit. The text could not be reached from here; the method was read in the ADMESH source instead. |
| Borouchaki, Hecht, Frey 1998, Mesh gradation control | Another origin of gradation control. Not reachable. |
| Conroy, Kubatko, West 2012, ADMESH, [doi 10.1007/s10236-012-0574-0](https://doi.org/10.1007/s10236-012-0574-0) | The paper behind the package above. |
| Tobler 1973, A continuous transformation useful for districting, [doi 10.1111/j.1749-6632.1973.tb41401.x](https://doi.org/10.1111/j.1749-6632.1973.tb41401.x) | Early proposal to draw districts on a density-equalising map. |
| Swamy, King, Jacobson 2023, Operations Research 71(2) 536-562, [doi 10.1287/opre.2022.2311](https://doi.org/10.1287/opre.2022.2311) | Multilevel districting: coarsen, solve, refine. |
| Magleby, Mosesson 2018, Political Analysis 26, 147-167, [doi 10.1017/pan.2017.37](https://doi.org/10.1017/pan.2017.37) | Graph partitioning for neutral plans. |
| Smith, Boutilier 2024, [arXiv 2406.09457](https://arxiv.org/abs/2406.09457) | Graph coarsening in a districting problem. |
| DeFord, Duchin, Solomon 2019, [arXiv 1911.05725](https://arxiv.org/abs/1911.05725) | Recombination of districts, a common way to sample plans. |
| Hess and others 1965; Gersho 1979; Du, Faber, Gunzburger 1999; Du, Wang 2003 | Classic sources, known here only through the papers above. |

No work was found that draws districts with a mesh size function, an adaptive mesh or adaptive hexagons. The search
was a handful of queries, so this does not prove that none exists.

## Data

| Data | Where from |
| --- | --- |
| Block groups, people, borders, counties | 2020 Census, as built by this repository (public domain) |
| Places, county subdivisions, roads, rivers, lakes, commuting zones | Built by `research/mesh_size/build_inputs.py`, which names vintage and licence of every file |
| Watersheds, school districts, ridges | Layers of pull request 3 of this repository (commit `bdd43e6`), read for the test and not copied |
| ZIP areas | Results in `docs/ZIP_MAPS.md` of the same commit; no new computation |
