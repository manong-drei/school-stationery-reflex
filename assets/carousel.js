customElements.define("folio-carousel", class extends HTMLElement {
  connectedCallback() {
    this.frame = requestAnimationFrame(() => this.connectControls());
  }

  disconnectedCallback() {
    cancelAnimationFrame(this.frame);
    clearTimeout(this.timer);
    this.listeners?.abort();
  }

  connectControls() {
    this.listeners = new AbortController();
    const options = { signal: this.listeners.signal };
    const slides = [...this.querySelectorAll(".carousel-slide")];
    const dots = [...this.querySelectorAll("[data-slide]")];
    const rotation = this.querySelector("[data-rotation]");
    const slideGroup = this.querySelector(".carousel-slides");
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let current = 0;
    let playing = !motion.matches;

    const schedule = () => {
      clearTimeout(this.timer);
      if (playing && !document.hidden) {
        this.timer = setTimeout(() => show(current + 1), 6000);
      }
    };

    const show = (index) => {
      current = (index + slides.length) % slides.length;
      slides.forEach((slide, position) => { slide.hidden = position !== current; });
      dots.forEach((dot, position) => dot.setAttribute("aria-current", String(position === current)));
      schedule();
    };

    const setPlaying = (value) => {
      playing = value;
      rotation.setAttribute("aria-label", playing ? "Pause slideshow" : "Play slideshow");
      this.toggleAttribute("data-paused", !playing);
      slideGroup.setAttribute("aria-live", playing ? "off" : "polite");
      schedule();
    };

    rotation.addEventListener("click", () => setPlaying(!playing), options);
    this.querySelectorAll("[data-step]").forEach((button) =>
      button.addEventListener("click", () => show(current + Number(button.dataset.step)), options)
    );
    dots.forEach((dot, index) => dot.addEventListener("click", () => show(index), options));
    motion.addEventListener("change", () => { if (motion.matches) setPlaying(false); }, options);
    document.addEventListener("visibilitychange", schedule, options);
    show(current);
    setPlaying(playing);
  }
});
