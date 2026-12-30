**[Leer en español](security.es.md)** · [Back to the start](../README.md)

# Security

There's a form open to the internet and a model that believes what it reads. This is what I've covered, with the test that checks each thing.

| What can happen | What stops it |
|---|---|
| A stranger looks for the n8n editor | The public door serves one path and the editor is on another port.<br><sub>`test_the_public_door_serves_one_thing`</sub> |
| The first visitor becomes the owner of n8n | The owner is created before the first start.<br><sub>`test_the_owner_already_exists`</sub> |
| A customer hides an order in the message | The model has no tools or keys. It writes a paragraph and a person reads it.<br><sub>`test_a_message_with_an_order_inside…`</sub> |
| A customer draws a fake "Approve" button | Their message is shown as text.<br><sub>`test_a_customer_cannot_draw_a_button…`</sub> |
| Two people approve the same reply | Postgres hands each enquiry over once.<br><sub>`test_nothing_goes_out_until…`</sub> |
| Somebody floods the form | Ten a minute per visitor, counted by the address Caddy sees.<br><sub>`test_one_visitor_cannot_use_up…`</sub> |
| A container is taken over | Read-only disk, no privileges, only its own secrets and no way out to the internet, except Caddy.<br><sub>`test_there_is_no_way_out…`</sub> |

Images are pinned by digest. Dependabot proposes updates every month, and the `known-holes` workflow scans the image we build every week.

## What it doesn't stop

- Somebody who can edit the workflows can send an email without asking anybody. Keep the office door inside the VPN and give the editor's password to few people.
- Anybody with the approval link can decide. It's signed and only works through the office door. In the demo the mail is read through that same door, and getting to it is enough.
- The backups have personal data and aren't encrypted. Take them to another machine with something like restic or age.
- Root on the server can read everything, `secrets/` too.
- The "possible injection" flag only knows a few phrases. It's a hint for the person who reads.
- The `enquiries` table keeps everything. n8n deletes its finished runs after a week, but for the table you have to set a period and delete the data yourself.

Nobody from outside has audited this.
