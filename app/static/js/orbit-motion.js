(() => {
  const orbit = document.querySelector('.word-orbit__body');
  if (!orbit) return;

  const storageKey = 'shift-orbit-started-at';
  const durationMs = 34000;

  const syncOrbitPhase = () => {
    let startedAt;
    try {
      startedAt = Number(window.sessionStorage.getItem(storageKey));
      if (!Number.isFinite(startedAt) || startedAt <= 0) {
        startedAt = Date.now();
        window.sessionStorage.setItem(storageKey, String(startedAt));
      }
    } catch (_) {
      startedAt = Date.now();
    }

    const elapsed = ((Date.now() - startedAt) % durationMs + durationMs) % durationMs;
    orbit.style.animationDelay = `-${elapsed}ms`;
    orbit.style.animationPlayState = 'running';
    orbit.style.visibility = 'visible';
  };

  syncOrbitPhase();
  window.addEventListener('pageshow', syncOrbitPhase);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) syncOrbitPhase();
  });

  let speedBoostStartedAt = 0;
  let speedBoostUntil = 0;
  let speedBoostFrame = 0;
  let currentSpeed = 1;
  let speedBoostFrom = 1;
  let directionSpin;
  const peakSpeed = 68;
  const decelerateMs = 3000;

  const getOrbitAnimation = () => orbit.getAnimations().find((animation) =>
    animation.animationName === 'word-orbit-turn'
  );

  const animateSpeedBoost = (now) => {
    const animation = getOrbitAnimation();
    if (!animation) {
      speedBoostFrame = 0;
      return;
    }

    if (now >= speedBoostUntil) {
      currentSpeed = 1;
      animation.playbackRate = 1;
      speedBoostFrame = 0;
      return;
    }

    const progress = Math.max(0, (now - speedBoostStartedAt) / decelerateMs);
    const remaining = 1 - progress;
    currentSpeed = 1 + (speedBoostFrom - 1) * remaining * remaining;
    animation.playbackRate = currentSpeed;
    speedBoostFrame = window.requestAnimationFrame(animateSpeedBoost);
  };

  document.addEventListener('click', (event) => {
    if (event.button !== 0 || !(event.target instanceof Element)) return;
    if (event.target.closest('a, button, input, textarea, select, label, summary, dialog, [role="button"], [role="option"], [contenteditable="true"]')) return;
    if (!getOrbitAnimation()) return;

    const now = performance.now();
    speedBoostFrom = peakSpeed;
    speedBoostStartedAt = now;
    speedBoostUntil = now + decelerateMs;
    getOrbitAnimation().playbackRate = peakSpeed;
    currentSpeed = peakSpeed;
    if (!speedBoostFrame) speedBoostFrame = window.requestAnimationFrame(animateSpeedBoost);

    if (directionSpin?.playState !== 'running') {
      const axis = Array.from({ length: 3 }, () => Math.random() * 2 - 1);
      const magnitude = Math.hypot(...axis) || 1;
      const normalizedAxis = axis.map((component) => (component / magnitude).toFixed(3)).join(' ');
      const direction = Math.random() < 0.5 ? -1 : 1;
      directionSpin = orbit.animate(
        [
          { rotate: `${normalizedAxis} 0deg` },
          { rotate: `${normalizedAxis} ${direction * 1080}deg` },
        ],
        { duration: decelerateMs, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' },
      );
    }
  });
})();
