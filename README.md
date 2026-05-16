# Azure VM Auto-Deploy + RDP

> One command to spin up a Windows 11 Pro VM on Azure and instantly connect via RDP.

![Python](https://img.shields.io/badge/Python-3.9+-blue?logo=python&logoColor=white)
![Azure](https://img.shields.io/badge/Azure-VM-0078D4?logo=microsoftazure&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

## Features

- **3-input setup** — only needs IAM Username, Client ID, and Client Secret
- **Auto-discovers** Tenant ID, Subscription ID, and Resource Group
- **Auto-detects** the latest available Windows 11 Pro image SKU
- **Random VM names** to avoid conflicts on repeated runs
- **Live progress spinner** with elapsed time during deployment
- **Auto-launches RDP** connection when VM is ready

## Quick Start

### 1. Clone & Install

```bash
git clone https://github.com/cnmasud/azure-vm-auto-deploy-.git
cd azure-vm-auto-deploy-
pip install -r requirements.txt
```

### 2. Run

```bash
python create_vm.py
```

### 3. Enter your credentials when prompted

```
--- Azure Credentials ---
  IAM Username (email) : user@yourdomain.onmicrosoft.com
  Client ID            : xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
  Client Secret        : xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

That's it. The script handles everything else automatically.

## How It Works

```
┌─────────────────────────────────────────────────────┐
│  INPUT: IAM Username, Client ID, Client Secret      │
└──────────────────────┬──────────────────────────────┘
                       │
          ┌────────────▼────────────┐
          │  Auto-discover:         │
          │  • Tenant ID            │
          │  • Subscription ID      │
          │  • Resource Group       │
          │  • Windows 11 SKU       │
          └────────────┬────────────┘
                       │
          ┌────────────▼────────────┐
          │  Provision:             │
          │  • Virtual Network      │
          │  • Public IP (Static)   │
          │  • NSG (RDP port 3389)  │
          │  • Network Interface    │
          │  • Windows 11 Pro VM    │
          └────────────┬────────────┘
                       │
          ┌────────────▼────────────┐
          │  OUTPUT:                │
          │  • IP Address           │
          │  • Username: Mass       │
          │  • Password             │
          │  • Auto-open .rdp file  │
          └─────────────────────────┘
```

## VM Defaults

| Setting | Value |
|---------|-------|
| OS | Windows 11 Pro (latest available SKU) |
| Size | `Standard_D2s_v3` (2 vCPU, 8 GB RAM) |
| Region | Auto (from existing Resource Group) |
| Username | `Mass` |
| Password | `MassMassMass1` |
| Public IP | Static |
| RDP Port | 3389 (open) |

## Requirements

- **Python 3.9+**
- **Azure Service Principal** with access to an existing Resource Group
- **Windows OS** (for auto-launching `.rdp` files)

## Dependencies

```
azure-identity
azure-mgmt-compute
azure-mgmt-network
azure-mgmt-resource
python-dotenv
```

Install all with:

```bash
pip install -r requirements.txt
```

## Project Structure

```
AzureRDP/
├── create_vm.py       # Main automation script
├── requirements.txt   # Python dependencies
├── .gitignore         # Ignores .env, .rdp, __pycache__
└── README.md          # This file
```

## Example Output

```
============================================================
  Azure VM Auto-Deploy (Windows 11 Pro + RDP)
============================================================

--- Azure Credentials ---
  IAM Username (email) : user@domain.onmicrosoft.com
  Client ID            : 67ea5000-7a8c-xxxx-xxxx-xxxxxxxxxxxx
  Client Secret        : rgr8Q~xxxxxxxxxxxxxxxxxxxxxxxxxxxxx
  [✓] Tenant ID: 30fe8ff1-xxxx-xxxx-xxxx-xxxxxxxxxxxx
  [✓] Subscription: MySubscription (a2b28c85-xxxx-xxxx-xxxx-xxxxxxxxxxxx)
  [✓] Resource Group: my-resource-group (Location: eastus)
  [✓] VM Name: win11-a3x9kf
  [✓] Admin: Mass / MassMassMass1

[1/7] Authenticating with Azure...
      ✓ Authenticated successfully
[2/7] Creating Virtual Network...
      ✓ VNet created
[3/7] Creating Public IP...
      ✓ Public IP allocated: 20.xx.xx.xx
[4/7] Creating NSG with RDP rule...
      ✓ NSG created
[5/7] Creating NIC...
      ✓ NIC created
[6/7] Creating VM (Standard_D2s_v3, Windows 11 Pro)...
      ⠹ Deploying VM... [02:34]
      ✓ VM deployed successfully! (took 03:12)

============================================================
  VM CONNECTION DETAILS
============================================================
  IP Address : 20.xx.xx.xx
  Username   : Mass
  Password   : MassMassMass1
============================================================

[7/7] Generating RDP file and launching connection...
      ✓ RDP connection launched!
```

## License

MIT
