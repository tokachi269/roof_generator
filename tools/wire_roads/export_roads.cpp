// SPDX-License-Identifier: GPL-3.0-or-later
// Writes what houses and a renderer need from roads saved by wire: the lines where
// the roads end, and their meshes. Wire decides all of it; nothing is added here.
//
//     export_roads roads.txt roads.json [driveways.txt]
//
// The driveways are the ones the houses ask for, one a line: road, side, from, to. Wire
// lowers its own kerbs there. The saved roads stay as they are.
#include "city/road/road.hpp"

#include <algorithm>
#include <fstream>
#include <iostream>
#include <iterator>

using namespace city::road;

namespace {

void write(std::ostream& out, double value) { out << value; }
void write(std::ostream& out, std::uint32_t value) { out << value; }
void write(std::ostream& out, const Vec2d& p) { out << '[' << p.x << ',' << p.y << ']'; }
void write(std::ostream& out, const Vec3d& p) { out << '[' << p.x << ',' << p.y << ',' << p.z << ']'; }
template <typename T>
void write(std::ostream& out, const std::vector<T>& row) {
  out << '[';
  for (std::size_t i = 0; i < row.size(); ++i) {
    if (i != 0) out << ',';
    write(out, row[i]);
  }
  out << ']';
}

template <typename List, typename Row>
void rows(std::ostream& out, const char* name, const List& list, Row row) {
  out << ",\n\"" << name << "\":[";
  bool first = true;
  for (const auto& item : list) {
    out << (first ? "\n" : ",\n");
    first = false;
    row(item);
  }
  out << ']';
}

const char* side(RoadSide value) { return value == RoadSide::kLeft ? "\"left\"" : "\"right\""; }

void approach(std::ostream& out, const ApproachKey& key, RoadSide on) {
  out << "[" << key.segment_id << ",\"" << (key.endpoint_role == EndpointRole::kStart ? "start" : "end")
      << "\"," << side(on) << "]";
}

void mesh(std::ostream& out, const Mesh& item) {
  out << "{\"groups\":[";
  for (std::size_t i = 0; i < item.material_groups.size(); ++i) {
    const auto& group = item.material_groups[i];
    out << (i == 0 ? "" : ",") << "[\"" << (group.style.domain == RenderStyleDomain::kSurface ? "surface" : "marking")
        << "\"," << group.style.value << ',' << group.index_start << ',' << group.index_count << ']';
  }
  out << "],\"vertices\":";
  write(out, item.vertices);
  out << ",\"indices\":";
  write(out, item.indices);
  out << '}';
}

// The step and ramp of DRIVEWAY in web/src/road_templates.ts, which owns them.
constexpr double kStepM = 0.05;
constexpr double kRampM = 0.6;

bool lower(RoadState& roads, const char* path) {
  std::ifstream in(path);
  RoadSegmentId segment = 0;
  std::string on{};
  double from = 0.0, to = 0.0;
  while (in >> segment >> on >> from >> to) {
    const auto added = roads.AddSideOverride({segment, on == "left" ? RoadSide::kLeft : RoadSide::kRight,
                                              (from + to) / 2.0, to - from, kStepM, kRampM});
    if (!added.ok) std::cerr << "driveway at road " << segment << ", " << from << " m: " << added.error << '\n';
  }
  return in.eof();
}

} // namespace

int main(int argc, char** argv) {
  if (argc != 3 && argc != 4) {
    std::cerr << "export_roads <saved roads> <json> [<driveways>]\n";
    return 2;
  }
  std::ifstream in(argv[1], std::ios::binary);
  std::string text{std::istreambuf_iterator<char>(in), {}};
  if (!in) {
    std::cerr << "cannot read " << argv[1] << '\n';
    return 1;
  }
  // What stands beside the roads follows them in the same record.
  if (const auto roadside = text.rfind("\nroadside "); roadside != std::string::npos) text.resize(roadside + 1);
  auto loaded = RoadState::Load(text);
  if (!loaded.ok) {
    std::cerr << "cannot load " << argv[1] << ": " << loaded.error << '\n';
    return 1;
  }
  if (argc == 4 && !lower(loaded.value, argv[3])) {
    std::cerr << "cannot read " << argv[3] << '\n';
    return 1;
  }
  const DerivedRoad& road = loaded.value.derived();
  std::ofstream out(argv[2], std::ios::binary);
  out.precision(9);
  out << "{\"version\":1";
  rows(out, "segments", loaded.value.graph().segments, [&](const RoadSegment& item) {
    const DerivedSegment* found = FindDerivedSegment(road, item.id);
    double left = 0.0, right = 0.0;
    for (const auto& at : found->sections.front().boundaries) {
      left = std::max(left, at.lateral_m);
      right = std::min(right, at.lateral_m);
    }
    out << "{\"id\":" << item.id << ",\"nodes\":[" << item.node_a << ',' << item.node_b << "],\"length\":"
        << found->length_m << ",\"width\":" << left - right << ",\"section\":" << item.layout_template
        << ",\"on_ground\":" << (item.structure == 0 ? "true" : "false") << '}';
  });
  // Whether people walk on a pavement along the edge, at its height, or on the road itself.
  const auto paved = [&](const RoadEdge& item) {
    for (const auto& segment : loaded.value.graph().segments) {
      if (segment.id != item.segment_id) continue;
      for (const auto& section : loaded.value.graph().layout_templates) {
        if (section.id != segment.layout_template || section.strips.empty()) continue;
        // The first strip stands on the right.
        const auto& strip = item.side == RoadSide::kRight ? section.strips.front() : section.strips.back();
        return strip.function == StripFunction::kSidewalk;
      }
    }
    return false;
  };
  rows(out, "edges", road.edges, [&](const RoadEdge& item) {
    out << "{\"segment\":" << item.segment_id << ",\"side\":" << side(item.side)
        << ",\"pavement\":" << (paved(item) ? "true" : "false") << ",\"points\":";
    write(out, item.points);
    out << ",\"along\":";
    write(out, item.segment_distances_m);
    out << '}';
  });
  rows(out, "corners", road.corner_edges, [&](const RoadCornerEdge& item) {
    out << "{\"from\":";
    approach(out, item.from, item.from_side);
    out << ",\"to\":";
    approach(out, item.to, item.to_side);
    out << ",\"points\":";
    write(out, item.points);
    out << '}';
  });
  rows(out, "footprints", road.footprints, [&](const RoadFootprint& item) { write(out, item.pieces); });
  const auto meshes = [&](const Mesh& item) { mesh(out, item); };
  rows(out, "segment_meshes", road.segment_meshes, meshes);
  rows(out, "connection_meshes", road.connection_meshes, meshes);
  rows(out, "junction_meshes", road.junction_meshes, meshes);
  rows(out, "marking_meshes", road.marking_meshes, meshes);
  out << "}\n";
  return out ? 0 : 1;
}
