**[Leer en español](runbook.es.md)** · [Back to the start](../README.md)

# Runbook

First, always:

```bash
./stack check
docker compose ps
```

## A service does not answer

Prometheus hasn't reached n8n, the rules or the public door for a minute, or n8n has lost its database.

```bash
docker compose ps                       # which one, and since when
docker compose logs --tail 50 policy    # change policy for the name in the alert
docker compose up --detach --wait       # starts what is missing, touches nothing else
```

| Service | What people notice |
|---|---|
| `policy` | The form answers 503, "try again in a minute". Nothing is stored or sent |
| `n8n` | The form answers 502. Pending decisions are still there when it comes back |
| `postgres` | The form answers 503. n8n looks alive but can't do anything. Don't delete its volume. Restore a copy only if it doesn't start |
| `model` | Nothing, and there's no alert. The reply comes from the template |

If it doesn't start after two attempts, look at the disk (`df -h`) and the memory (`docker stats --no-stream`) before touching the configuration.

## A run failed

The office got an email with the step where it stopped. Open its link, and n8n shows that step and the data it had. Then look at the state of the enquiry:

```bash
docker compose exec postgres psql -d office -c \
  "SELECT id, status, received_at FROM enquiries WHERE status IN ('waiting', 'approved', 'sending') ORDER BY 3"
```

- `waiting`: nobody has decided, or the decision didn't arrive. Open the link in the first email again. If it doesn't work, answer by hand.
- `approved`: nothing was sent. Answer by hand.
- `sending`: it stopped while sending and the email may have gone out. **Look in the mail server before doing anything.**

An enquiry is never sent again by itself. I'd rather have one reply missing than the same one twice.

## The model keeps breaking the rules

More than half of its drafts in the last hour were refused. Customers get the template.

The panel "Why the model's drafts were not used" says which rule:

- `unreadable`: it doesn't keep to the format. It's probably too small for the job.
- `price`, `phone or account`, `link`: leave the rule alone and change the instructions in `rules.toml`, or the model.
- `delicate`: not a fault. They're complaints and urgent messages, and they don't count for this alert.

Before and after any change, try the same twenty messages:

```bash
docker compose exec -T policy python - < tests/measure_model.py
```

To switch the model off, take `ai` out of `COMPOSE_PROFILES` in `.env` and run `docker compose stop model`.

## A flood of enquiries

More than 30 a minute for five minutes. The limit is ten a minute per visitor and sixty in all. After that the form says "try again in a minute".

Who is writing:

```bash
docker compose logs --since 10m caddy | grep -o '"client_ip":"[^"]*"' | sort | uniq -c | sort -rn | head
```

If it's an attack, close the public door. The office one stays open:

```bash
PUBLIC_BIND=127.0.0.1 docker compose up --detach caddy
```

The next `./stack up` opens it again, unless you change `PUBLIC_BIND` in `.env`.

## Restore a copy

```bash
ls backups
./stack restore backups/20260101T031500Z --yes
```

It checks first that the copy isn't damaged and that you have its key. Without `secrets/n8n_encryption_key` the credentials inside n8n can't be read. **Keep that file somewhere else too**, away from the copies.

## Update an image

Dependabot proposes it and CI brings up the whole stack with it. If it passes:

```bash
./stack backup
git pull
./stack up
./stack check
```

It doesn't propose major versions. Postgres 18 can't open the data of 17, and `./stack up` alone would leave it stopped. Those are tried by hand.

If something goes wrong, go back and restore the copy you've just made. No `./stack up` in between, because the old version doesn't understand the new data:

```bash
git checkout <previous version>
./stack restore backups/<the one from before updating> --yes
```
