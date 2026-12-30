**[Read in English](security.md)** · [Volver al principio](../README.es.md)

# Seguridad

Aquí se tienen en cuenta cuatro casos: un desconocido de internet, un cliente que intenta colar algo en el mensaje, un modelo al que engañan y un despiste nuestro. Debajo de cada medida está la prueba que la comprueba.

| Riesgo | Medida |
|---|---|
| Un desconocido encuentra el editor de n8n | La puerta de la calle sirve una sola ruta. El editor está en otro puerto, que se puede dejar solo en una dirección de VPN.<br><sub>`test_the_public_door_serves_one_thing`</sub> |
| El primero que entra se queda como dueño de n8n | El dueño se crea antes del primer arranque, con una contraseña al azar.<br><sub>`test_the_owner_already_exists`</sub> |
| Un cliente esconde una orden en el mensaje | El modelo no tiene herramientas, claves ni direcciones. Solo puede escribir un párrafo, que pasa por las reglas y después lo lee una persona.<br><sub>`test_a_message_with_an_order_inside…`</sub> |
| Un cliente dibuja un botón falso de «Aprobar» | La página de aprobación enseña su mensaje como texto.<br><sub>`test_a_customer_cannot_draw_a_button…`</sub> |
| Un antivirus de correo abre el enlace de aprobación | El enlace solo abre un formulario. Hasta que no se envía, no hay decisión.<br><sub>`test_nothing_goes_out_until…`</sub> |
| Alguien pulsa dos veces, o contestan dos personas | La base de datos entrega cada consulta una sola vez.<br><sub>La misma prueba</sub> |
| Falta el paso que apunta la aprobación, o una ejecución se repite | El usuario del flujo en la base de datos solo puede llamar a seis funciones, y cada una exige el estado anterior.<br><sub>`test_the_workflow_role_cannot_skip_the_approval`</sub> |
| Alguien inunda el formulario | Diez envíos por minuto y visitante, sesenta en total. Se cuenta la dirección que ve Caddy, aunque el visitante diga otra.<br><sub>`test_one_visitor_cannot_use_up…`</sub> |
| El modelo se inventa un precio | Las reglas rechazan el borrador y se usa la plantilla.<br><sub>`policy/tests`</sub> |
| Alguien toma el control de un contenedor | Disco de solo lectura, sin privilegios y solo sus secretos. El único con salida a internet es Caddy, y las reglas, el modelo y los paneles no llegan al correo.<br><sub>`test_there_is_no_way_out…`, `test_the_rules_cannot_even_find_the_mail…` y `./stack check`</sub> |
| Se muere el disco | Copia cada noche, comprobada al hacerla. Restaurarla es parte de las pruebas.<br><sub>`test_a_copy_brings_everything_back…`</sub> |
| Un servicio deja de funcionar | La oficina recibe un correo que no pasa por n8n, porque lo que ha fallado puede ser n8n.<br><sub>`tests/test_alerts.py`</sub> |
| Una imagen tiene una vulnerabilidad conocida | Fijadas por su huella, con propuestas de actualización cada mes y un escaneo semanal de lo que construimos.<br><sub>El flujo `known-holes`</sub> |

## Límites

- La base de datos protege de errores, pero no para a una persona que pueda editar los flujos, y un flujo puede enviar un correo sin preguntar a nadie. Deja la puerta de la oficina dentro de la VPN y da la contraseña del editor a poca gente.
- Con el enlace de aprobación, cualquiera puede decidir. Va firmado y solo funciona por la puerta de la oficina, otro motivo para dejarla dentro de la VPN. En la demo, por esa misma puerta se lee el correo, así que basta con llegar a ella para poder decidir.
- Las copias llevan datos personales y no van cifradas. Solo las puede leer el usuario que las hace. Llévalas a otra máquina con algo que cifre, como restic o age.
- Quien sea root en el servidor tiene acceso a todo, incluida la carpeta `secrets/`.
- La marca de «posible engaño» busca frases conocidas y solo es una pista para leer con más cuidado. La protección de verdad es que el modelo no puede hacer nada por su cuenta.
- Las reglas pillan un precio o un enlace, pero no saben si algo es verdad. Al medirlo, el modelo aseguró haber encontrado una factura que no había visto, y eso solo lo puede notar la persona que lee el borrador.
- n8n olvida las ejecuciones terminadas a la semana, pero la tabla de consultas lo guarda todo. El plazo depende de cada empresa, así que tienes que fijarlo tú y borrar los datos.
- No ha pasado una auditoría externa.
