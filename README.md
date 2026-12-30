# Design and Implementation of a Zero Trust Architecture for a Small Enterprise Network(prototype)

## Project Overview

This project presents the design and implementation of a prototype Zero Trust Architecture (ZTA) for a simulated small enterprise network.

The prototype demonstrates selected Zero Trust principles through identity-based authentication, role-based access control, network segmentation, least-privilege access, session management, and security event monitoring.

The implementation combines Keycloak, Flask, SQLite, Linux network namespaces, and nftables to demonstrate how access can be restricted at both the application and network layers.

## Objectives

- Implement centralized identity authentication using Keycloak and OpenID Connect.
- Enforce role-based authorization for employee and administrator accounts.
- Apply network segmentation and default-deny firewall policies.
- Record authentication and access-control events.
- Demonstrate restricted access through controlled network and application tests.
- Automate deployment and cleanup of the simulated network environment.

## Technology Stack

| Component               | Technology                      |
|-------------------------|---------------------------------|
| Identity provider       | Keycloak                        |
| Authentication protocol | OpenID Connect                  |
| Web application         | Python Flask                    |
| Authorization           | Flask role-based access control |
| Event storage           | SQLite                          |
| Audit export            | JSON Lines (JSONL)              |
| Network isolation       | Linux network namespaces        |
| Firewall                | nftables                        |
| Packet analysis         | Wireshark / TShark              |
| Automation              | Bash                            |

## Architecture and Implementation

### 1. Identity and Authentication

Keycloak provides centralized identity management and authenticates users through OpenID Connect.

The Flask application integrates with Keycloak using Authlib to establish authenticated application sessions.

### 2. Role-Based Access Control

The application distinguishes between employee and administrator roles.

- Employees can access the protected employee resource.
- Administrators can access the management dashboard.
- Unauthorized requests are denied and recorded.

### 3. Network Segmentation

Linux network namespaces simulate separate employee, administrator, server, and firewall environments.

The nftables firewall applies a default-deny policy and permits explicitly authorized traffic.

### 4. Security Monitoring and Audit Logging

Security events are recorded in SQLite and exported in JSON Lines format.

A Python-based alerting mechanism detects repeated access-denied attempts from an account within a defined time window.

### 5. Automation

Bash scripts automate the creation, configuration, startup, and cleanup of the network lab and application services.

## Repository Structure

```text
zta-project/
├── .gitignore
├── README.md
├── app.py
├── database.py
├── requirements.txt
├── start_zta.sh
├── stop_zta.sh
└── network-lab/
    ├── setup_network.sh
    ├── start_services.sh
    ├── cleanup_network.sh
    ├── firewall.nft
    └── services/
        ├── employee/
        │   └── index.html
        └── management/
            └── index.html
```

## Testing and Validation

The prototype was evaluated using application access tests, network connectivity tests, firewall counters, and packet captures.

| Test                                                  | Expected result  | Observed result      |
|-------------------------------------------------------|------------------|----------------------|
| Employee accessing employee resource (TCP 8000)       | Allowed          | HTTP 200             |
| Employee accessing management service (TCP 9000)      | Blocked          | Connection timed out |
| Administrator accessing management service (TCP 9000) | Allowed          | HTTP 200             |
| Employee accessing administrator network via ICMP     | Blocked          | Packet loss          |
| Unauthorized application access                       | Denied           | HTTP 403             |

Packet captures were analyzed using Wireshark/TShark to examine permitted and blocked traffic.

## Running the Project

### Prerequisites

- Linux system
- Python 3 and Python virtual environment support
- Docker
- An existing Keycloak Docker container named `keycloak-zta`
- `nftables`
- `iproute2`
- `curl`
- Bash
- Administrator privileges (`sudo`) for network configuration

### Python Environment

Clone the repository and enter the project directory:

```bash
git clone https://github.com/bluepenguin3/zero-trust-architecture-lab
cd zta-project
```

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Environment Configuration

Create a local `.env` file using the required variables:

```dotenv
FLASK_SECRET_KEY=replace-with-a-random-secret
KEYCLOAK_REALM=zta-lab
KEYCLOAK_SERVER_URL=http://127.0.0.1:8080
KEYCLOAK_CLIENT_ID=zta-portal
KEYCLOAK_CLIENT_SECRET=replace-with-your-client-secret
```

The Keycloak environment must be configured separately before running the application.

The startup script expects an existing Docker container named `keycloak-zta`. It starts this container and waits for the Keycloak OpenID Connect discovery endpoint.

Configure the Keycloak realm and client to match the `.env` values. The client must have the appropriate redirect URI configured for the Flask application.

For local development, configure the Keycloak client's valid redirect URI as:

`http://127.0.0.1:5000/callback`

### Starting and Stopping

After configuring Keycloak and the environment, use the project startup script:

```bash
./start_zta.sh
```

To stop the application and clean up the lab:

```bash
./stop_zta.sh
```

**Note:** Docker must be running, and the Keycloak container must already exist and be configured. The startup and network configuration scripts require administrator privileges for certain operations.

## Security Considerations and Limitations

This implementation is an academic proof of concept rather than a production-ready enterprise Zero Trust deployment.

- Network firewall policies are based on network interfaces, addresses, and ports; they are not directly integrated with Keycloak identity decisions.
- Application role checks and network-layer restrictions operate as separate enforcement mechanisms.
- The prototype uses HTTP for its isolated lab services and requires additional TLS configuration for production.
- Production deployment would require stronger session lifecycle management, centralized monitoring, hardened infrastructure, and additional security controls.

## Future Enhancements

- Integrate a dedicated SIEM platform such as Wazuh.
- Introduce stronger continuous authentication and session validation.
- Improve centralized policy enforcement.
- Deploy TLS and production-grade secrets management.
- Expand automated security testing.

## Academic Project

Developed as part of the Diploma in Cybersecurity and Forensics programme.

**Project:** Design and Implementation of a Zero Trust Architecture for Securing a Small Enterprise Network.
