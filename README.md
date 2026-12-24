**[Leer en español](README.es.md)**

# self-hosted-automation-stack

[![ci](https://github.com/fernandoirun/self-hosted-automation-stack/actions/workflows/ci.yml/badge.svg)](https://github.com/fernandoirun/self-hosted-automation-stack/actions/workflows/ci.yml)

A small company's enquiries, answered from its own server. Somebody writes in, a local language model can draft the reply, and **nothing goes out until a person says so**. n8n moves the steps, a small Python service holds the rules, and Postgres makes sure the steps happen in order.

The company, Lumen Electrical, is invented. The rest runs: one command brings it up, and on every change GitHub brings it up from nothing, uses it, attacks it, destroys it and restores it from a copy.

<picture>
  <source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/images/architecture-en-dark.png">
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/architecture-en-dark-mobile.png">
  <source media="(max-width: 600px)" srcset="docs/images/architecture-en-light-mobile.png">
  <img src="docs/images/architecture-en-light.png" alt="Customers and the office come in through two doors in Caddy. Behind it, on a network with no route to the internet: n8n, the rules service, an optional local model, mail and panels. PostgreSQL sits on its own network and keeps the order of the steps.">
</picture>

[Bring it up](#bring-it-up) · [The flow](#the-flow) · [Five decisions](#five-decisions-and-why) · [What is checked](#what-is-checked) · [On a real server](#on-a-real-server) · [Limits](#what-it-does-not-do)

## Bring it up

You need Linux with Docker (Compose 2.24 or later), `openssl`, and about 2 GB of free memory.

```bash
git clone https://github.com/fernandoirun/self-hosted-automation-stack.git
cd self-hosted-automation-stack
./stack up
```

```
@@UP@@
```

It creates its own passwords, waits until every service is healthy and loads the workflows. Now write in as a customer would:

```bash
docker compose exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > root.crt

curl --cacert root.crt https://forms.localhost:8443/enquiry \
  --header 'Content-Type: application/json' \
  --data '{"name": "Ana Ruiz", "email": "ana@example.com", "language": "en",
           "message": "How much would it cost to replace an old fuse box?"}'
```

```json
{"accepted":true}
```

Open `https://office.localhost:9443/mail`: the office has an email with a link. The link opens this, and opening it decides nothing.

<img src="docs/images/approval-form.png" width="560" alt="The approval page: what the customer wrote, the reply ready to edit, and two options, Send it or Do not send it">

Nothing here can write to a real person: the mail server of the demo catches everything.

## The flow

<img src="docs/images/workflow.png" alt="The n8n workflow in four blocks: from outside, the model proposes, a person decides, it goes out once">

1. **From outside.** The rules service reads the message before anybody else. It cleans it, sorts it, and turns away what is not an enquiry. If the rules do not answer, nothing gets in.
2. **The model proposes.** It gets the message and nothing else: no name, no address, no tools. It writes one paragraph. If it is off, slow or says something it should not, a template goes on instead, and the customer never notices.
3. **A person decides.** They read, change what they want, and send it or not. After 48 hours it closes by itself, without sending.
4. **It goes out, once.** To the address in the database, not to one that the model or the form says.

The workflow is in [`n8n/workflows/`](n8n/workflows). Import it in any n8n and you will see the same picture.

## Five decisions, and why

### 1. The order lives in the database, not in the drawing

Drawing the steps in the right order is not a guarantee: anybody can move an arrow and not notice. So n8n's user cannot touch the table. It can only call six functions, and each one demands the state before it:

```sql
UPDATE enquiries e SET status = 'sending' WHERE e.id = p_id AND e.status = 'approved'
RETURNING e.email, e.subject, e.body;
IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not approved', p_id; END IF;
```

Trying to jump the queue:

```
office=> SELECT * FROM take_enquiry('6f1c…');
ERROR:  enquiry 6f1c… is not approved
office=> UPDATE enquiries SET status = 'approved';
ERROR:  permission denied for table enquiries
```

This stops mistakes, double clicks and repeated runs. It does not stop somebody who has the password to the editor, who could draw a workflow that approves by itself: that is why the editor is behind the office's door.

[`postgres/init/20-office.sql`](postgres/init/20-office.sql)

### 2. What may be said is a text file with tests, not a node

The rules are in [`rules.toml`](policy/src/policy_service/rules.toml), where somebody who does not program can read them. The service applies them the same way every time:

```python
def test_a_price_from_the_model_is_not_used():
    assert from_model('{"paragraph": "A new panel costs 450 euros and we can come round to fit it."}')[2] == ["price"]


def test_a_person_may_write_a_price_because_that_is_their_decision():
    assert check(author="person", body=f"{GOOD}\nIt costs 450 €.") == []
```

### 3. Three networks and two doors

Only Caddy can reach the internet. n8n, the rules, the model and the database cannot, so what comes in through a message has no way to leave.

```yaml
networks:
  edge: {}
  app: { internal: true }
  data: { internal: true }
```

The world's door serves one path and answers 404 to everything else. The office's door is another port, so it can be opened on a VPN address only.

### 4. A copy that has not been restored is not a copy

```bash
./stack backup
```

```
@@BACKUP@@
```

Every copy is read back when it is made. And in every run of the tests, the volumes are deleted, the copy is restored, and an approval that was pending **still works with the link from before the disaster**.

### 5. Every container with the minimum

No privileges, read-only disk, memory limits, its own secret and no other, and images pinned by digest. `./stack check` says whether it is still true:

```
@@CHECK@@
```

[What could go wrong and what stops it](docs/security.md) · [What to do when something breaks](docs/runbook.md)

## The model, measured

The model is optional, because the flow has to work without it:

```bash
echo 'COMPOSE_PROFILES=ai' >> .env
./stack model     # downloads gemma3:1b once
./stack up
```

@@MODEL@@

## Panels and alerts

```bash
echo 'COMPOSE_PROFILES=observability' >> .env && ./stack up
```

<img src="docs/images/panel.png" alt="Grafana: enquiries waiting for a person, how long the oldest has waited, stuck while sending, last backup, and what people ask for">

The panels count. They do not know who wrote or what they said: their database user can only see a view without names, addresses or messages. If a service stops answering, the office gets an email in about a minute and a half, and that email does not go through n8n, because n8n may be what is broken.

## What is checked

On every change, on a clean machine:

| What it says here | How it is checked |
|---|---|
| Comes up with one command | From an empty machine, with nothing cached |
| Nothing is sent without a person | The link is opened three times: no email. It is submitted: one. Submitted again: still one |
| A customer cannot trick the page | A message with a false link and an image: they appear as text |
| The model does not decide | Hidden orders, prices and links in what it writes |
| Closed from outside | Paths, methods, sizes, host names, and ways out to the internet |
| Survives a disaster | Volumes deleted, copy restored, pending decision completed |
| A damaged copy is refused | One byte changed: it stops before touching anything |
| Somebody finds out | A service is stopped and the test waits for the email |

```bash
python -m pytest policy/tests               # the rules, in two seconds, without Docker
python -m pytest tests/test_stack.py -v     # the whole thing. It deletes the data at the end
```

## On a real server

What changes, in `.env`:

```bash
PUBLIC_HOST=enquiries.your-company.com
PUBLIC_BIND=0.0.0.0
PUBLIC_PORT=443
TLS_MODE=you@your-company.com     # real certificates from Let's Encrypt
OFFICE_BIND=100.64.0.10           # this machine's address inside the VPN
```

And so that it starts with the machine and copies itself every night:

```bash
sudo cp -r . /opt/automation-stack
sudo cp deploy/systemd/* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now automation-stack.service automation-backup.timer
systemctl list-timers automation-backup.timer
```

Then replace Mailpit with your mail provider: the credential "Office mail" in n8n, and the network it needs to reach it. That is the only service that will need a way out.

## What it does not do

- It answers one message. It does not hold a conversation or read a mailbox.
- It runs on one machine. If the machine goes down, so does it.
- The copies are not encrypted and stay on the same disk until you take them somewhere else.
- It has not been through an outside audit, and Lumen Electrical has no customers: nobody has used it for real work yet.

## Who made this

[Fernando Irún](https://github.com/fernandoirun). I build agents and automations for small businesses at [Legium](https://legium.studio). Client code stays private, so this is the way I work with an invented company.

It is built with Claude Code, like the rest of my work. I decide what it has to do and what it must never do, and the checks above are how I know that it does. The idea behind it is in [How I build AI agents](https://github.com/fernandoirun/how-i-build-ai-agents).

MIT licence.
