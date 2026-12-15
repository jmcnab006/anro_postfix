# anro_postfix

Ubuntu-only Ansible role for installing and configuring Postfix. It preserves
unmanaged `main.cf` settings using native `postconf`, deploys optional protected
lookup-map source files, and starts/enables the systemd service. Its default
configuration listens on loopback only and is not an internet-facing SMTP server.

## Requirements

- Ubuntu **22.04 (Jammy)** and **24.04 (Noble)** only; Debian, Rocky Linux,
  and RHEL are unsupported and rejected before package changes.
- Ansible Core 2.16–2.19, gathered facts, `become: true`, and available Ubuntu
  package repositories. The role expects systemd and Ubuntu's `postfix` package.
- No Fedora/RHEL firewall, SELinux, or transactional-update dependencies.

## Role inputs

All public variables use `anro_postfix_` and are declared in
`meta/argument_specs.yml`. Internal facts/results use `_anro_postfix_`.
Postfix parameter keys inside the extra-parameters dictionary remain native
Postfix names. No `postfix_*` legacy aliases are supported.

| Variable | Default | Description |
|---|---|---|
| `anro_postfix_package` | `postfix` | Ubuntu package name |
| `anro_postfix_service` | `postfix` | systemd service name |
| `anro_postfix_myhostname` | `''` | Uses discovered FQDN when empty |
| `anro_postfix_relayhost` | `''` | Empty uses direct delivery |
| `anro_postfix_inet_interfaces` | `loopback-only` | SMTP listeners |
| `anro_postfix_inet_protocols` | `all` | `all`, `ipv4`, or `ipv6` |
| `anro_postfix_mynetworks` | `127.0.0.0/8, [::1]/128` | Trusted networks |
| `anro_postfix_smtp_tls_security_level` | `may` | Outbound TLS policy |
| `anro_postfix_service_enabled` | `true` | Start at boot |
| `anro_postfix_extra_parameters` | `{}` | Other main.cf parameters |
| `anro_postfix_additional_packages` | `[]` | Additional Ubuntu packages |
| `anro_postfix_files` | `[]` | Optional protected Postfix files/hash maps |
| `anro_postfix_backup` | `false` | Keep `main.cf.backup` before editing |
| `anro_postfix_secure_logging` | `true` | Suppress sensitive Ansible task output |

### Additional files and lookup maps

Inspired by [linux-system-roles/postfix](https://github.com/linux-system-roles/postfix),
`anro_postfix_files` manages files under `/etc/postfix` without overwriting
`main.cf`, `master.cf`, or the persistent backup. Names must be simple basenames
(letters, numbers, periods, `_`, or `-`), must not end in `.db`, and must be unique. Files are root-owned, mode `0600`.

When `postmap: true`, the role builds a **hash** lookup table with `postmap`
and protects the resulting `.db` file with mode `0600`. Refer to it in
`main.cf` using `hash:/etc/postfix/<name>`. Source changes or a missing
`.db` trigger regeneration. For other lookup types, manage the database
separately; this role intentionally supports only hash tables.

```yaml
anro_postfix_files:
  - name: sender_rewrite
    content: |
      sender@example.org forwarding@example.org
    postmap: true
anro_postfix_extra_parameters:
  sender_canonical_maps: hash:/etc/postfix/sender_rewrite
```

**Secrets:** Use Ansible Vault for credentials. Keep
`anro_postfix_secure_logging: true`; setting it to `false` can reveal secrets
in task results. Lookup files and generated databases are mode `0600`.
The role does not configure SMTP SASL authentication or certificate material.

### Example playbook

```yaml
---
- name: Configure Ubuntu Postfix
  hosts: mail_clients
  become: true
  gather_facts: true
  roles:
    - role: anro_postfix
      anro_postfix_myhostname: mail.example.org
      anro_postfix_relayhost: '[smtp.example.org]:25'
      anro_postfix_smtp_tls_security_level: encrypt
      anro_postfix_additional_packages:
        - postfix-pcre
      anro_postfix_backup: true
      anro_postfix_extra_parameters:
        message_size_limit: '20480000'
        myorigin: '$mydomain'
```

Square brackets around the relay hostname suppress MX lookup. `encrypt`
requires TLS but does not, by itself, authenticate the remote SMTP server.
Configure proper certificate validation and DNS as required.

## Configuration and backups

The role validates parameter names, types, and single-line values before
installation. `postconf -n` reads explicitly configured values; only changed
settings are passed to one `postconf -e` call. Ansible command argument expansion
is disabled so native Postfix expressions such as `$mydomain` remain literal.
Unmanaged parameters are preserved. Removing a key from inventory does not
remove an existing `main.cf` entry; set a replacement explicitly if necessary.

When `anro_postfix_backup: true`, the role copies the previous `main.cf` to
`/etc/postfix/main.cf.backup` **only on a change**. That backup is root-owned
and mode `0600`; the previous backup is overwritten on future updates.
The role also makes a temporary in-memory snapshot of `main.cf` and attempts
to restore it on ordinary configuration write or validation failures. This
is **best-effort rollback**, not a transaction: lookup-map changes, handler
failures, unreachable hosts, and external changes are not rolled back.

Postfix is validated with `postfix check` before a restart is notified.
Handlers restart Postfix only when the configuration or lookup files changed.
Check mode does not fully predict changes; on a fresh host it cannot query
`postconf`. A fully validated production deployment requires a normal run.

## Molecule Docker test

The `default` scenario tests both Ubuntu 22.04 and Ubuntu 24.04 with Docker,
systemd and privileged containers. It verifies package installation, effective
and explicit Postfix configuration, literal `$mydomain`, an actual hash lookup,
root-only file/database permissions, the SMTP loopback listener, systemd state,
and idempotence. The relay does not need to resolve: no mail is sent.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ansible-galaxy collection install -r requirements.yml
yamllint .
ansible-lint
molecule test -s default
```

Use a dedicated trusted Docker-capable runner; privileged containers and the
Docker socket are effectively host-root. Container image tags are mutable;
pin digests after validating them in your infrastructure. GitLab CI expects
a runner tagged `docker-socket` with cgroup support.

## Intentional scope differences from linux-system-roles/postfix

The upstream role targets multiple Linux families and can manage firewall,
SELinux and transactional-update systems, or reset configs by reinstalling
Postfix. This role intentionally **does not** implement those capabilities:
Ubuntu-only package/service behavior and preservation of unmanaged
configuration are safer and easier to test for this use case. It adopts
upstream-style optional extra packages, secure lookup maps, backup settings,
and log protection without adding cross-distro logic.

## License

MIT.
