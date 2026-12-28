# Optional lab · Put HoloLab on Azure

**Goal** Open a working HTTPS demo from another device and prove that it requires a password. Run this lab only after the app works locally. These instructions have been checked against Microsoft's documentation. No cloud resources were created or tested for you.

**Cost** Azure can charge for the [registry and build](https://azure.microsoft.com/en-us/pricing/details/container-registry/) and [Container Apps usage](https://azure.microsoft.com/en-us/pricing/details/container-apps/). The registry can incur charges even with zero running replicas. Delete the demo group in step 5, including after a failed build.

**Scope** Use the bundled examples only. Everyone with the password shares one workspace. The app runs at most one replica and can scale to zero. Its [temporary storage](https://learn.microsoft.com/en-us/azure/container-apps/storage-mounts) can disappear on restart. Leave the optional language model off. Keep private papers and real experimental data on your own machine.

## 1. Start in your browser

Use a personal Azure subscription where you can create resources, register providers and assign the AcrPull role. Open [Azure Cloud Shell](https://shell.azure.com/) in **Bash**. An ephemeral session is fine. Use **Manage files → Upload** to [upload](https://learn.microsoft.com/en-us/azure/cloud-shell/use-the-shell-window) the original, clean `HoloLab.zip`. No local Docker installation is needed.

Run each block in the same session. Stop on any error. Check the subscription name before proceeding.

```bash
az account show --query name -o tsv
```

```bash
WORK=$(mktemp -d)
python3 -m zipfile -e "$HOME/HoloLab.zip" "$WORK"
cd "$WORK/HoloLab" && ls Dockerfile
az extension add --name containerapp --upgrade
for provider in Microsoft.App Microsoft.ContainerRegistry Microsoft.ManagedIdentity Microsoft.OperationalInsights
do
  az provider register --namespace "$provider" --wait
done
```

## 2. Build in Azure

Save the group name printed below for cleanup. The last command sends the current directory to [Azure Container Registry](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-quickstart-task-cli). Check that you are inside the clean HoloLab folder.

```bash
SUFFIX=$(openssl rand -hex 5)
RG="hololab-demo-$SUFFIX"
REG="hololab$SUFFIX"
REGION=canadacentral
echo "$RG"
az group create -n "$RG" -l "$REGION" -o none
az acr create -g "$RG" -n "$REG" --sku Basic --role-assignment-mode rbac -o none
SERVER=$(az acr show -n "$REG" --query loginServer -o tsv)
az acr build -r "$REG" -t hololab:v1 --platform linux/amd64 .
```

## 3. Start one password-protected app

The [managed identity](https://learn.microsoft.com/en-us/azure/container-apps/managed-identity-image-pull) lets Azure pull the private image. The CLI attempts to grant it AcrPull. Wait for each command to finish.

```bash
IDENTITY=$(az identity create -g "$RG" -n holo-reader --query id -o tsv)
az containerapp env create -g "$RG" -n holo-env -l "$REGION" --logs-destination none -o none
```

Use a password manager to generate and save a unique **40-character random alphanumeric password** for username `demo`. Run the next line alone, paste the password into the hidden prompt and press Enter.

```bash
read -rs -p 'Demo password: ' TOKEN
```

The app reads an [Azure secret](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets). Keep the password out of source files, screenshots and command history.

```bash
if [[ "$TOKEN" =~ ^[a-zA-Z0-9]{40}$ ]]; then
  az containerapp create -g "$RG" -n hololab --environment holo-env \
    --image "$SERVER/hololab:v1" --registry-server "$SERVER" \
    --user-assigned "$IDENTITY" --registry-identity "$IDENTITY" \
    --ingress external --target-port 8000 --cpu 0.5 --memory 1.0Gi \
    --min-replicas 0 --max-replicas 1 \
    --secrets "demo-token=$TOKEN" --env-vars HOLO_TOKEN=secretref:demo-token -o none
else
  echo "Check the password format and repeat step 3 from the hidden prompt."
fi
unset TOKEN
```

## 4. Prove it works

Wait for the first startup. The three checks should print **200, 401, 200**. For the last check, enter the saved password when prompted.

```bash
HOST=$(az containerapp show -g "$RG" -n hololab --query properties.configuration.ingress.fqdn -o tsv)
echo "https://$HOST"
curl -sS -o /dev/null -w '%{http_code}\n' "https://$HOST/health"
curl -sS -o /dev/null -w '%{http_code}\n' "https://$HOST/"
curl -sS -o /dev/null -w '%{http_code}\n' -u demo "https://$HOST/"
```

If the unauthenticated home page returns 200, delete the demo immediately and check the token configuration locally. After all checks pass, open the printed HTTPS address, sign in and run a synthetic comparison. Save a screenshot of the results and record the three status codes for your project notes.

## 5. Clean up

Inspect the listing. Continue only if the group contains just this demo. Deleting the group removes **everything in it**. If your session expired, find the exact saved group name in the Azure portal under **Resource groups** and delete it there.

```bash
az resource list -g "$RG" -o table
```

```bash
az group delete -n "$RG"
az group exists -n "$RG"
```

Confirm deletion when prompted. The final command should print `false`.
