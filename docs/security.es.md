**[Read in English](security.md)** · [Volver al principio](../README.es.md)

# Seguridad

Hay un formulario abierto a internet y un modelo que se cree lo que lee. Debajo de cada medida está su prueba.

| Qué puede pasar | Qué lo para |
|---|---|
| Un desconocido busca el editor de n8n | La puerta de la calle sirve una sola ruta. El editor está en otro puerto.<br><sub>`test_the_public_door_serves_one_thing`</sub> |
| El primero que entra se queda como dueño de n8n | El dueño ya está creado antes de arrancar.<br><sub>`test_the_owner_already_exists`</sub> |
| Un cliente esconde una orden en el mensaje | El modelo no tiene herramientas ni claves. Escribe un párrafo y lo lee una persona.<br><sub>`test_a_message_with_an_order_inside…`</sub> |
| Un cliente dibuja un botón falso de «Aprobar» | Su mensaje sale como texto.<br><sub>`test_a_customer_cannot_draw_a_button…`</sub> |
| Dos personas aprueban la misma respuesta | Postgres entrega cada consulta una vez.<br><sub>`test_nothing_goes_out_until…`</sub> |
| Alguien inunda el formulario | Diez por minuto y visitante, según la dirección que ve Caddy.<br><sub>`test_one_visitor_cannot_use_up…`</sub> |
| Alguien se hace con un contenedor | Disco de solo lectura, sin privilegios y con sus secretos nada más. A internet solo sale Caddy.<br><sub>`test_there_is_no_way_out…`</sub> |

Las imágenes van fijadas por su huella. Dependabot propone actualizaciones cada mes y el flujo `known-holes` escanea cada semana la que construimos.

## Lo que no para

- A quien pueda editar los flujos, que puede hacer uno que envíe correos sin preguntar. Deja la puerta de la oficina dentro de la VPN y da la contraseña del editor a poca gente.
- A quien tenga el enlace de aprobación. Va firmado y solo funciona por la puerta de la oficina, pero en la demo el correo se lee por esa misma puerta y basta con llegar a ella.
- Las copias llevan datos personales y no van cifradas. Llévalas a otra máquina con algo como restic o age.
- Si alguien es root en el servidor lo tiene todo, también `secrets/`.
- La marca de «posible engaño» solo conoce unas cuantas frases. Es una pista para quien lee.
- La tabla de consultas no se borra nunca sola. n8n sí olvida sus ejecuciones a la semana. El plazo de la tabla lo tienes que poner tú.

No ha pasado ninguna auditoría externa.
