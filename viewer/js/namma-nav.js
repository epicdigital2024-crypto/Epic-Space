/**
 * Epic Space (Namma Space) — Spatial Index, A* Pathfinding, POI Manager & Minimap Math
 * Zero-dependency ES module compatible with static browser hosting and Node 20+ tests.
 */

export const POI_STORAGE_KEY = 'namma-space-pois-v1';

export const POI_CATEGORIES = [
  'furniture',
  'appliance',
  'architecture',
  'portal',
  'decor',
  'utility',
];

export function normalizeAngle(rad) {
  let a = (rad + Math.PI) % (2 * Math.PI);
  if (a < 0) a += 2 * Math.PI;
  return a - Math.PI;
}

export function radToDeg(rad) {
  return (rad * 180) / Math.PI;
}

export function dist2(a, b) {
  const dx = a.x - b.x;
  const dz = a.z - b.z;
  return Math.hypot(dx, dz);
}

export function dist3(a, b) {
  const dx = a.x - b.x;
  const dy = (a.y ?? 1.5) - (b.y ?? 1.5);
  const dz = a.z - b.z;
  return Math.hypot(dx, dy, dz);
}

/**
 * Metric heading (Three.js camera Y rotation convention: 0 = -Z, -PI/2 = +X, +-PI = +Z, +PI/2 = -X).
 */
export function stationYawTo(from, to) {
  const dx = to.x - from.x;
  const dz = to.z - from.z;
  return Math.atan2(-dx, -dz);
}

export function dirFromYawPitch(yaw, pitch) {
  const cp = Math.cos(pitch);
  return {
    x: -Math.sin(yaw) * cp,
    y: Math.sin(pitch),
    z: -Math.cos(yaw) * cp,
  };
}

export function yawPitchFromDir(dir) {
  const yaw = Math.atan2(-dir.x, -dir.z);
  const pitch = Math.atan2(dir.y, Math.hypot(dir.x, dir.z));
  return { yaw, pitch };
}

/**
 * Calibrated Three.js scene.backgroundRotation.y so panorama equirectangular heading u=0.5 matches world frame.
 */
export function stationBgRotY(st) {
  if (!st) return 0;
  if (typeof st.bg_rot_y === 'number' && Number.isFinite(st.bg_rot_y)) return st.bg_rot_y;
  if (typeof st.u05_world_yaw === 'number' && Number.isFinite(st.u05_world_yaw)) {
    return normalizeAngle(st.u05_world_yaw + Math.PI / 2);
  }
  return 0;
}

export function flattenVenue(venue) {
  const rooms = {};
  const stations = {};
  const graph = {};
  for (const room of venue.rooms || []) {
    rooms[room.id] = room;
    for (const st of room.stations || []) {
      stations[st.id] = {
        ...st,
        roomId: room.id,
        panoDir: room.pano_dir,
        color: room.color,
      };
      graph[st.id] = [];
    }
  }
  for (const [a, b] of venue.edges || []) {
    if (!stations[a] || !stations[b]) continue;
    const w = dist2(stations[a], stations[b]);
    if (!graph[a].some((nb) => nb.id === b)) graph[a].push({ id: b, w });
    if (!graph[b].some((nb) => nb.id === a)) graph[b].push({ id: a, w });
  }
  return {
    rooms,
    stations,
    graph,
    portals: venue.portals || [],
    walls: venue.walls || [],
  };
}

export function clampToRoomBounds(pt, room) {
  if (!room?.bounds) return { x: pt.x, y: pt.y ?? 1.5, z: pt.z };
  const b = room.bounds;
  return {
    x: Number(Math.max(b.x_min, Math.min(b.x_max, pt.x)).toFixed(3)),
    y: Number(Math.max(0.05, Math.min(2.55, pt.y ?? 1.2)).toFixed(3)),
    z: Number(Math.max(b.z_min, Math.min(b.z_max, pt.z)).toFixed(3)),
  };
}

export function findNearestStation(pt, roomId, stations, preferNonPortal = true, walls = []) {
  const all = Object.values(stations);
  if (!all.length) return null;
  let pool = roomId ? all.filter((s) => s.roomId === roomId) : all;
  if (!pool.length) pool = all;
  if (preferNonPortal) {
    const nonPortal = pool.filter((s) => !s.is_portal);
    if (nonPortal.length) pool = nonPortal;
  }
  const blockers = (walls || []).filter((w) => w.blocks_path);
  if (blockers.length) {
    const visible = pool.filter(
      (s) => !blockers.some((w) => segmentsIntersect(pt.x, pt.z, s.x, s.z, w.x0, w.z0, w.x1, w.z1))
    );
    if (visible.length) pool = visible;
  }
  let best = pool[0];
  let bestDist = dist2(pt, best);
  for (let i = 1; i < pool.length; i++) {
    const d = dist2(pt, pool[i]);
    if (d < bestDist) {
      best = pool[i];
      bestDist = d;
    }
  }
  return best;
}

export function normalizePoi(raw, rooms, stations, walls = []) {
  if (!raw || raw._deleted) return raw;
  const fallbackSt = (raw.station && stations[raw.station]) || Object.values(stations)[0];
  const roomId = raw.roomId && rooms[raw.roomId]
    ? raw.roomId
    : (fallbackSt ? fallbackSt.roomId : Object.keys(rooms)[0]);
  const room = rooms[roomId];
  const clamped = clampToRoomBounds(raw, room);
  const blockers = (walls || []).filter((w) => w.blocks_path);
  let stationId = raw.station;
  const stObj = stationId ? stations[stationId] : null;
  const crossesWall = stObj && blockers.some(
    (w) => segmentsIntersect(clamped.x, clamped.z, stObj.x, stObj.z, w.x0, w.z0, w.x1, w.z1)
  );
  if (!stObj || stObj.roomId !== roomId || crossesWall) {
    stationId = findNearestStation(clamped, roomId, stations, true, walls)?.id || fallbackSt?.id || '';
  }
  const cat = POI_CATEGORIES.includes(raw.category) ? raw.category : 'utility';
  const tags = Array.isArray(raw.tags)
    ? raw.tags.map((t) => String(t).trim()).filter(Boolean)
    : String(raw.tags || '').split(',').map((t) => t.trim()).filter(Boolean);
  return {
    id: raw.id || `poi-${Date.now()}`,
    title: String(raw.title || 'Untitled POI').trim(),
    category: cat,
    roomId,
    station: stationId,
    x: clamped.x,
    y: clamped.y,
    z: clamped.z,
    tags,
    description: String(raw.description || '').trim(),
  };
}

export function astar(graph, stations, startId, goalId) {
  if (!stations[startId] || !stations[goalId]) return null;
  if (startId === goalId) return [startId];
  const open = [{ id: startId, g: 0, f: dist2(stations[startId], stations[goalId]) }];
  const came = {};
  const gScore = { [startId]: 0 };
  const inOpen = new Set([startId]);

  while (open.length) {
    open.sort((a, b) => a.f - b.f);
    const current = open.shift();
    inOpen.delete(current.id);
    if (current.id === goalId) {
      const path = [current.id];
      while (came[path[0]]) path.unshift(came[path[0]]);
      return path;
    }
    for (const nb of graph[current.id] || []) {
      const tentative = gScore[current.id] + nb.w;
      if (tentative < (gScore[nb.id] ?? Infinity)) {
        came[nb.id] = current.id;
        gScore[nb.id] = tentative;
        const f = tentative + dist2(stations[nb.id], stations[goalId]);
        if (!inOpen.has(nb.id)) {
          open.push({ id: nb.id, g: tentative, f });
          inOpen.add(nb.id);
        } else {
          const queued = open.find((n) => n.id === nb.id);
          if (queued) {
            queued.g = tentative;
            queued.f = f;
          }
        }
      }
    }
  }
  return null;
}

export function pathLength(path, stations) {
  if (!path || path.length < 2) return 0;
  let d = 0;
  for (let i = 1; i < path.length; i++) {
    d += dist2(stations[path[i - 1]], stations[path[i]]);
  }
  return d;
}

/**
 * Converts a relative signed turn angle (Three.js yaw delta: negative = right/CW, positive = left/CCW) into plain guidance.
 */
export function turnPhrase(turnRad) {
  const absDeg = Math.round(Math.abs(radToDeg(turnRad)));
  if (absDeg <= 15) return 'Continue straight';
  const dir = turnRad < 0 ? 'right' : 'left';
  if (absDeg >= 150) return `Turn around (${absDeg}° ${dir})`;
  if (absDeg <= 38) return `Bear ${absDeg}° ${dir}`;
  return `Turn ${absDeg}° ${dir}`;
}

function detectPortal(fromId, toId, portals) {
  if (!portals?.length) return null;
  return portals.find(
    (p) => (p.stationA === fromId && p.stationB === toId) || (p.stationA === toId && p.stationB === fromId)
  ) || null;
}

export function buildRouteInstructions(path, stations, rooms, portals = [], initialYaw = null, targetPoi = null) {
  if (!path || !path.length) {
    return {
      path: [],
      stationDistanceM: 0,
      totalDistanceM: 0,
      hopCount: 0,
      roomTransitions: [],
      instructions: [],
      targetPoi: null,
    };
  }
  const stationDistanceM = pathLength(path, stations);
  const instructions = [];
  const roomTransitions = [];
  let prevHeading = typeof initialYaw === 'number' && Number.isFinite(initialYaw) ? initialYaw : null;

  for (let i = 1; i < path.length; i++) {
    const fromSt = stations[path[i - 1]];
    const toSt = stations[path[i]];
    const segDist = dist2(fromSt, toSt);
    const bearingYaw = stationYawTo(fromSt, toSt);
    const turnRad = prevHeading === null ? 0 : normalizeAngle(bearingYaw - prevHeading);
    const portal = detectPortal(fromSt.id, toSt.id, portals);
    const enteredRoom = fromSt.roomId !== toSt.roomId ? rooms[toSt.roomId] : null;
    const turnText = prevHeading === null ? `Head toward ${toSt.name}` : turnPhrase(turnRad);

    let text;
    if (enteredRoom) {
      const via = portal ? ` via ${portal.name}` : '';
      text = `Enter ${enteredRoom.name}${via} -> ${toSt.name} · ${segDist.toFixed(1)} m`;
      roomTransitions.push({
        hopIndex: i,
        fromRoom: fromSt.roomId,
        toRoom: toSt.roomId,
        portalName: portal?.name || null,
        viaStation: toSt.id,
      });
    } else if (portal) {
      text = `${turnText} through ${portal.name} to ${toSt.name} · ${segDist.toFixed(1)} m`;
    } else {
      text = `${turnText} toward ${toSt.name} · ${segDist.toFixed(1)} m`;
    }

    instructions.push({
      index: i,
      kind: portal || enteredRoom ? 'portal' : 'hop',
      fromId: fromSt.id,
      toId: toSt.id,
      roomId: toSt.roomId,
      distM: segDist,
      bearingYaw,
      turnRad,
      turnText,
      portal,
      roomTransition: enteredRoom ? { fromRoom: fromSt.roomId, toRoom: toSt.roomId, portalName: portal?.name || null } : null,
      text,
    });
    prevHeading = bearingYaw;
  }

  let finalOffsetM = 0;
  if (targetPoi) {
    const endSt = stations[path[path.length - 1]];
    finalOffsetM = dist2(endSt, targetPoi);
    const poiYaw = stationYawTo(endSt, targetPoi);
    const poiTurn = prevHeading === null ? 0 : normalizeAngle(poiYaw - prevHeading);
    const turnText = prevHeading === null ? `Look toward ${targetPoi.title}` : turnPhrase(poiTurn);
    instructions.push({
      index: path.length,
      kind: 'poi',
      fromId: endSt.id,
      toId: targetPoi.id,
      roomId: targetPoi.roomId,
      distM: finalOffsetM,
      bearingYaw: poiYaw,
      turnRad: poiTurn,
      turnText,
      portal: null,
      roomTransition: null,
      text: `${turnText} at ${targetPoi.title} · ${finalOffsetM.toFixed(1)} m`,
    });
  }

  return {
    path,
    stationDistanceM,
    totalDistanceM: stationDistanceM + finalOffsetM,
    hopCount: Math.max(0, path.length - 1),
    roomTransitions,
    instructions,
    targetPoi: targetPoi || null,
  };
}

export function resolveDestination(spec, index, startId) {
  const { rooms, stations, graph, pois } = index;
  if (!spec) return null;
  if (typeof spec === 'string') {
    if (spec.startsWith('poi:')) {
      const poi = pois.find((p) => p.id === spec.slice(4));
      if (!poi) return null;
      return { goalStationId: poi.station, targetPoi: poi };
    }
    if (spec.startsWith('room:')) {
      const rId = spec.slice(5);
      const room = rooms[rId];
      if (!room) return null;
      let bestPath = null;
      let bestLen = Infinity;
      for (const st of room.stations) {
        const p = astar(graph, stations, startId, st.id);
        if (p) {
          const d = pathLength(p, stations);
          if (d < bestLen) {
            bestLen = d;
            bestPath = p;
          }
        }
      }
      return bestPath ? { goalStationId: bestPath[bestPath.length - 1], targetPoi: null, precomputedPath: bestPath } : null;
    }
    return stations[spec] ? { goalStationId: spec, targetPoi: null } : null;
  }
  if (spec.type === 'poi' && spec.poi) {
    return { goalStationId: spec.poi.station, targetPoi: spec.poi };
  }
  if (spec.type === 'room' && spec.id) {
    return resolveDestination(`room:${spec.id}`, index, startId);
  }
  if (spec.type === 'station' && spec.id) {
    return stations[spec.id] ? { goalStationId: spec.id, targetPoi: null } : null;
  }
  return null;
}

export function findRoute(index, startId, destSpec, initialYaw = null) {
  const { stations, rooms, graph, portals } = index;
  if (!stations[startId]) return null;
  const resolved = resolveDestination(destSpec, index, startId);
  if (!resolved) return null;
  const path = resolved.precomputedPath || astar(graph, stations, startId, resolved.goalStationId);
  if (!path) return null;
  return buildRouteInstructions(path, stations, rooms, portals, initialYaw, resolved.targetPoi);
}

export function visiblePoisForStation(stationId, pois, graph, stations, opts = {}) {
  const st = stations[stationId];
  if (!st) return [];
  const includeAdjacent = opts.includeAdjacent ?? true;
  const maxAdjDist = opts.maxAdjDist ?? 3.6;
  const adjIds = includeAdjacent ? new Set((graph[stationId] || []).map((n) => n.id)) : new Set();

  const out = [];
  for (const poi of pois) {
    const d = dist3(st, poi);
    if (poi.station === stationId) {
      out.push({ poi, distanceM: d, sameStation: true });
    } else if (
      adjIds.has(poi.station) &&
      poi.roomId === st.roomId &&
      d <= maxAdjDist
    ) {
      out.push({ poi, distanceM: d, sameStation: false });
    } else if (adjIds.has(poi.station) && poi.category === 'portal' && d <= maxAdjDist) {
      out.push({ poi, distanceM: d, sameStation: false });
    }
  }
  out.sort((a, b) => (a.sameStation === b.sameStation ? a.distanceM - b.distanceM : a.sameStation ? -1 : 1));
  return out;
}

export function fuzzyScore(query, fields) {
  const q = String(query || '').trim().toLowerCase();
  if (!q) return 1;
  const tokens = q.split(/\s+/).filter(Boolean);
  const haystack = fields.filter(Boolean).join(' ').toLowerCase();
  if (!haystack) return 0;

  let score = 0;
  for (const tok of tokens) {
    const idx = haystack.indexOf(tok);
    if (idx >= 0) {
      score += idx === 0 ? 120 : 80 - Math.min(40, idx * 0.5);
    } else {
      // Ordered character subsequence match for typo-tolerant search
      let hi = 0;
      let ti = 0;
      while (hi < haystack.length && ti < tok.length) {
        if (haystack[hi] === tok[ti]) ti++;
        hi++;
      }
      if (ti === tok.length) {
        score += 32;
      } else {
        return 0;
      }
    }
  }
  // Exact title/name boost
  const primary = String(fields[0] || '').toLowerCase();
  if (primary === q) score += 160;
  else if (primary.startsWith(q)) score += 90;
  else if (primary.includes(q)) score += 45;
  return score;
}

export function createSpatialIndex(venue, mergedPois) {
  const flat = flattenVenue(venue);
  const world = venueWorldBounds(flat.rooms);
  const pois = (mergedPois || venue.pois || []).map((p) => normalizePoi(p, flat.rooms, flat.stations, flat.walls));

  return {
    venue,
    ...flat,
    world,
    pois,
    assignStation(poi) {
      return normalizePoi(poi, flat.rooms, flat.stations, flat.walls);
    },
    visiblePois(stationId, opts) {
      return visiblePoisForStation(stationId, pois, flat.graph, flat.stations, opts);
    },
    route(startId, destSpec, initialYaw = null) {
      return findRoute(this, startId, destSpec, initialYaw);
    },
    search(query, { category = 'all', fromStationId = null } = {}) {
      const fromSt = fromStationId ? flat.stations[fromStationId] : null;
      const items = [];

      if (category === 'all' || category === 'rooms') {
        for (const r of Object.values(flat.rooms)) {
          const score = fuzzyScore(query, [r.name, r.short, r.id, 'room']);
          if (score <= 0) continue;
          const entry = r.stations[0];
          items.push({
            kind: 'room',
            id: r.id,
            routeSpec: `room:${r.id}`,
            title: r.name,
            subtitle: `${r.stations.length} stations`,
            category: 'room',
            roomId: r.id,
            stationId: entry.id,
            color: r.color,
            distanceM: fromSt ? dist2(fromSt, entry) : null,
            score: score + 10,
            room: r,
          });
        }
      }

      if (category === 'all' || category === 'stations') {
        for (const st of Object.values(flat.stations)) {
          const rm = flat.rooms[st.roomId];
          const score = fuzzyScore(query, [st.name, st.label, rm.name, st.id, st.is_portal ? 'portal' : '']);
          if (score <= 0) continue;
          items.push({
            kind: 'station',
            id: st.id,
            routeSpec: st.id,
            title: st.name,
            subtitle: `${rm.short} · ${st.label}`,
            category: 'station',
            roomId: st.roomId,
            stationId: st.id,
            color: rm.color,
            distanceM: fromSt ? dist2(fromSt, st) : null,
            score,
            station: st,
          });
        }
      }

      for (const poi of pois) {
        if (category !== 'all' && poi.category !== category) continue;
        const rm = flat.rooms[poi.roomId];
        const st = flat.stations[poi.station];
        const score = fuzzyScore(query, [poi.title, poi.category, ...(poi.tags || []), poi.description, rm?.name]);
        if (score <= 0) continue;
        items.push({
          kind: 'poi',
          id: poi.id,
          routeSpec: `poi:${poi.id}`,
          title: poi.title,
          subtitle: `${rm?.short || poi.roomId} · ${poi.category}${st ? ` · ${st.name}` : ''}`,
          category: poi.category,
          roomId: poi.roomId,
          stationId: poi.station,
          color: rm?.color || '#ffd479',
          distanceM: fromSt ? dist3(fromSt, poi) : null,
          score: score + 5,
          poi,
        });
      }

      items.sort((a, b) => {
        if (b.score !== a.score) return b.score - a.score;
        return (a.distanceM ?? 999) - (b.distanceM ?? 999);
      });
      return items;
    },
  };
}

function safeStorage() {
  return typeof localStorage !== 'undefined' ? localStorage : null;
}

export function loadCustomPois() {
  try {
    const store = safeStorage();
    return store ? JSON.parse(store.getItem(POI_STORAGE_KEY) || '[]') : [];
  } catch {
    return [];
  }
}

export function saveCustomPois(list) {
  const store = safeStorage();
  if (store) store.setItem(POI_STORAGE_KEY, JSON.stringify(list));
}

export function mergePois(venuePois, rooms = null, stations = null, walls = []) {
  const custom = loadCustomPois();
  const removed = new Set(custom.filter((p) => p._deleted).map((p) => p.id));
  const extras = custom.filter((p) => !p._deleted);
  const base = (venuePois || []).filter((p) => !removed.has(p.id));
  const byId = new Map(base.map((p) => [p.id, p]));
  for (const p of extras) byId.set(p.id, p);
  const merged = [...byId.values()];
  if (rooms && stations) return merged.map((p) => normalizePoi(p, rooms, stations, walls));
  return merged;
}

export function addCustomPoi(poi, rooms = null, stations = null, walls = []) {
  const normalized = rooms && stations ? normalizePoi(poi, rooms, stations, walls) : poi;
  const list = loadCustomPois().filter((p) => p.id !== normalized.id);
  list.push(normalized);
  saveCustomPois(list);
  return normalized;
}

export function removePoi(id) {
  const list = loadCustomPois().filter((p) => p.id !== id);
  list.push({ id, _deleted: true });
  saveCustomPois(list);
}

export function resetCustomPois() {
  const store = safeStorage();
  if (store) store.removeItem(POI_STORAGE_KEY);
}

export function exportVenueJson(venue, mergedPois) {
  return JSON.stringify(
    {
      ...venue,
      schema_version: venue.schema_version || '2.1',
      exported_at: new Date().toISOString(),
      pois: mergedPois,
    },
    null,
    2
  ) + '\n';
}

export function parseImportedPois(jsonText, venue) {
  const data = JSON.parse(jsonText);
  const incomingPois = Array.isArray(data) ? data : data?.pois;
  if (!Array.isArray(incomingPois)) {
    throw new Error('JSON must be a venue object with a pois array or an array of POI objects.');
  }
  const { rooms, stations, walls } = flattenVenue(venue);
  const baseIds = new Set((venue.pois || []).map((p) => p.id));
  const incomingIds = new Set(incomingPois.map((p) => p.id));
  const custom = [];
  for (const id of baseIds) {
    if (!incomingIds.has(id)) custom.push({ id, _deleted: true });
  }
  for (const raw of incomingPois) {
    custom.push(normalizePoi(raw, rooms, stations, walls));
  }
  saveCustomPois(custom);
  return mergePois(venue.pois, rooms, stations, walls);
}

export function worldToMinimap(x, z, world, canvas) {
  const pad = 14;
  const w = canvas.width - pad * 2;
  const h = canvas.height - pad * 2;
  const bw = Math.max(0.1, world.x_max - world.x_min);
  const bh = Math.max(0.1, world.z_max - world.z_min);
  const scale = Math.min(w / bw, h / bh);
  const ox = pad + (w - bw * scale) / 2;
  const oy = pad + (h - bh * scale) / 2;
  return {
    cx: ox + (x - world.x_min) * scale,
    cy: oy + (z - world.z_min) * scale,
    scale,
  };
}

export function venueWorldBounds(rooms) {
  let x_min = Infinity;
  let x_max = -Infinity;
  let z_min = Infinity;
  let z_max = -Infinity;
  for (const room of Object.values(rooms)) {
    x_min = Math.min(x_min, room.bounds.x_min);
    x_max = Math.max(x_max, room.bounds.x_max);
    z_min = Math.min(z_min, room.bounds.z_min);
    z_max = Math.max(z_max, room.bounds.z_max);
  }
  return { x_min, x_max, z_min, z_max };
}

function orient2d(ax, az, bx, bz, cx, cz) {
  return (bx - ax) * (cz - az) - (bz - az) * (cx - ax);
}

function onSegment(ax, az, bx, bz, px, pz) {
  return (
    px >= Math.min(ax, bx) - 1e-9 &&
    px <= Math.max(ax, bx) + 1e-9 &&
    pz >= Math.min(az, bz) - 1e-9 &&
    pz <= Math.max(az, bz) + 1e-9
  );
}

export function segmentsIntersect(ax, az, bx, bz, cx, cz, dx, dz) {
  const d1 = orient2d(cx, cz, dx, dz, ax, az);
  const d2 = orient2d(cx, cz, dx, dz, bx, bz);
  const d3 = orient2d(ax, az, bx, bz, cx, cz);
  const d4 = orient2d(ax, az, bx, bz, dx, dz);
  if (((d1 > 1e-9 && d2 < -1e-9) || (d1 < -1e-9 && d2 > 1e-9)) &&
      ((d3 > 1e-9 && d4 < -1e-9) || (d3 < -1e-9 && d4 > 1e-9))) {
    return true;
  }
  if (Math.abs(d1) <= 1e-9 && onSegment(cx, cz, dx, dz, ax, az)) return true;
  if (Math.abs(d2) <= 1e-9 && onSegment(cx, cz, dx, dz, bx, bz)) return true;
  if (Math.abs(d3) <= 1e-9 && onSegment(ax, az, bx, bz, cx, cz)) return true;
  if (Math.abs(d4) <= 1e-9 && onSegment(ax, az, bx, bz, dx, dz)) return true;
  return false;
}

export function validateVenueGraph(venue) {
  const errors = [];
  const { rooms, stations, graph, walls } = flattenVenue(venue);
  const ids = Object.keys(stations);

  for (const [a, b] of venue.edges || []) {
    if (!stations[a] || !stations[b]) {
      errors.push(`Edge references missing station: ${a} <-> ${b}`);
      continue;
    }
    for (const w of walls) {
      if (!w.blocks_path) continue;
      if (segmentsIntersect(stations[a].x, stations[a].z, stations[b].x, stations[b].z, w.x0, w.z0, w.x1, w.z1)) {
        errors.push(`Edge ${a} <-> ${b} crosses blocking wall ${w.id}`);
      }
    }
  }

  let reachablePairs = 0;
  for (const s of ids) {
    for (const g of ids) {
      const p = astar(graph, stations, s, g);
      if (!p || !p.length) {
        errors.push(`Unreachable path: ${s} -> ${g}`);
      } else {
        reachablePairs++;
      }
    }
  }

  for (const poi of venue.pois || []) {
    if (!stations[poi.station]) errors.push(`POI ${poi.id} references invalid station ${poi.station}`);
    if (!rooms[poi.roomId]) errors.push(`POI ${poi.id} references invalid room ${poi.roomId}`);
  }

  return {
    ok: errors.length === 0,
    errors,
    stationCount: ids.length,
    edgeCount: (venue.edges || []).length,
    reachablePairs,
  };
}
