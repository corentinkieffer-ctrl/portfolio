# Ton nouveau site, mode d'emploi

Le site est une copie de ton portfolio Adobe (29 séries, 603 photos, textes, vidéos), hébergée gratuitement, avec les tirages Fine Art America intégrés et des photos environ 3,5 fois plus légères.

## Ce qu'il y a dans le dossier

| Dossier ou fichier | Rôle |
|---|---|
| `photos/` | Tes photos sources, une sous-dossier par série. **Garde-le précieusement.** Il n'est pas envoyé en ligne. |
| `content/projects/*.json` | Une fiche par série : titre, description, ordre des photos, textes, vidéos. |
| `content/prints.json` | La liste des tirages en vente, avec leur lien Fine Art America. |
| `content/site.json` | Ton nom, ta bio, tes liens (Instagram, YouTube, e-mail). |
| `assets/` | Le style (`site.css`), la police Jost et le script de la visionneuse. |
| `tools/build.py` | Le générateur : transforme tout ça en site web. |
| `docs/` | **Le site généré**, c'est ce dossier qui est mis en ligne. Ne le modifie pas à la main. |

Pour régénérer le site après une modification (Terminal, dans le dossier `kaourantin-site`) :

```bash
python3 tools/build.py
```

Pour le voir en local avant de publier : `python3 -m http.server 8642 --directory docs`, puis ouvre http://localhost:8642.

---

## 1. Mettre le site en ligne (GitHub Pages, gratuit)

1. Crée un compte sur https://github.com (gratuit) et installe **GitHub Desktop** (https://desktop.github.com).
2. Dans GitHub Desktop : **File → Add Local Repository…**, choisis le dossier `kaourantin-site`. Il propose de le transformer en dépôt (« create a repository ») : accepte.
3. Fais un premier **Commit to main**, puis **Publish repository**. **Décoche « Keep this code private »** : GitHub Pages est gratuit pour les dépôts publics. Seules les versions web des photos sont envoyées ; le dossier `photos/` reste sur ton ordinateur.
4. Sur github.com, dans ton dépôt : **Settings → Pages**
   - *Source* : **Deploy from a branch**
   - *Branch* : **main**, dossier **/docs** → **Save**
   - *Custom domain* : `kaourantinlebreton.com` → **Save**

Au bout de quelques minutes, le site est visible sur `https://<ton-pseudo>.github.io/kaourantin-site/`. Les liens n'y fonctionnent qu'une fois le domaine branché (étape 2), c'est normal.

## 2. Brancher ton domaine OVH

Dans l'espace client OVH : **Web Cloud → Noms de domaine → kaourantinlebreton.com → Zone DNS**.

**Supprime** les enregistrements qui pointent vers Adobe :
- les entrées **A** et **AAAA** dont le sous-domaine est vide (le domaine lui-même) ;
- l'entrée **www** (CNAME, souvent vers `…myportfolio.com`).

⚠️ Ne touche pas aux entrées **MX**, **SPF/TXT** ni **autoconfig** : elles servent à tes e-mails.

**Ajoute** :

| Type | Sous-domaine | Cible |
|---|---|---|
| A | *(vide)* | `185.199.108.153` |
| A | *(vide)* | `185.199.109.153` |
| A | *(vide)* | `185.199.110.153` |
| A | *(vide)* | `185.199.111.153` |
| AAAA | *(vide)* | `2606:50c0:8000::153` |
| AAAA | *(vide)* | `2606:50c0:8001::153` |
| AAAA | *(vide)* | `2606:50c0:8002::153` |
| AAAA | *(vide)* | `2606:50c0:8003::153` |
| CNAME | `www` | `<ton-pseudo-github>.github.io.` |

Compte entre 1 et 24 h pour que le changement se propage. Retourne ensuite dans **Settings → Pages** sur GitHub et coche **Enforce HTTPS** (le certificat est gratuit et automatique).

## 3. Avant de résilier Adobe

- [ ] **Vidéo d'Amazonie** : elle est hébergée chez Adobe et disparaîtra avec ton compte. Mets-la sur YouTube (par exemple sur la chaîne Wird Crow), puis dans `content/projects/amazonie.json` remplace l'adresse `https://www-ccv.adobe.io/…` par `https://www.youtube.com/embed/XXXX` (XXXX = l'identifiant après `watch?v=`).
- [x] ~~Vidéos Vimeo~~ : les 5 vidéos qui étaient sur Vimeo (DuM, Tek Hilarant, Spiral Tribe, Autarcie, 3D Cosmos) pointent maintenant vers la chaîne YouTube Wird Crow. Plus aucun lien vers Vimeo sur le site.
- [ ] **E-mail de contact** : renseigne `"email"` dans `content/site.json` pour afficher un bouton « m'écrire » sur la page bio & contact. Le formulaire Adobe ne peut pas être conservé ; pour l'instant, la page renvoie vers Instagram.
- [ ] Vérifie que le nouveau site répond bien sur kaourantinlebreton.com **avant** de résilier.
- [ ] Une fois Adobe résilié, tes photos restent dans `photos/`. Fais-en une sauvegarde (disque externe, iCloud…).

## 4. Faire évoluer le site

**Ajouter une série**
1. Crée `photos/ma-serie/` et mets-y tes JPEG (1920 à 2400 px de large suffisent), plus une `cover.jpg` carrée.
2. Copie une fiche existante, par exemple `content/projects/corsica.json`, sous `content/projects/ma-serie.json`, et adapte-la :
   ```json
   {
     "title": "Islande",
     "description": "Une ligne de description.",
     "category": "travels",
     "order": 0,
     "cover": "ma-serie/cover.jpg",
     "blocks": [
       { "type": "text", "html": "<p>Un texte d'intro…</p>" },
       { "type": "gallery", "images": ["ma-serie/001.jpg", "ma-serie/002.jpg"] }
     ]
   }
   ```
   - `category` : `travels` ou `raves`.
   - `order` : la position dans la grille (0 = en premier). Pense à décaler les autres si besoin.
   - Types de blocs : `gallery`, `image` (`"src"`), `text` (`"html"`), `video` (`"src"`, adresse d'intégration YouTube : `https://www.youtube.com/embed/XXXX`), `button` (`"url"`, `"label"`).
   - Pour masquer une série sans la supprimer : ajoute `"hidden": true`.
3. Lance `python3 tools/build.py`, puis dans GitHub Desktop fais **Commit** puis **Push**. Le site est à jour en 1 à 2 minutes.

**Ajouter un tirage à vendre**
1. Mets la photo en ligne sur Fine Art America comme d'habitude.
2. Mets une copie de l'image dans `photos/_prints/`.
3. Ajoute une entrée dans `content/prints.json` :
   ```json
   { "title": "Reykjavik", "place": "Islande", "url": "https://fineartamerica.com/featured/….html", "image": "_prints/reykjavik.jpg", "series": "ma-serie" }
   ```
   Le champ `series` (facultatif) fait aussi apparaître le tirage en bas de la série correspondante, et ajoute le badge « Tirages » sur sa couverture.

Côté vente, il n'y a rien à gérer : Fine Art America encaisse, imprime, expédie et gère le service client. Tu reçois ta marge.

## 5. Protection de tes photos

### Ce qui est en place

| Protection | Effet |
|---|---|
| **Pas de licence open source** + fichier `LICENSE` « Tous droits réservés » (FR/EN) | Le dépôt GitHub public ne donne aucun droit de réutilisation. |
| **Page [/legal](https://kaourantinlebreton.com/legal)** (FR/EN) + mention © dans le pied de chaque page | Copyright, interdiction de reproduction, Convention de Berne, contact pour les licences. |
| **Réserve « IA / fouille de données »** : `robots.txt` (36 robots d'IA bloqués), `/.well-known/tdmrep.json`, `ai.txt`, balises `noai` et `tdm-reservation` | C'est l'opposition « lisible par machine » exigée par le droit européen (art. L.122-5-3 du Code de la propriété intellectuelle, art. 4 de la directive 2019/790). Les éditeurs d'IA vendues dans l'UE doivent la respecter (AI Act, art. 53). |
| **Copyright inscrit dans chaque image** (EXIF + IPTC/XMP : auteur, © , conditions, « Data Mining : interdit ») | Si une photo circule, ton nom et tes droits la suivent. Google Images lit ces champs. |
| **Données de licence pour Google Images** (structured data) | Google peut afficher « Licensable » avec un lien vers ta page contact. |
| **Taille max. 2200 px** en ligne | Trop petit pour un vrai tirage (environ 18 cm de large à 300 dpi). Tes fichiers HD restent chez toi et chez Fine Art America. |
| **Clic droit et glisser-déposer désactivés** sur les photos | Simple dissuasion : ça décourage les copies de passage, pas quelqu'un de déterminé. |
| **Vidéos en youtube-nocookie.com**, aucun cookie ni mesure d'audience | Pas de bannière cookies nécessaire (RGPD). |

Ce que je n'ai **pas** ajouté volontairement : un filigrane sur les photos. Ça abîme le rendu d'un portfolio. Si tu en veux un, je peux l'ajouter automatiquement à la génération.

Compromis à connaître : `robots.txt` bloque aussi les robots de ChatGPT, Claude ou Perplexity quand un utilisateur leur demande de lire ton site. Google et Bing restent autorisés, donc ton référencement classique n'est pas touché.

### Nom d'artiste ou nom civil ?

- **Pour le copyright, ton nom d'artiste suffit.** Une œuvre signée d'un pseudonyme est protégée comme les autres (art. L.113-6 du Code de la propriété intellectuelle). Le jour où tu dois faire valoir tes droits, il faudra seulement prouver que tu es bien Kaourantin Le Breton. Tes fichiers RAW originaux et tes comptes (Fine Art America, Instagram) servent de preuve.
- **Pour les mentions légales, ça dépend de ton statut.**
  - **Particulier** (tu ne vends pas en ton nom propre ; c'est Fine Art America le vendeur) : la loi (LCEN, art. 6) te permet de rester sous pseudonyme, à condition que l'hébergeur puisse t'identifier. C'est le cas ici via ton compte GitHub. Laisse `legal_name` vide.
  - **Activité déclarée** (micro-entreprise, photographe pro…) : ton nom civil et ton SIRET doivent apparaître. Remplis `"legal_name"` et `"siret"` dans `content/site.json`, puis relance le build.
- À noter : ton adresse de profil Fine Art America (`/profiles/corentin-kieffer`) affiche déjà ton nom civil.

### Pour aller plus loin (facultatif)

- **Preuve d'antériorité** : une enveloppe Soleau à l'INPI (dépôt en ligne, environ 15 € pour 5 ans, renouvelable) date officiellement tes séries. C'est utile en cas de litige, même si le droit d'auteur existe sans aucun dépôt.
- **États-Unis** : pour réclamer des dommages et intérêts forfaitaires devant un tribunal américain, il faut avoir enregistré l'œuvre au **US Copyright Office** (copyright.gov). L'enregistrement de photos peut se faire par lots. À envisager seulement si tu vends beaucoup aux États-Unis.
- **Si tu trouves une photo volée** :
  1. Fais une capture d'écran datée.
  2. Retrouve les copies avec la recherche par image de Google Lens ou de TinEye.
  3. Utilise le formulaire « droit d'auteur » de la plateforme concernée (Instagram, Facebook, Etsy, Amazon… ; Google pour retirer un résultat de recherche).
  4. Si le site est hébergé aux États-Unis, envoie une notification DMCA à son hébergeur.

## Ce qui a été optimisé

- Photos en **WebP**, en 4 tailles (400 à 2200 px) : chaque écran charge seulement la taille dont il a besoin.
- **Chargement progressif** : les photos sous l'écran ne se chargent qu'au défilement.
- Les **vidéos** YouTube ne se chargent qu'au clic, avec une miniature.
- Police **Jost** hébergée sur le site, une alternative libre à Futura, plus de dépendance à Adobe Fonts. Aucun tracker et aucune bannière cookies nécessaire.
- Mesure faite : page *West, Canada* sur écran Retina, **8,5 Mo → 3 Mo** à l'ouverture. Sur téléphone, la page *New York* charge 0,3 Mo.
- Les adresses des pages sont **identiques** à l'ancien site (`/west-canada`, `/shop`, `/about`…) : les liens partagés et le référencement Google sont conservés. Un `sitemap.xml` est généré pour Google.
