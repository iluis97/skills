/* Optional dependency-free helpers for Artifact pages. Exposes window.ArtifactKit. */
(function (global) {
  "use strict";

  function escapeHtml(value) {
    return String(value)
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function debounce(fn, wait) {
    let timer = null;
    return function debounced(...args) {
      if (timer) global.clearTimeout(timer);
      timer = global.setTimeout(() => {
        timer = null;
        fn.apply(this, args);
      }, wait);
    };
  }

  function prefersReducedMotion() {
    return Boolean(
      global.matchMedia && global.matchMedia("(prefers-reduced-motion: reduce)").matches,
    );
  }

  function seededRandom(seed) {
    let state = seed >>> 0;
    return function next() {
      state += 0x6d2b79f5;
      let value = state;
      value = Math.imul(value ^ (value >>> 15), value | 1);
      value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
      return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
    };
  }

  function createLogSlider(min, max, sliderSpan = 100) {
    return {
      toValue(position) {
        const t = clamp(Number(position) / sliderSpan, 0, 1);
        return min * Math.pow(max / min, t);
      },
      toPosition(value) {
        const safe = clamp(Number(value), min, max);
        return (Math.log(safe / min) / Math.log(max / min)) * sliderSpan;
      },
    };
  }

  function niceStep(span, targetTicks = 5) {
    if (!(span > 0)) return 1;
    const rough = span / Math.max(1, targetTicks);
    const power = Math.pow(10, Math.floor(Math.log10(rough)));
    const fraction = rough / power;
    const nice = fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 5 ? 5 : 10;
    return nice * power;
  }

  function smoothPath(points, tension = 0.5) {
    if (!points || points.length === 0) return "";
    if (points.length === 1) return `M${points[0][0]} ${points[0][1]}`;
    const line = [`M${points[0][0]} ${points[0][1]}`];
    for (let index = 0; index < points.length - 1; index += 1) {
      const previous = points[Math.max(0, index - 1)];
      const current = points[index];
      const next = points[index + 1];
      const after = points[Math.min(points.length - 1, index + 2)];
      const c1x = current[0] + ((next[0] - previous[0]) / 6) * tension * 2;
      const c1y = current[1] + ((next[1] - previous[1]) / 6) * tension * 2;
      const c2x = next[0] - ((after[0] - current[0]) / 6) * tension * 2;
      const c2y = next[1] - ((after[1] - current[1]) / 6) * tension * 2;
      line.push(`C${c1x.toFixed(2)} ${c1y.toFixed(2)} ${c2x.toFixed(2)} ${c2y.toFixed(2)} ${next[0].toFixed(2)} ${next[1].toFixed(2)}`);
    }
    return line.join(" ");
  }

  const announcementTimers = new WeakMap();

  function announce(message, region) {
    const text = String(message ?? "").trim();
    if (!text || !global.document) return;
    let target = region;
    if (typeof target === "string") target = global.document.querySelector(target);
    if (!target || target.nodeType !== 1) {
      target = global.document.querySelector("[data-artifact-live]");
    }
    if (!target) {
      target = global.document.createElement("div");
      target.className = "kit-sr-only";
      target.style.cssText =
        "position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;";
      target.setAttribute("aria-live", "polite");
      target.setAttribute("aria-atomic", "true");
      global.document.body.appendChild(target);
    }
    const pending = announcementTimers.get(target);
    if (pending) global.clearTimeout(pending);
    target.textContent = "";
    const timer = global.setTimeout(() => {
      target.textContent = text;
      announcementTimers.delete(target);
    }, 35);
    announcementTimers.set(target, timer);
  }

  const numberAnimations = new WeakMap();

  function animateNumber(element, target, options = {}) {
    if (!element) return;
    const duration = options.duration ?? 500;
    const decimals = options.decimals ?? 0;
    const format = options.format || ((value) => value.toLocaleString("zh-CN"));
    const from = options.from ?? Number(element.dataset.value ?? 0);
    const finish = Number(target) || 0;
    const previousFrame = numberAnimations.get(element);
    if (previousFrame) global.cancelAnimationFrame(previousFrame);
    element.dataset.value = String(finish);
    if (prefersReducedMotion() || duration <= 0 || !Number.isFinite(from)) {
      element.textContent = format(Number(finish.toFixed(decimals)));
      return;
    }
    const started = performance.now();
    const tick = (now) => {
      const progress = clamp((now - started) / duration, 0, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      const value = from + (finish - from) * eased;
      element.textContent = format(Number(value.toFixed(decimals)));
      if (progress < 1) {
        numberAnimations.set(element, global.requestAnimationFrame(tick));
      } else {
        numberAnimations.delete(element);
      }
    };
    numberAnimations.set(element, global.requestAnimationFrame(tick));
  }

  function createStepPlayer(options) {
    const steps = Array.isArray(options.steps) ? options.steps : [];
    const interval = options.interval ?? 2800;
    const onChange = typeof options.onChange === "function" ? options.onChange : () => {};
    let index = 0;
    let playing = false;
    let timer = null;

    function emit(reason) {
      onChange({ index, playing, total: steps.length, last: index >= steps.length - 1, reason });
    }

    function clearTimer() {
      if (timer) {
        global.clearTimeout(timer);
        timer = null;
      }
    }

    function schedule() {
      clearTimer();
      if (!playing) return;
      timer = global.setTimeout(() => {
        if (!playing) return;
        if (index < steps.length - 1) {
          index += 1;
          if (index >= steps.length - 1) {
            playing = false;
            emit("finish");
          } else {
            emit("tick");
            schedule();
          }
        } else {
          playing = false;
          emit("finish");
        }
      }, interval);
    }

    function pause() {
      if (!playing) return;
      playing = false;
      clearTimer();
      emit("pause");
    }

    function play() {
      if (!steps.length) return;
      if (playing) return;
      if (index >= steps.length - 1) index = 0;
      playing = true;
      emit("play");
      schedule();
    }

    function toggle() {
      if (playing) pause();
      else play();
    }

    function goTo(nextIndex, reason = "goto") {
      if (!steps.length) return;
      clearTimer();
      playing = false;
      index = clamp(Number(nextIndex) || 0, 0, steps.length - 1);
      emit(reason);
    }

    function next() {
      if (!steps.length) return;
      if (index < steps.length - 1) goTo(index + 1, "next");
    }

    function previous() {
      if (!steps.length) return;
      if (index > 0) goTo(index - 1, "previous");
    }

    function stop() {
      clearTimer();
      playing = false;
      index = 0;
      emit("reset");
    }

    function onVisibilityChange() {
      if (global.document.hidden) {
        clearTimer();
      } else if (playing) {
        schedule();
      }
    }

    global.document.addEventListener("visibilitychange", onVisibilityChange);

    return {
      get state() {
        return { index, playing, total: steps.length, last: index >= steps.length - 1 };
      },
      play,
      pause,
      toggle,
      next,
      previous,
      goTo,
      stop,
      destroy() {
        clearTimer();
        global.document.removeEventListener("visibilitychange", onVisibilityChange);
      },
    };
  }

  function createDialog(options) {
    const dialog = options.dialog;
    const backdrop = options.backdrop || null;
    const closeButton = options.closeButton || null;
    const onOpen = typeof options.onOpen === "function" ? options.onOpen : () => {};
    const onClose = typeof options.onClose === "function" ? options.onClose : () => {};
    const bodyClass = options.bodyClass || "kit-dialog-open";
    const focusableSelector =
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    let open = false;
    let lastFocused = null;
    let hideTimer = null;

    function focusable() {
      if (!dialog) return [];
      return Array.from(dialog.querySelectorAll(focusableSelector)).filter((element) => {
        const style = global.getComputedStyle(element);
        return style.display !== "none" && style.visibility !== "hidden";
      });
    }

    function onKeyDown(event) {
      if (!open) return;
      if (event.key === "Escape") {
        event.preventDefault();
        close();
        return;
      }
      if (event.key !== "Tab") return;
      const items = focusable();
      if (!items.length) {
        event.preventDefault();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && global.document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && global.document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    function show(trigger) {
      if (!dialog) return;
      if (open) return;
      open = true;
      lastFocused =
        trigger || (global.document.activeElement instanceof global.HTMLElement
          ? global.document.activeElement
          : null);
      if (hideTimer) {
        global.clearTimeout(hideTimer);
        hideTimer = null;
      }
      if (backdrop) {
        backdrop.hidden = false;
        global.requestAnimationFrame(() => backdrop.classList.add("is-visible"));
      }
      dialog.hidden = false;
      dialog.classList.add("is-open");
      dialog.setAttribute("aria-hidden", "false");
      global.document.body.classList.add(bodyClass);
      onOpen();
      global.requestAnimationFrame(() => {
        const target = options.initialFocus || closeButton || focusable()[0];
        if (target) global.setTimeout(() => target.focus({ preventScroll: true }), 30);
      });
    }

    function close(restoreFocus = true) {
      if (!dialog || !open) return;
      open = false;
      dialog.classList.remove("is-open");
      dialog.setAttribute("aria-hidden", "true");
      global.document.body.classList.remove(bodyClass);
      if (backdrop) {
        backdrop.classList.remove("is-visible");
        hideTimer = global.setTimeout(() => {
          if (!open) backdrop.hidden = true;
        }, 240);
      }
      onClose();
      if (restoreFocus && lastFocused && global.document.contains(lastFocused)) {
        lastFocused.focus({ preventScroll: true });
      }
      lastFocused = null;
    }

    function onBackdropClick() {
      close();
    }

    global.document.addEventListener("keydown", onKeyDown);
    if (backdrop) backdrop.addEventListener("click", onBackdropClick);

    return {
      get isOpen() {
        return open;
      },
      show,
      close,
      destroy() {
        global.document.removeEventListener("keydown", onKeyDown);
        if (backdrop) backdrop.removeEventListener("click", onBackdropClick);
        if (hideTimer) global.clearTimeout(hideTimer);
      },
    };
  }

  function observeResize(element, callback) {
    if (!element) return () => {};
    let frame = null;
    const run = () => {
      frame = null;
      callback();
    };
    if (global.ResizeObserver) {
      const observer = new ResizeObserver(() => {
        if (frame) global.cancelAnimationFrame(frame);
        frame = global.requestAnimationFrame(run);
      });
      observer.observe(element);
      return () => {
        if (frame) global.cancelAnimationFrame(frame);
        observer.disconnect();
      };
    }
    const onResize = debounce(run, 100);
    global.addEventListener("resize", onResize);
    return () => global.removeEventListener("resize", onResize);
  }

  global.ArtifactKit = {
    escapeHtml,
    clamp,
    debounce,
    prefersReducedMotion,
    seededRandom,
    createLogSlider,
    niceStep,
    smoothPath,
    animateNumber,
    announce,
    createStepPlayer,
    createDialog,
    observeResize,
  };
})(window);