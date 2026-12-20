// Menu mobile, vidéos chargées au clic, visionneuse photo. Aucune dépendance.
(function () {
  var toggle = document.querySelector('.menu-toggle');
  var nav = document.getElementById('site-nav');
  if (toggle && nav) {
    toggle.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open);
    });
  }

  // Vidéos : l'iframe (lourde) n'est chargée qu'au clic.
  document.querySelectorAll('.video').forEach(function (v) {
    var btn = v.querySelector('button');
    btn.addEventListener('click', function () {
      var src = v.dataset.src;
      src += (src.indexOf('?') < 0 ? '?' : '&') + 'autoplay=1';
      var f = document.createElement('iframe');
      f.src = src;
      f.allow = 'autoplay; fullscreen; picture-in-picture';
      f.allowFullscreen = true;
      f.title = btn.getAttribute('aria-label') || 'Vidéo';
      v.replaceChild(f, btn);
    });
  });

  // Dissuasion légère : pas de clic droit ni de glisser-déposer sur les photos.
  document.addEventListener('contextmenu', function (e) {
    if (e.target.tagName === 'IMG') e.preventDefault();
  });
  document.addEventListener('dragstart', function (e) {
    if (e.target.tagName === 'IMG') e.preventDefault();
  });

  // Formulaire de contact (envoi sans quitter la page)
  var form = document.querySelector('.contact-form');
  if (form && !form.hasAttribute('data-inactive')) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var status = form.querySelector('.form-status');
      var btn = form.querySelector('button');
      btn.disabled = true;
      status.className = 'form-status';
      status.textContent = 'Envoi en cours… / Sending…';
      fetch(form.action, {method: 'POST', headers: {'Accept': 'application/json'}, body: new FormData(form)})
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (!data.success) throw new Error(data.message || 'error');
          form.reset();
          status.className = 'form-status ok';
          status.textContent = 'Merci ! Votre message est bien parti. / Thanks, your message has been sent.';
        })
        .catch(function () {
          status.className = 'form-status err';
          status.textContent = "L'envoi a échoué. Réessayez, ou écrivez-moi sur Instagram. / Sending failed, please try again.";
        })
        .then(function () { btn.disabled = false; });
    });
  }

  // Visionneuse
  var links = Array.prototype.slice.call(document.querySelectorAll('a[data-lb]'));
  if (!links.length) return;
  var box, image, count, index = 0, startX = null;

  function show(i) {
    index = (i + links.length) % links.length;
    var ss = links[index].dataset.srcset;
    image.removeAttribute('srcset');
    if (ss) { image.sizes = '94vw'; image.srcset = ss; }
    image.src = links[index].href;
    var thumb = links[index].querySelector('img');
    image.alt = thumb ? thumb.alt : '';
    count.textContent = (index + 1) + ' / ' + links.length;
    // précharge la suivante
    var next = links[(index + 1) % links.length], pre = new Image();
    if (next.dataset.srcset) { pre.sizes = '94vw'; pre.srcset = next.dataset.srcset; }
    pre.src = next.href;
  }
  function close() {
    box.remove();
    box = null;
    document.removeEventListener('keydown', onKey);
    document.body.style.overflow = '';
  }
  function onKey(e) {
    if (e.key === 'Escape') close();
    else if (e.key === 'ArrowRight') show(index + 1);
    else if (e.key === 'ArrowLeft') show(index - 1);
  }
  function open(i) {
    box = document.createElement('div');
    box.className = 'lb';
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-modal', 'true');
    box.innerHTML = '<img alt=""><button class="lb-close" aria-label="Fermer">×</button>' +
      '<button class="lb-prev" aria-label="Précédente">‹</button><button class="lb-next" aria-label="Suivante">›</button>' +
      '<div class="lb-count"></div>';
    image = box.querySelector('img');
    count = box.querySelector('.lb-count');
    box.querySelector('.lb-close').onclick = close;
    box.querySelector('.lb-prev').onclick = function (e) { e.stopPropagation(); show(index - 1); };
    box.querySelector('.lb-next').onclick = function (e) { e.stopPropagation(); show(index + 1); };
    box.addEventListener('click', function (e) { if (e.target === box) close(); });
    box.addEventListener('touchstart', function (e) { startX = e.touches[0].clientX; }, {passive: true});
    box.addEventListener('touchend', function (e) {
      if (startX === null) return;
      var dx = e.changedTouches[0].clientX - startX;
      if (Math.abs(dx) > 50) show(index + (dx < 0 ? 1 : -1));
      startX = null;
    });
    document.body.appendChild(box);
    document.body.style.overflow = 'hidden';
    document.addEventListener('keydown', onKey);
    show(i);
    box.querySelector('.lb-close').focus();
  }
  links.forEach(function (a, i) {
    a.addEventListener('click', function (e) {
      if (e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      open(i);
    });
  });
})();
