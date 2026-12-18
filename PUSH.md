# Pousser sur `main`

## Prérequis
- Être sur la branche `main`
- Avoir intégré les changements distants (`git pull`)

## Commandes

```bash
# 1. Se placer sur main
git checkout main

# 2. Récupérer et intégrer les changements du remote
git pull origin main

# 3. Pousser ses commits locaux
git push origin main
```

## En cas de rejet du push

Si le remote a avancé :

```bash
git pull --rebase origin main
git push origin main
```

## Branche protégée

La branche `main` est protégée sur GitHub : le force-push est interdit et les modifications passent par une pull request.

```bash
# Pousser sa propre branche puis ouvrir une PR vers main sur GitHub
git push origin feat/avatars-3d-visible
```
