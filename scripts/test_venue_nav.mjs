#!/usr/bin/env node
/**
 * Epic Space — Headless Venue Graph & Spatial Navigation Test Suite
 * Tests 100% pairwise A* reachability across all rooms & stations, POI normalization,
 * portal-constrained wall clearance, turn-by-turn guidance, and fuzzy spatial search.
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import {
  astar,
  createSpatialIndex,
  findRoute,
  normalizeAngle,
  normalizePoi,
  radToDeg,
  segmentsIntersect,
  stationBgRotY,
  validateVenueGraph,
} from '../viewer/js/namma-nav.js';
import { computeAlignedCompassOffsetDeg } from '../viewer/js/ar-nav.js';

const venue = JSON.parse(fs.readFileSync('viewer/data/venue.json', 'utf8'));

// 1. Validate schema & graph integrity (edges, walls, 100% reachability, POIs)
const validation = validateVenueGraph(venue);
assert.equal(validation.ok, true, `Venue validation failed:\n${validation.errors.join('\n')}`);
assert.equal(validation.stationCount, 17, 'Expected 17 calibrated panorama stations across 3 rooms');
assert.equal(validation.reachablePairs, 17 * 17, 'Expected 100% pairwise reachability (289 pairs)');

const index = createSpatialIndex(venue, venue.pois);
const stationIds = Object.keys(index.stations);

// 2. Assert non-zero paths between every distinct pair and accurate room transitions
for (const fromId of stationIds) {
  for (const toId of stationIds) {
    if (fromId === toId) continue;
    const plan = findRoute(index, fromId, toId, index.stations[fromId].yaw_rad);
    assert.ok(plan && plan.path.length >= 2, `Missing path ${fromId} -> ${toId}`);
    assert.ok(plan.totalDistanceM > 0.2, `Expected non-zero metric distance for ${fromId} -> ${toId}`);
    assert.equal(plan.instructions.length, plan.path.length - 1);
  }
}

// 3. Cross-room Kitchen <-> Bedroom routing must traverse portals through Living Room
const kb = findRoute(index, 'kitchen.appliance', 'poi:poi-queen-bed', 0);
assert.ok(kb, 'Kitchen -> Queen Bed route missing');
assert.ok(kb.path.includes('kitchen.nook'), 'Route must cross Kitchen Arch portal via kitchen.nook');
assert.ok(kb.path.includes('bedroom.portal') && kb.path.includes('bedroom.hallway'), 'Route must cross Hallway Curtain portal');
assert.ok(kb.path.includes('bedroom.entry'), 'Route must pass through Bedroom Wooden Door via bedroom.entry');
assert.ok(kb.roomTransitions.length >= 2, 'Cross-room route should report >= 2 room transitions');
assert.equal(kb.instructions[kb.instructions.length - 1].kind, 'poi', 'Last step should aim at target POI');
assert.ok(kb.totalDistanceM > 5.0 && kb.totalDistanceM < 18.0, `Unexpected distance ${kb.totalDistanceM}`);

// 4. Barrier integrity: bedroom.corridor <-> bedroom.entry must go through bedroom.hallway (never cut wall)
const corrToBed = findRoute(index, 'bedroom.corridor', 'bedroom.entry', 0);
assert.deepEqual(
  corrToBed.path,
  ['bedroom.corridor', 'bedroom.hallway', 'bedroom.entry'],
  'Corridor to Bedroom must route around corridor partition wall via bedroom.hallway'
);

// 5. Living -> Sofa / Foyer divider integrity: front_left <-> back_left must not cut Foyer Jaali + Sofa
const foyerToSofa = findRoute(index, 'living.front_left', 'living.back_left', 0);
assert.ok(foyerToSofa.path.length >= 3, 'Foyer to Sofa Lounge must route around Jaali & L-Sofa via living.centre');

// 6. Fuzzy & tag search tests
const cookHits = index.search('cooktop', { category: 'all', fromStationId: 'living.centre' });
assert.ok(cookHits.length >= 2, 'Searching cooktop should return both station and POI matches');
assert.ok(
  cookHits.slice(0, 2).some((h) => h.id === 'poi-cooktop'),
  '4-Burner Gas Cooktop POI should rank in top 2 for cooktop'
);
const gasHits = index.search('gas cooktop', { category: 'all', fromStationId: 'living.centre' });
assert.equal(gasHits[0].id, 'poi-cooktop', 'Searching gas cooktop should rank 4-Burner Gas Cooktop POI first');
const wifiHits = index.search('wifi', { category: 'utility', fromStationId: 'bedroom.hallway' });
assert.equal(wifiHits[0].id, 'poi-wifi-router', 'Searching tag wifi in utility category should match router POI');

// 7. Calibrated bg_rot_y present for all 17 stations
for (const st of Object.values(index.stations)) {
  const bgRot = stationBgRotY(st);
  assert.ok(Number.isFinite(bgRot) && Math.abs(bgRot) <= Math.PI + 1e-4, `Invalid bg_rot_y for ${st.id}`);
}

// 8. Every POI sightline to its assigned station must be unobstructed by blocking walls
const blockers = index.walls.filter((w) => w.blocks_path);
for (const poi of index.pois) {
  const st = index.stations[poi.station];
  assert.ok(st, `Missing assigned station for POI ${poi.id}`);
  for (const w of blockers) {
    assert.equal(
      segmentsIntersect(poi.x, poi.z, st.x, st.z, w.x0, w.z0, w.x1, w.z1),
      false,
      `POI ${poi.id} -> ${poi.station} crosses blocking wall ${w.id}`
    );
  }
}
assert.equal(index.pois.find((p) => p.id === 'poi-study-desk')?.station, 'bedroom.bed');
assert.equal(index.pois.find((p) => p.id === 'poi-foyer-jaali')?.station, 'living.front_left');

// 9. A* must update queued open-set node priorities when a shorter path via another branch arrives
const synStations = {
  S: { id: 'S', x: 0, z: 0 },
  A: { id: 'A', x: 4, z: 0 },
  B: { id: 'B', x: 1, z: 0 },
  G: { id: 'G', x: 10, z: 0 },
};
const synGraph = {
  S: [{ id: 'A', w: 6 }, { id: 'B', w: 1 }],
  A: [{ id: 'G', w: 6 }],
  B: [{ id: 'A', w: 1 }],
  G: [],
};
assert.deepEqual(
  astar(synGraph, synStations, 'S', 'G'),
  ['S', 'B', 'A', 'G'],
  'A* should update queued node A when B->A improves gScore'
);

// 10. AR compass alignment helper zeroes bearing error and Poi normalization preserves special characters
const bearingRad = 0.8;
const camYawRad = -0.4;
const offsetDeg = computeAlignedCompassOffsetDeg(bearingRad, camYawRad);
const calibrated = normalizeAngle(bearingRad + (offsetDeg * Math.PI) / 180);
assert.ok(Math.abs(normalizeAngle(calibrated - camYawRad)) <= (Math.PI / 180) + 1e-6);

const htmlPoi = normalizePoi(
  { id: 'poi-xss-unit', title: 'Lamp <img src=x onerror=1>', category: 'decor', roomId: 'living', x: 0.2, y: 1.4, z: 0.2 },
  index.rooms,
  index.stations,
  index.walls
);
assert.equal(htmlPoi.title, 'Lamp <img src=x onerror=1>');
assert.equal(htmlPoi.station, 'living.centre');

console.log(
  `PASS: 17 stations, ${validation.edgeCount} edges, ${validation.reachablePairs}/${validation.reachablePairs} A* pairs, ` +
  `${index.pois.length} POIs verified (Kitchen->Bedrooms ${kb.totalDistanceM.toFixed(2)}m in ${kb.hopCount} hops).`
);
