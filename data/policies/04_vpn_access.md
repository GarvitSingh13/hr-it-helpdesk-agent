# VPN Access Policy

## Purpose and Scope
The AcmeCorp Corporate VPN (WireGuard-based client) is mandatory whenever accessing internal engineering repositories, production dashboards, staging databases, or HR/Finance portals from outside an AcmeCorp office network.

## Requesting VPN Access
New employees receive VPN provisioning automatically during IT onboarding. Contractors or interns requiring VPN access must have their sponsoring manager submit an **IT ticket** specifying the required network groups and duration.

## How to Reset Your VPN Password
AcmeCorp VPN authentication is integrated directly with **Corporate SSO**. There is no separate standalone VPN password. To reset your VPN password:
1. Open the **AcmeCorp Identity Portal** (`sso.acmecorp.example`) and select **Reset SSO Password**.
2. Complete MFA verification using your YubiKey or authenticator app.
3. Once your SSO password is updated, reopen the WireGuard VPN client and re-authenticate with the new password within 5 minutes.
If your SSO account is locked or MFA is unavailable, open an **IT Helpdesk ticket** for manual credential reset by IT Operations.

## VPN Usage Rules
Split-tunneling is disabled for production environments. Sharing VPN configuration files or private keys with anyone is strictly prohibited and triggers automatic certificate revocation.
