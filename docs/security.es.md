**[Read in English](security.md)** · [Volver al principio](../README.es.md)

# Seguridad: qué puede salir mal y qué lo para

Hay que pensar en cuatro: un desconocido de internet, un cliente que escribe algo con picardía, un modelo al que engañan y uno de nosotros en un mal día.

Cada fila dice qué lo para y dónde se comprueba. Si no hay comprobación, lo dice.

| Qué puede pasar | Qué lo para |
|---|---|
| **Un desconocido encuentra el editor de n8n** | La puerta de la calle sirve una sola ruta. El editor está en otro puerto, que puede vivir solo en una dirección de VPN.<br><sub>Se comprueba en `test_the_public_door_serves_one_thing`</sub> |
| **El primero que entra se queda como dueño de n8n** | El dueño se crea antes del primer arranque, con una contraseña al azar.<br><sub>Se comprueba en `test_the_owner_already_exists`</sub> |
| **Un cliente esconde una orden en el mensaje** | El modelo no tiene herramientas, ni llaves, ni direcciones. Escriba lo que escriba, es un párrafo que pasa por las reglas y después por una persona.<br><sub>Se comprueba en `test_a_message_with_an_order_inside…`</sub> |
| **Un cliente dibuja un botón falso de «Aprobar»** | La página de aprobación enseña su mensaje como texto.<br><sub>Se comprueba en `test_a_customer_cannot_draw_a_button…`</sub> |
| **Un antivirus de correo abre el enlace de aprobación** | Abrirlo enseña un formulario. Solo decide quien lo envía.<br><sub>Se comprueba en `test_nothing_goes_out_until…`</sub> |
| **Alguien pulsa dos veces, o contestan dos personas** | La base de datos entrega cada consulta una sola vez.<br><sub>Se comprueba en la misma prueba</sub> |
| **Falta el paso que apunta la aprobación, o una ejecución se repite** | El usuario del flujo en la base de datos solo puede llamar a seis funciones, y cada una exige el estado anterior.<br><sub>Se comprueba en `test_the_workflow_role_cannot_skip_the_approval`</sub> |
| **Alguien inunda el formulario** | Diez envíos por minuto y visitante, sesenta en total. Cuenta la dirección que ve Caddy, no la que diga el visitante.<br><sub>Se comprueba en `test_one_visitor_cannot_use_up…`</sub> |
| **El modelo se inventa un precio** | Las reglas rechazan el borrador y sigue la plantilla.<br><sub>Se comprueba en `policy/tests`</sub> |
| **Alguien toma el control de un contenedor** | Disco de solo lectura, sin privilegios y solo sus secretos. Ninguno menos Caddy tiene salida a internet, y las reglas, el modelo y los paneles no llegan al correo.<br><sub>Se comprueba en `test_there_is_no_way_out…`, `test_the_rules_cannot_even_find_the_mail…` y `./stack check`</sub> |
| **Se muere el disco** | Copia cada noche, comprobada al hacerla. Restaurarla es parte de las pruebas.<br><sub>Se comprueba en `test_a_copy_brings_everything_back…`</sub> |
| **Se rompe y nadie se entera** | Un correo que no pasa por n8n, porque lo roto puede ser n8n.<br><sub>Se comprueba en `tests/test_alerts.py`</sub> |
| **Una imagen tiene un agujero conocido** | Fijadas por su huella, con propuestas de actualización cada mes y un escaneo semanal de lo que construimos.<br><sub>Se comprueba en el flujo `known-holes`</sub> |

## Lo que esto no cubre

- **Quien puede editar los flujos puede hacer lo que haga un flujo**, y eso incluye enviar un correo sin preguntar a nadie. La base de datos protege de errores, no de esa persona. Deja la puerta de la oficina dentro de la VPN y da esa contraseña a pocos.
- **El enlace de aprobación es una llave.** Quien lo tiene puede decidir. Va firmado y solo funciona por la puerta de la oficina, así que deja esa puerta dentro de la VPN. En la demo, quien llega a esa puerta puede leer también el correo, y por tanto decidir.
- **Las copias no van cifradas** y llevan datos personales. Solo las puede leer el usuario que las hace. Llévalas a otra máquina con algo que cifre, como restic o age.
- **Quien sea root en el servidor lo tiene todo**, incluida la carpeta `secrets/`.
- **La marca de «posible engaño» es una pista, no un muro.** Busca frases conocidas y está para que la persona lea con más cuidado. Lo que protege es que el modelo no puede hacer nada.
- **Las reglas miran la forma, no la verdad.** Pillan un precio o un enlace. No pillan una frase amable y equivocada: al medirlo, el modelo prometió haber encontrado una factura que no había visto. Para eso está la persona.
- **Cuánto se guardan los datos.** n8n olvida las ejecuciones terminadas a la semana. La tabla de consultas lo guarda todo hasta que decidas un plazo y borres: es una decisión de cada empresa, y aquí no está tomada por ti.
- **No ha pasado una auditoría externa.**
