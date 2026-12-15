# anro_postfix

Install and configure Postfix with native `postconf`, preserving unrelated main.cf settings. Defaults listen only on loopback, trust loopback networks, and use opportunistic outbound TLS. This is an SMTP client/relay foundation, not a complete internet-facing mail server.

## Requirements

Ansible Core 2.16–2.19, privilege escalation, gathered facts, systemd and package repositories. Intended platforms: EL 8/9, Ubuntu 22.04/24.04 and Debian 12. The default Molecule scenario covers Ubuntu 24.04 and Rocky Linux 9 only; other platforms are not tested here.

## Variables

All public inputs are validated by `meta/argument_specs.yml`. Extra parameter values must be strings. Quote numeric values and Postfix expressions such as `$mydomain` (the command uses argv, not a shell).

| Variable | Default | Purpose |
|---|---|---|
| `anro_postfix_package` | `postfix` | Package name |
| `anro_postfix_service` | `postfix` | Service name |
| `anro_postfix_myhostname` | `empty` | SMTP hostname; empty uses discovered FQDN |
| `anro_postfix_relayhost` | `empty` | Relay destination; empty means direct delivery |
| `anro_postfix_inet_interfaces` | `loopback-only` | Listening interfaces |
| `anro_postfix_inet_protocols` | `all` | IP protocol selection |
| `anro_postfix_mynetworks` | `127.0.0.0/8, [::1]/128` | Trusted SMTP client networks |
| `anro_postfix_smtp_tls_security_level` | `may` | Outbound TLS policy |
| `anro_postfix_service_enabled` | `True` | Enable service at boot |
| `anro_postfix_extra_parameters` | `{}` | Additional string-valued main.cf parameters; override defaults |

## Variable namespace

All role inputs use the `anro_postfix_` prefix. Internal role facts and registered results use `_anro_postfix_`. If upgrading from the earlier role, rename existing `postfix_*` inventory variables to `anro_postfix_*`; legacy names are not supported. Native Postfix parameter names inside `anro_postfix_extra_parameters` remain unchanged.

## Example

```yaml
- hosts: mail_clients
  become: true
  roles:
    - role: anro_postfix
      anro_postfix_myhostname: mail.example.org
      anro_postfix_relayhost: '[smtp.example.org]:25'
      anro_postfix_smtp_tls_security_level: encrypt
      anro_postfix_extra_parameters:
        message_size_limit: '20480000'
```

Bracketed relay names suppress MX lookup. `encrypt` requires TLS but does not by itself authenticate the remote certificate. Configure a suitable verification policy and trust store when required. SASL credentials, TLS certificates, firewall rules, DNS, aliases and mail delivery testing are outside this role's scope. Never put credentials in main.cf extra parameters; use protected lookup maps and Ansible Vault in a separate workflow. Overrides can weaken relay protections; review them carefully. Removing an extra parameter from inventory does not reset its previous value. Explicitly set its replacement if needed.

## Test locally

Use a disposable Linux Docker host with systemd-compatible privileged containers and cgroup v2 access. Clone or extract into a directory named `anro_postfix` (the scenario resolves the role by directory name).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ansible-galaxy collection install -r requirements.yml
ansible-lint
molecule test -s default
```

The scenario checks package installation, effective parameters, configuration validity, daemon status, boot enablement, loopback listener and idempotence. It does not send email or require an actual relay. Images use mutable tags; pin digests after validating them in your environment. Docker socket access and privileged containers are effectively host-root access: use a dedicated trusted runner, not a shared runner for untrusted branches.

GitLab CI expects a runner tagged `docker-socket` with the host Docker socket mounted, and a compatible cgroup setup. Keep the checkout directory named `anro_postfix`. Adjust runner tags to your environment.

## Operational notes

Changes restart Postfix, which may briefly interrupt SMTP. `postfix check` is a pre-restart sanity check, not a complete semantic or delivery test. There is no transactional rollback: back up existing configuration before rollout. Check mode is not supported on a fresh host because postconf must already exist. The role always starts Postfix; the enabled flag controls boot startup only.

## License

MIT. Replace the placeholder maintainer/copyright identity before publishing if appropriate.
