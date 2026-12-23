# Atelier 1 : écouter l'usine

**Durée :** 1 h 15 environ. **Niveau :** débutant, après l'atelier 0. Il n'y a rien à programmer.

À l'atelier 0, vous avez protégé le convoyeur avec un code. Ici, vous allez découvrir que ce code peut être lu sur le réseau, puis corriger ce défaut.

Trois mots à connaître :

- **Automate :** le petit ordinateur industriel qui commande une machine.
- **Réseau :** ce qui relie les équipements et transporte leurs messages.
- **Chiffrer :** rendre une information illisible pour toute personne qui n'a pas la clé.

> ⚠️ Vous écoutez ici une usine simulée, faite pour cela. Écouter un vrai réseau sans autorisation est interdit par la loi.

## Étape 1 : ouvrir votre espace de travail

Ce sont les mêmes gestes qu'à l'atelier 0.

1. En haut de la page de cet atelier, cliquez sur **Use this template**, puis **Create a new repository**.
2. Donnez-lui un nom, par exemple `mon-atelier-1`, choisissez **Private**, puis validez.
3. Dans votre copie, cliquez sur le bouton vert **Code**, puis sur l'onglet **Codespaces**, puis sur **Create codespace on main**.

✅ Vous voyez la liste des fichiers à gauche et une zone **TERMINAL** en bas.

## Étape 2 : démarrer l'usine

1. Dans le terminal, tapez cette ligne, puis appuyez sur Entrée :

   ```
   python3 usine.py
   ```

2. Un message apparaît en bas à droite. Cliquez sur **Open in Browser**.

✅ Un nouvel onglet montre l'écran opérateur, avec le convoyeur qui avance.

> Message disparu ? Ouvrez l'onglet **PORTS**, à côté de **TERMINAL**. Sur la ligne « Mini-usine », cliquez sur l'icône en forme de globe.

## Étape 3 : repérer les équipements

Avant de protéger une usine, il faut savoir ce qu'elle contient.

1. En bas de l'écran opérateur, lisez le tableau **Équipements du réseau**. Chaque équipement a une **adresse**, comme une maison dans une rue.
2. Dans Codespaces, ouvrez le fichier `REPONSES.md` dans la liste de gauche.
3. Complétez le schéma de la **question 1**. Le fichier s'enregistre tout seul.

✅ Votre schéma contient trois équipements et trois adresses.

## Étape 4 : écouter le réseau

L'usine doit continuer à tourner. Vous allez donc ouvrir un **deuxième terminal**.

1. En haut à droite de la zone **TERMINAL**, cliquez sur **+**. Un nouveau terminal s'ouvre. Le premier continue de fonctionner : vous passez de l'un à l'autre avec la petite liste à droite.
2. Dans ce nouveau terminal, tapez :

   ```
   python3 ecoute.py
   ```

3. Attendez une dizaine de secondes. Des lignes apparaissent : ce sont les messages échangés par les équipements.

   | Colonne | Ce qu'elle indique |
   |---|---|
   | HEURE | Le moment où le message est passé. |
   | DE | L'adresse de l'équipement qui envoie. |
   | VERS | L'adresse de l'équipement qui reçoit. |
   | MESSAGE | Le contenu du message. |

4. Sur l'écran opérateur, tapez le code `tapis-42`, puis cliquez sur **Arrêter**.
5. Revenez au terminal d'écoute et cherchez la ligne qui contient `ordre=ARRETER`. La ligne suivante donne le résultat : `resultat=EXECUTE` ou `resultat=REFUSE`.
6. Répondez aux **questions 2 et 3** dans `REPONSES.md`.

✅ Vous avez trouvé le code de l'opérateur dans les messages, sans l'avoir demandé à personne.

## Étape 5 : corriger le défaut

Laissez tourner l'usine et l'écoute. Vous allez activer le chiffrement, puis choisir un nouveau code, car l'ancien a été lu.

1. Ouvrez `reglages.ini`. Tout en bas, remplacez `chiffrement = non` par `chiffrement = oui`.
2. Regardez l'écran opérateur.

   ✅ La page affiche **Chiffrement du code : Activé**.

3. Dans `reglages.ini`, remplacez `tapis-42` par un nouveau code de votre choix, par exemple `rouleau-77`. N'utilisez jamais un de vos vrais mots de passe.

## Étape 6 : vérifier la correction

Une correction n'est terminée que lorsqu'on a vérifié qu'elle fonctionne.

1. Sur l'écran opérateur, tapez votre **nouveau** code, puis cliquez sur **Démarrer**.
2. Revenez au terminal d'écoute et regardez les dernières lignes.
3. Essayez d'y retrouver votre nouveau code, puis cherchez qui a donné l'ordre, à quelle heure, et s'il a été exécuté.
4. Répondez aux **questions 4 et 5** dans `REPONSES.md`.

✅ Le code est devenu `ILLISIBLE`. L'heure, l'ordre, son résultat et l'état du convoyeur restent lisibles : on en a besoin pour comprendre une panne.

> Ici, seul le code est chiffré. D'autres systèmes, comme les sites en « https », chiffrent tout le message. Il faut alors un journal séparé pour diagnostiquer les pannes.

## Étape 7 : enregistrer votre travail sur GitHub

1. Dans le terminal d'écoute, appuyez sur **Ctrl + C**. L'écoute s'arrête et ce terminal est de nouveau disponible.
2. Regardez ce qui a changé :

   ```
   git status
   ```

   Les fichiers `reglages.ini` et `REPONSES.md` apparaissent comme modifiés (*modified*).

3. Tapez ces trois commandes, une par une :

   ```
   git add reglages.ini REPONSES.md
   ```

   ```
   git commit -m "Chiffrement activé et réponses"
   ```

   ```
   git push
   ```

4. Retournez sur la page de votre copie, dans GitHub, et actualisez-la.

✅ Votre message apparaît à côté des fichiers `reglages.ini` et `REPONSES.md`.

## Étape 8 : éteindre votre espace de travail

1. Allez sur [github.com/codespaces](https://github.com/codespaces).
2. À droite de votre espace, cliquez sur **…**, puis sur **Stop codespace**.

🎉 C'est terminé. Vous avez suivi la démarche de base en sécurité : **observer, corriger, vérifier**.
