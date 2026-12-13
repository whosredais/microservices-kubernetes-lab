# Microservices Spring Boot sur Kubernetes

Projet de Mohamed Reda Boujir : trois applications Spring Boot indépendantes, avec des appels HTTP réels, des images versionnées, des Services Kubernetes et des tests de résilience.

- `user-service`, port 8081 : `/users`, `/users/1/overview`, `/meta`.
- `product-service`, port 8082 : `/products`, `/products/101`, `/meta`.
- `order-service`, port 8083 : `/orders`, `/orders/1001/details`, `/meta`.
- Santé : `/health`, `/actuator/health/liveness` et `/actuator/health/readiness`.

`user-service` construit un aperçu en appelant les services produit et commande. Les détails d'une commande appellent les services utilisateur et produit. Les données d'exemple sont immuables et en mémoire ; aucune base ni aucun secret applicatif n'est nécessaire.

Construire et tester : `./mvnw clean verify` (Windows : `.\mvnw.cmd clean verify`). Le workflow GitHub Actions construit les images, teste les appels sur un réseau Docker et publie dans GHCR avec son token temporaire. Les images d'un même package portent les tags `user-1.0`, `product-1.0`, `order-1.0`, `user-1.1` et `user-1.1-broken`.

La version utilisateur 1.1 ajoute le statut de fidélité `gold` à Alice. La variante `broken` simule un HTTP 500 sur `/users`, avec des probes de processus toujours vertes : cela illustre la nécessité d'un contrôle métier et d'un rollback explicite. Les résultats sont consignés dans `LAB-RESULTATS.json` et le dossier `preuves/` après validation.

## Architecture et ports

```text
Accès local → Service NodePort user-service-gateway → user-service:8081
                                                      ├─ product-service:8082
                                                      └─ order-service:8083
order-service:8083 → user-service:8081 et product-service:8082
```

Les trois Services internes sont de type ClusterIP. Les URL des dépendances sont dans la ConfigMap `service-urls`. Le namespace est `microservices-lab`, le profil Minikube `codex-micro-k8s`. Le DNS court fonctionne dans ce namespace ; le nom complet est par exemple `product-service.microservices-lab.svc.cluster.local`.

Les données sont statiques, fictives et accessibles en lecture seule. Il n'y a ni base de données ni session partagée à gérer dans cette démonstration. Une architecture de production doit traiter persistance, cohérence, authentification et protection réseau.

## Images réellement publiées

Les cinq images sont rassemblées sous le même nom de package GHCR, avec un tag distinct pour chaque service/version. Ce regroupement ne fusionne pas les applications : chaque image contient son propre JAR et chaque Deployment lance son propre processus Spring Boot.

```text
ghcr.io/whosredais/microservices-kubernetes-lab:user-1.0
ghcr.io/whosredais/microservices-kubernetes-lab:product-1.0
ghcr.io/whosredais/microservices-kubernetes-lab:order-1.0
ghcr.io/whosredais/microservices-kubernetes-lab:user-1.1
ghcr.io/whosredais/microservices-kubernetes-lab:user-1.1-broken
```

[Le workflow de publication](https://github.com/whosredais/microservices-kubernetes-lab/actions/runs/49114802242) exécute les tests unitaires, les appels réseau Docker et la publication. `GITHUB_TOKEN` possède `packages: write` uniquement dans ce job. Aucun PAT personnel n'est stocké dans le code. Le package a été rendu public par son propriétaire ; l'accès anonyme aux manifestes est vérifié. Aucun `imagePullSecret` n'est donc nécessaire pour ce lab. Avec des images privées, il faudrait un secret de tirage adapté et durable ; le token éphémère du job Actions ne convient pas comme accès permanent du cluster.

`images-publiees.json` conserve les digests des index OCI et de leurs manifestes Linux AMD64. Les manifestes Kubernetes sont épinglés à ces digests. Les actions et l'image JRE sont également épinglées. L'image finale utilise un utilisateur non-root et n'embarque pas de JDK de compilation.

Le Dockerfile suppose les JAR déjà construits par Maven. Pour une construction locale complète, depuis la racine :

```powershell
.\mvnw.cmd clean verify
python scripts/build_images.py --repository microservices-lab-local
```

Le script teste les trois images sur un réseau Docker isolé, puis construit les variantes utilisateur 1.1. Les applications ont des JAR distincts ; leur version de démonstration est filtrée dans `application.properties`. Le JAR utilisateur 1.1 diffère de celui de 1.0. L'image défectueuse utilise ce JAR 1.1 avec `SIMULATE_FAILURE=true`, mécanisme volontaire et explicite du test.

## Refaire le parcours Kubernetes

Prérequis : Docker Desktop démarré, Minikube, kubectl compatible et Python 3. Les sources Java ciblent Java 17 ; la construction utilise Spring Boot 4.2.0. Le cluster vérifié utilise Kubernetes/kubectl 1.37.0 et Minikube 1.39.0.

```powershell
.\Lab.ps1 -Action Prepare
python run_lab.py --kubectl kubectl --kubeconfig "$PWD\.local\kubeconfig" --context codex-micro-k8s --proofs "$PWD\preuves-rejeu"
```

Le script exige un namespace du lab absent et refuse de remplacer un exercice existant. Pour rejouer, inspecter d'abord le namespace puis utiliser `Lab.ps1 -Action CleanNamespace`. Cette opération supprime seulement le namespace étiqueté du lab. L'arrêt du profil, `Lab.ps1 -Action Stop`, conserve les objets et libère leurs ressources d'exécution.

Le profil a un nœud, deux CPU et une limite de 4 Go de RAM. Chaque conteneur demande 100 millicœurs et 192 MiB, avec une limite de 750 millicœurs et 256 MiB. Le heap Java est limité à 64 MiB et la metaspace à 96 MiB. Ces réglages ont été testés pour cette petite démonstration et ne constituent pas un dimensionnement de production.

Les URLs et ports ne sont pas des secrets : une ConfigMap convient. Aucun Secret factice inutilisé n'est ajouté. Le kubeconfig et les clés du cluster restent hors du dépôt et de l'archive.

### Déploiement initial

Après avoir préparé un cluster, pour une session PowerShell manuelle :

```powershell
$env:KUBECONFIG = "$PWD\.local\kubeconfig"
kubectl --context codex-micro-k8s apply -f k8s-manifests/namespace.yaml
kubectl --context codex-micro-k8s apply -f k8s-manifests/configmap.yaml
kubectl --context codex-micro-k8s apply -f k8s-manifests/product-service.yaml -f k8s-manifests/order-service.yaml -f k8s-manifests/user-service.yaml
kubectl --context codex-micro-k8s apply -f k8s-manifests/product-deployment.yaml -f k8s-manifests/order-deployment.yaml -f k8s-manifests/user-deployment.yaml
kubectl --context codex-micro-k8s apply -f k8s-manifests/user-service-gateway.yaml
kubectl --context codex-micro-k8s -n microservices-lab get deployments,pods,services
```

Ne pas appliquer aveuglément tous les fichiers du dossier : il contient aussi les variantes 1.1 et défectueuse destinées à des étapes différentes.

Le script attend deux Pods prêts par service, six au total. Il consulte les logs Spring Boot et teste les appels applicatifs : l'aperçu utilisateur contient les produits et commandes reçus par HTTP ; les détails d'une commande contiennent l'utilisateur et le produit récupérés par HTTP. Il résout aussi les noms DNS et appelle `/health` depuis un vrai Pod utilisateur.

### Scaling indépendant et self-healing

```powershell
kubectl --context codex-micro-k8s -n microservices-lab scale deployment product-service --replicas=4
kubectl --context codex-micro-k8s -n microservices-lab rollout status deployment/product-service
kubectl --context codex-micro-k8s -n microservices-lab scale deployment product-service --replicas=1
kubectl --context codex-micro-k8s -n microservices-lab delete pod NOM_D_UN_POD_USER
```

Le script vérifie le passage produit `2 → 4 → 1`, la conservation des UID des Pods utilisateur/commande et de l'IP du Service produit, puis reteste les appels. Le scaling ne modifie pas les URL des autres services. Il n'est pas instantané : la planification, le téléchargement et le démarrage demandent du temps.

Pour l'auto-réparation, il supprime un Pod utilisateur et vérifie un **nouvel UID** et un nouveau nom, tout en retrouvant deux copies prêtes. Le ReplicaSet recrée un Pod ; un redémarrage de conteneur par le kubelet serait un mécanisme distinct. Un Pod de contrôle mesure le trafic vers le DNS utilisateur pendant cette séquence.

### Mise à jour et rollback métier

```powershell
kubectl --context codex-micro-k8s apply -f k8s-manifests/user-deployment-v1.1.yaml
kubectl --context codex-micro-k8s -n microservices-lab rollout status deployment/user-service
kubectl --context codex-micro-k8s -n microservices-lab rollout undo deployment/user-service
kubectl --context codex-micro-k8s apply -f k8s-manifests/user-deployment-broken.yaml
kubectl --context codex-micro-k8s -n microservices-lab rollout status deployment/user-service
kubectl --context codex-micro-k8s -n microservices-lab rollout undo deployment/user-service
```

Le parcours met d'abord à jour vers la bonne 1.1, confirme le statut `gold` d'Alice et mesure les requêtes pendant la transition. Il revient ensuite à 1.0 pour établir la base du test de rollback. La variante 1.1 défectueuse démarre normalement et ses probes restent `UP`, mais `/users` renvoie réellement HTTP 500. Le test métier détecte l'erreur, enregistre que le rollout a pu réussir malgré elle, puis lance explicitement `rollout undo` pour restaurer 1.0.

Le trafic pendant la variante défectueuse peut donc contenir des erreurs **attendues**, recensées dans les preuves. Elles ne sont pas masquées ni présentées comme une disponibilité parfaite. Un rollback remplace progressivement les Pods : il n'est pas instantané et n'est pas automatiquement déclenché par de simples réponses HTTP 500.

Après chaque retour à 1.0, le manifeste utilisateur initial est réappliqué pour réaligner aussi l'annotation de suivi de `kubectl apply`. `rollout undo` restaure le template mais ne met pas à jour cette annotation, ce qui produit un avertissement sur certaines versions de kubectl. Cette réconciliation conserve les Pods déjà restaurés quand leur template est identique.

L'état final conserve deux utilisateurs, un produit et deux commandes, soit cinq Pods. Le fichier produit initial contient toujours deux réplicas pour reproduire le début du lab ; le réappliquer rétablit cette consigne déclarée.

## Probes, réseau et limites

Les trois Deployments ont une `startupProbe`, une `livenessProbe` et une `readinessProbe` Actuator. La startup probe donne du temps à la JVM. La readiness contrôle l'admission dans les endpoints prêts ; elle ne redémarre pas le conteneur. La liveness peut provoquer un redémarrage après des échecs répétés.

Les groupes de santé ne vérifient pas la justesse de toutes les routes métier : le HTTP 500 simulé le démontre. Une liveness dépendante de tous les autres services pourrait déclencher des redémarrages en cascade ; les appels distants ont ici des délais bornés et renvoient 503 en cas d'indisponibilité.

Les mises à jour utilisent `maxUnavailable: 0`, `maxSurge: 1` et un court délai de stabilité. Un `preStop` de cinq secondes laisse le temps au réseau de retirer le Pod avant l'arrêt gracieux de Spring. Les requêtes de continuité proviennent d'un Pod vers le Service, pas d'un port-forward attaché à une seule copie.

Le Service `user-service-gateway` est un **point d'accès NodePort**, pas un véritable API Gateway de niveau HTTP. Il ne fournit ni authentification, ni routage par chemins vers les trois Services, ni limitation de débit. L'agrégation visible sur `/users/1/overview` est du code applicatif utilisateur. Un véritable gateway nécessiterait un composant dédié et sa configuration.

Sur Windows avec le driver Docker, l'IP interne Minikube peut ne pas être directement routable. Pour consulter l'application :

```powershell
.\Lab.ps1 -Action Open -Port 8090
```

Ouvrir `http://localhost:8090/users/1/overview`. Garder le terminal ouvert ; `Ctrl+C` arrête le port-forward. Le NodePort interne du profil est fixé à 30081. Le lanceur ne crée pas de LoadBalancer public.

Le cluster n'a qu'un nœud : les tests ne démontrent pas une tolérance à sa panne. L'état final comporte aussi un seul Pod produit : sa perte pourrait interrompre temporairement les routes qui en dépendent, même avec deux utilisateurs et deux commandes. Les succès HTTP mesurés sont des observations, pas une garantie absolue de disponibilité. Les événements sont temporaires et sont exportés avant l'arrêt. Une observabilité de production, un HPA, un stockage d'événements durable et des politiques réseau ne sont pas installés dans ce lab.

## Régénérer les manifestes

Après une nouvelle publication, récupérer le nouveau fichier `images.json` de l'artefact Actions, puis :

```powershell
python -m pip install -r requirements-tools.txt
python scripts/write_manifests.py --images images-publiees.json
```

Les fichiers produits sont du YAML lisible. Les tags peuvent changer lors d'une republication ; les digests enregistrés garantissent que le parcours livré utilise les images validées.

Références : [DNS Kubernetes](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/), [Actuator](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html), [GHCR et accès aux images](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).

## Résultats vérifiés le 13 décembre 2026

| Étape | Observation |
| --- | --- |
| Build | 8 tests unitaires réussis ; appels réseau Docker réels validés |
| Registry | 5 images versionnées publiées dans GHCR ; accès anonyme et digests vérifiés |
| Déploiement initial | 6 Pods prêts, 2 par service ; appels applicatifs et DNS vérifiés |
| Scaling produit | 2 → 4 → 1 ; UID utilisateur/commande et IP du Service produit inchangés |
| Auto-réparation | Nouveau nom/UID en 24.55 s ; 100 HTTP réussis, 0 erreurs observées |
| Bonne mise à jour | Version utilisateur 1.1 et statut gold vérifiés ; 208 HTTP réussis, 0 erreurs observées |
| Bug métier | /users renvoie réellement 500 malgré 2 Pods Ready et des probes UP |
| Variante défectueuse et rollback | 187 échecs HTTP attendus recensés ; retour vérifié à 1.0 en 48.51 s |
| État final | 2 utilisateurs, 1 produit, 2 commandes ; profil arrêté après les vérifications pour libérer la RAM |
