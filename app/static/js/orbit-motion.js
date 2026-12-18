(() => {
  const orbitBody = document.querySelector('.word-orbit__body');
  if (!orbitBody) return;

  const STORAGE_KEY = 'shift-orbit-motion-state-v6';
  const TIME_STEP_MS = 8;
  const RING_SETTINGS = [
    { id: 'outer', selector: '[data-orbit-ring="outer"]', durationMs: 34000, boostMs: 3000, peakSpeed: 68, baseTransform: 'rotateX(66deg) rotateY(-18deg)' },
    { id: 'cross', selector: '[data-orbit-ring="cross"]', durationMs: 46000, boostMs: 3700, peakSpeed: 54, baseTransform: 'rotateX(24deg) rotateY(62deg)' },
    { id: 'inner', selector: '[data-orbit-ring="inner"]', durationMs: 27000, boostMs: 3300, peakSpeed: 62, baseTransform: 'rotateX(-48deg) rotateY(22deg)' },
  ];
  const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
  const absoluteNow = () => window.performance.timeOrigin + window.performance.now();
  const smoothstep = (value) => value * value * (3 - 2 * value);
  const normalizeQuaternion = ({ x, y, z, w }) => {
    const length = Math.hypot(x, y, z, w) || 1;
    return { x: x / length, y: y / length, z: z / length, w: w / length };
  };
  const multiplyQuaternions = (left, right) => normalizeQuaternion({
    x: left.w * right.x + left.x * right.w + left.y * right.z - left.z * right.y,
    y: left.w * right.y - left.x * right.z + left.y * right.w + left.z * right.x,
    z: left.w * right.z + left.x * right.y - left.y * right.x + left.z * right.w,
    w: left.w * right.w - left.x * right.x - left.y * right.y - left.z * right.z,
  });
  const randomSeed = () => {
    const seed = new Uint32Array(1);
    window.crypto.getRandomValues(seed);
    return seed[0] || 1;
  };

  class OrbitRing {
    constructor(settings, element, savedState, savedAt, now) {
      this.settings = settings;
      this.element = element;
      this.orientation = { x: 0, y: 0, z: 0, w: 1 };
      this.lastUpdatedAt = now;
      this.segmentStartedAt = now;
      this.segmentDurationMs = 3000;
      this.startVelocity = { x: 0, y: 0, z: 0 };
      this.targetVelocity = { x: 0, y: 0, z: 0 };
      this.randomState = randomSeed();
      this.boost = null;

      element.style.transform = settings.baseTransform;
      element.style.transformOrigin = '50% 50%';
      element.style.willChange = 'transform, rotate';

      if (!this.restore(savedState, savedAt, now)) {
        this.startVelocity = this.randomVelocity(this.baseSpeed * (0.5 + this.random() * 0.5));
        this.targetVelocity = { ...this.startVelocity };
        this.startNextSegment(now, this.startVelocity);
      }
      this.render();
    }

    get baseSpeed() {
      return 360000 / this.settings.durationMs;
    }

    canRestore(state) {
      const vectorIsValid = (vector) => vector
        && Number.isFinite(vector.x) && Number.isFinite(vector.y) && Number.isFinite(vector.z);
      const quaternionIsValid = (quaternion) => quaternion
        && Number.isFinite(quaternion.x) && Number.isFinite(quaternion.y)
        && Number.isFinite(quaternion.z) && Number.isFinite(quaternion.w);
      return state
        && state.id === this.settings.id
        && quaternionIsValid(state.orientation)
        && Number.isFinite(state.segmentStartedAt)
        && Number.isFinite(state.segmentDurationMs) && state.segmentDurationMs > 0
        && vectorIsValid(state.startVelocity)
        && vectorIsValid(state.targetVelocity)
        && Number.isFinite(state.randomState)
        && (!state.boost || (Number.isFinite(state.boost.startedAt)
          && Number.isFinite(state.boost.durationMs) && state.boost.durationMs > 0
          && Number.isFinite(state.boost.peakSpeed) && state.boost.peakSpeed >= 1));
    }

    restore(state, savedAt, now) {
      if (!this.canRestore(state) || !Number.isFinite(savedAt)) return false;
      this.orientation = normalizeQuaternion(state.orientation);
      this.lastUpdatedAt = savedAt;
      this.segmentStartedAt = state.segmentStartedAt;
      this.segmentDurationMs = state.segmentDurationMs;
      this.startVelocity = { ...state.startVelocity };
      this.targetVelocity = { ...state.targetVelocity };
      this.randomState = state.randomState >>> 0 || 1;
      this.boost = state.boost ? { ...state.boost } : null;
      this.advanceTo(Math.max(now, savedAt));
      return true;
    }

    random() {
      let state = this.randomState >>> 0;
      state ^= state << 13;
      state ^= state >>> 17;
      state ^= state << 5;
      this.randomState = state >>> 0 || 1;
      return this.randomState / 4294967296;
    }

    randomVelocity(magnitude) {
      const vertical = this.random() * 2 - 1;
      const azimuth = this.random() * Math.PI * 2;
      const horizontal = Math.sqrt(1 - vertical * vertical);
      return {
        x: Math.cos(azimuth) * horizontal * magnitude,
        y: Math.sin(azimuth) * horizontal * magnitude,
        z: vertical * magnitude,
      };
    }

    startNextSegment(startAt, startVelocity = this.targetVelocity) {
      this.segmentStartedAt = startAt;
      this.segmentDurationMs = 700 + this.random() * 2600;
      this.startVelocity = { ...startVelocity };
      this.targetVelocity = this.randomVelocity(this.baseSpeed * (0.15 + this.random() * 2.45));
    }

    velocityAt(time) {
      const progress = clamp((time - this.segmentStartedAt) / this.segmentDurationMs, 0, 1);
      const eased = smoothstep(progress);
      return {
        x: this.startVelocity.x + (this.targetVelocity.x - this.startVelocity.x) * eased,
        y: this.startVelocity.y + (this.targetVelocity.y - this.startVelocity.y) * eased,
        z: this.startVelocity.z + (this.targetVelocity.z - this.startVelocity.z) * eased,
      };
    }

    boostMultiplierAt(time) {
      const progress = clamp((time - this.boost.startedAt) / this.boost.durationMs, 0, 1);
      return 1 + (this.boost.peakSpeed - 1) * (1 - progress) ** 2;
    }

    rotateBy(velocity, elapsedMs, multiplier = 1) {
      const scaled = {
        x: velocity.x * multiplier,
        y: velocity.y * multiplier,
        z: velocity.z * multiplier,
      };
      const magnitude = Math.hypot(scaled.x, scaled.y, scaled.z);
      if (magnitude < 1e-8 || elapsedMs <= 0) return;
      const angle = magnitude * elapsedMs / 1000 * Math.PI / 180;
      const sinHalfAngle = Math.sin(angle / 2);
      const delta = {
        x: scaled.x / magnitude * sinHalfAngle,
        y: scaled.y / magnitude * sinHalfAngle,
        z: scaled.z / magnitude * sinHalfAngle,
        w: Math.cos(angle / 2),
      };
      this.orientation = multiplyQuaternions(this.orientation, delta);
    }

    advanceTo(requestedNow) {
      const now = Math.max(requestedNow, this.lastUpdatedAt);
      let cursor = this.lastUpdatedAt;
      while (cursor < now) {
        const segmentEnd = this.segmentStartedAt + this.segmentDurationMs;
        if (cursor >= segmentEnd) {
          this.startNextSegment(segmentEnd, this.targetVelocity);
          continue;
        }

        let end = Math.min(now, segmentEnd, (Math.floor(cursor / TIME_STEP_MS) + 1) * TIME_STEP_MS);
        const boostEnd = this.boost ? this.boost.startedAt + this.boost.durationMs : 0;
        if (this.boost && this.boost.startedAt > cursor) end = Math.min(end, this.boost.startedAt);
        if (this.boost && this.boost.startedAt <= cursor && boostEnd > cursor) end = Math.min(end, boostEnd);
        if (end <= cursor) end = Math.min(now, cursor + TIME_STEP_MS);

        const midpoint = (cursor + end) / 2;
        let multiplier = 1;
        if (this.boost && midpoint >= this.boost.startedAt
          && midpoint < this.boost.startedAt + this.boost.durationMs) {
          multiplier = this.boostMultiplierAt(midpoint);
        }
        this.rotateBy(this.velocityAt(midpoint), end - cursor, multiplier);
        cursor = end;

        if (cursor >= segmentEnd) this.startNextSegment(segmentEnd, this.targetVelocity);
        if (this.boost && cursor >= boostEnd) this.boost = null;
      }

      this.lastUpdatedAt = now;
      this.render();
    }

    accelerate(now) {
      this.advanceTo(now);
      this.boost = {
        startedAt: now,
        durationMs: this.settings.boostMs,
        peakSpeed: this.settings.peakSpeed,
      };
      const velocityNow = this.velocityAt(now);
      this.startNextSegment(now, velocityNow);
    }

    render() {
      const { x, y, z, w } = normalizeQuaternion(this.orientation);
      const halfAngle = Math.acos(clamp(w, -1, 1));
      const sinHalfAngle = Math.sin(halfAngle);
      const axis = sinHalfAngle < 1e-7
        ? { x: 0, y: 0, z: 1 }
        : { x: x / sinHalfAngle, y: y / sinHalfAngle, z: z / sinHalfAngle };
      const angleDegrees = halfAngle * 2 * 180 / Math.PI;
      this.element.style.rotate = `${axis.x.toFixed(6)} ${axis.y.toFixed(6)} ${axis.z.toFixed(6)} ${angleDegrees.toFixed(4)}deg`;
    }

    serialize() {
      return {
        id: this.settings.id,
        orientation: this.orientation,
        segmentStartedAt: this.segmentStartedAt,
        segmentDurationMs: this.segmentDurationMs,
        startVelocity: this.startVelocity,
        targetVelocity: this.targetVelocity,
        randomState: this.randomState,
        boost: this.boost,
      };
    }
  }

  class OrbitMotion {
    constructor(root) {
      this.root = root;
      this.frame = 0;
      this.savedState = this.readState();
      const now = absoluteNow();
      this.rings = RING_SETTINGS.map((settings) => {
        const element = root.querySelector(settings.selector);
        if (!element) return null;
        const savedRing = this.savedState?.rings.find((ring) => ring.id === settings.id);
        return new OrbitRing(settings, element, savedRing, this.savedState?.savedAt, now);
      }).filter(Boolean);
      if (!this.rings.length) return;

      root.style.visibility = 'visible';
      this.onFrame = this.onFrame.bind(this);
      this.onPageHide = this.onPageHide.bind(this);
      this.onVisibilityChange = this.onVisibilityChange.bind(this);
      this.onPageShow = this.onPageShow.bind(this);
      this.onClick = this.onClick.bind(this);
      this.start();
      window.addEventListener('pagehide', this.onPageHide);
      document.addEventListener('visibilitychange', this.onVisibilityChange);
      window.addEventListener('pageshow', this.onPageShow);
      document.addEventListener('click', this.onClick, true);
    }

    readState() {
      try {
        const state = JSON.parse(window.sessionStorage.getItem(STORAGE_KEY) ?? 'null');
        return state && Number.isFinite(state.savedAt) && Array.isArray(state.rings) ? state : null;
      } catch (_) {
        return null;
      }
    }

    update(now = absoluteNow()) {
      this.rings.forEach((ring) => ring.advanceTo(now));
    }

    saveState() {
      const savedAt = absoluteNow();
      this.update(savedAt);
      try {
        window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify({
          savedAt,
          rings: this.rings.map((ring) => ring.serialize()),
        }));
      } catch (_) {
        // Motion continues even when browser storage is unavailable.
      }
    }

    start() {
      if (!this.frame && !document.hidden) this.frame = window.requestAnimationFrame(this.onFrame);
    }

    stop() {
      if (this.frame) window.cancelAnimationFrame(this.frame);
      this.frame = 0;
    }

    onFrame(frameTime) {
      this.frame = 0;
      this.update(window.performance.timeOrigin + frameTime);
      this.start();
    }

    onPageHide() {
      this.saveState();
      this.stop();
    }

    onVisibilityChange() {
      if (document.hidden) {
        this.saveState();
        this.stop();
      } else {
        this.update();
        this.start();
      }
    }

    onPageShow(event) {
      if (!event.persisted) return;
      const now = absoluteNow();
      const latestState = this.readState();
      if (latestState && latestState.savedAt <= now) {
        for (const ring of this.rings) {
          const savedRing = latestState.rings.find((item) => item.id === ring.settings.id);
          ring.restore(savedRing, latestState.savedAt, now);
        }
      } else {
        this.update(now);
      }
      this.start();
    }

    onClick(event) {
      if (event.button !== 0 || !(event.target instanceof Element)) return;
      const controlSelector = 'a, button, input, textarea, select, label, summary, dialog, form, [role="button"], [role="option"], [role="menuitem"], [role="menuitemcheckbox"], [role="menuitemradio"], [role="tab"], [role="checkbox"], [role="switch"], [contenteditable="true"], [data-no-orbit-boost]';
      if (event.target.closest(controlSelector)) return;
      const now = absoluteNow();
      this.rings.forEach((ring) => ring.accelerate(now));
      this.start();
    }
  }

  new OrbitMotion(orbitBody);
})();
