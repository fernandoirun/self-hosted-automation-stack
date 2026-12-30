**[Read in English](runbook.md)** · [Volver al principio](../README.es.md)

# Manual de averías

Qué hacer cuando algo va mal, en el orden en que lo harías. Cada aviso enlaza con su apartado.

Lo primero, siempre:

```bash
./stack check
docker compose ps
```

## Un servicio no contesta

**Qué significa.** Prometheus lleva un minuto sin poder llegar a n8n, a las reglas o a la puerta de la calle, o n8n ha perdido su base de datos.

```bash
docker compose ps                       # cuál, y desde cuándo
docker compose logs --tail 50 policy    # cambia policy por el nombre del aviso
docker compose up --detach --wait       # arranca lo que falte y no toca nada más
```

| Servicio | Qué nota la gente mientras tanto |
|---|---|
| `policy` | El formulario contesta 503, «inténtalo en un minuto». No se guarda ni se envía nada |
| `n8n` | El formulario contesta 502. Las decisiones pendientes siguen ahí cuando vuelve |
| `postgres` | El formulario contesta 503. n8n parece vivo, pero no puede hacer nada. No borres su volumen: restaura una copia solo si no arranca |
| `model` | Nadie nota nada, y no salta ningún aviso. La respuesta sale de la plantilla |

Si no arranca después de dos intentos, mira el disco (`df -h`) y la memoria (`docker stats --no-stream`) antes de tocar la configuración.

## Una ejecución ha fallado

**Qué significa.** La oficina ha recibido un correo que dice en qué paso se ha parado una ejecución.

1. Abre el enlace de ese correo. n8n enseña el paso y los datos que tenía.
2. Mira en qué estado está la consulta:

```bash
docker compose exec postgres psql -d office -c \
  "SELECT id, status, received_at FROM enquiries WHERE status IN ('waiting', 'approved', 'sending') ORDER BY 3"
```

- **`waiting`**: nadie ha decidido, o la decisión no llegó. Abre otra vez el enlace del primer correo. Si ya no funciona, contesta a mano.
- **`approved`**: se aprobó pero no llegó a salir de la cola, así que no se ha enviado nada. Contesta a mano.
- **`sending`**: se paró mientras enviaba. **Antes que nada, mira en el servidor de correo.** Puede haber salido.

Una consulta nunca se vuelve a enviar sola. Prefiero que falte una respuesta, porque una persona lo verá aquí, a que llegue la misma dos veces.

## El modelo no deja de saltarse las reglas

**Qué significa.** En la última hora se ha rechazado más de la mitad de sus borradores. A los clientes no les afecta: reciben la plantilla.

El panel «Why the model's drafts were not used» dice qué regla es. Entonces:

- `unreadable`: el modelo no respeta el formato. Seguramente es demasiado pequeño para este trabajo.
- `price`, `phone`, `link`: escribe lo que se le dijo que no escribiera. Deja la regla como está y cambia las instrucciones en `rules.toml`, o el modelo.

`delicate` no es un fallo: las quejas y las urgencias llevan siempre la plantilla, y no cuentan para este aviso.

Prueba cualquier cambio con los mismos veinte mensajes, antes y después:

```bash
docker compose exec -T policy python - < tests/measure_model.py
```

Para apagar el modelo, quita `ai` de `COMPOSE_PROFILES` en `.env` y ejecuta `docker compose stop model`. El flujo sigue con plantillas.

## Una avalancha de consultas

**Qué significa.** Más de 30 por minuto durante cinco minutos. Cada visitante tiene diez por minuto, y entre todos sesenta. A partir de ahí, el formulario dice «inténtalo en un minuto».

Quién está escribiendo, y cuánto:

```bash
docker compose logs --since 10m caddy | grep -o '"client_ip":"[^"]*"' | sort | uniq -c | sort -rn | head
```

Si es un ataque, cierra la puerta de la calle y deja abierta la de la oficina:

```bash
PUBLIC_BIND=127.0.0.1 docker compose up --detach caddy
```

El siguiente `./stack up` la vuelve a abrir. Para que siga cerrada, cambia `PUBLIC_BIND` en `.env`.

## Restaurar una copia

```bash
ls backups
./stack restore backups/20260101T031500Z --yes
```

Antes de tocar nada comprueba que la copia no está dañada y que tienes la llave que necesita. Sin `secrets/n8n_encryption_key` no se pueden leer las credenciales guardadas en n8n: **guarda ese fichero también en otro sitio**, nunca junto a las copias.

## Actualizar una imagen

Dependabot propone la versión nueva y las comprobaciones levantan todo con ella. Si pasan:

```bash
./stack backup
git pull
./stack up
./stack check
```

Un salto de versión grande (de Postgres 17 a 18, por ejemplo) no lo propone: se lee y se prueba a mano. Postgres no puede abrir los datos de la anterior, así que con `./stack up` solo se quedaría parado.

Si algo sale mal, vuelve a la versión anterior y restaura la copia que acabas de hacer. Sin `./stack up` en medio: la versión antigua no entiende los datos de la nueva, y restaurar ya la levanta.

```bash
git checkout <versión anterior>
./stack restore backups/<la de antes de actualizar> --yes
```
