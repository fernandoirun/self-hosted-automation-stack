**[Read in English](README.md)**

# self-hosted-automation-stack

[![ci](https://github.com/fernandoirun/self-hosted-automation-stack/actions/workflows/ci.yml/badge.svg)](https://github.com/fernandoirun/self-hosted-automation-stack/actions/workflows/ci.yml)

Las consultas de una empresa pequeña, contestadas desde su propio servidor. Alguien escribe, un modelo de lenguaje en local puede preparar la respuesta, y **nada sale hasta que una persona lo dice**. n8n mueve los pasos, un servicio pequeño en Python guarda las reglas y Postgres se asegura de que los pasos van en orden.

La empresa, Lumen Electrical, es inventada. Lo demás funciona: una orden lo levanta y, en cada cambio, GitHub lo levanta desde cero, lo usa, lo ataca, lo destruye y lo recupera de una copia.

<picture>
  <source media="(min-width: 601px) and (prefers-color-scheme: dark)" srcset="docs/images/architecture-es-dark.png">
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/images/architecture-es-dark-mobile.png">
  <source media="(max-width: 600px)" srcset="docs/images/architecture-es-light-mobile.png">
  <img src="docs/images/architecture-es-light.png" alt="La clientela y la oficina entran por dos puertas en Caddy. Detrás, en una red sin salida a internet: n8n, el servicio de reglas, un modelo en local opcional, el correo y los paneles. PostgreSQL está en su propia red y guarda el orden de los pasos.">
</picture>

[Levántalo](#levántalo) · [El flujo](#el-flujo) · [Cinco decisiones](#cinco-decisiones-y-por-qué) · [Qué se comprueba](#qué-se-comprueba) · [En un servidor de verdad](#en-un-servidor-de-verdad) · [Límites](#lo-que-no-hace)

## Levántalo

Hace falta Linux con Docker (Compose 2.24 o posterior), `openssl` y unos 2 GB de memoria libre.

```bash
git clone https://github.com/fernandoirun/self-hosted-automation-stack.git
cd self-hosted-automation-stack
./stack up
```

```
@@UP@@
```

Crea sus propias contraseñas, espera a que cada servicio esté sano y carga los flujos. Ahora escribe como lo haría un cliente:

```bash
docker compose exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > root.crt

curl --cacert root.crt https://forms.localhost:8443/enquiry \
  --header 'Content-Type: application/json' \
  --data '{"name": "Ana Ruiz", "email": "ana@example.com", "language": "es",
           "message": "¿Cuánto costaría cambiar un cuadro eléctrico antiguo?"}'
```

```json
{"accepted":true}
```

Abre `https://office.localhost:9443/mail`: la oficina tiene un correo con un enlace. El enlace abre esto, y abrirlo no decide nada.

<img src="docs/images/approval-form.png" width="560" alt="La página de aprobación: lo que escribió el cliente, la respuesta lista para cambiarla y dos opciones, enviarla o no enviarla">

Desde aquí no se puede escribir a nadie de verdad: el servidor de correo de la demo se lo queda todo.

## El flujo

<img src="docs/images/workflow.png" alt="El flujo de n8n en cuatro bloques: llega de fuera, el modelo propone, una persona decide, sale una vez">

1. **Llega de fuera.** El servicio de reglas lee el mensaje antes que nadie. Lo limpia, lo clasifica y rechaza lo que no es una consulta. Si las reglas no contestan, no entra nada.
2. **El modelo propone.** Recibe el mensaje y nada más: ni nombre, ni dirección, ni herramientas. Escribe un párrafo. Si está apagado, tarda o dice algo que no debe, sigue una plantilla en su lugar, y el cliente no lo nota.
3. **Una persona decide.** Lee, cambia lo que quiera y lo envía o no. A las 48 horas se cierra solo, sin enviar.
4. **Sale, una vez.** A la dirección de la base de datos, no a una que digan el modelo o el formulario.

El flujo está en [`n8n/workflows/`](n8n/workflows). Impórtalo en cualquier n8n y verás el mismo dibujo.

## Cinco decisiones, y por qué

### 1. El orden vive en la base de datos, no en el dibujo

Dibujar los pasos en el orden correcto no es una garantía: cualquiera puede mover una flecha sin darse cuenta. Por eso el usuario de n8n no puede tocar la tabla. Solo puede llamar a seis funciones, y cada una exige el estado anterior:

```sql
UPDATE enquiries e SET status = 'sending' WHERE e.id = p_id AND e.status = 'approved'
RETURNING e.email, e.subject, e.body;
IF NOT FOUND THEN RAISE EXCEPTION 'enquiry % is not approved', p_id; END IF;
```

Si intentas colarte:

```
office=> SELECT * FROM take_enquiry('6f1c…');
ERROR:  enquiry 6f1c… is not approved
office=> UPDATE enquiries SET status = 'approved';
ERROR:  permission denied for table enquiries
```

Esto para errores, dobles clics y ejecuciones repetidas. No para a quien tenga la contraseña del editor, que podría dibujar un flujo que se aprobase solo: por eso el editor está detrás de la puerta de la oficina.

[`postgres/init/20-office.sql`](postgres/init/20-office.sql)

### 2. Lo que se puede decir es un texto con pruebas, no un nodo

Las reglas están en [`rules.toml`](policy/src/policy_service/rules.toml), donde las puede leer quien no programa. El servicio las aplica siempre igual:

```python
def test_a_price_from_the_model_is_not_used():
    assert from_model('{"paragraph": "A new panel costs 450 euros and we can come round to fit it."}')[2] == ["price"]


def test_a_person_may_write_a_price_because_that_is_their_decision():
    assert check(author="person", body=f"{GOOD}\nIt costs 450 €.") == []
```

### 3. Tres redes y dos puertas

Solo Caddy llega a internet. n8n, las reglas, el modelo y la base de datos no pueden, así que lo que entra en un mensaje no tiene por dónde salir.

```yaml
networks:
  edge: {}
  app: { internal: true }
  data: { internal: true }
```

La puerta de la calle sirve una sola ruta y contesta 404 a todo lo demás. La de la oficina es otro puerto, para poder abrirla solo en la dirección de una VPN.

### 4. Una copia que no se ha restaurado no es una copia

```bash
./stack backup
```

```
@@BACKUP@@
```

Cada copia se lee entera al hacerla. Y en cada pasada de las pruebas se borran los datos, se restaura la copia, y una aprobación que estaba pendiente **sigue funcionando con el enlace de antes del desastre**.

### 5. Cada contenedor, con lo mínimo

Sin privilegios, con el disco de solo lectura, límites de memoria, su secreto y ningún otro, y las imágenes fijadas por su huella. `./stack check` dice si sigue siendo verdad:

```
@@CHECK@@
```

[Qué puede salir mal y qué lo para](docs/security.es.md) · [Qué hacer cuando algo se rompe](docs/runbook.es.md)

## El modelo, medido

El modelo es opcional, porque el flujo tiene que funcionar sin él:

```bash
echo 'COMPOSE_PROFILES=ai' >> .env
./stack model     # descarga gemma3:1b una vez
./stack up
```

@@MODEL@@

## Paneles y avisos

```bash
echo 'COMPOSE_PROFILES=observability' >> .env && ./stack up
```

<img src="docs/images/panel.png" alt="Grafana: consultas que esperan a una persona, cuánto lleva esperando la más antigua, atascadas al enviar, última copia y qué pide la gente">

Los paneles cuentan. No saben quién escribió ni qué dijo: su usuario de la base de datos solo ve una vista sin nombres, direcciones ni mensajes. Si un servicio deja de contestar, la oficina recibe un correo en alrededor de minuto y medio, y ese correo no pasa por n8n, porque lo roto puede ser n8n.

## Qué se comprueba

En cada cambio, en una máquina limpia:

| Lo que se dice aquí | Cómo se comprueba |
|---|---|
| Se levanta con una orden | Desde una máquina vacía, sin nada guardado |
| Nada se envía sin una persona | Se abre el enlace tres veces: ningún correo. Se envía el formulario: uno. Otra vez: sigue habiendo uno |
| Un cliente no puede engañar a la página | Un mensaje con un enlace falso y una imagen: salen como texto |
| El modelo no decide | Órdenes escondidas, precios y enlaces en lo que escribe |
| Cerrado por fuera | Rutas, métodos, tamaños, nombres de servidor y salidas a internet |
| Aguanta un desastre | Datos borrados, copia restaurada, decisión pendiente terminada |
| Una copia dañada se rechaza | Un byte cambiado: se para antes de tocar nada |
| Alguien se entera | Se para un servicio y la prueba espera el correo |

```bash
python -m pytest policy/tests               # las reglas, en dos segundos y sin Docker
python -m pytest tests/test_stack.py -v     # todo entero. Al terminar borra los datos
```

## En un servidor de verdad

Lo que cambia, en `.env`:

```bash
PUBLIC_HOST=consultas.tu-empresa.com
PUBLIC_BIND=0.0.0.0
PUBLIC_PORT=443
TLS_MODE=tu@tu-empresa.com        # certificados de verdad, de Let's Encrypt
OFFICE_BIND=100.64.0.10           # la dirección de esta máquina en la VPN
```

Y para que arranque con la máquina y haga una copia cada noche:

```bash
sudo cp -r . /opt/automation-stack
sudo cp deploy/systemd/* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now automation-stack.service automation-backup.timer
systemctl list-timers automation-backup.timer
```

Después cambia Mailpit por tu proveedor de correo: la credencial «Office mail» de n8n y la red que necesita para llegar a él. Será el único servicio que necesite salir.

## Lo que no hace

- Contesta a un mensaje. No mantiene una conversación ni lee un buzón.
- Vive en una sola máquina. Si se cae la máquina, se cae.
- Las copias no van cifradas y se quedan en el mismo disco hasta que las lleves a otro sitio.
- No ha pasado una auditoría externa, y Lumen Electrical no tiene clientes: nadie lo ha usado todavía para trabajar de verdad.

## Quién lo ha hecho

[Fernando Irún](https://github.com/fernandoirun/fernandoirun/blob/main/README.es.md). Hago agentes y automatizaciones para pymes en [Legium](https://legium.studio). El código de los clientes es privado, así que esto es mi forma de trabajar con una empresa inventada.

Está hecho con Claude Code, como el resto de mi trabajo. Yo decido qué tiene que hacer y qué no puede hacer nunca, y las comprobaciones de arriba son cómo sé que lo cumple. La idea que hay detrás está en [Cómo construyo agentes de IA](https://github.com/fernandoirun/how-i-build-ai-agents/blob/main/README.es.md).

Licencia MIT.
