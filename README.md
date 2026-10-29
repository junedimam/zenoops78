# ZenoOps

**End-to-end multi-environment GitOps and DevSecOps platform** automating security scanning, container builds, Kubernetes delivery (`dev`, `stage`, `prod`), and cluster observability across AWS EKS and local Kind environments.

---

## System Architecture

```mermaid
flowchart TD
    Dev([Developer Push to GitHub]) --> CI

    subgraph CI [GitHub Actions & SonarQube CI Pipeline]
        direction TB
        Kust[Kustomize Overlay Validation<br/>dev / stage / prod] --> Scan
        Checkov[Checkov IaC Security Scan<br/>Terraform VPC & EKS] --> Scan
        Sonar[SonarQube Cloud Analysis<br/>Code & Dependency Quality Gate] --> Scan
        Scan[Multi-Stage Docker Build<br/>Non-Root Runtime] --> Trivy[Trivy Vulnerability Gate<br/>Critical CVE Block]
        Trivy --> GHCR[(GitHub Container Registry<br/>ghcr.io/junedimam/zenoops78)]
    end

    GHCR --> Argo

    subgraph Infra [Kubernetes Infrastructure]
        direction LR
        AWS[AWS EKS Spot Cluster<br/>Modular Terraform VPC + EKS]
        Kind[Local Kind Cluster<br/>Multi-Port NodePort Mapping]
    end

    Infra --- Argo

    subgraph Argo [Argo CD GitOps Controller]
        direction TB
        DevEnv[zenoops-dev<br/>Auto-Sync • 1 Replica • Port 8081]
        StageEnv[zenoops-stage<br/>Auto-Sync • 2 Replicas • Port 8082]
        ProdEnv[zenoops-prod<br/>Manual Approval • 3 Replicas • Port 8080]
    end

    Argo --> Obs

    subgraph Obs [Observability & Alerting Stack]
        direction LR
        Prom[Prometheus<br/>Cluster & Pod Metrics] --> Alert[Alertmanager<br/>CrashLoop & Memory Rules]
        Prom --> Graf[Grafana Dashboards<br/>Real-Time Resource Telemetry]
    end
```

---

## Repository Structure

```text
zenoops78/
├── application/
│   ├── app.py                  # FastAPI application
│   ├── dockerfile              # Multi-stage container build
│   └── requirements.txt        # Python dependencies
├── argocd/
│   ├── dev-app.yaml            # Development application
│   ├── stage-app.yaml          # Staging application
│   └── prod-app.yaml           # Production application
├── k8s/
│   ├── base/
│   │   ├── deployment.yaml
│   │   ├── kustomization.yaml
│   │   └── service.yaml
│   └── overlays/
│       ├── dev/                # 1 replica • port 30081
│       ├── stage/              # 2 replicas • port 30082
│       └── prod/               # 3 replicas • manual sync
├── terraform/
│   ├── main.tf                 # AWS VPC and EKS resources
│   └── variables.tf
├── monitoring/
│   └── prometheus-rules.yaml   # Alerting rules
└── .github/
    └── workflows/
        └── ci.yml              # CI and DevSecOps pipeline
```

---

## Tech Stack

* **Application:** Python (FastAPI, Uvicorn)
* **Containerization:** Docker (Multi-stage build, pinned binary wheels, non-root `appuser`)
* **Infrastructure as Code:** Terraform (Modular AWS VPC & EKS with Spot Node Groups)
* **CI & DevSecOps:** GitHub Actions, SonarQube Cloud, Kustomize, Checkov, Trivy, GHCR
* **Continuous Delivery:** Argo CD (GitOps pull-based multi-environment promotion)
* **Observability:** Prometheus, Grafana, Alertmanager

---

## Environment Configuration

| Environment | Namespace | Replicas | Sync Policy | NodePort | Local Access URL |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Development** | `dev` | 1 | Automated (Self-Heal) | `30081` | `http://localhost:8081` |
| **Staging** | `stage` | 2 | Automated (Self-Heal) | `30082` | `http://localhost:8082` |
| **Production** | `prod` | 3 | Manual Approval Gate | `30080` | `http://localhost:8080` |

---

## Local Deployment Guide

### 1. Prerequisites
Ensure the following CLI tools are installed locally:
* Docker
* `kind`
* `kubectl`
* `helm`

### 2. Provision Local Multi-Port Kubernetes Cluster
Create a `kind-config.yaml` file in your project root to expose ports `8080`, `8081`, and `8082` from the cluster to your local machine:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
    extraPortMappings:
      - containerPort: 30081
        hostPort: 8081
        protocol: TCP
      - containerPort: 30082
        hostPort: 8082
        protocol: TCP
      - containerPort: 30080
        hostPort: 8080
        protocol: TCP
```

Provision the cluster using the configuration file:

```bash
kind create cluster --name zenoops --config kind-config.yaml
```

### 3. Install Argo CD & Deploy Environments
*(Ensure the `zenoops78` container package visibility in GitHub Packages is set to **Public** before syncing.)*

```bash
kubectl create namespace argocd
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl wait --for=condition=available --timeout=300s deployment/argocd-server -n argocd

kubectl apply -f argocd/
```

Retrieve the initial Argo CD `admin` password and forward the UI port:

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d; echo
kubectl port-forward svc/argocd-server -n argocd 8443:443
```

* **Argo CD Dashboard:** `https://localhost:8443` (Username: `admin`)
* Trigger a manual **Sync** on the `prod` application inside the Argo CD UI to promote the release to production.

### 4. Deploy Observability Stack (Prometheus & Grafana)

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace

kubectl wait --for=condition=available --timeout=300s deployment/monitoring-grafana -n monitoring
kubectl apply -f monitoring/prometheus-rules.yaml
```

Retrieve the Grafana `admin` password and forward the UI port:

```bash
kubectl get secret --namespace monitoring monitoring-grafana -o jsonpath="{.data.admin-password}" | base64 --decode; echo
kubectl port-forward svc/monitoring-grafana -n monitoring 3000:80
```

* **Grafana Dashboard:** `http://localhost:3000` (Username: `admin`)

### 5. Cleanup

```bash
kind delete cluster --name zenoops
```

---

## Cloud Infrastructure (AWS EKS)

Production cloud infrastructure definitions are maintained under `terraform/` using modular AWS VPC and EKS configurations with Spot node groups for cost optimization:

```bash
cd terraform
terraform init
terraform validate
terraform plan
```

---

## Key Engineering Highlights

* **Zero-Trust Container Security:** Multi-stage Docker build enforces binary-only locked dependencies (`--only-binary :all:`), strips build dependencies, and executes the FastAPI server under a restricted non-root UID (`appuser`), verified via Trivy critical vulnerability gates and SonarQube Cloud in CI.
* **Shift-Left Governance:** Pull requests validate all three Kustomize overlays (`kubectl kustomize`) and run Checkov static analysis against Terraform AWS VPC/EKS modules before allowing merges.
* **Controlled Production Promotion:** Non-production namespaces (`dev`, `stage`) reconcile automatically via Argo CD self-heal, while `prod` enforces a manual sync approval gate and higher resource quotas.
