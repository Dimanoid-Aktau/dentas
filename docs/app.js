/* DentAs — параллакс, появление секций, меню, форма. Без зависимостей.
   Переводов здесь нет: страницы собираются под каждый язык заранее (build.py). */
(() => {
  'use strict';
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* ---- шапка: фон после прокрутки + кнопка «наверх» ---- */
  const hdr = $('#hdr'), toTop = $('#toTop');
  const onScrollUI = () => {
    hdr.classList.toggle('stuck', scrollY > 40);
    toTop.classList.toggle('show', scrollY > innerHeight * 0.8);
  };
  toTop.addEventListener('click', () => scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' }));

  /* ---- мобильное меню ---- */
  const nav = $('#nav'), burger = $('#burger');
  const setMenu = open => { nav.classList.toggle('open', open); burger.setAttribute('aria-expanded', open); };
  burger.addEventListener('click', () => setMenu(!nav.classList.contains('open')));
  nav.addEventListener('click', e => { if (e.target.tagName === 'A') setMenu(false); });
  addEventListener('keydown', e => { if (e.key === 'Escape') setMenu(false); });

  /* ---- появление секций ---- */
  const io = new IntersectionObserver((entries, obs) => {
    for (const en of entries) if (en.isIntersecting) { en.target.classList.add('in'); obs.unobserve(en.target); }
  }, { rootMargin: '0px 0px -12% 0px' });
  $$('.reveal').forEach(el => io.observe(el));

  /* =========================================================
     ПАРАЛЛАКС: data-par = смещение в px за полный проход элемента
     ========================================================= */
  const layers = $$('[data-par]').map(el => ({ el, k: parseFloat(el.dataset.par) }));
  let mx = 0, my = 0, ticking = false;

  function frame() {
    ticking = false;
    const vh = innerHeight;
    for (const { el, k } of layers) {
      const r = el.getBoundingClientRect();
      if (r.bottom < -200 || r.top > vh + 200) continue;      // за экраном — не считаем
      const p = 1 - 2 * ((r.top + r.height / 2) / (vh + r.height));  // -1 внизу … +1 вверху
      el.style.transform = `translate3d(${mx * k * 0.25}px, ${p * k + my * k * 0.2}px, 0)`;
    }
    onScrollUI();
  }
  const request = () => { if (!ticking) { ticking = true; requestAnimationFrame(frame); } };

  if (!calm) {
    addEventListener('scroll', request, { passive: true });
    addEventListener('resize', request);
    addEventListener('pointermove', e => {           // лёгкий наклон героя за курсором
      if (e.pointerType !== 'mouse' || innerWidth < 980) return;
      mx = (e.clientX / innerWidth - 0.5) * 2;
      my = (e.clientY / innerHeight - 0.5) * 2;
      request();
    }, { passive: true });
    frame();
  } else {
    onScrollUI();
    addEventListener('scroll', onScrollUI, { passive: true });
  }

  /* ---- 3D-наклон карточек ---- */
  if (!calm && matchMedia('(hover:hover)').matches) {
    for (const card of $$('[data-tilt]')) {
      card.addEventListener('pointermove', e => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = `perspective(900px) rotateY(${x * 7}deg) rotateX(${-y * 7}deg) translateY(-6px)`;
      });
      card.addEventListener('pointerleave', () => { card.style.transform = ''; });
    }
  }

  /* =========================================================
     ФОРМА → WHATSAPP (бэкенда нет)
     Подписи берём из самой формы — они уже на нужном языке.
     ========================================================= */
  const WA = '77018460038';
  for (const form of document.querySelectorAll('form[data-lead]')) form.addEventListener('submit', e => {
    e.preventDefault();
    const f = e.target;
    if (!f.reportValidity()) return;
    const lines = [f.dataset.lead];
    for (const label of f.querySelectorAll('label')) {
      const field = label.querySelector('input, select, textarea');
      const title = label.querySelector('span');
      if (field && title && field.value.trim()) lines.push(`${title.textContent}: ${field.value.trim()}`);
    }
    open(`https://wa.me/${WA}?text=${encodeURIComponent(lines.join('\n'))}`, '_blank', 'noopener');
  });
})();
