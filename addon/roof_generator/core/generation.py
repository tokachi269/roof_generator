# SPDX-License-Identifier: GPL-3.0-or-later
"""Canonical roof models to explicit topology, fixed geometry and mesh."""

from dataclasses import dataclass
import math
from typing import TYPE_CHECKING
from .errors import UnsupportedRoofError
from .footprint import analyze, Footprint
from .partition_candidates import candidates
from .architecture_selection import recommend, Recommendation, Policy
from .topology_candidates import TopologyCandidate, TopologyCandidates
from .solve import solve
from .mesh import RoofMesh
from .roof_types import ROOF_TYPES
from .seed import derive
if TYPE_CHECKING:
    from .roof_candidates import RoofCandidates
    from .region_generation import RegionRoofCandidate
    from .polygon_generation import PolygonInterpretation, PolygonCandidates, PolygonCandidate


@dataclass(frozen=True)
class GenerationSettings:
    roof_type: str = "gable"
    pitch: float = 0.5
    eave_height: float = 0.0
    seed: int | str = 0
    reference_direction: tuple[float, float] = (1.0, 0.0)
    # Of several possible roofs, as on a square, the one with its ridges along the
    # reference direction. Otherwise the seed decides, and an edit may turn the roof.
    ridge_along: bool = False
    metres_per_unit: float = 1.0
    max_candidates: int = 4096
    max_work: int = 65536
    max_axis_assignments: int = 4096
    # Dutch gable: share of the end's rise where its gable starts. Half-hip: where
    # its gable stops.
    end_share: float = 0.5
    # Gambrel and mansard: pitch below the fold, and the share of the deepest run
    # where the fold lies.
    fold_pitch: float = 1.5
    fold_share: float = 0.4

    def __post_init__(self):
        if self.roof_type not in ROOF_TYPES:
            raise ValueError("unsupported roof type")
        if (
            not math.isfinite(self.pitch)
            or self.pitch < 0
            or (self.roof_type != "flat" and self.pitch == 0)
            or not math.isfinite(self.eave_height)
        ):
            raise ValueError("positive finite pitch and finite eave height required")
        if not all(0 < x < 1 for x in (self.end_share, self.fold_share)):
            raise ValueError("end and fold shares must lie between 0 and 1")
        if not 0 < self.fold_pitch < math.inf:
            raise ValueError("positive finite fold pitch required")
        if (
            len(self.reference_direction) != 2
            or not all(math.isfinite(x) for x in self.reference_direction)
            or math.hypot(*self.reference_direction) == 0
        ):
            raise ValueError("reference direction must be a finite nonzero XY vector")
        if not math.isfinite(self.metres_per_unit) or self.metres_per_unit <= 0:
            raise ValueError("metres_per_unit must be positive and finite")
        if any(
            isinstance(x, bool) or not isinstance(x, int) or x < 1
            for x in (self.max_candidates, self.max_work, self.max_axis_assignments)
        ):
            raise ValueError("search budgets must be positive integers")
        derive(self.seed, "roof_candidate")


@dataclass(frozen=True)
class Generation:
    footprint: Footprint
    settings: GenerationSettings
    interpretation: "Recommendation | PolygonInterpretation"
    candidates: "TopologyCandidates | RoofCandidates | PolygonCandidates"
    selected: "TopologyCandidate | RegionRoofCandidate | PolygonCandidate"

    @property
    def geometry_problem(self):
        return self.selected.geometry


@dataclass(frozen=True)
class GeneratedRoof:
    generation: Generation
    mesh: RoofMesh


def _mesh(pool, candidate):
    from .roof_candidates import RoofCandidates
    from .polygon_generation import PolygonCandidates
    return (pool.mesh(candidate) if isinstance(pool, (RoofCandidates, PolygonCandidates))
            else solve(candidate.graph, candidate.geometry))


def _select(fp, pool, settings):
    selected = pool.select(settings.seed)
    if not settings.ridge_along:
        return selected
    along = math.atan2(*settings.reference_direction[::-1])

    def fit(candidate):
        """Length of the ridges along the direction less that of those across it."""
        points, total = _mesh(pool, candidate).vertices, 0.0
        for edge in candidate.graph.edges:
            if edge.kind == "ridge":
                a, b = (fp.frame.world_xy(points[v]) for v in edge.vertices)
                total += math.dist(a, b) * math.cos(2 * (math.atan2(b[1] - a[1], b[0] - a[0]) - along))
        return round(total, 9), candidate.id

    return max(pool.valid, key=fit)


def prepare_generation(points, settings=GenerationSettings()):
    return prepare(analyze(points), settings)


def prepare(fp, settings=GenerationSettings()):
    if uses_polygon_model(fp,settings.roof_type):
        from .polygon_generation import candidates as polygon_candidates
        pool=polygon_candidates(fp,settings)
        return Generation(fp,settings,pool.interpretation,pool,_select(fp,pool,settings))
    search = candidates(
        fp, max_candidates=settings.max_candidates, max_work=settings.max_work
    )
    interpretation = recommend(search, Policy(metres_per_unit=settings.metres_per_unit),
                               defer_ranking=True)
    from .roof_candidates import roof_candidates
    pool = roof_candidates(fp,interpretation,settings)
    return Generation(fp, settings, interpretation, pool, _select(fp, pool, settings))


def uses_polygon_model(fp, roof_type):
    """Input/model dispatch shared with staged inspection, never failure retry."""
    if len(fp.walls) == len(fp.vertices) and roof_type != 'flat':
        raise UnsupportedRoofError('an area enclosed by higher storeys has no eave to drain to')
    # Only a gable on a quadrilateral without parallel sides is another model.
    return (roof_type!='gable' or bool(fp.walls) or fp.orthogonal or len(fp.vertices)!=4
            or bool(fp.reflex))


def generate_roof(points, settings=GenerationSettings()):
    return generate(analyze(points), settings)


def generate(fp, settings=GenerationSettings()):
    generation = prepare(fp, settings)
    return GeneratedRoof(generation, _mesh(generation.candidates, generation.selected))
