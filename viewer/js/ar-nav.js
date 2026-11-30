/**
 * Epic Space — 3-Tier AR Navigation Controller
 * Tier 1: WebXR immersive-ar with real 3D directional arrow + distance ring + dom-overlay
 * Tier 2: Rear camera pass-through (getUserMedia) + DeviceOrientation gyro with screen orientation & compass offset
 * Tier 3: Desktop AR Waypoint Preview HUD (compass tape, heading error, turn chevron, distance + 3D chevron)
 */

import { dirFromYawPitch, normalizeAngle, radToDeg, stationYawTo, dist2 } from './namma-nav.js';

function injectArStyles() {
  if (document.getElementById('epic-ar-styles')) return;
  const style = document.createElement('style');
  style.id = 'epic-ar-styles';
  style.textContent = `
    #ar-cam-video {
      display: none; position: fixed; inset: 0; width: 100vw; height: 100vh;
      object-fit: cover; z-index: 1; pointer-events: none; background: #000;
    }
    #ar-hud-card {
      display: none; position: fixed; top: 104px; left: 50%; transform: translateX(-50%);
      z-index: 18; width: min(92vw, 410px);
      background: rgba(9, 15, 24, 0.86); backdrop-filter: blur(16px);
      border: 1px solid rgba(52, 211, 153, 0.5); border-radius: 16px; padding: 12px 14px;
      box-shadow: 0 18px 44px rgba(0, 0, 0, 0.6); color: #f8fafc;
      font-family: system-ui, -apple-system, Segoe UI, sans-serif; pointer-events: auto;
    }
    #ar-hud-card.visible { display: block; }
    .ar-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }
    .ar-tier { font: 700 10px ui-monospace, monospace; text-transform: uppercase; letter-spacing: .08em; color: #34d399; background: rgba(52,211,153,.14); border: 1px solid rgba(52,211,153,.35); border-radius: 999px; padding: 3px 8px; }
    .ar-close { border: 1px solid rgba(255,255,255,.2); background: rgba(255,255,255,.06); color: #f1f5f9; border-radius: 8px; padding: 4px 9px; font: 600 11px system-ui; cursor: pointer; }
    .ar-main { display: flex; align-items: center; gap: 12px; }
    .ar-arrow-box {
      width: 56px; height: 56px; border-radius: 14px; flex-shrink: 0;
      background: radial-gradient(circle at 50% 45%, rgba(255,212,121,.22), rgba(255,212,121,.05));
      border: 1px solid rgba(255,212,121,.4); display: flex; align-items: center; justify-content: center;
    }
    #ar-turn-svg { width: 32px; height: 32px; transition: transform .12s linear; }
    .ar-info { flex: 1; min-width: 0; }
    #ar-step-title { font: 700 14px system-ui; color: #ffd479; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    #ar-step-meta { font: 600 12px ui-monospace, monospace; color: #e2e8f0; margin-top: 2px; }
    #ar-heading-err { font: 600 11px system-ui; color: #6ee7b7; margin-top: 2px; }
    .ar-compass {
      margin-top: 10px; position: relative; height: 22px; border-radius: 8px;
      background: rgba(255,255,255,.06); border: 1px solid rgba(255,255,255,.1); overflow: hidden;
    }
    #ar-compass-target {
      position: absolute; top: 2px; bottom: 2px; width: 4px; border-radius: 2px;
      background: #ffd479; box-shadow: 0 0 8px #ffd479; transform: translateX(-50%);
    }
    #ar-compass-center {
      position: absolute; left: 50%; top: 0; bottom: 0; width: 2px; background: #34d399;
    }
    .ar-calib { display: flex; align-items: center; gap: 8px; margin-top: 8px; font: 500 11px system-ui; color: rgba(241,245,249,.68); }
    .ar-calib input { flex: 1; margin: 0 !important; accent-color: #34d399; }
    .ar-actions { display: flex; gap: 6px; margin-top: 8px; }
    .ar-actions button {
      flex: 1; border: 1px solid rgba(255,255,255,.18); background: rgba(255,255,255,.07);
      color: #f8fafc; border-radius: 9px; padding: 6px 8px; font: 600 11px system-ui; cursor: pointer;
    }
    .ar-actions button.primary { border-color: rgba(255,212,121,.5); color: #ffd479; background: rgba(255,212,121,.12); }
  `;
  document.head.appendChild(style);
}

export function computeAlignedCompassOffsetDeg(bearingRad, camYawRad) {
  // Choose offset so normalizeAngle(bearingRad + offsetRad) equals camYawRad
  return Math.round(radToDeg(normalizeAngle(camYawRad - bearingRad)));
}

export function createArNavigator({
  THREE,
  renderer,
  scene,
  camera,
  getStation,
  getNextHopStation,
  getTargetPoi,
  ensureRouteStarted,
  onAdvanceHop,
  onRestoreBackground,
  onToast,
}) {
  injectArStyles();

  // Attach full-viewport camera backdrop behind the canvas
  const videoEl = document.createElement('video');
  videoEl.id = 'ar-cam-video';
  videoEl.autoplay = true;
  videoEl.muted = true;
  videoEl.playsInline = true;
  document.body.insertBefore(videoEl, document.body.firstChild);

  // Floating AR guidance card (works in XR dom-overlay, Camera+Gyro, AND Desktop Preview)
  const card = document.createElement('div');
  card.id = 'ar-hud-card';
  card.innerHTML = `
    <div class="ar-top">
      <span class="ar-tier" id="ar-tier-badge">AR WAYPOINT</span>
      <button type="button" class="ar-close" id="ar-card-exit">Exit AR</button>
    </div>
    <div class="ar-main">
      <div class="ar-arrow-box">
        <svg id="ar-turn-svg" viewBox="0 0 24 24" fill="none" stroke="#ffd479" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 19V5"/>
          <path d="M5 12l7-7 7 7"/>
        </svg>
      </div>
      <div class="ar-info">
        <div id="ar-step-title">Select a destination to route</div>
        <div id="ar-step-meta">— m · Waypoint</div>
        <div id="ar-heading-err">Look around to align beacon</div>
      </div>
    </div>
    <div class="ar-compass" title="Compass alignment bar: align gold target with green center tick">
      <div id="ar-compass-target" style="left:50%"></div>
      <div id="ar-compass-center"></div>
    </div>
    <div class="ar-calib">
      <span>Compass offset</span>
      <input id="ar-offset-slider" type="range" min="-180" max="180" step="1" value="0" />
      <span id="ar-offset-val">0°</span>
    </div>
    <div class="ar-actions">
      <button type="button" class="primary" id="ar-card-next">Arrived at Hop →</button>
      <button type="button" id="ar-card-recenter">Align Forward</button>
    </div>
  `;
  document.body.appendChild(card);

  // Build real 3D WebGL directional arrow, chevron & distance ring
  const beaconGroup = new THREE.Group();
  beaconGroup.visible = false;

  const goldMat = new THREE.MeshBasicMaterial({ color: 0xffd479, transparent: true, opacity: 0.92 });
  const cyanMat = new THREE.MeshBasicMaterial({ color: 0x34d399, transparent: true, opacity: 0.78, side: THREE.DoubleSide });

  const chevron = new THREE.Group();
  const shaft = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.03, 0.28), goldMat);
  shaft.position.set(0, 0, 0.08);
  const head = new THREE.Mesh(new THREE.ConeGeometry(0.14, 0.26, 4), goldMat);
  head.rotation.x = -Math.PI / 2;
  head.rotation.y = Math.PI / 4;
  head.position.set(0, 0, -0.15);
  chevron.add(shaft, head);

  const ringMesh = new THREE.Mesh(new THREE.RingGeometry(0.24, 0.30, 32), cyanMat);
  ringMesh.rotation.x = -Math.PI / 2;
  ringMesh.position.y = -0.10;

  const beaconPillar = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.045, 0.36, 12), cyanMat);
  beaconPillar.position.set(0, 0.14, -0.18);

  beaconGroup.add(chevron, ringMesh, beaconPillar);
  scene.add(beaconGroup);

  let mode = null; // null | 'xr' | 'camera-gyro' | 'preview'
  let xrSession = null;
  let camStream = null;
  let compassOffsetDeg = 0;
  let gyroYawRad = 0;

  const slider = card.querySelector('#ar-offset-slider');
  const offsetLabel = card.querySelector('#ar-offset-val');
  slider.addEventListener('input', () => {
    compassOffsetDeg = Number(slider.value) || 0;
    offsetLabel.textContent = `${compassOffsetDeg}°`;
  });

  card.querySelector('#ar-card-exit').addEventListener('click', () => stop());
  card.querySelector('#ar-card-next').addEventListener('click', () => onAdvanceHop?.());
  card.querySelector('#ar-card-recenter').addEventListener('click', () => {
    const st = getStation?.();
    const target = getNextHopStation?.() || getTargetPoi?.();
    if (!st || !target) return;
    const bearing = stationYawTo(st, target);
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    const camYaw = mode === 'camera-gyro' ? gyroYawRad : Math.atan2(-fwd.x, -fwd.z);
    compassOffsetDeg = Math.max(-180, Math.min(180, computeAlignedCompassOffsetDeg(bearing, camYaw)));
    slider.value = String(compassOffsetDeg);
    offsetLabel.textContent = `${compassOffsetDeg}°`;
    onToast?.('Compass calibrated to current forward direction');
  });

  function onOrient(ev) {
    if (mode !== 'camera-gyro') return;
    if (ev.alpha == null && ev.beta == null) return;
    const alpha = THREE.MathUtils.degToRad(ev.alpha || 0);
    const beta = THREE.MathUtils.degToRad(ev.beta || 0);
    const gamma = THREE.MathUtils.degToRad(ev.gamma || 0);
    const orientAngle = THREE.MathUtils.degToRad(window.screen?.orientation?.angle || 0);

    // Three.js DeviceOrientation standard Z-X'-Y'' quaternion conversion with screen rotation compensation
    const zee = new THREE.Vector3(0, 0, 1);
    const euler = new THREE.Euler(beta, alpha, -gamma, 'YXZ');
    const q = new THREE.Quaternion().setFromEuler(euler);
    q.multiply(new THREE.Quaternion(-Math.sqrt(0.5), 0, 0, Math.sqrt(0.5)));
    q.multiply(new THREE.Quaternion().setFromAxisAngle(zee, -orientAngle));
    camera.quaternion.copy(q);

    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    gyroYawRad = Math.atan2(-fwd.x, -fwd.z);
  }

  async function start() {
    ensureRouteStarted?.();
    // Ensure Three.js clear alpha is 0 so transparent canvas reveals video backdrop cleanly
    renderer.setClearColor(0x000000, 0);

    // Tier 1: WebXR immersive-ar
    try {
      if (navigator.xr && await navigator.xr.isSessionSupported('immersive-ar')) {
        xrSession = await navigator.xr.requestSession('immersive-ar', {
          optionalFeatures: ['local-floor', 'dom-overlay'],
          domOverlay: { root: card },
        });
        await renderer.xr.setSession(xrSession);
        mode = 'xr';
        scene.background = null;
        beaconGroup.visible = true;
        card.classList.add('visible');
        card.querySelector('#ar-tier-badge').textContent = 'TIER 1 · WEBXR AR';
        xrSession.addEventListener('end', () => cleanupState());
        onToast?.('WebXR AR started · follow gold 3D chevron');
        return mode;
      }
    } catch (err) {
      console.warn('WebXR AR unavailable:', err);
    }

    // Tier 2: Mobile Rear Camera Pass-Through + Gyro Orientation
    let hasGyro = false;
    const doe = window.DeviceOrientationEvent;
    if (doe) {
      try {
        if (typeof doe.requestPermission === 'function') {
          const perm = await doe.requestPermission();
          hasGyro = perm === 'granted';
        } else {
          // Verify actual mobile / touch sensor environment vs desktop dummy DeviceOrientationEvent
          const touchCapable = 'ontouchstart' in window || navigator.maxTouchPoints > 0;
          hasGyro = touchCapable;
        }
      } catch {
        hasGyro = false;
      }
    }

    if (hasGyro && navigator.mediaDevices?.getUserMedia) {
      try {
        camStream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: 'environment' }, width: { ideal: 1280 } },
          audio: false,
        });
        videoEl.srcObject = camStream;
        videoEl.style.display = 'block';
        await videoEl.play().catch(() => {});
        mode = 'camera-gyro';
        scene.background = null;
        beaconGroup.visible = true;
        window.addEventListener('deviceorientation', onOrient);
        card.classList.add('visible');
        card.querySelector('#ar-tier-badge').textContent = 'TIER 2 · CAMERA + GYRO AR';
        onToast?.('Camera AR active · align gold arrow');
        return mode;
      } catch (err) {
        console.warn('Camera+Gyro AR unavailable, falling back to Desktop Preview:', err);
      }
    }

    // Tier 3: Desktop AR Waypoint Preview HUD (with live 3D directional arrow + compass tape)
    mode = 'preview';
    beaconGroup.visible = true;
    card.classList.add('visible');
    card.querySelector('#ar-tier-badge').textContent = 'TIER 3 · AR WAYPOINT PREVIEW';
    onToast?.('Desktop AR Preview · drag to rotate toward gold 3D chevron');
    return mode;
  }

  function cleanupState() {
    window.removeEventListener('deviceorientation', onOrient);
    if (camStream) {
      camStream.getTracks().forEach((t) => t.stop());
      camStream = null;
    }
    videoEl.srcObject = null;
    videoEl.style.display = 'none';
    mode = null;
    xrSession = null;
    beaconGroup.visible = false;
    card.classList.remove('visible');
    onRestoreBackground?.();
  }

  function stop() {
    if (xrSession) {
      const s = xrSession;
      xrSession = null;
      s.end().catch(() => {});
    }
    cleanupState();
  }

  function update(timeSec = 0) {
    if (!mode) return;
    const st = getStation?.();
    const nextHop = getNextHopStation?.();
    const targetPoi = getTargetPoi?.();
    const target = nextHop || targetPoi;

    const titleEl = card.querySelector('#ar-step-title');
    const metaEl = card.querySelector('#ar-step-meta');
    const errEl = card.querySelector('#ar-heading-err');
    const arrowSvg = card.querySelector('#ar-turn-svg');
    const compassTarget = card.querySelector('#ar-compass-target');

    if (!st || !target) {
      beaconGroup.visible = false;
      titleEl.textContent = 'No active waypoint';
      metaEl.textContent = 'Pick a destination via Route or Search (Ctrl+K)';
      errEl.textContent = 'Arrived or route empty';
      arrowSvg.style.transform = 'rotate(0deg)';
      compassTarget.style.left = '50%';
      return;
    }

    beaconGroup.visible = true;
    const baseBearing = stationYawTo(st, target);
    const offsetRad = THREE.MathUtils.degToRad(compassOffsetDeg);
    const calibratedBearing = normalizeAngle(baseBearing + offsetRad);
    const d = dist2(st, target);

    // Anchor 3D directional arrow + distance ring 1.4m away in world bearing
    const anchorPos = new THREE.Vector3(
      camera.position.x - Math.sin(calibratedBearing) * 1.45,
      camera.position.y - 0.36 + Math.sin(timeSec * 3.0) * 0.035,
      camera.position.z - Math.cos(calibratedBearing) * 1.45
    );
    beaconGroup.position.copy(anchorPos);
    beaconGroup.rotation.set(0, calibratedBearing, 0);
    const pulse = 1.0 + Math.sin(timeSec * 4.0) * 0.08;
    ringMesh.scale.set(pulse, pulse, 1);

    // Current view yaw
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
    const currentYaw = Math.atan2(-fwd.x, -fwd.z);
    // Relative delta: negative = target is to user's right
    const errRad = normalizeAngle(calibratedBearing - currentYaw);
    const errDeg = Math.round(radToDeg(errRad));
    const absErr = Math.abs(errDeg);

    // HUD arrow rotation (CSS rotate: +deg rotates clockwise -> right)
    arrowSvg.style.transform = `rotate(${(-errDeg).toFixed(1)}deg)`;
    const pct = Math.max(4, Math.min(96, 50 - (errDeg / 180) * 46));
    compassTarget.style.left = `${pct.toFixed(1)}%`;

    titleEl.textContent = nextHop ? `Next: ${nextHop.name}` : `Target: ${targetPoi.title}`;
    metaEl.textContent = `${d.toFixed(1)} m ahead · bearing ${Math.round(((-radToDeg(baseBearing)) % 360 + 360) % 360)}°`;

    if (absErr <= 12) {
      errEl.textContent = `Straight ahead (${absErr}° error) · walk ${d.toFixed(1)} m`;
      errEl.style.color = '#34d399';
    } else if (errDeg < 0) {
      errEl.textContent = `Turn right ${absErr}° to face beacon`;
      errEl.style.color = '#ffd479';
    } else {
      errEl.textContent = `Turn left ${absErr}° to face beacon`;
      errEl.style.color = '#ffd479';
    }
  }

  return {
    start,
    stop,
    update,
    getMode: () => mode,
    isActive: () => mode !== null,
  };
}
