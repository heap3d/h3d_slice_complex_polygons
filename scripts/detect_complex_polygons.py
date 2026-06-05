#!/usr/bin/python
# ================================
# (C)2026 Dmytro Holub
# heap3d@gmail.com
# --------------------------------
# modo python
# detect and process complex polygons. complex polygons are polygons with edge shared same polygon with two sides

import modo
import modo.constants as c

from h3d_utilites.scripts.h3d_utils import (
    drop_selection,
    set_selection_mode,
    execution_time_alarm,
    select_polygons,
    select_edges,
    select_if_exists,
    # remove_if_exist,
    )

from h3d_slice_complex_polygons.scripts.complex_polygons_tools import (
    ITEM_SEL,
    POLYGON_SEL,
    EDGE_SEL,
    VERTEX_SEL,
    ComplexMesh,
    )

from h3d_utilites.scripts.h3d_debug import (
    h3dd,
    execution_time,
    # prints,
    )


@execution_time
@execution_time_alarm
def main():
    meshes = modo.Scene().selectedByType(itype=c.MESH_TYPE)
    if not meshes:
        print('No meshes selected')
        return

    complex_mesh_items: list[modo.Mesh] = []
    complex_mesh_polygons: list[modo.MeshPolygon] = []
    complex_mesh_edges: list[modo.MeshEdge] = []
    for mesh in meshes:
        complex_mesh = ComplexMesh(mesh)
        if complex_mesh.complex_polygons:
            complex_mesh_items.append(mesh)
            complex_mesh_polygons.extend(complex_mesh.complex_polygons)
            complex_mesh_edges.extend(complex_mesh.complex_edges)

    drop_selection(ITEM_SEL)
    drop_selection(POLYGON_SEL)
    drop_selection(EDGE_SEL)
    drop_selection(VERTEX_SEL)
    set_selection_mode(POLYGON_SEL)

    select_if_exists(complex_mesh_items)
    select_polygons(complex_mesh_polygons)
    select_edges(complex_mesh_edges)


if __name__ == '__main__':
    h3dd.enable_debug_output(True)
    main()
