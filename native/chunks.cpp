#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include <algorithm>
#include <cstdint>
#include <memory>
#include <new>
#include <vector>
#include "terrain_profile.h"

namespace {

struct DropReference {
    void operator()(PyObject* object) const { Py_XDECREF(object); }
};
using Object = std::unique_ptr<PyObject, DropReference>;

struct AllowThreads {
    PyThreadState* state = PyEval_SaveThread();
    ~AllowThreads() { PyEval_RestoreThread(state); }
};

bool append_cell(PyObject* cells, PyObject* pos, PyObject* bid) {
    Object entry(PyTuple_Pack(2, pos, bid));
    return entry && PyList_Append(cells, entry.get()) == 0;
}

bool set_column_cell(PyObject* data, PyObject* x, int y, PyObject* z, PyObject* bid) {
    Object height(PyLong_FromLong(y));
    if (!height) return false;
    Object pos(PyTuple_Pack(3, x, height.get(), z));
    return pos && PyDict_SetItem(data, pos.get(), bid) == 0;
}

PyObject* fill_columns(PyObject*, PyObject* args) {
    PyObject *data, *columns, *stone, *water;
    int bottom, depth, water_level;
    if (!PyArg_ParseTuple(args, "O!O!iiOiO", &PyDict_Type, &data, &PyList_Type, &columns,
                          &bottom, &depth, &stone, &water_level, &water)) return nullptr;
    for (Py_ssize_t i = 0; i < PyList_GET_SIZE(columns); ++i) {
        PyObject *x, *z, *surface, *subsoil;
        int top;
        if (!PyArg_ParseTuple(PyList_GET_ITEM(columns, i), "OOiOO",
                              &x, &z, &top, &surface, &subsoil)) return nullptr;
        for (int y = bottom; y <= std::min(top - depth, top - 1); ++y) {
            if (!set_column_cell(data, x, y, z, stone)) return nullptr;
        }
        for (int y = std::max(bottom, top - depth + 1); y < top; ++y) {
            if (!set_column_cell(data, x, y, z, subsoil)) return nullptr;
        }
        if (top >= bottom && !set_column_cell(data, x, top, z, surface)) return nullptr;
        if (water != Py_None) {
            for (int y = top + 1; y <= water_level; ++y) {
                if (!set_column_cell(data, x, y, z, water)) return nullptr;
            }
        }
    }
    Py_RETURN_NONE;
}

PyObject* ocean_profile(PyObject*, PyObject* args) {
    double x, z;
    PyObject* seed;
    int legacy, biome_size, height_raise, water_level, deep_floor;
    int elevations[9];
    if (!PyArg_ParseTuple(args, "ddOpiiii(iiiiiiiii)", &x, &z, &seed, &legacy, &biome_size,
                          &height_raise, &water_level, &deep_floor, &elevations[0], &elevations[1],
                          &elevations[2], &elevations[3], &elevations[4], &elevations[5],
                          &elevations[6], &elevations[7], &elevations[8])) return nullptr;
    const auto wrapped_seed = PyLong_AsUnsignedLongMask(seed);
    if (PyErr_Occurred()) return nullptr;
    const auto result = terrain::ocean_profile(x, z, static_cast<std::uint32_t>(wrapped_seed),
                                               legacy != 0, biome_size, height_raise, water_level,
                                               deep_floor, elevations);
    return Py_BuildValue("(ii)", result.biome, result.height);
}

constexpr int height_limit = 512;
constexpr int column_pitch = height_limit + 2;  // Include one neighbour above and below.
constexpr int directions[6][3] = {
    {1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1},
};
constexpr int faces[6][4][3] = {
    {{1, 0, 1}, {1, 0, 0}, {1, 1, 0}, {1, 1, 1}},
    {{0, 0, 0}, {0, 0, 1}, {0, 1, 1}, {0, 1, 0}},
    {{0, 1, 1}, {1, 1, 1}, {1, 1, 0}, {0, 1, 0}},
    {{0, 0, 0}, {1, 0, 0}, {1, 0, 1}, {0, 0, 1}},
    {{0, 0, 1}, {1, 0, 1}, {1, 1, 1}, {0, 1, 1}},
    {{1, 0, 0}, {0, 0, 0}, {0, 1, 0}, {1, 1, 0}},
};

struct Material {
    bool opaque = false;
    bool atlas = false;
    float uv[3][4] = {};
};

struct Cubes {
    int size;
    int x0;
    int z0;
    std::vector<std::uint8_t> opaque;

    Cubes(int size, int x0, int z0)
        : size(size), x0(x0), z0(z0), opaque((size + 2) * (size + 2) * column_pitch) {}

    int offset(int x, int y, int z) const {
        return ((x - x0 + 1) * (size + 2) + z - z0 + 1) * column_pitch + y + 1;
    }
};

struct Cell {
    int x, y, z, bid;
};

bool read_materials(PyObject* ids, PyObject* atlas, std::vector<Material>& materials) {
    for (Py_ssize_t i = 0; i < PyTuple_GET_SIZE(ids); ++i) {
        PyObject* id = PyTuple_GET_ITEM(ids, i);
        const long bid = PyLong_AsLong(id);
        if (bid < 0 || static_cast<size_t>(bid) >= materials.size()) {
            if (!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError, "block ID exceeds material table");
            return false;
        }
        auto& material = materials[bid];
        material.opaque = true;
        PyObject* rectangles = PyDict_GetItemWithError(atlas, id);
        if (!rectangles) {
            if (PyErr_Occurred()) return false;
            continue;
        }
        if (!PyArg_ParseTuple(rectangles, "(ffff)(ffff)(ffff)",
                              &material.uv[0][0], &material.uv[0][1], &material.uv[0][2], &material.uv[0][3],
                              &material.uv[1][0], &material.uv[1][1], &material.uv[1][2], &material.uv[1][3],
                              &material.uv[2][0], &material.uv[2][1], &material.uv[2][2], &material.uv[2][3])) return false;
        material.atlas = true;
    }
    return true;
}

bool read_cells(PyObject* index, PyObject* remaining, const std::vector<Material>& materials,
                Cubes& cubes, std::vector<Cell>& cells) {
    PyObject *pos, *block;
    Py_ssize_t iteration = 0;
    while (PyDict_Next(index, &iteration, &pos, &block)) {
        const auto bid = PyLong_AsLong(block);
        if (PyErr_Occurred()) return false;
        if (bid < 0 || static_cast<size_t>(bid) >= materials.size() || !materials[bid].opaque) {
            if (!append_cell(remaining, pos, block)) return false;
            continue;
        }
        if (!PyTuple_Check(pos) || PyTuple_GET_SIZE(pos) != 3) {
            PyErr_SetString(PyExc_ValueError, "a voxel position must contain three coordinates");
            return false;
        }
        int overflow = 0;
        const long y = PyLong_AsLongAndOverflow(PyTuple_GET_ITEM(pos, 1), &overflow);
        if (PyErr_Occurred()) return false;
        if (overflow || y < -1 || y > height_limit) {
            if (!append_cell(remaining, pos, block)) return false;
            continue;
        }
        const auto x = PyLong_AsLong(PyTuple_GET_ITEM(pos, 0));
        const auto z = PyLong_AsLong(PyTuple_GET_ITEM(pos, 2));
        if (PyErr_Occurred()) return false;
        if (x < cubes.x0 || x >= cubes.x0 + cubes.size || z < cubes.z0 || z >= cubes.z0 + cubes.size) {
            if (!append_cell(remaining, pos, block)) return false;
            continue;
        }
        cubes.opaque[cubes.offset(x, y, z)] = 1;
        if (y >= 0 && y < height_limit && materials[bid].atlas) {
            cells.push_back({static_cast<int>(x), static_cast<int>(y), static_cast<int>(z), static_cast<int>(bid)});
        } else if (!append_cell(remaining, pos, block)) {
            return false;
        }
    }
    return true;
}

bool read_border(PyObject* world, const std::vector<Material>& materials,
                 Cubes& cubes, const std::vector<Cell>& cells) {
    for (const Cell& cell : cells) {
        if (cell.x > cubes.x0 && cell.x < cubes.x0 + cubes.size - 1 &&
            cell.z > cubes.z0 && cell.z < cubes.z0 + cubes.size - 1) continue;
        for (const auto& direction : directions) {
            const int x = cell.x + direction[0];
            const int z = cell.z + direction[2];
            if (x >= cubes.x0 && x < cubes.x0 + cubes.size &&
                z >= cubes.z0 && z < cubes.z0 + cubes.size) continue;
            Object pos(Py_BuildValue("(iii)", x, cell.y, z));
            if (!pos) return false;
            PyObject* value = PyDict_GetItemWithError(world, pos.get());
            if (!value) {
                if (PyErr_Occurred()) return false;
                continue;
            }
            const auto bid = PyLong_AsLong(value);
            if (PyErr_Occurred()) return false;
            if (bid >= 0 && static_cast<size_t>(bid) < materials.size() && materials[bid].opaque)
                cubes.opaque[cubes.offset(x, cell.y, z)] = 1;
        }
    }
    return true;
}

struct Mesh {
    std::vector<float> vertices, uv;
    std::vector<std::uint32_t> triangles;
    std::vector<Cell> surface;

    void add_face(const Cell& cell, int face, const float* rect) {
        const auto i = static_cast<std::uint32_t>(vertices.size() / 3);
        for (const auto& corner : faces[face]) {
            vertices.push_back(static_cast<float>(cell.x + corner[0]));
            vertices.push_back(static_cast<float>(cell.y + corner[1]));
            vertices.push_back(static_cast<float>(cell.z + corner[2]));
        }
        triangles.insert(triangles.end(), {i, i+2, i+1, i, i+3, i+2});
        uv.insert(uv.end(), {rect[0], rect[1], rect[2], rect[1], rect[2], rect[3], rect[0], rect[3]});
    }
};

template <typename T>
Object bytes(const std::vector<T>& buffer) {
    return Object(PyBytes_FromStringAndSize(reinterpret_cast<const char*>(buffer.data()),
                                            buffer.size() * sizeof(T)));
}

PyObject* mesh_cubes(PyObject*, PyObject* args) {
    int x0, z0, size, material_count;
    PyObject *index, *world, *opaque_ids, *atlas;
    if (!PyArg_ParseTuple(args, "iiiiO!O!O!O!", &x0, &z0, &size, &material_count,
                          &PyDict_Type, &index, &PyDict_Type, &world,
                          &PyTuple_Type, &opaque_ids, &PyDict_Type, &atlas)) return nullptr;
    if (size < 1 || size > 64 || material_count < 1 || material_count > 65536) {
        PyErr_SetString(PyExc_ValueError, "invalid chunk size or material count");
        return nullptr;
    }
    try {
        std::vector<Material> materials(material_count);
        Cubes cubes(size, x0, z0);
        std::vector<Cell> cells;
        Object remaining(PyList_New(0));
        if (!remaining || !read_materials(opaque_ids, atlas, materials) ||
            !read_cells(index, remaining.get(), materials, cubes, cells) ||
            !read_border(world, materials, cubes, cells)) return nullptr;

        Mesh mesh;
        {
            AllowThreads unlocked;
            for (const Cell& cell : cells) {
                const auto before = mesh.triangles.size();
                for (int face = 0; face < 6; ++face) {
                    const auto& d = directions[face];
                    if (cubes.opaque[cubes.offset(cell.x + d[0], cell.y + d[1], cell.z + d[2])]) continue;
                    const int texture_face = face == 2 ? 0 : face == 3 ? 1 : 2;
                    mesh.add_face(cell, face, materials[cell.bid].uv[texture_face]);
                }
                if (mesh.triangles.size() != before) mesh.surface.push_back(cell);
            }
        }

        Object surface(PyDict_New());
        if (!surface) return nullptr;
        for (const Cell& cell : mesh.surface) {
            Object pos(Py_BuildValue("(iii)", cell.x, cell.y, cell.z));
            Object bid(PyLong_FromLong(cell.bid));
            if (!pos || !bid || PyDict_SetItem(surface.get(), pos.get(), bid.get()) != 0) return nullptr;
        }
        auto vertices = bytes(mesh.vertices);
        auto triangles = bytes(mesh.triangles);
        auto uv = bytes(mesh.uv);
        if (!vertices || !triangles || !uv) return nullptr;
        return PyTuple_Pack(5, vertices.get(), triangles.get(), uv.get(), surface.get(), remaining.get());
    } catch (const std::bad_alloc&) {
        return PyErr_NoMemory();
    }
}

PyMethodDef methods[] = {
    {"mesh_cubes", mesh_cubes, METH_VARARGS, "Build packed geometry for full opaque atlas blocks."},
    {"fill_columns", fill_columns, METH_VARARGS, "Populate the base terrain columns."},
    {"ocean_profile", ocean_profile, METH_VARARGS, "Sample the seeded land and ocean elevation."},
    {nullptr, nullptr, 0, nullptr},
};

PyModuleDef module = {PyModuleDef_HEAD_INIT, "_chunk_native", nullptr, -1, methods};

}  // namespace

PyMODINIT_FUNC PyInit__chunk_native() { return PyModule_Create(&module); }
