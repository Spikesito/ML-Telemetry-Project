# Frontend Streamlit - Deploiement AWS EC2

## Architecture

Application Streamlit deployee sur une instance EC2 (m7i-flex.large) dans la region eu-west-3 (Paris).
L'app se connecte a :
- **Ollama Cloud** pour le LLM : `https://api.ollama.com` (modeles cloud, ex: GPT OSS 120B)
- **MCP Server** (Cloud Run) pour les outils MLOps : `https://mcp-server-583636252325.europe-west1.run.app/mcp`

```
Utilisateur  -->  Streamlit (EC2:8501)  -->  Ollama Cloud API
                                        -->  MCP Server (Cloud Run)
```

## Prerequis

- AWS CLI installe et configure
- Un key pair AWS (fichier `.pem`)

## Fonctionnalites

- Login utilisateur
- Connexion a Ollama Cloud via API key
- Selection du modele Ollama Cloud disponible
- Chat avec le LLM
- Appel automatique des outils MCP (predict_lap_time, train_model, etc.)

---

## Etapes de deploiement completes

### 1. Configuration AWS CLI

```bash
aws configure
```

Valeurs saisies :
- **AWS Access Key ID** : `<votre_access_key>`
- **AWS Secret Access Key** : `<votre_secret_key>`
- **Default region name** : `eu-west-3`
- **Default output format** : `json`

Verification de la connexion :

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

Resultat : `ami-092c64119783c2f31` (al2023-ami-2023.10.20260202.2-kernel-6.12-x86_64)

### 3. Verification du VPC par defaut

```bash
aws ec2 describe-vpcs \
  --region eu-west-3 \
  --filters "Name=is-default,Values=true" \
  --query "Vpcs[0].VpcId" \
  --output text
```

Resultat : `vpc-0356bf10a455a1943`

### 4. Creation du Security Group

```bash
aws ec2 create-security-group \
  --group-name streamlit-sg \
  --description "Security group for Streamlit app" \
  --vpc-id vpc-0356bf10a455a1943 \
  --region eu-west-3
```

Resultat : `sg-0c6bcc35760146da0`

### 5. Ouverture des ports (regles ingress)

Port 22 (SSH) :

```bash
aws ec2 authorize-security-group-ingress \
  --group-id sg-0c6bcc35760146da0 \
  --protocol tcp \
  --port 22 \
  --cidr 0.0.0.0/0 \
  --region eu-west-3
```

Port 8501 (Streamlit) :

```bash
aws ec2 authorize-security-group-ingress \
  --group-id sg-0c6bcc35760146da0 \
  --protocol tcp \
  --port 8501 \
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
  --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=streamlit-moto}]' \
  --user-data '#!/bin/bash
yum update -y
yum install -y docker
systemctl start docker
systemctl enable docker
usermod -aG docker ec2-user'
```

Resultat : Instance `i-0ae2863e6be993a0c`

### 7. Attente et recuperation de l'IP publique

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

Resultat : `35.181.168.150  running`

### 8. Deploiement du conteneur Streamlit

Copier les fichiers sur l'instance :

```bash
scp -i ynov.pem Dockerfile app.py ec2-user@35.181.168.150:~
```

Build et lancement du conteneur :

```bash
ssh -i ynov.pem ec2-user@35.181.168.150 \
  "sudo docker build -t streamlit-moto -f Dockerfile . && \
   sudo docker run -d --name streamlit-moto \
     -p 8501:8501 \
     --restart unless-stopped \
     streamlit-moto"
```

## Acces

- **Streamlit** : http://35.181.168.150:8501
- **SSH** : `ssh -i ynov.pem ec2-user@35.181.168.150`
- **Login** : admin / admin

## Ressources AWS creees

| Ressource | Valeur |
|-----------|--------|
| Instance EC2 | `i-0ae2863e6be993a0c` (m7i-flex.large, Amazon Linux 2023) |
| Security Group | `sg-0c6bcc35760146da0` (ports 22, 8501) |
| Key Pair | `ynov` |
| Region | `eu-west-3` (Paris) |
| IP publique | `35.181.168.150` |

## Commandes utiles

```bash
# Voir les logs du conteneur
ssh -i ynov.pem ec2-user@35.181.168.150 "sudo docker logs streamlit-moto --tail 50"

# Redemarrer le conteneur
ssh -i ynov.pem ec2-user@35.181.168.150 "sudo docker restart streamlit-moto"

# Arreter l'instance (pour economiser les couts)
aws ec2 stop-instances --instance-ids i-0ae2863e6be993a0c --region eu-west-3

# Relancer l'instance
aws ec2 start-instances --instance-ids i-0ae2863e6be993a0c --region eu-west-3

# Supprimer l'instance
aws ec2 terminate-instances --instance-ids i-0ae2863e6be993a0c --region eu-west-3
```
