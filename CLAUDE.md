# FactCheck Agent — Agent multimodal de vérification des faits et de détection de deepfakes

Projet académique du module d'IA générative (IACS, ENSA Béni Mellal).

## Objectif (cahier des charges du professeur)
- Extraire les affirmations vérifiables d'un post (texte, image, vidéo, audio), en particulier en arabe et en Darija.
- Rechercher des preuves (sources fiables, recherche d'image inversée) et produire un verdict argumenté avec citations.
- Estimer la probabilité qu'une image, une voix ou une vidéo soit générée ou manipulée.
- Fonctionnalités : agent extracteur, agent chercheur (web), agent juge avec citations ; détecteurs deepfake image/audio ; lecture C2PA et filigranes ; rapport de vérification exportable pour les rédactions.
- Technologies suggérées : LangGraph, API de recherche, détecteurs CLIP/ViT, AASIST (anti-spoofing audio), bibliothèques C2PA, Whisper.
- Données : FakeNewsNet, AraFacts, ASVspoof, FaceForensics++, contenus collectés et annotés.
- Livrables : plateforme de vérification, détecteurs évalués, étude de cas sur contenus arabophones.
- Évaluation : exactitude des verdicts vs fact-checkers humains, AUC des détecteurs, robustesse aux nouveaux générateurs.
- Vigilance : course générateurs/détecteurs, neutralité, faux positifs à fort impact.

## Principe d'architecture
Un post passe par deux branches en parallèle dans un graphe LangGraph :
- Branche fact-checking : extracteur -> chercheur (web + image inversée).
- Branche forensique : C2PA/EXIF -> détecteur image (CLIP) -> AASIST (audio).
L'agent juge fusionne les deux (ex. vraie photo + fausse légende = "Trompeur").
Le verdict n'est jamais un simple "fake" : probabilité + sources + explication.

## Stack
- Docker Compose : frontend (Next.js + Tailwind), backend (FastAPI + LangGraph), forensics (FastAPI, GPU), db (PostgreSQL). Frontend et db pas encore créés.
- LLM des agents : via API (pas en local, VRAM insuffisante pour le partager avec les détecteurs).
- Rapport PDF : WeasyPrint (template HTML).

## Machine
- Windows + WSL2 (Ubuntu 24.04) + Docker Desktop (intégration WSL activée), 16 Go RAM.
- GPU : RTX 4050 Laptop, 6 Go VRAM (6141 MiB), driver CUDA 13.3. GPU vérifié dans Windows, WSL et dans un conteneur Docker.
- Contrainte VRAM : un seul gros modèle chargé à la fois (Whisper, puis CLIP, puis AASIST), libérer la mémoire entre chaque.
- Projet dans ~/factcheck-agent (système de fichiers WSL, pas /mnt/c).
- L'horloge WSL a 1 h d'écart avec Windows : à corriger avant l'horodatage des rapports.

## Feuille de route
0. Environnement + vérification GPU — FAIT (sauf squelette ci-dessous).
1. Prétraitement : Whisper (audio/vidéo -> texte), OCR, extraction de frames.
2. Agent extracteur -> affirmations en JSON.
3. Agent chercheur : recherche web + image inversée.
4. Agent juge : verdict + citations.
5. Graphe LangGraph à deux branches (forensique en stub au départ).
6. Détecteurs réels : C2PA/EXIF, CLIP, AASIST.
7. Logique de fusion du juge.
8. Rapport PDF + interface.
9. Évaluation (AraFacts, AUC, générateurs récents).
10. Étude de cas arabe/Darija + limites.

## État actuel / prochaine étape
- Dossiers créés : frontend, backend/app/{agents,graph,api}, forensics/app/{image,audio,provenance}, data/{raw,processed}, reports, docs. git init fait.
- Prochaine étape : squelette backend + forensics (health endpoints, forensics renvoie cuda/gpu_name/vram via torch, image python:3.11-slim + torch depuis l'index cu124, réservation GPU dans compose), .gitignore (data/, reports/, *.pt, *.pth, .env). Test : docker compose up --build puis curl localhost:8000/health/forensics -> cuda: true.

## Façon de travailler
- Répondre en français, de façon concise et directe.
- Avancer étape par étape, avec un test à valider avant de passer à la suite.
- Toujours donner le fichier complet quand on corrige ou modifie du code.
- Ne rien inventer : vérifier (versions, API, tags d'images), demander en cas de doute, s'auto-critiquer avant de livrer.
- Rester dans un cadre académique. Schémas : normes reconnues (formes ISO/flowchart, palette cohérente).
- Ne jamais commiter de clés API ni de données.
