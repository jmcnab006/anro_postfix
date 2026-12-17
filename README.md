# anro_postfix

Ubuntu-only Ansible role for installing and configuring Postfix. It renders
the entire `main.cf` from a deterministic template, deploys optional protected
lookup-map source files, and starts/enables the systemd service. Its default
configuration listens on loopback only and is not an internet-facing SMTP server.

## Requirements

- Ubuntu **22.04 (Jammy)**, **24.04 (Noble)** and **26.04 (Resolute)** only; Debian, Rocky Linux,
  and RHEL are unsupported and rejected before package changes.
- Ansible Core 2.16–2.19, gathered facts, `become: true`, and available Ubuntu
  package repositories. The role expects systemd and Ubuntu's `postfix` package.
- No Fedora/RHEL firewall, SELinux, or transactional-update dependencies.

## Role inputs

All public variables use `anro_postfix_` and are declared in
`meta/argument_specs.yml`. Internal facts/results use `_anro_postfix_`.
Postfix parameter keys inside `anro_postfix_conf` remain native Postfix names.
No `postfix_*` legacy aliases are supported.

| Variable | Default | Description |
|---|---|---|
| `anro_postfix_package` | `postfix` | Ubuntu package name |
| `anro_postfix_service` | `postfix` | systemd service name |
| `anro_postfix_conf` | `{}` | Native main.cf overrides |
| `anro_postfix_service_enabled` | `true` | Start at boot |
| `anro_postfix_additional_packages` | `[]` | Additional Ubuntu packages |
| `anro_postfix_files` | `[]` | Optional protected Postfix files/hash maps |
| `anro_postfix_backup` | `false` | Keep `main.cf.backup` before editing |
| `anro_postfix_secure_logging` | `true` | Suppress sensitive Ansible task output |

### Native Postfix configuration

`anro_postfix_conf` is merged over `anro_postfix_conf_defaults` from
`vars/main.yml` at runtime. User keys win; unspecified baseline keys remain
managed. An empty dictionary applies the baseline below, not an unmanaged
Postfix installation. Use single-line string values, quoting numbers and
YAML boolean-like values where necessary.

| Native parameter | Baseline value |
|---|---|
| `myhostname` | Target `ansible_facts.fqdn` |
| `relayhost` | Empty (direct delivery) |
| `inet_interfaces` | `loopback-only` |
| `inet_protocols` | `all` |
| `mynetworks` | `127.0.0.0/8, [::1]/128` |
| `smtp_tls_security_level` | `may` |
| `smtpd_relay_restrictions` | `permit_mynetworks, permit_sasl_authenticated, defer_unauth_destination` |
| `myorigin` | `$myhostname` |
| `mydestination` | `$myhostname, localhost.$mydomain, localhost` |
| `alias_maps`, `alias_database` | `hash:/etc/aliases` |
| `recipient_delimiter` | `+` |
| `mailbox_size_limit` | `0` |
| `biff`, `append_dot_mydomain` | `no` |
| `smtp_tls_CAfile` | `/etc/ssl/certs/ca-certificates.crt` |
| `compatibility_level` | `3.6` |

**Migration:** Move the former individual `anro_postfix_` configuration
variables into `anro_postfix_conf`, removing their prefix, and move all
entries from `anro_postfix_extra_parameters` into the same dictionary.
If both previously specified a key, retain the extra-parameters value.
Omit an old empty `myhostname` to use the discovered FQDN. Removed variables
are rejected before installation to prevent silently changing relay policy.
Operational inputs remain unchanged. Native parameter values are validated
as strings, not against the former per-variable choice lists.

### Additional files and lookup maps

Inspired by [linux-system-roles/postfix](https://github.com/linux-system-roles/postfix),
`anro_postfix_files` manages files under `/etc/postfix` using the reserved
`anro_` prefix. Names must match `^anro_[A-Za-z0-9][A-Za-z0-9_-]*$` and
be unique. Existing files must be regular, root-owned, single-link files
with the expected protected permissions. The prefix is reserved exclusively
for this role; do not use it for independently managed files. Rename older
nonconforming files and update references before upgrading. Symlinks, hard
links, alternate configuration directories and unsafe existing paths are
rejected before configuration writes.

When `postmap: true`, the role builds a **hash** lookup table with `postmap`
and protects the resulting `.db` file with mode `0600` by default. Set
`daemon_readable: true` for nonsecret maps read by unprivileged Postfix
processes (root:postfix, mode `0640` for source and database). Refer to it in
`main.cf` using `hash:/etc/postfix/<name>`. Source changes or a missing
`.db` trigger regeneration. For other lookup types, manage the database
separately; this role intentionally supports only hash tables.

```yaml
anro_postfix_files:
  - name: anro_sender_rewrite
    content: |
      sender@example.org forwarding@example.org
    postmap: true
    daemon_readable: true
anro_postfix_conf:
  sender_canonical_maps: hash:/etc/postfix/anro_sender_rewrite
```

**Secrets:** Use Ansible Vault for credentials. Keep
`anro_postfix_secure_logging: true`; setting it to `false` can reveal secrets
in task results. Secret lookup files and generated databases default to mode `0600`.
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
      anro_postfix_additional_packages:
        - postfix-pcre
      anro_postfix_backup: true
      anro_postfix_conf:
        myhostname: mail.example.org
        relayhost: '[smtp.example.org]:25'
        smtp_tls_security_level: encrypt
        message_size_limit: '20480000'
        myorigin: '$mydomain'
```

Square brackets around the relay hostname suppress MX lookup. `encrypt`
requires TLS but does not, by itself, authenticate the remote SMTP server.
Configure proper certificate validation and DNS as required.

## Configuration and backups

The role validates parameter names, types, and single-line values before
installation. Parameter names are case-sensitive. The template renders the
merged dictionary in deterministic case-sensitive order, preserving literal
Postfix expressions such as `$mydomain`. The template module compares file
contents and metadata; only a changed configuration or lookup file triggers
restart. Native `postfix check` still validates the installed configuration.

**Breaking change:** the role owns all of `/etc/postfix/main.cf`. Manual edits,
package-generated settings and keys absent from the merged dictionary are
removed. Before upgrading, review `postconf -n` and move required settings
(including local delivery, TLS certificates, relay and authentication policy)
into `anro_postfix_conf`. The baseline deliberately uses `$myhostname` rather
than `/etc/mailname`, pins compatibility to 3.6, and does not configure inbound
TLS certificates. `master.cf` and undeclared lookup files are not templated or
removed. Enable `anro_postfix_backup` for migration. The Ubuntu baseline must
be acceptance-tested on each supported release.

When `anro_postfix_backup: true`, the role copies the previous `main.cf` to
`/etc/postfix/main.cf.backup` **only on a change**. That backup is root-owned
and mode `0600`; the previous backup is overwritten on future updates.
The role snapshots `main.cf`, declared lookup sources, generated databases
and the optional persistent backup in a private remote directory before
mutation. On failure it restores existing files (including binary databases),
removes newly created paths and restores the previous daemon and boot state.
Activation and native daemon status checks run inside the recovery block,
not a deferred handler, so restart failures trigger recovery. Temporary
snapshots are removed after success or successful recovery; failed recovery
leaves the private directory for manual intervention.

This is best-effort recovery, not atomic isolation: live processes may observe
map changes before activation, and package installation, queue changes,
filesystem side effects of `postfix check`, unreachable hosts and concurrent
external edits are outside the rollback boundary. Run only one configuration
writer at a time. The role requires a normal enabled or disabled systemd unit.
Check mode does not fully predict changes; the deployment transaction is skipped in check mode. A fully validated production deployment requires a normal run.

## Molecule Docker test

The `default` scenario tests Ubuntu 22.04, 24.04 and 26.04 with Docker,
systemd and privileged containers. It verifies package installation, effective
and explicit Postfix configuration, literal `$mydomain`, an actual hash lookup,
root-only file/database permissions, the SMTP loopback listener, systemd state,
and idempotence. A side-effect play introduces stale and wrong-case keys,
changes a managed value and removes a baseline key before reconvergence.
Verification checks the complete explicit parameter set. A bounded local SMTP receiver on port 2525 verifies delivery
through Postfix, including the rewritten envelope sender and message body.
The isolated test uses opportunistic TLS, not mandatory TLS; it never needs
an external relay.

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
Ubuntu-only package/service behavior and authoritative template
configuration are intentional for this use case. It adopts
upstream-style optional extra packages, secure lookup maps, backup settings,
and log protection without adding cross-distro logic.

## License

MIT.
