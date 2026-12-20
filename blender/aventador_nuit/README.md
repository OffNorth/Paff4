# Aventador de nuit — vidéo

Scripts appliqués au fichier `blendswap.blend` fourni (modèle « Lamborghini Aventador » par **Papa_Dragon**,
BlendSwap #72453, licence CC BY 3.0). Le `.blend` d'origine n'est pas versionné.

1. `prep.py entree.blend prep.blend` : supprime le garage, ferme les portes, repeint la voiture en bleu
   électrique et remplace les matériaux dont les textures manquent (logos retirés).
2. `scene.py prep.blend scene.blend` : route de nuit mouillée, lampadaires, roues qui tournent,
   flammes d'échappement et trois plans de caméra (240 images, 24 i/s).
3. `vhs.sh "frames/f_%04d.png" aventador_vhs.mp4` : assemble les images en vidéo avec un effet VHS
   (bavure de chroma, lignes de balayage, grain, glitchs de tracking, incrustation PLAY / date).
