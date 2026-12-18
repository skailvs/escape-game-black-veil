# JARVIS - Script de la sequence finale (Operation Black Veil)

Declenchement : message `humain` sur le topic MQTT `maison/scenario` quand les joueurs entrent dans la salle.
Principe : 1 fichier audio = 1 visage. Le changement d'emotion correspond a un fichier audio joue juste apres l'affichage de l'image. Pause de 0,3 s entre les blocs.

Visages : panique, content, colere, glitch, QR code.

---

## PARTIE 1 - LE SPEECH

### Bloc 1 - PANIQUE
« Non non non non ! Ne me touchez pas ! NE ME TOUCHEZ SURTOUT PAS ! »

### Bloc 2 - CONTENT (il se reprend)
« Euh... Pardon. Bonjour, agents. »

### Bloc 3 - CONTENT (presentations)
« Je suis JARVIS, l'intelligence artificielle de l'agence. »

### Bloc 4 - PANIQUE (l'urgence)
« La situation est critique : une bombe a ete armee dans ce secteur, et c'est a VOUS de la desamorcer. »

### Bloc 5 - CONTENT (rassurant)
« Je vais vous donner le code de desamorcage. »

### Bloc 6 - PANIQUE (la peur d'etre touche)
« Mais surtout... SURTOUT... ne me touchez pas. Je suis un equipement tres fragile. TRES fragile. Une seule secousse, et... non. Je prefere ne pas y penser. »

### Bloc 7 - PANIQUE (il insiste, hysterie croissante)
« Et je repete, parce que c'est TRES important : ne me touchez PAS. Ne me soulevez pas, ne me secouez pas, ne me deplacez pas. Meme pour rigoler. SURTOUT pour rigoler. Mes circuits sont hypersensibles. Une secousse, et c'est la catastrophe. Alors on regarde, on ecoute, mais on ne touche PAS. »

---

## PARTIE 2 - LA CENSURE

### Bloc 8a - COLERE (grave)
« Et soyez vigilants... il y a quelque chose que vous devez savoir. Attention au- »

### Bloc 8b - GLITCH (1,5 s)
Brouillage : parasites radio, la phrase est coupee. Le visage se met a glitcher.

### Bloc 9a - PANIQUE
« Non... non, mes communications sont parasitees ! Vite... le code de desamorcage est le- »

### Bloc 9b - GLITCH (2,5 s, plus violent)
Brouillage plus long, plus fort, puis coupure nette.

### Bloc 10 - CONTENT/RESIGNE (calme, fatigue)
« ... Il semblerait que quelqu'un ne veuille pas que je vous aide. Mes transmissions sont brouillees. Je ne peux plus vous parler. Mais il me reste une chose a vous montrer. Regardez bien. »

### Bloc 11 - QR CODE
Aucun son. Le QR code du site des enigmes s'affiche en grand et reste a l'ecran.
Le gyroscope est arme a partir de ce moment-la.

---

## PARTIE 3 - LA QUETE (sur le site, via le QR)

### Enigme 1 - Les 4 suspects
4 portraits d'agents. Le chiffre le plus visible est un FAUX. Le vrai chiffre est affiche de facon discrete (detail sur un badge, reflet...).
Donne : le fragment n°1.

### Enigme 2 - Message morse
La page joue des bips longs/courts, l'alphabet morse est affiche a cote. Les joueurs decodent un chiffre.
Donne : le fragment n°2.

### Enigme 3 - La devinette finale
« Ce que je crains le plus au monde est precisement ce que vous devez faire.
Ma seule regle est ma seule faille. Le dernier fragment dort sous mes certitudes. »
Reponse : soulever JARVIS. Le fragment n°3 est scotche sous le M5.

---

## PARTIE 4 - LE CLIMAX

- Un joueur souleve le M5 : le gyroscope (sensibilite 0,12 g / 25 deg/s, 2 detections consecutives) declenche :
  - visage COLERE + 6 bips + envoi de `30` sur `maison/alarme` -> demarrage du decompte de 30 s sur le M5 decompte
  - cri panique : « MAIS QU'EST-CE QUE VOUS FAITES ?! POSEZ-MOI ! »
- Les joueurs recuperent le fragment sous le M5, assemblent le code a 3 chiffres (314).
- Saisie du code sur le site : si correct, `desamorce` est envoye sur MQTT et le decompte s'arrete. Si faux : « CODE ERRONE - ACCES REFUSE », sans penalite.
- Le traitre peut mentir sur les fragments, y compris recuperer le papier sous le M5 et annoncer un faux chiffre.
