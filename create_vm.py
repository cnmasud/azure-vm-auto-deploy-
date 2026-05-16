import os
import sys
import random
import string
import time
import threading
import requests
from azure.identity import ClientSecretCredential
from azure.mgmt.resource import ResourceManagementClient, SubscriptionClient
from azure.mgmt.network import NetworkManagementClient
from azure.mgmt.compute import ComputeManagementClient


# ─── Auto-discovery helpers ──────────────────────────────────────────────────
def discover_tenant_id(username):
    """Discover Tenant ID from the username's email domain."""
    if "@" not in username:
        print("  [ERROR] Username must be an email (user@domain)")
        sys.exit(1)
    domain = username.split("@")[1]
    print(f"  [*] Discovering Tenant ID from domain '{domain}'...")
    url = f"https://login.microsoftonline.com/{domain}/.well-known/openid-configuration"
    resp = requests.get(url, timeout=10)
    if resp.status_code != 200:
        print(f"  [ERROR] Could not discover tenant for domain '{domain}'")
        sys.exit(1)
    # Extract tenant ID from authorization_endpoint
    auth_endpoint = resp.json().get("authorization_endpoint", "")
    # Format: https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/authorize
    tenant_id = auth_endpoint.split("/")[3]
    print(f"  [✓] Tenant ID: {tenant_id}")
    return tenant_id


def discover_subscription_id(credential):
    """List subscriptions and auto-select (or let user pick)."""
    print("  [*] Discovering Subscription ID...")
    sub_client = SubscriptionClient(credential)
    subs = list(sub_client.subscriptions.list())
    if not subs:
        print("  [ERROR] No subscriptions found for this Service Principal")
        sys.exit(1)
    if len(subs) == 1:
        sub = subs[0]
        print(f"  [✓] Subscription: {sub.display_name} ({sub.subscription_id})")
        return sub.subscription_id
    # Multiple subscriptions — let user choose
    print("  Found multiple subscriptions:")
    for i, sub in enumerate(subs):
        print(f"    [{i+1}] {sub.display_name} ({sub.subscription_id})")
    choice = int(input("  Select subscription number: ").strip()) - 1
    return subs[choice].subscription_id


def discover_resource_group(credential, subscription_id):
    """List existing resource groups and auto-select or let user pick."""
    print("  [*] Discovering Resource Groups...")
    resource_client = ResourceManagementClient(credential, subscription_id)
    rgs = list(resource_client.resource_groups.list())
    if not rgs:
        print("  [ERROR] No resource groups found. SP may lack permissions.")
        sys.exit(1)
    if len(rgs) == 1:
        rg = rgs[0]
        print(f"  [✓] Resource Group: {rg.name} (Location: {rg.location})")
        return rg.name, rg.location
    # Multiple RGs — let user choose
    print("  Found resource groups:")
    for i, rg in enumerate(rgs):
        print(f"    [{i+1}] {rg.name} ({rg.location})")
    choice = int(input("  Select resource group number: ").strip()) - 1
    return rgs[choice].name, rgs[choice].location


# ─── Configuration (collected at runtime) ────────────────────────────────────
def get_config():
    print("=" * 60)
    print("  Azure VM Auto-Deploy (Windows 11 Pro + RDP)")
    print("=" * 60)
    print()
    print("--- Azure Credentials ---")
    config = {}
    username = input("  IAM Username (email) : ").strip()
    config["CLIENT_ID"] = input("  Client ID            : ").strip()
    config["CLIENT_SECRET"] = input("  Client Secret        : ").strip()

    if not config["CLIENT_ID"] or not config["CLIENT_SECRET"]:
        print("\n[ERROR] Client ID and Client Secret are required")
        sys.exit(1)

    # Auto-discover Tenant ID
    config["TENANT_ID"] = discover_tenant_id(username)

    # Authenticate to discover Subscription ID
    credential = ClientSecretCredential(
        tenant_id=config["TENANT_ID"],
        client_id=config["CLIENT_ID"],
        client_secret=config["CLIENT_SECRET"]
    )
    config["SUBSCRIPTION_ID"] = discover_subscription_id(credential)

    # Auto-discover resource group
    config["RESOURCE_GROUP"], config["LOCATION"] = discover_resource_group(credential, config["SUBSCRIPTION_ID"])

    # Fixed credentials & auto settings
    config["ADMIN_USERNAME"] = "Mass"
    config["ADMIN_PASSWORD"] = "MassMassMass1"
    random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
    config["VM_NAME"] = f"win11-{random_suffix}"
    config["VM_SIZE"] = "Standard_D2s_v3"
    print(f"  [✓] VM Name: {config['VM_NAME']}")
    print(f"  [✓] Admin: {config['ADMIN_USERNAME']} / {config['ADMIN_PASSWORD']}")

    # Derived names
    config["VNET_NAME"] = f"{config['VM_NAME']}-vnet"
    config["SUBNET_NAME"] = f"{config['VM_NAME']}-subnet"
    config["IP_NAME"] = f"{config['VM_NAME']}-ip"
    config["NSG_NAME"] = f"{config['VM_NAME']}-nsg"
    config["NIC_NAME"] = f"{config['VM_NAME']}-nic"

    print()
    return config


def authenticate(config):
    print("[1/7] Authenticating with Azure...")
    credential = ClientSecretCredential(
        tenant_id=config["TENANT_ID"],
        client_id=config["CLIENT_ID"],
        client_secret=config["CLIENT_SECRET"]
    )
    resource_client = ResourceManagementClient(credential, config["SUBSCRIPTION_ID"])
    network_client = NetworkManagementClient(credential, config["SUBSCRIPTION_ID"])
    compute_client = ComputeManagementClient(credential, config["SUBSCRIPTION_ID"])
    print("      ✓ Authenticated successfully")
    return resource_client, network_client, compute_client


def create_resource_group(resource_client, config):
    print(f"[2/8] Creating Resource Group '{config['RESOURCE_GROUP']}' in {config['LOCATION']}...")
    resource_client.resource_groups.create_or_update(
        config["RESOURCE_GROUP"], {"location": config["LOCATION"]}
    )
    print("      ✓ Resource Group ready")


def create_vnet(network_client, config):
    print(f"[2/7] Creating Virtual Network '{config['VNET_NAME']}'...")
    poller = network_client.virtual_networks.begin_create_or_update(
        config["RESOURCE_GROUP"],
        config["VNET_NAME"],
        {
            "location": config["LOCATION"],
            "address_space": {"address_prefixes": ["10.0.0.0/16"]},
            "subnets": [{"name": config["SUBNET_NAME"], "address_prefix": "10.0.0.0/24"}],
        },
    )
    vnet = poller.result()
    print("      ✓ VNet created")
    return vnet.subnets[0].id


def create_public_ip(network_client, config):
    print(f"[3/7] Creating Public IP '{config['IP_NAME']}'...")
    poller = network_client.public_ip_addresses.begin_create_or_update(
        config["RESOURCE_GROUP"],
        config["IP_NAME"],
        {
            "location": config["LOCATION"],
            "sku": {"name": "Standard"},
            "public_ip_allocation_method": "Static",
        },
    )
    ip = poller.result()
    print(f"      ✓ Public IP allocated: {ip.ip_address}")
    return ip.ip_address, ip.id


def create_nsg(network_client, config):
    print(f"[4/7] Creating NSG '{config['NSG_NAME']}' with RDP rule...")
    poller = network_client.network_security_groups.begin_create_or_update(
        config["RESOURCE_GROUP"],
        config["NSG_NAME"],
        {
            "location": config["LOCATION"],
            "security_rules": [
                {
                    "name": "Allow-RDP",
                    "protocol": "Tcp",
                    "source_port_range": "*",
                    "destination_port_range": "3389",
                    "source_address_prefix": "*",
                    "destination_address_prefix": "*",
                    "access": "Allow",
                    "priority": 1000,
                    "direction": "Inbound",
                }
            ],
        },
    )
    nsg = poller.result()
    print("      ✓ NSG created with RDP inbound rule")
    return nsg.id


def create_nic(network_client, subnet_id, public_ip_id, nsg_id, config):
    print(f"[5/7] Creating NIC '{config['NIC_NAME']}'...")
    poller = network_client.network_interfaces.begin_create_or_update(
        config["RESOURCE_GROUP"],
        config["NIC_NAME"],
        {
            "location": config["LOCATION"],
            "network_security_group": {"id": nsg_id},
            "ip_configurations": [
                {
                    "name": "default",
                    "subnet": {"id": subnet_id},
                    "public_ip_address": {"id": public_ip_id},
                }
            ],
        },
    )
    nic = poller.result()
    print("      ✓ NIC created")
    return nic.id


def find_windows11_sku(compute_client, location):
    """Find an available Windows 11 Pro SKU in the given region."""
    print("      [*] Finding available Windows 11 Pro image...")
    try:
        skus = compute_client.virtual_machine_images.list_skus(
            location, "MicrosoftWindowsDesktop", "windows-11"
        )
        # Prefer 'pro' SKUs, pick the latest available
        pro_skus = [s.name for s in skus if "pro" in s.name and "entn" not in s.name]
        if pro_skus:
            sku = pro_skus[-1]  # Latest pro SKU
            print(f"      [✓] Using image SKU: {sku}")
            return sku
    except Exception:
        pass
    # Fallback: try Windows Server if Windows 11 not available
    print("      [!] Windows 11 Pro not found, trying Windows Server 2022...")
    return None


def create_vm(compute_client, nic_id, config):
    print(f"[6/7] Creating VM '{config['VM_NAME']}' (Size: {config['VM_SIZE']}, OS: Windows 11 Pro)...")
    print("      This may take several minutes...")

    # Auto-detect available image
    sku = find_windows11_sku(compute_client, config["LOCATION"])
    if sku:
        publisher = "MicrosoftWindowsDesktop"
        offer = "windows-11"
    else:
        # Fallback to Windows Server 2022
        publisher = "MicrosoftWindowsServer"
        offer = "WindowsServer"
        sku = "2022-datacenter-g2"

    poller = compute_client.virtual_machines.begin_create_or_update(
        config["RESOURCE_GROUP"],
        config["VM_NAME"],
        {
            "location": config["LOCATION"],
            "hardware_profile": {"vm_size": config["VM_SIZE"]},
            "storage_profile": {
                "image_reference": {
                    "publisher": publisher,
                    "offer": offer,
                    "sku": sku,
                    "version": "latest",
                },
                "os_disk": {
                    "create_option": "FromImage",
                    "managed_disk": {"storage_account_type": "Standard_LRS"},
                },
            },
            "os_profile": {
                "computer_name": config["VM_NAME"],
                "admin_username": config["ADMIN_USERNAME"],
                "admin_password": config["ADMIN_PASSWORD"],
            },
            "network_profile": {
                "network_interfaces": [{"id": nic_id}]
            },
        },
    )

    # Progress spinner while waiting
    stop_spinner = threading.Event()
    start_time = time.time()

    def spinner():
        chars = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"
        i = 0
        while not stop_spinner.is_set():
            elapsed = int(time.time() - start_time)
            mins, secs = divmod(elapsed, 60)
            sys.stdout.write(f"\r      {chars[i % len(chars)]} Deploying VM... [{mins:02d}:{secs:02d}]")
            sys.stdout.flush()
            i += 1
            time.sleep(0.2)

    t = threading.Thread(target=spinner, daemon=True)
    t.start()
    poller.result()
    stop_spinner.set()
    t.join()
    elapsed = int(time.time() - start_time)
    mins, secs = divmod(elapsed, 60)
    print(f"\r      ✓ VM deployed successfully! (took {mins:02d}:{secs:02d})          ")


def generate_rdp_file(ip_address, config):
    print("[7/7] Generating RDP file and launching connection...")
    rdp_content = (
        f"full address:s:{ip_address}:3389\n"
        f"username:s:{config['ADMIN_USERNAME']}\n"
        "prompt for credentials:i:0\n"
        "administrative session:i:1\n"
    )
    rdp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{config['VM_NAME']}.rdp")
    with open(rdp_path, "w") as f:
        f.write(rdp_content)
    print(f"      ✓ RDP file saved: {rdp_path}")
    os.startfile(rdp_path)
    print("      ✓ RDP connection launched!")


def main():
    config = get_config()

    resource_client, network_client, compute_client = authenticate(config)
    subnet_id = create_vnet(network_client, config)
    ip_address, ip_id = create_public_ip(network_client, config)
    nsg_id = create_nsg(network_client, config)
    nic_id = create_nic(network_client, subnet_id, ip_id, nsg_id, config)
    create_vm(compute_client, nic_id, config)

    print()
    print("=" * 60)
    print("  VM CONNECTION DETAILS")
    print("=" * 60)
    print(f"  IP Address : {ip_address}")
    print(f"  Username   : {config['ADMIN_USERNAME']}")
    print(f"  Password   : {config['ADMIN_PASSWORD']}")
    print("=" * 60)
    print()

    generate_rdp_file(ip_address, config)


if __name__ == "__main__":
    main()
