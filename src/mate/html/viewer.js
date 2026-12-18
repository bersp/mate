// Deck viewer: shows one page at a time, plays each video in the slots of
// the page shown and the animation of a page shown after the page before it,
// which the first page is when the deck opens on it.
// The page number (1-based) is the URL hash.
"use strict";
(() => {
  const pages = [...document.querySelectorAll(".mate-page")];
  const videos = [...document.querySelectorAll(".mate-videos video")];

  // The slots of each page, by video index, in document order.
  const pageSlots = pages.map((page) => {
    const slots = new Map();
    for (const slot of page.querySelectorAll("foreignObject[data-mate-video]")) {
      const index = Number(slot.dataset.mateVideo);
      if (!slots.has(index)) slots.set(index, []);
      slots.get(index).push(slot);
    }
    return slots;
  });

  // The players of each video: its <video> element, then one clone for every
  // further slot of the video on the page shown.
  const players = videos.map((video) => [video]);
  const prepared = new Set();
  // A promise of the Blob URL of each embedded video file, by the id of its
  // payload element.
  const fileUrls = new Map();
  let current = -1;

  // The animation of each page that plays one, by page index.
  const animations = new Map(
    JSON.parse(document.getElementById("mate-animations").textContent)
      .map((animation) => [animation.page, animation]),
  );
  // The animation playing: its pending frame request and what puts its
  // groups back as the page draws them.
  let playing = null;

  function stopAnimation() {
    if (playing === null) return;
    cancelAnimationFrame(playing.request);
    playing.restore();
    playing = null;
  }

  // Play the animation of a page: each piece's group takes, per sample, an
  // offset on top of its own transform, an opacity and its markup, and a
  // piece with a center also a rotation and a scale about it. A group given
  // markup sets its own nodes aside, and a video playing in them resumes when
  // they come back. The first sample is drawn at once and the page's own
  // drawing comes back at the end.
  function playAnimation(page) {
    const animation = animations.get(page);
    const pieces = [];
    for (const piece of animation.pieces) {
      const group = pages[page].querySelector(`[data-typst-label="mate-animation-${piece.label}"]`);
      if (group === null) continue;
      pieces.push({
        piece, group, shown: -1, own: null, playing: [],
        transform: group.getAttribute("transform") || "",
      });
    }
    const fill = (state, content) => {
      if (state.own === null) {
        state.playing = [...state.group.querySelectorAll("video")]
          .filter((video) => !video.paused);
        state.own = [...state.group.childNodes];
      }
      if (content < 0) {
        state.group.replaceChildren(...state.own);
        state.playing.forEach(start);
      } else {
        state.group.innerHTML = state.piece.contents[content];
      }
      state.shown = content;
    };
    const draw = (sample) => {
      for (const state of pieces) {
        const [dx, dy, opacity, content, angle, scale] = state.piece.frames[sample];
        const center = state.piece.center;
        const moved = center === null
          ? `translate(${dx} ${dy})`
          : `translate(${dx + center[0]} ${dy + center[1]}) rotate(${angle}) scale(${scale}) `
            + `translate(${-center[0]} ${-center[1]})`;
        state.group.setAttribute("transform", `${moved} ${state.transform}`);
        state.group.style.opacity = opacity;
        if (content !== state.shown) fill(state, content);
      }
    };
    const restore = () => {
      for (const state of pieces) {
        if (state.transform) state.group.setAttribute("transform", state.transform);
        else state.group.removeAttribute("transform");
        state.group.style.opacity = "";
        if (state.shown !== -1) fill(state, -1);
      }
    };
    const last = animation.pieces[0].frames.length - 1;
    const began = performance.now();
    const step = (now) => {
      // A display frame's time can precede the call that started the animation.
      const elapsed = Math.max(now - began, 0);
      if (elapsed >= animation.duration) {
        stopAnimation();
        return;
      }
      draw(Math.floor((elapsed / animation.duration) * last));
      playing.request = requestAnimationFrame(step);
    };
    draw(0);
    playing = { restore, request: requestAnimationFrame(step) };
  }

  function start(player) {
    // Rejected when the browser blocks playback with sound before a user gesture.
    player.play().catch(() => {});
  }

  // The Blob URL of the file a payload element holds, made from its data URL on
  // the first request, which then removes the payload element.
  function fileUrl(payloadId) {
    if (!fileUrls.has(payloadId)) {
      const payload = document.getElementById(payloadId);
      fileUrls.set(
        payloadId,
        fetch(payload.dataset.src)
          .then((response) => response.blob())
          .then((blob) => {
            payload.remove();
            return URL.createObjectURL(blob);
          }),
      );
    }
    return fileUrls.get(payloadId);
  }

  // Load a video's data ahead of its page: an embedded video takes the Blob URL
  // of its file, a referenced one starts buffering its file.
  function prepare(index) {
    if (prepared.has(index)) return;
    prepared.add(index);
    const video = videos[index];
    if (video.hasAttribute("src")) {
      video.preload = "auto";
      return;
    }
    fileUrl(video.dataset.payload)
      .then((url) => {
        const shown = (pageSlots[current].get(index) || []).length;
        players[index].forEach((player, position) => {
          player.src = url;
          if (position < shown && video.hasAttribute("data-autoplay")) start(player);
        });
      })
      .catch((error) => console.error(`mate: cannot load ${video.id}:`, error));
  }

  // Prepare the videos of the page shown and of its neighbours, once the whole
  // document (payloads included) is parsed.
  function prepareAround(page) {
    if (document.readyState === "loading") return;
    for (let near = Math.max(page - 1, 0); near <= Math.min(page + 1, pages.length - 1); near++) {
      for (const index of pageSlots[near].keys()) prepare(index);
    }
  }

  function show(page) {
    page = Math.min(Math.max(page, 0), pages.length - 1);
    // Players shown on the page before, of the same slide, keep playing.
    const sameSlide = current !== -1 && pages[current].dataset.slide === pages[page].dataset.slide;
    const previousSlots = sameSlide ? pageSlots[current] : new Map();
    const isNext = page === current + 1;
    stopAnimation();
    pages[page].hidden = false;
    players.forEach((list, index) => {
      const slots = pageSlots[page].get(index) || [];
      const continuing = (previousSlots.get(index) || []).length;
      while (list.length < slots.length) {
        const clone = videos[index].cloneNode();
        clone.removeAttribute("id");
        clone.muted = clone.defaultMuted;
        list.push(clone);
      }
      list.forEach((player, position) => {
        if (position >= slots.length) {
          player.pause();
          if (position > 0) player.remove();
          return;
        }
        // A playing video moved to another slot keeps playing.
        slots[position].append(player);
        if (position >= continuing) {
          player.currentTime = 0;
          if (player.hasAttribute("data-autoplay")) start(player);
          else player.pause();
        }
      });
      list.length = Math.max(Math.min(list.length, slots.length), 1);
    });
    if (isNext && animations.has(page)) playAnimation(page);
    if (current !== -1 && current !== page) pages[current].hidden = true;
    current = page;
    history.replaceState(null, "", `#${page + 1}`);
    prepareAround(page);
  }

  function pageInHash() {
    return (parseInt(location.hash.slice(1), 10) || 1) - 1;
  }

  const steps = {
    ArrowRight: 1, ArrowDown: 1, " ": 1, PageDown: 1,
    ArrowLeft: -1, ArrowUp: -1, PageUp: -1,
  };

  document.addEventListener("keydown", (event) => {
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    // Space on a focused video of the page shown toggles its playback.
    if (event.key === " " && event.target instanceof HTMLVideoElement
        && pages[current].contains(event.target)) return;
    if (event.key in steps) show(current + steps[event.key]);
    else if (event.key === "Home") show(0);
    else if (event.key === "End") show(pages.length - 1);
    else if (event.key === "f") {
      if (document.fullscreenElement) document.exitFullscreen();
      else document.documentElement.requestFullscreen();
    } else return;
    event.preventDefault();
  });

  // Pixels a touch travels sideways to count as a swipe, and pixels a pointer
  // travels between press and release to count as a drag, not a click.
  const swipeMinimumDistance = 50;
  const clickMaximumTravel = 10;
  // Where the last press and the last one-finger touch started; null when it
  // started on a video with controls.
  let pressStart = null;
  let swipeStart = null;

  // A press on a video with controls (the controls included) acts on it
  // alone; a video without controls is part of the page.
  function isOnVideoWithControls(target) {
    return target.closest("video[controls]") !== null;
  }

  // A click or tap left of the line one third across the page shown, the band
  // around the page included, goes back; anywhere else, forward.
  document.addEventListener("pointerdown", (event) => {
    pressStart = isOnVideoWithControls(event.target)
      ? null
      : { x: event.clientX, y: event.clientY };
  });
  document.addEventListener("click", (event) => {
    if (pressStart === null || isOnVideoWithControls(event.target)) return;
    const travel = Math.hypot(event.clientX - pressStart.x, event.clientY - pressStart.y);
    if (travel > clickMaximumTravel) return;
    const box = pages[current].getBoundingClientRect();
    show(current + (event.clientX < box.left + box.width / 3 ? -1 : 1));
  });

  // A one-finger swipe, more sideways than up or down, goes forward when it
  // moves left and back when it moves right.
  document.addEventListener("touchstart", (event) => {
    const touch = event.touches[0];
    swipeStart = event.touches.length === 1 && !isOnVideoWithControls(event.target)
      ? { x: touch.clientX, y: touch.clientY }
      : null;
  });
  document.addEventListener("touchend", (event) => {
    if (swipeStart === null || event.touches.length > 0) return;
    const touch = event.changedTouches[0];
    const dx = touch.clientX - swipeStart.x;
    const dy = touch.clientY - swipeStart.y;
    swipeStart = null;
    if (Math.abs(dx) >= swipeMinimumDistance && Math.abs(dx) > Math.abs(dy)) {
      show(current + (dx < 0 ? 1 : -1));
    }
  });

  window.addEventListener("hashchange", () => show(pageInHash()));
  document.addEventListener("DOMContentLoaded", () => prepareAround(current));
  show(pageInHash());
})();
