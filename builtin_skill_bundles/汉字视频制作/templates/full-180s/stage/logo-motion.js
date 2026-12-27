/* Deterministic logo motion for the 180s starter stage.
   The magnifier lens is a transparent overlay; rotate it around the lens center every 7 s.
   Driven only by window.setTime(t) so headless frame rendering is repeatable (no rAF/timers). */
(function () {
  'use strict';
  var PERIOD = 7.0;     // one magnifier "inspection" every 7 seconds
  var DURATION = 1.8;   // 1.8 s per gesture
  var START = 2.0;      // first gesture starts at 00:02
  // [normalized time, rotation in degrees] — gentle look left/right, then settle.
  var KEYS = [[0, 0], [0.24, 8], [0.53, -6], [0.78, 2.5], [1, 0]];
  function smooth(u) { u = Math.max(0, Math.min(1, u)); return u * u * (3 - 2 * u); }
  function pose(t) {
    var phase = t - START;
    if (phase < 0) return { angle: 0, pulse: 0 };
    phase = phase % PERIOD;
    if (phase >= DURATION) return { angle: 0, pulse: 0 };
    var p = phase / DURATION, angle = 0;
    for (var i = 1; i < KEYS.length; i++) {
      if (p <= KEYS[i][0]) {
        var a = KEYS[i - 1], b = KEYS[i];
        angle = a[1] + (b[1] - a[1]) * smooth((p - a[0]) / (b[0] - a[0]));
        break;
      }
    }
    var pulse = Math.pow(Math.sin(Math.PI * p), 2);
    return { angle: angle, pulse: pulse };
  }
  function applyBrandLogoMotion(t) {
    var lens = document.getElementById('brand-lens');
    if (lens) {
      var ps = pose(t);
      lens.style.transform = 'rotate(' + ps.angle.toFixed(3) + 'deg) scale(' + (1 + .025 * ps.pulse).toFixed(4) + ')';
      lens.style.filter = 'brightness(' + (1 + .18 * ps.pulse).toFixed(3) + ') drop-shadow(0 0 ' + (3 * ps.pulse).toFixed(2) + 'px rgba(255,224,150,.55))';
    }
  }
  window.logoBrandPose = pose;
  window.applyBrandLogoMotion = applyBrandLogoMotion;
})();
