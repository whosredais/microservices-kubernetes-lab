# Microservices Spring Boot sur Kubernetes

Projet de Mohamed Reda Boujir : trois applications Spring Boot indépendantes, avec des appels HTTP réels, des images versionnées, des Services Kubernetes et des tests de résilience.

- `user-service`, port 8081 : `/users`, `/users/1/overview`, `/meta`.
- `product-service`, port 8082 : `/products`, `/products/101`, `/meta`.
- `order-service`, port 8083 : `/orders`, `/orders/1001/details`, `/meta`.
- Santé : `/health`, `/actuator/health/liveness` et `/actuator/health/readiness`.

`user-service` construit un aperçu en appelant les services produit et commande. Les détails d'une commande appellent les services utilisateur et produit. Les données d'exemple sont immuables et en mémoire ; aucune base ni aucun secret applicatif n'est nécessaire.

Construire et tester : `./mvnw clean verify` (Windows : `.\mvnw.cmd clean verify`). Le workflow GitHub Actions construit les images, teste les appels sur un réseau Docker et publie dans GHCR avec son token temporaire. Les images d'un même package portent les tags `user-1.0`, `product-1.0`, `order-1.0`, `user-1.1` et `user-1.1-broken`.

La version utilisateur 1.1 ajoute le statut de fidélité `gold` à Alice. La variante `broken` simule un HTTP 500 sur `/users`, avec des probes de processus toujours vertes : cela illustre la nécessité d'un contrôle métier et d'un rollback explicite. Les résultats Kubernetes, les manifestes et les instructions de reproduction seront ajoutés après exécution du lab.
