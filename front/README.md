# Open WebUI - Déploiement AWS EC2

## Architecture

Open WebUI est déployé sur une instance EC2 (m7i-flex.large) dans la région eu-west-3 (Paris), via un conteneur Docker utilisant l'image officielle `ghcr.io/open-webui/open-webui:main`.

## Prérequis

- AWS CLI installé
- Un key pair AWS (fichier `.pem`)

## Variable d'environnement

| Variable | Description |
|----------|-------------|
| `WEBUI_SECRET_KEY` | Clé secrète pour l'authentification WebUI |

---

## Étapes de déploiement complètes

### 1. Configuration AWS CLI

```bash
aws configure
```

Valeurs saisies :
- **AWS Access Key ID** : `<votre_access_key>`
- **AWS Secret Access Key** : `<votre_secret_key>`
- **Default region name** : `eu-west-3`
- **Default output format** : `json`

Vérification de la connexion :

```bash
aws sts get-caller-identity
```

### 2. Recherche de l'AMI Amazon Linux 2023

```bash
aws ec2 describe-images \
  --region eu-west-3 \
  --owners amazon \
  --filters "Name=name,Values=al2023-ami-2023*-x86_64" "Name=state,Values=available" \
  --query "Images | sort_by(@, &CreationDate) | [-1].[ImageId,Name]" \
  --output text
```

Résultat : `ami-092c64119783c2f31` (al2023-ami-2023.10.20260202.2-kernel-6.12-x86_64)

### 3. Vérification du VPC par défaut

```bash
aws ec2 describe-vpcs \
  --region eu-west-3 \
  --filters "Name=is-default,Values=true" \
  --query "Vpcs[0].VpcId" \
  --output text
```

Résultat : `vpc-0356bf10a455a1943`

### 4. Création du Security Group

```bash
aws ec2 create-security-group \
  --group-name openwebui-sg \
  --description "Security group for Open WebUI" \
  --vpc-id vpc-0356bf10a455a1943 \
  --region eu-west-3
```

Résultat : `sg-0c6bcc35760146da0`

### 5. Ouverture des ports (règles ingress)

Port 22 (SSH) :

```bash
aws ec2 authorize-security-group-ingress \
  --group-id sg-0c6bcc35760146da0 \
  --protocol tcp \
  --port 22 \
  --cidr 0.0.0.0/0 \
  --region eu-west-3
```

Port 8080 (Open WebUI) :

```bash
aws ec2 authorize-security-group-ingress \
  --group-id sg-0c6bcc35760146da0 \
  --protocol tcp \
  --port 8080 \
  --cidr 0.0.0.0/0 \
  --region eu-west-3
```

### 6. Lancement de l'instance EC2

```bash
aws ec2 run-instances \
  --image-id ami-092c64119783c2f31 \
  --instance-type m7i-flex.large \
  --key-name ynov \
  --security-group-ids sg-0c6bcc35760146da0 \
  --region eu-west-3 \
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=openwebui-server}]' \
  --user-data '#!/bin/bash
yum update -y
yum install -y docker
systemctl start docker
systemctl enable docker
usermod -aG docker ec2-user
docker run -d --name open-webui \
  -p 8080:8080 \
  -e WEBUI_SECRET_KEY=super-secret-key-123 \
  -v open-webui-data:/app/backend/data \
  --restart unless-stopped \
  ghcr.io/open-webui/open-webui:main'
```

Résultat : Instance `i-0ae2863e6be993a0c`

### 7. Attente et récupération de l'IP publique

```bash
aws ec2 wait instance-running \
  --instance-ids i-0ae2863e6be993a0c \
  --region eu-west-3

aws ec2 describe-instances \
  --instance-ids i-0ae2863e6be993a0c \
  --region eu-west-3 \
  --query "Reservations[0].Instances[0].[PublicIpAddress,State.Name]" \
  --output text
```

Résultat : `35.181.168.150  running`


## Accès

- **Open WebUI** : http://35.181.168.150:8080
- **SSH** : `ssh -i ynov.pem ec2-user@35.181.168.150`

## Ressources AWS créées

| Ressource | Valeur |
|-----------|--------|
| Instance EC2 | `i-0ae2863e6be993a0c` (m7i-flex.large, Amazon Linux 2023) |
| Security Group | `sg-0c6bcc35760146da0` (openwebui-sg) |
| Key Pair | `ynov` |
| Région | `eu-west-3` (Paris) |
| IP publique | `35.181.168.150` |

## Commandes utiles

```bash
# Voir les logs du conteneur
ssh -i ynov.pem ec2-user@35.181.168.150 "sudo docker logs open-webui --tail 50"

# Redémarrer le conteneur
ssh -i ynov.pem ec2-user@35.181.168.150 "sudo docker restart open-webui"

# Arrêter l'instance (pour économiser les coûts)
aws ec2 stop-instances --instance-ids i-0ae2863e6be993a0c --region eu-west-3

# Relancer l'instance
aws ec2 start-instances --instance-ids i-0ae2863e6be993a0c --region eu-west-3

# Supprimer l'instance
aws ec2 terminate-instances --instance-ids i-0ae2863e6be993a0c --region eu-west-3
```
