**[Read in English](runbook.md)** · [Volver al principio](../README.es.md)

# Manual de averías

Siempre lo primero:

```bash
./stack check
docker compose ps
```

## Un servicio no contesta

Prometheus lleva un minuto sin llegar a n8n, a las reglas o a la puerta de la calle, o n8n ha perdido su base de datos.

```bash
docker compose ps                       # cuál, y desde cuándo
docker compose logs --tail 50 policy    # cambia policy por el nombre del aviso
docker compose up --detach --wait       # arranca lo que falte y no toca nada más
```

| Servicio | Qué se nota |
|---|---|
| `policy` | El formulario contesta 503, «inténtalo en un minuto». No se guarda ni se envía nada |
| `n8n` | El formulario contesta 502. Las decisiones pendientes siguen ahí cuando vuelve |
| `postgres` | El formulario contesta 503. n8n parece vivo, pero no puede hacer nada. No borres su volumen. Restaura una copia solo si no arranca |
| `model` | Nada, y no hay aviso. Sale la plantilla |

Si a la segunda no arranca, mira el disco (`df -h`) y la memoria (`docker stats --no-stream`) antes de tocar la configuración.

## Una ejecución ha fallado

A la oficina le ha llegado un correo con el paso en el que se ha parado. El enlace abre n8n con ese paso y sus datos. Mira después en qué estado está la consulta:

```bash
docker compose exec postgres psql -d office -c \
  "SELECT id, status, received_at FROM enquiries WHERE status IN ('waiting', 'approved', 'sending') ORDER BY 3"
```

- `waiting`: nadie ha decidido, o la decisión no llegó. Vuelve a abrir el enlace del primer correo. Si ya no va, contesta a mano.
- `approved`: no se ha enviado nada. Contesta a mano.
- `sending`: se paró mientras enviaba y puede haber salido. **Mira en el servidor de correo antes de nada.**

Las consultas no se reenvían solas. Prefiero que falte una respuesta a que llegue dos veces.

## El modelo no deja de saltarse las reglas

En la última hora se ha rechazado más de la mitad de sus borradores. Los clientes reciben la plantilla.

En el panel «Why the model's drafts were not used» sale la regla:

- `unreadable`: no respeta el formato. Seguramente es demasiado pequeño para esto.
- `price`, `phone or account`, `link`: no toques la regla. Cambia las instrucciones en `rules.toml`, o el modelo.
- `delicate`: no es un fallo. Son quejas y urgencias, y no cuentan para este aviso.

Pásale los mismos veinte mensajes antes y después de cada cambio:

```bash
docker compose exec -T policy python - < tests/measure_model.py
```

Para apagarlo, quita `ai` de `COMPOSE_PROFILES` en `.env` y ejecuta `docker compose stop model`.

## Una avalancha de consultas

Más de 30 por minuto durante cinco minutos. Cada visitante tiene diez por minuto y entre todos sesenta. Pasado eso, el formulario dice «inténtalo en un minuto».

Quién escribe y cuánto:

```bash
docker compose logs --since 10m caddy | grep -o '"client_ip":"[^"]*"' | sort | uniq -c | sort -rn | head
```

Si es un ataque, cierra la puerta de la calle. La de la oficina sigue abierta:

```bash
PUBLIC_BIND=127.0.0.1 docker compose up --detach caddy
```

Con el siguiente `./stack up` se vuelve a abrir, si no cambias `PUBLIC_BIND` en `.env`.

## Restaurar una copia

```bash
ls backups
./stack restore backups/20260101T031500Z --yes
```

Antes de tocar nada comprueba que la copia no está dañada y que tienes su llave. Sin `secrets/n8n_encryption_key` no se leen las credenciales de n8n. **Guarda ese fichero también en otro sitio**, lejos de las copias.

## Actualizar una imagen

Dependabot la propone y la CI lo levanta todo con ella. Si pasa:

```bash
./stack backup
git pull
./stack up
./stack check
```

Los saltos grandes no los propone y se prueban a mano. Postgres 18, por ejemplo, no abre los datos del 17, y con `./stack up` solo se quedaría parado.

Si sale mal, vuelve a la versión anterior y restaura la copia que acabas de hacer. Sin `./stack up` en medio, porque la versión antigua no entiende los datos nuevos:

```bash
git checkout <versión anterior>
./stack restore backups/<la de antes de actualizar> --yes
```
