**[Leer en español](runbook.es.md)** · [Back to the start](../README.md)

# Runbook

What to do when something goes wrong, in the order you would do it. Every alert links to its section.

First thing, always:

```bash
./stack check
docker compose ps
```

## A service does not answer

**What it means.** Prometheus has not been able to reach n8n, the rules or the public door for a minute, or n8n has lost its database.

```bash
docker compose ps                       # which one, and since when
docker compose logs --tail 50 policy    # change policy for the name in the alert
docker compose up --detach --wait       # starts what is missing, touches nothing else
```

| Service | What people notice meanwhile |
|---|---|
| `policy` | The form answers 503, "try again in a minute". Nothing is stored and nothing is sent |
| `n8n` | The form answers 502. Decisions that were waiting are still there when it comes back |
| `postgres` | The form answers 503. n8n looks alive, but cannot do anything. Do not delete its volume: restore a copy only if it does not start |
| `model` | Nobody notices, and no alert goes off. The reply comes from the template |

If it does not start after two attempts, look at the disk (`df -h`) and the memory (`docker stats --no-stream`) before touching the configuration.

## A run failed

**What it means.** The office got an email that says at which step a run stopped.

1. Open the link in that email. n8n shows the step and the data it had.
2. Look at the state of the enquiry:

```bash
docker compose exec postgres psql -d office -c \
  "SELECT id, status, received_at FROM enquiries WHERE status IN ('waiting', 'approved', 'sending') ORDER BY 3"
```

- **`waiting`**: nobody has decided, or the decision did not arrive. Open the link in the first email again. If it no longer works, answer by hand.
- **`approved`**: it was approved but never taken out of the queue, so nothing was sent. Answer by hand.
- **`sending`**: it stopped while sending. **Look in the mail server before anything else.** It may have gone out.

An enquiry is never sent again by itself. I would rather have one reply missing, because a person will see it here, than send the same one twice.

## The model keeps breaking the rules

**What it means.** More than half of its drafts in the last hour were refused. Customers are not affected: they get the template.

The panel "Why the model's drafts were not used" says which rule. Then:

- `unreadable`: the model does not keep to the format. It is probably too small for the job.
- `price`, `phone`, `link`: it writes what it was told not to. Leave the rule as it is and change the instructions in `rules.toml`, or the model.

`delicate` is not a fault: complaints and urgent messages always get the template, and they do not count for this alert.

Try any change with the same twenty messages before and after:

```bash
docker compose exec -T policy python - < tests/measure_model.py
```

To switch the model off, take `ai` out of `COMPOSE_PROFILES` in `.env` and run `docker compose stop model`. The flow carries on with templates.

## A flood of enquiries

**What it means.** More than 30 a minute for five minutes. Each visitor gets ten a minute, and all of them together sixty. From there on, the form says "try again in a minute".

Who is writing, and how much:

```bash
docker compose logs --since 10m caddy | grep -o '"client_ip":"[^"]*"' | sort | uniq -c | sort -rn | head
```

If it is an attack, close the public door and leave the office one open:

```bash
PUBLIC_BIND=127.0.0.1 docker compose up --detach caddy
```

The next `./stack up` opens it again. To keep it closed, change `PUBLIC_BIND` in `.env`.

## Restore a copy

```bash
ls backups
./stack restore backups/20260101T031500Z --yes
```

Before touching anything it checks that the copy is not damaged and that you have the key it needs. Without `secrets/n8n_encryption_key` the credentials inside n8n cannot be read: **keep that file somewhere else too**, never next to the copies.

## Update an image

Dependabot proposes the new version and the checks bring up the whole stack with it. If they pass:

```bash
./stack backup
git pull
./stack up
./stack check
```

A new major version (Postgres 17 to 18, say) is not proposed: it is read and tried by hand. Postgres can't open the data of the previous one, so `./stack up` alone would leave it stopped.

If something goes wrong, go back to the previous version and restore the copy you have just made. No `./stack up` in between: the old version does not understand the new one's data, and restoring brings it up anyway.

```bash
git checkout <previous version>
./stack restore backups/<the one from before updating> --yes
```
