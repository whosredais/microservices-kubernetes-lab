param(
    [ValidateSet('Prepare','Start','Open','Status','Stop','CleanNamespace')]
    [string]$Action = 'Start',
    [string]$StateDir = (Join-Path $PSScriptRoot '.local'),
    [string]$MinikubePath = $env:MINIKUBE_EXE,
    [string]$KubectlPath = $env:KUBECTL_EXE,
    [string]$MinikubeHomePath = '',
    [int]$Port = 8090
)
$ErrorActionPreference = 'Stop'
if (-not $MinikubePath) { $MinikubePath = (Get-Command minikube -ErrorAction Stop).Source }
if (-not $KubectlPath) { $KubectlPath = (Get-Command kubectl -ErrorAction Stop).Source }
$MinikubePath = [System.IO.Path]::GetFullPath($MinikubePath)
$KubectlPath = [System.IO.Path]::GetFullPath($KubectlPath)
$env:Path = (Split-Path $KubectlPath -Parent) + [System.IO.Path]::PathSeparator + $env:Path
$StateDir = [System.IO.Path]::GetFullPath($StateDir)
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
if (-not $MinikubeHomePath) { $MinikubeHomePath = Join-Path $StateDir 'minikube-home' }
$env:MINIKUBE_HOME = [System.IO.Path]::GetFullPath($MinikubeHomePath)
$env:KUBECONFIG = Join-Path $StateDir 'kubeconfig'
$profileName = 'codex-micro-k8s'
$namespaceName = 'microservices-lab'
function Invoke-Kubectl {
    & $KubectlPath --kubeconfig $env:KUBECONFIG --context $profileName -n $namespaceName @args
    if ($LASTEXITCODE -ne 0) { throw 'La commande kubectl a echoue.' }
}
if ($Action -in @('Prepare','Start','Open')) {
    $profileState = & $MinikubePath status -p $profileName -o json 2>$null
    $profileReady = $false
    if ($LASTEXITCODE -eq 0) {
        $statusObject = $profileState | ConvertFrom-Json
        $profileReady = $statusObject.Host -eq 'Running' -and $statusObject.APIServer -eq 'Running'
    }
    if (-not $profileReady) {
        & $MinikubePath start -p $profileName --driver=docker --cpus=2 --memory=4096 --disk-size=8g --keep-context --embed-certs --kubernetes-version=v1.37.0
        if ($LASTEXITCODE -ne 0) { throw 'Demarrage de Minikube impossible.' }
    }
    if ($Action -eq 'Prepare') { return }
    $existingDeployment = Invoke-Kubectl get deployment user-service --ignore-not-found -o name
    if (-not $existingDeployment) {
        $manifestDir = Join-Path $PSScriptRoot 'k8s-manifests'
        foreach ($file in @('namespace.yaml','configmap.yaml','product-service.yaml','order-service.yaml','user-service.yaml','product-deployment.yaml','order-deployment.yaml','user-deployment.yaml','user-service-gateway.yaml')) {
            Invoke-Kubectl apply -f (Join-Path $manifestDir $file)
        }
    }
    foreach ($name in @('user-service','product-service','order-service')) {
        Invoke-Kubectl rollout status "deployment/$name" --timeout=330s
    }
    Invoke-Kubectl get 'deployments,pods,services'
    if ($Action -eq 'Open') {
        Write-Host "Ouvrir http://localhost:$Port/users/1/overview dans le navigateur. Ctrl+C arrete le transfert."
        Invoke-Kubectl port-forward service/user-service-gateway "${Port}:80" --address=127.0.0.1
    }
} elseif ($Action -eq 'Status') {
    & $MinikubePath status -p $profileName
    if ($LASTEXITCODE -eq 0) { Invoke-Kubectl get 'deployments,pods,services' }
} elseif ($Action -eq 'Stop') {
    & $MinikubePath stop -p $profileName
    if ($LASTEXITCODE -ne 0) { throw 'Arret de Minikube impossible.' }
} elseif ($Action -eq 'CleanNamespace') {
    $namespaceObject = Invoke-Kubectl get namespace $namespaceName -o json | ConvertFrom-Json
    if ($namespaceObject.metadata.labels.'app.kubernetes.io/part-of' -ne 'microservices-kubernetes-lab') {
        throw 'Le namespace ne porte pas le label du lab : nettoyage refuse.'
    }
    Invoke-Kubectl delete namespace $namespaceName --wait=true
}
