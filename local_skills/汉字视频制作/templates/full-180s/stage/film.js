/* Starter stage for a 180s Hanzi film. Every visual state is a function of t (seconds).
   Replace the placeholder scenes/copy/design, keep window.setTime(t) + window.filmReady.
   Render: node scripts/render_html_frames.mjs --html templates/full-180s/stage/index.html --out video/frames --frames 5400 --hook setTime */
(function () {
  'use strict';
  const CHAR = '字'; // TODO: replace with your target Hanzi (single character). Do not ship the placeholder glyph/copy.
  // The default timings mirror the seven-scene structure; adjust t0/t1 to your final timeline.json.
  const SCENES = [
    { t0: 0, t1: 15.598, num: '00', label: '冷开场', kicker: '字形悬案', title: '把这里换成你的钩子。', body: '先用三句话让观众想知道：这个字，为什么值得重新认识？', glyph: CHAR, dark: true },
    { t0: 15.598, t1: 38.510, num: '01', label: '两份档案', kicker: '身份核对', title: '同一个字，\n为什么有两个身份？', body: '读音 / 今日字形 / 两种说法。把关键冲突放在最前面。', glyph: CHAR, dark: false },
    { t0: 38.510, t1: 65.930, num: '02', label: '线索一 · 拆字', kicker: '字形结构', title: '先看它的\n现代字形。', body: '拆解、部件、笔顺：用一个最直观的视觉，把抽象结构讲清。', glyph: CHAR, dark: true },
    { t0: 65.930, t1: 99.180, num: '03', label: '线索二 · 本字', kicker: '第二份证据', title: '可是，\n它原来是谁？', body: '古字 / 繁体 / 异体：把第二份证据与前面的线索对照。', glyph: CHAR, dark: false },
    { t0: 99.180, t1: 122.403, num: '04', label: '线索三 · 查年代', kicker: '时间会说话', title: '把时间\n倒回去看。', body: '用年代、文献或常见误说，完成第二次转折。', glyph: CHAR, dark: true },
    { t0: 122.403, t1: 149.309, num: '05', label: '线索四 · 简化时刻', kicker: '今天的写法', title: '今天的字，\n从哪里来？', body: '近现代规范/简化：只写有来源、有年代的结论。', glyph: CHAR, dark: false },
    { t0: 149.309, t1: 180.0, num: '06', label: '结案陈词', kicker: '一句话记住', title: '把答案，\n还给开头。', body: '收束金句；片名下屏；留 2–4 秒余韵，然后切黑。', glyph: CHAR, dark: true }
  ];
  const $ = id => document.getElementById(id);
  const eo = x => 1 - Math.pow(1 - Math.max(0, Math.min(1, x)), 3);
  const seg = (t, a, b) => Math.max(0, Math.min(1, (t - a) / Math.max(1e-6, b - a)));
  let last = -1;
  function setTime(t) {
    t = Math.max(0, Math.min(179.999, t));
    let i = 0; while (i < SCENES.length - 1 && t >= SCENES[i].t1) i++;
    const s = SCENES[i]; const local = t - s.t0, dur = s.t1 - s.t0;
    const stage = $('stage'); stage.className = s.dark ? '' : 'light';
    const inP = eo(seg(local, 0, .55)); const outP = 1 - eo(seg(local, dur - .35, dur));
    $('num').textContent = s.num; $('label').textContent = s.label; $('kicker').textContent = s.kicker;
    $('line').textContent = s.title.replace('\\n', '\n'); $('line').style.whiteSpace = 'pre-line';
    $('body').textContent = s.body; $('glyph').textContent = s.glyph;
    $('copy').style.opacity = (Math.min(inP, outP) * .96 + .04).toFixed(4);
    $('copy').style.transform = `translateY(${((1 - inP) * 22).toFixed(2)}px)`;
    $('glyph').style.transform = `scale(${(.97 + .03 * eo(seg(local, 0, dur))).toFixed(4)}) rotate(${((i % 2 ? 1 : -1) * (local / dur - .5) * 1.4).toFixed(3)}deg)`;
    $('bar').style.width = ((t / 180) * 100).toFixed(3) + '%';
    $('tc').textContent = String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(Math.floor(t % 60)).padStart(2, '0');
    if (typeof window.applyBrandLogoMotion === 'function') window.applyBrandLogoMotion(t);
    // simple transition veil at scene boundaries (keep deterministic)
    document.body.style.background = s.dark ? '#071b1d' : '#f4ead6';
    last = i;
  }
  window.setTime = setTime;
  window.filmReady = document.fonts.ready.then(() => { setTime(0); return true; });
  setTime(0);
})();
