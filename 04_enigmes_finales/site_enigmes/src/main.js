// AGENCE — logique du dossier (vanilla JS, aucune dépendance)
// Chaque page n'active que ce qui la concerne.

// ---------- Zoom sur les photos (dossier 1) ----------
const zoom = document.getElementById('zoom');
if (zoom) {
  const zoomImg = document.getElementById('zoom-img');
  const zoomNom = document.getElementById('zoom-nom');
  const zoomFermer = document.getElementById('zoom-fermer');
  let dernierBouton = null;
  document.querySelectorAll('.photo').forEach((btn) => {
    btn.addEventListener('click', () => {
      dernierBouton = btn;
      zoomImg.src = btn.dataset.src;
      zoomNom.textContent = btn.dataset.nom;
      zoom.hidden = false;
      zoomFermer.focus();
    });
  });
  function fermerZoom() {
    zoom.hidden = true;
    zoomImg.src = '';
    if (dernierBouton) dernierBouton.focus();
  }
  zoomFermer.addEventListener('click', fermerZoom);
  zoom.addEventListener('click', (e) => { if (e.target === zoom) fermerZoom(); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !zoom.hidden) fermerZoom();
  });
}

// ---------- Lecture du morse (dossier 2) ----------
const btnMorse = document.getElementById('btn-morse');
if (btnMorse) {
  const morseEtat = document.getElementById('morse-etat');
  const audioMorse = new Audio('assets/morse.wav');
  audioMorse.addEventListener('ended', () => {
    btnMorse.disabled = false;
    btnMorse.textContent = '▶ RÉÉCOUTER';
    morseEtat.textContent = 'terminé — vous pouvez réécouter autant de fois que nécessaire';
  });
  btnMorse.addEventListener('click', () => {
    btnMorse.disabled = true;
    btnMorse.textContent = '··· ÉCOUTE EN COURS';
    morseEtat.textContent = 'transmission en cours…';
    audioMorse.currentTime = 0;
    audioMorse.play().catch(() => {
      btnMorse.disabled = false;
      btnMorse.textContent = '▶ ÉCOUTER';
      morseEtat.textContent = 'erreur de lecture — réessayez';
    });
  });
}

// ---------- Validation du code (page désamorçage) ----------
const form = document.getElementById('form-code');
if (form) {
  const fin = document.getElementById('fin');
  const retour = document.getElementById('retour');
  const input = document.getElementById('code');
  const finDetail = document.getElementById('fin-detail');

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const code = input.value.trim();
    retour.className = '';
    if (!/^[0-9]{3}$/.test(code)) {
      retour.className = 'err';
      retour.textContent = '// SAISIE INVALIDE — 3 CHIFFRES ATTENDUS';
      input.classList.add('shake');
      setTimeout(() => input.classList.remove('shake'), 350);
      return;
    }
    retour.textContent = '// VÉRIFICATION DU CODE…';
    try {
      const res = await fetch('/valider', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code }),
      });
      const data = await res.json();
      if (data.ok) {
        finDetail.textContent = data.mqtt
          ? '// signal « désamorcé » transmis au détonateur'
          : '// code accepté, mais le signal MQTT n\'est pas parti : prévenez le game master !';
        fin.hidden = false;
        document.getElementById('fin-fermer').focus();
        retour.textContent = '';
      } else {
        retour.className = 'err';
        retour.textContent = '// CODE ERRONÉ — ACCÈS REFUSÉ';
        input.classList.add('shake');
        setTimeout(() => input.classList.remove('shake'), 350);
        input.select();
      }
    } catch (err) {
      retour.className = 'err';
      retour.textContent = '// SERVEUR INJOIGNABLE — appelez le game master';
    }
  });
  document.getElementById('fin-fermer').addEventListener('click', () => { fin.hidden = true; });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !fin.hidden) fin.hidden = true;
  });
}
