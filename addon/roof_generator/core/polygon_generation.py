# SPDX-License-Identifier: GPL-3.0-or-later
"""Polygon support and resolved ends to complete, embedded, seeded roofs."""
from dataclasses import asdict, dataclass
import json
import math

from .cells import decompose
from .errors import UnsupportedRoofError, GenerationIssue
from .member_layout import member_layout
from .polygon_roof import PolygonRoof, topology
from .receiver_regions import receiver_regions
from .roof_intent import RoofIntent, cap_domain, terminal_configurations, TerminalDomain, opposed_supports
from .roof_preference import recommend
from .roof_regions import minimum_regions
from .seed import choose, derive, point_identity
from .solve import problem, solve
from .roof_types import ROOF_TYPES
from .wavefront import wavefront
from .constraints import check_planes


@dataclass(frozen=True)
class Guide:
    proposal: object
    axes: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class PolygonTopology:
    id: str
    architecture: PolygonRoof
    guides: tuple[Guide, ...]
    graph: object
    geometry: object

    def __post_init__(self):
        fp=self.architecture.footprint
        if self.graph.outline!=fp.vertices or self.graph.source_edges!=fp.source_edges or \
           self.graph.following!=fp.following or \
           self.geometry.faces!=tuple(f.loop for f in self.graph.faces) or \
           self.graph.roof_type!=self.architecture.roof_type:
            raise UnsupportedRoofError('polygon geometry contradicts resolved support')
        for edge in self.graph.edges:
            if edge.boundary is not None:
                role=self.architecture.role(edge.boundary.edge)
                own_eave=edge.kind=='eave' and any(e==edge.boundary.edge for e,_ in self.architecture.changes)
                if edge.kind!=role and not own_eave:
                    raise UnsupportedRoofError('polygon graph contradicts resolved roof ends')

    def inspect_features(self):
        return tuple({'vertices':e.vertices,'kind':e.kind,'region':0,
                      'source_eaves':tuple(self.graph.faces[i].eaves for i in e.faces),
                      'operation':'global source-facet incidence'}
                     for e in self.graph.edges if e.boundary is None)


@dataclass(frozen=True)
class PolygonCandidate(PolygonTopology):
    mesh: object

    def __post_init__(self):
        super().__post_init__()
        if self.mesh.graph is not self.graph:
            raise UnsupportedRoofError('polygon embedding changes resolved topology')


@dataclass(frozen=True)
class PolygonRejection:
    stage: str
    reason: str
    gable_edges: tuple[int, ...] = ()


@dataclass(frozen=True)
class PolygonInterpretation:
    footprint: object
    guides: tuple
    models: tuple[PolygonRoof, ...]
    terminal_domain: TerminalDomain | None = None

    def inspect(self):
        result={'support':self.footprint.vertices,
                'guides':[p.inspect() for p in self.guides],
                'resolved_models':[m.inspect() for m in self.models],
                'authority':'whole polygon models and explicit exterior ends'}
        if self.terminal_domain is not None:
            result['terminal_domain']=asdict(self.terminal_domain)
        return result


@dataclass(frozen=True)
class PolygonCandidates:
    interpretation: PolygonInterpretation
    valid: tuple[PolygonCandidate, ...]
    rejected: tuple[PolygonRejection, ...]
    complete: bool
    reason: str | None
    work: int
    constructible: tuple[PolygonTopology, ...]

    def select(self, seed):
        if not self.complete or not self.valid:
            details='; '.join(sorted({r.reason for r in self.rejected}))
            raise UnsupportedRoofError(self.reason or 'no compatible polygon roof: '+details,
                issues=(GenerationIssue('architecture','polygon_incomplete' if not self.complete else 'polygon_unsupported'),))
        return choose(self.valid,seed,'roof_candidate',key=lambda c:c.id)

    def mesh(self, candidate):
        return next(c.mesh for c in self.valid if c.id==candidate.id)

    def inspect_ranking(self):
        return {'complete':self.complete,'reason':self.reason,
                'proposal_sources':[p.inspect() for p in self.interpretation.guides],
                'constructible_candidate_ids':[c.id for c in self.constructible],
                'available_embedded_candidate_ids':[c.id for c in self.valid],
                'selectable_candidate_ids':[c.id for c in self.valid] if self.complete else [],
                'selection_rule':('soft componentwise long-axis preference; maximal compatible gable ends per model; deduplicate then seed'
                                  if self.interpretation.guides else
                                  'all-eave hip or maximal opposed-support terminal sets; validated then seed'),
                'scope':'continuous polygon roof; exterior intent is not independent Cell roof parts'}


def candidates(fp, settings):
    kind=ROOF_TYPES[settings.roof_type]
    if kind.plane:
        climbs=_climbs(fp,settings.reference_direction) if settings.roof_type=='shed' else None
        interpretation=PolygonInterpretation(fp,(),(PolygonRoof(fp,(),settings.roof_type,climbs=climbs),))
        return _embed_models(interpretation,settings,{():[]},{})
    incidence=wavefront(fp,max_work=settings.max_work)
    fold=settings.fold_share*incidence.run if kind.fold else None

    def model(ends):
        changes=tuple((e,settings.end_share*_end_run(fp,incidence,e)) for e in ends) if kind.changes else ()
        return PolygonRoof(fp,ends,settings.roof_type,changes,fold)

    if not kind.ends:
        interpretation=PolygonInterpretation(fp,(),(model(()),))
        return _embed_models(interpretation,settings,{():[]},{},work=incidence.work)
    available,conflicts,blocked=cap_domain(fp,incidence)
    if not kind.gable_first:
        # A gable inside the roof stands on its own slope between two others.
        beside={e for w in fp.walls for e in (fp.previous[w],fp.following[w])}
        available=tuple(e for e in available if e not in beside)
    if not fp.orthogonal or fp.walls:
        domain=TerminalDomain(tuple(e for e in range(len(fp.vertices)) if opposed_supports(fp,e)),
                              available,conflicts,blocked)
        remaining=settings.max_work-incidence.work
        if remaining<1:
            return PolygonCandidates(PolygonInterpretation(fp,(),(),domain),(),(),False,
                                     'combined polygon work budget exhausted',incidence.work,())
        pool=terminal_configurations(available,conflicts,blocked,max_work=remaining,
                                     max_candidates=settings.max_candidates)
        # A roof leaning on a wall closes without a gable where it has no end.
        choices=[c.selected for c in pool.configurations] or ([()] if fp.walls and pool.complete else [])
        models=tuple(model(ends) for ends in choices)
        interpretation=PolygonInterpretation(fp,(),models,domain)
        result=_embed_models(interpretation,settings,{m.gable_edges:[] for m in models},{},
                            complete=pool.complete,reason=pool.reason,work=incidence.work+pool.work)
        if pool.complete and not models:
            rejected=(PolygonRejection('architecture','no opposed-support terminal gable cap'),)
            return PolygonCandidates(interpretation,(),rejected,True,rejected[0].reason,result.work,())
        return result
    decomposition=decompose(fp)
    minimum=minimum_regions(decomposition)
    receiver=receiver_regions(fp,max_work=settings.max_work,max_candidates=settings.max_candidates,
                              provenance=decomposition)
    proposals=(minimum,*receiver.proposals) if receiver.complete else (minimum,)
    complete=receiver.complete;reason=receiver.reason;work=incidence.work
    layouts={p.id:member_layout(p) for p in proposals}
    configurations={}
    # Every source enters before any construction; incomplete sources forbid
    # seed selection even if another source produces a verified roof.
    for proposal in proposals:
        remaining=settings.max_work-work
        if remaining<=0:
            complete=False;reason='combined polygon architecture work budget exhausted';break
        pool=recommend(layouts[proposal.id],available,conflicts,blocked,max_work=remaining)
        work+=pool.work
        if not pool.complete:
            complete=False;reason=pool.reason;continue
        for option in pool.configurations:
            configurations.setdefault(option.selected,[]).append(Guide(proposal,option.axis_domains))
        if len(configurations)>settings.max_candidates:
            complete=False;reason='polygon roof candidate budget exhausted';break
    models=tuple(model(ends) for ends in sorted(configurations))
    interpretation=PolygonInterpretation(fp,proposals,models)
    return _embed_models(interpretation,settings,configurations,layouts,
                         complete=complete,reason=reason,work=work)


def _end_run(fp, incidence, end):
    """Horizontal run at which an end closes when it is a slope."""
    slope=next(s for s in incidence.slopes if s.eaves==(end,))
    (ax,ay),(bx,by),(x,y)=(incidence.points[v] for v in slope.loop)
    return ((bx-ax)*(y-ay)-(by-ay)*(x-ax))/math.dist((ax,ay),(bx,by))


def _climbs(fp, reference_direction):
    """Direction of a shed: up from one of the edges, away from no wall.

    Water may run along the wall of a higher storey but not toward it. Of the
    remaining directions the one that leans most on the walls is taken, then the
    one closest to the declared rise, across the reference direction.
    """
    origin=fp.frame.world_xy((0.,0.))
    normals=[]
    for i,j in enumerate(fp.following):
        a,b=fp.vertices[i],fp.vertices[j];size=math.dist(a,b)
        normals.append((-(b[1]-a[1])/size,(b[0]-a[0])/size,size))
    walls=[normals[w] for w in fp.walls]
    u=reference_direction;size=math.hypot(*u);rise=(-u[1]/size,u[0]/size)

    def preference(d):
        world=tuple(p-o for p,o in zip(fp.frame.world_xy(d),origin));length=math.hypot(*world)
        return (round(-sum(s*(x*d[0]+y*d[1]) for x,y,s in walls),9),
                round(sum(p*q for p,q in zip(world,rise))/length,9),*(round(x,9) for x in d))
    choices=[n[:2] for n in normals if all(n[0]*x+n[1]*y<1e-9 for x,y,_ in walls)]
    if not choices:
        raise UnsupportedRoofError('a shed roof has no direction that falls away from all walls')
    return max(choices,key=preference)


def _embed_models(interpretation, settings, configurations, layouts, *,
                  complete=True, reason=None, work=0):
    """One publisher validates every resolved polygon model before seed selection."""
    fp=interpretation.footprint
    identity=point_identity(fp,settings.reference_direction)
    outline=tuple(identity(p) for p in fp.vertices);valid=[];constructed=[];rejected=[]
    walls=[sorted(sorted((outline[e],outline[fp.following[e]])) for e in fp.walls)] if fp.walls else []
    for model in interpretation.models:
        ends=model.gable_edges;aliases=configurations[ends]
        stage='topology'
        try:
            if aliases:
                guide=min(aliases,key=lambda g:(g.proposal.id,g.proposal.source,g.axes))
                intent=RoofIntent.from_caps(layouts[guide.proposal.id],tuple(a[0] for a in guide.axes),ends)
            graph=topology(model,max_work=settings.max_work)
            if aliases:intent.verify(graph,{e for e,_ in model.changes})
            fold=None if model.fold is None else (model.fold,settings.fold_pitch)
            stage='geometry_problem';geometry=problem(graph,settings.pitch,settings.eave_height/fp.frame.scale,fold)
            boundary=tuple(sorted(tuple(sorted((outline[e],outline[fp.following[e]]))) for e in ends))
            namespace='global_roof' if model.roof_type=='gable' else 'global_roof_'+model.roof_type
            code=derive(0,namespace,json.dumps((tuple(sorted(outline)),boundary,*walls)))
            constructed.append(PolygonTopology(code,model,tuple(aliases),graph,geometry))
            stage='embedding';check_planes(geometry);mesh=solve(graph,geometry)
            valid.append(PolygonCandidate(code,model,tuple(aliases),graph,geometry,mesh))
        except UnsupportedRoofError as exc:
            rejected.append(PolygonRejection(stage,str(exc),ends))
    return PolygonCandidates(interpretation,tuple(sorted(valid,key=lambda c:c.id)),tuple(rejected),complete,reason,work,tuple(constructed))
