#!/usr/bin/python
# ================================
# (C)2026 Dmytro Holub
# heap3d@gmail.com
# --------------------------------
# modo python
# EMAG
# utilites for complex polygons detection and processing
# ================================

from typing import Iterable
from dataclasses import dataclass

import lx
import modo
from modo import Scene, Item, Mesh, MeshPolygon, MeshEdge, MeshVertex, Vector3
import modo.constants as c

from h3d_utilites.scripts.h3d_utils import (
    MeshComponent,
    SELECTION_MODE,
    set_selection_mode,
    drop_selection,
    parent_items_to,
    select_components,
    select_polygons,
    select_vertices,
    match_pos,
    remove_if_exist,
    )

from h3d_utilites.scripts.h3d_debug import (
    execution_time,
    h3dd,
    prints,
    fn_in,
    fn_out,
    )


ITEM_SEL = SELECTION_MODE.ITEM.value
POLYGON_SEL = SELECTION_MODE.POLYGON.value
EDGE_SEL = SELECTION_MODE.EDGE.value
VERTEX_SEL = SELECTION_MODE.VERTEX.value


@dataclass
class BoundingBox:
    corner1: Vector3
    corner2: Vector3


VertexPair = tuple[MeshVertex, MeshVertex]
VertexWpos = dict[MeshVertex, Vector3]


class ComplexMesh:
    def __init__(self, mesh: Mesh):
        self.mesh = mesh

        self.original_info: VertexWpos = ComplexMesh.build_vertex_wpos(self.mesh)
        self.shadow_info: VertexWpos = dict()
        self.complex_edges: list[MeshEdge] = []
        self.complex_polygons: list[MeshPolygon] = []

        self.update_complex_polygons()

    @execution_time
    def update_complex_polygons(self):
        fn_in()
        self.update_complex_edges()

        complex_polygons: set[MeshPolygon] = set()
        for edge in self.complex_edges:
            polygons = edge.polygons
            if not polygons:
                continue
            complex_polygons.update(polygons)

        self.complex_polygons = list(complex_polygons)
        fn_out()

    def update_complex_edges(self):
        geometry = self.mesh.geometry
        if not geometry:
            raise ValueError(f'Mesh <{self.mesh.name}> has no geometry')
        polygons = geometry.polygons
        if not polygons:
            raise ValueError(f'Mesh <{self.mesh.name}> has no polygons')

        one_polygon_edges = ComplexMesh.get_one_polygon_edges(polygons)
        open_edges = self.get_open_edges_all(polygons)
        complex_edges = set(one_polygon_edges) - set(open_edges)

        self.complex_edges = list(complex_edges)

    @staticmethod
    def get_one_polygon_edges(polygons: Iterable[MeshPolygon]) -> list[MeshEdge]:
        meshes = ComplexMesh.get_containing_meshes(polygons)
        if not meshes:
            raise ValueError('No meshes found for polygons')

        selected_edges: set[MeshEdge] = set()
        for mesh in meshes:
            mesh.select(replace=True)
            drop_selection(POLYGON_SEL)
            drop_selection(EDGE_SEL)

            # select all 1-polygon edges
            lx.eval('select.edge add poly equal 1')

            geometry = mesh.geometry
            if not geometry:
                raise ValueError(f'Mesh <{mesh.name}> has no geometry')
            edges = geometry.edges
            if not edges:
                raise ValueError(f'Mesh <{mesh.name}> has no edges')

            selected_edges.update(edges.selected)
            lx.eval('select.drop edge')

        return [edge for edge in selected_edges if ComplexMesh.is_edge_belong_to(edge, polygons)]

    @staticmethod
    def get_containing_meshes(components: Iterable[MeshComponent]) -> list[Mesh]:
        meshes: set[Mesh] = set()
        for component in components:
            mesh = ComplexMesh.get_containing_mesh(component)
            meshes.add(mesh)

        return list(meshes)

    @staticmethod
    def is_edge_belong_to(edge: MeshEdge, polygons: Iterable[MeshPolygon]) -> bool:
        for polygon in edge.polygons:
            if polygon in polygons:
                return True

        return False

    @staticmethod
    def get_open_edges_all(polygons: Iterable[MeshPolygon]) -> list[MeshEdge]:
        meshes = ComplexMesh.get_containing_meshes(polygons)
        if not meshes:
            raise ValueError('No meshes found for polygons')

        selected_edges: set[MeshEdge] = set()
        for mesh in meshes:
            mesh.select(replace=True)
            drop_selection(POLYGON_SEL)
            drop_selection(EDGE_SEL)

            # Select boundary edges
            lx.eval('script.run "macro.scriptservice:92663570022:macro"')

            geometry = mesh.geometry
            if not geometry:
                raise ValueError(f'Mesh <{mesh.name}> has no geometry')
            edges = geometry.edges
            if not edges:
                raise ValueError(f'Mesh <{mesh.name}> has no edges')

            selected_edges.update(edges.selected)
            drop_selection(EDGE_SEL)

        return list(selected_edges)

    def create_aligned_loc(self, component_type: str, components: Iterable[MeshComponent]) -> Item:
        LOCATOR_NAME = 'ComplexPolygon_Loc'

        if not self.is_component_mode(component_type):
            raise ValueError('Component type must be vertex, edge or polygon')

        drop_selection(POLYGON_SEL)
        drop_selection(EDGE_SEL)
        drop_selection(VERTEX_SEL)

        components_by_type = [
            component
            for component in components
            if self.is_component_of_type(component, component_type)
            ]
        if not components_by_type:
            raise ValueError(f'No components of type {component_type} found in the list')

        meshes = self.get_containing_meshes(components_by_type)
        if not meshes:
            raise ValueError('No meshes found for components')

        drop_selection(ITEM_SEL)
        for mesh in meshes:
            mesh.select()
        set_selection_mode(component_type)
        select_components(components_by_type)

        lx.eval('workPlane.fitSelect')
        drop_selection(VERTEX_SEL)
        drop_selection(EDGE_SEL)
        drop_selection(POLYGON_SEL)

        set_selection_mode(ITEM_SEL)
        locator = Scene().addItem(itype=c.LOCATOR_TYPE, name=LOCATOR_NAME)

        locator.select(replace=True)
        lx.eval('item.matchWorkplane pos')
        lx.eval('item.matchWorkplane rot')

        lx.eval('workPlane.reset')

        return locator

    @staticmethod
    def is_component_of_type(component: MeshComponent, component_type: str) -> bool:
        if component_type == VERTEX_SEL:
            return isinstance(component, MeshVertex)
        elif component_type == EDGE_SEL:
            return isinstance(component, MeshEdge)
        elif component_type == POLYGON_SEL:
            return isinstance(component, MeshPolygon)
        else:
            raise ValueError('Component type must be vertex, edge or polygon')

    @staticmethod
    def is_component_mode(select_type: str) -> bool:
        return select_type in (VERTEX_SEL, EDGE_SEL, POLYGON_SEL)

    @staticmethod
    def get_bb_area(bbox: tuple[Vector3, Vector3]) -> float:
        x = Vector3(bbox[1]).x - Vector3(bbox[0]).x
        z = Vector3(bbox[1]).z - Vector3(bbox[0]).z

        return x * z

    @execution_time
    def get_shadow_dist_pairs(self, polygon: MeshPolygon) -> tuple[list[VertexPair], VertexWpos, Item]:
        fn_in()
        tmp_loc = self.create_aligned_loc(POLYGON_SEL, (polygon,))

        drop_selection(ITEM_SEL)
        drop_selection(POLYGON_SEL)
        drop_selection(EDGE_SEL)
        drop_selection(VERTEX_SEL)
        set_selection_mode(POLYGON_SEL)

        polygon.select()

        # select boundary edges
        lx.eval('@AddBoundary.py')
        lx.eval('copy')

        shadow_mesh = modo.Scene().addMesh('shadow_mesh')

        shadow_mesh.select(replace=True)
        parent_items_to((shadow_mesh,), tmp_loc, inplace=False)
        lx.eval('paste')

        lx.eval('layer.unmergeMeshes')

        shadow_wpos: VertexWpos = dict()
        bb_areas = {mesh: self.process_mesh(mesh, shadow_wpos) for mesh in tmp_loc.childrenByType(c.MESH_TYPE)}
        bb_areas_sorted = sorted(list(bb_areas.items()), key=lambda x: x[1], reverse=True)

        boundary_loop_mesh = bb_areas_sorted[0][0]
        internal_loop_shadow_meshes = [bb_area[0] for bb_area in bb_areas_sorted[1:]]

        shadow_pairs_dist = {
            (v_internal, v_boundary): shadow_wpos[v_boundary].distanceBetweenPoints(shadow_wpos[v_internal])
            for loop_shadow_mesh in internal_loop_shadow_meshes
            for v_internal in loop_shadow_mesh.geometry.vertices
            for v_boundary in boundary_loop_mesh.geometry.vertices
            }

        shadow_pairs_dist_sorted = sorted(list(shadow_pairs_dist.items()), key=lambda x: x[1])
        shadow_pairs = [vertex_pair[0] for vertex_pair in shadow_pairs_dist_sorted]

        fn_out()
        return shadow_pairs, shadow_wpos, tmp_loc

    @execution_time
    def process_mesh(self, mesh: Item, vertex_wpos_to_update: VertexWpos) -> float:
        fn_in()
        prints(mesh)
        geometry = mesh.geometry
        if not geometry:
            raise ValueError('Mesh item contains no geometry')

        if not isinstance(mesh, Mesh):
            raise ValueError('Locator child item is not a mesh')
        vertex_wpos_to_update.update(ComplexMesh.build_vertex_wpos(mesh))

        fn_out()
        return self.get_bb_area((geometry.boundingBox))

    @staticmethod
    @execution_time
    def build_vertex_wpos(mesh: Mesh) -> VertexWpos:
        VERTEX_LOC_NAME = 'vertex loc'
        PROBE_LOC_NAME = 'vertex loc'
        CMGEOMETRYCONSTRAINT_CHANNEL = 'indexA'

        fn_in()
        prints(mesh)

        vertex_loc: Item = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=VERTEX_LOC_NAME)
        if not vertex_loc:
            raise ValueError(f'{VERTEX_LOC_NAME} creation failed.')

        probe_loc: Item = modo.Scene().addItem(itype=c.LOCATOR_TYPE, name=PROBE_LOC_NAME)
        if not probe_loc:
            raise ValueError(f'{PROBE_LOC_NAME} creation failed.')

        constraint = ComplexMesh.add_vertex_constraint(vertex_loc, mesh)

        channel = constraint.channel(CMGEOMETRYCONSTRAINT_CHANNEL)
        if not channel:
            raise ValueError(f'Channel {CMGEOMETRYCONSTRAINT_CHANNEL} not found for the constraint.')

        geometry = mesh.geometry
        if not geometry:
            raise ValueError(f'Mesh <{mesh.name}> has no geometry')

        vertices = geometry.vertices
        if not vertices:
            raise ValueError(f'Mesh <{mesh.name}> has no vertices')

        prints('Building vertex world positions...')
        vertex_wpos: VertexWpos = dict()
        for vertex in vertices:
            channel.set(vertex.index)
            match_pos(probe_loc, vertex_loc)

            vertex_wpos[vertex] = Vector3(probe_loc.position.get())
        prints('Building vertex world positions completed.')

        remove_if_exist(vertex_loc, children=True)
        remove_if_exist(probe_loc, children=True)
        ComplexMesh.remove_constraint(constraint)
        prints('Temporary vertex_loc, probe_loc, constraints removed.')

        fn_out()
        return vertex_wpos

    @staticmethod
    def add_vertex_constraint(locator: Item, mesh: Mesh) -> Item:
        locator.select(replace=True)
        mesh.select()
        lx.eval("constraintGeometry vert pos")

        constraint: Item = modo.Scene().selectedByType(itype=c.CMGEOMETRYCONSTRAINT_TYPE)[0]
        if not constraint:
            raise ValueError('Constraint creation error.')

        return constraint

    @staticmethod
    def remove_constraint(constraint: Item):
        remove_if_exist(constraint, children=True)

    @execution_time
    def process_complex_polygons(self):
        fn_in()

        while self.complex_polygons:
            # prints(self.complex_polygons, label='complex_polygons')

            complex_polygon = self.complex_polygons.pop()
            # prints(complex_polygon)

            shadow_dist_pairs, shadow_info, tmp_loc = self.get_shadow_dist_pairs(complex_polygon)

            self.shadow_info = shadow_info

            # prints(shadow_dist_pairs)
            # prints(self.shadow_info, label='self.shadow_info')

            for shadow_pair in shadow_dist_pairs:
                # prints(shadow_pair)

                original_vertex1 = self.get_matched_vertex(complex_polygon, shadow_pair[0])
                original_vertex2 = self.get_matched_vertex(complex_polygon, shadow_pair[1])

                original_vertex1_connected = any(original_vertex1 in edge.vertices for edge in self.complex_edges)
                original_vertex2_connected = any(original_vertex2 in edge.vertices for edge in self.complex_edges)

                if not (original_vertex1_connected or original_vertex2_connected):
                    self.slice_polygon(complex_polygon, (original_vertex1, original_vertex2))
                    break

            remove_if_exist(tmp_loc, children=True)

            self.update_complex_polygons()

        fn_out()

    def slice_polygon(self, polygon: MeshPolygon, vertex_pair: VertexPair):
        mesh = ComplexMesh.get_containing_mesh(polygon)

        set_selection_mode(ITEM_SEL)
        mesh.select(replace=True)

        set_selection_mode(POLYGON_SEL)
        drop_selection(POLYGON_SEL)
        select_polygons((polygon,))

        set_selection_mode(VERTEX_SEL)
        drop_selection(VERTEX_SEL)
        select_vertices(vertex_pair)

        lx.eval('poly.split')

    @execution_time
    def get_matched_vertex(
            self,
            polygon: MeshPolygon,
            shadow_vertex: MeshVertex,
            ) -> MeshVertex:

        fn_in()
        # to avoid KeyError bug
        _ = str(shadow_vertex)

        DIST_THRESHOLD = 0.00001
        for polygon_vertex in polygon.vertices:
            # to avoid KeyError bug
            _ = str(polygon_vertex)

            polygon_vertex_pos = self.original_info[polygon_vertex]
            shadow_vertex_pos = self.shadow_info[shadow_vertex]
            distance = polygon_vertex_pos.distanceBetweenPoints(shadow_vertex_pos)

            if distance <= DIST_THRESHOLD:
                fn_out()
                return polygon_vertex

        error_message = 'No matched vertex found.'
        fn_out()
        raise ValueError(error_message)

    @staticmethod
    def get_containing_mesh(component: MeshComponent) -> Mesh:
        geometry = component._geometry
        if not geometry:
            raise ValueError('Component has no geometry')
        item = geometry._item
        if not item:
            raise ValueError('Geometry has no item')
        id = item.Ident()
        if id is None:
            raise ValueError('Item has no id')
        mesh = Mesh(id)
        if not mesh:
            raise ValueError(f'Mesh with id {id} not found')

        return mesh


h3dd.enable_debug_output(True)
