**[Leer en español](security.es.md)** · [Back to the start](../README.md)

# Security: what could go wrong, and what stops it

Four people to think about: a stranger on the internet, a customer who writes something clever, a model that gets fooled, and one of us having a bad day.

Each row says what stops it and where that is checked. If there is no check, it says so.

| What could happen | What stops it |
|---|---|
| **A stranger finds the n8n editor** | The public door serves one path. The editor is on another port, which can live on a VPN address only.<br><sub>Checked in `test_the_public_door_serves_one_thing`</sub> |
| **The first visitor becomes the owner of n8n** | The owner is created before the first start, with a random password.<br><sub>Checked in `test_the_owner_already_exists`</sub> |
| **A customer hides an order in the message** | The model has no tools, no keys and no addresses. Whatever it writes is one paragraph that goes through the rules and then to a person.<br><sub>Checked in `test_a_message_with_an_order_inside…`</sub> |
| **A customer draws a fake "Approve" button** | The approval page shows their message as text.<br><sub>Checked in `test_a_customer_cannot_draw_a_button…`</sub> |
| **A mail scanner opens the approval link** | Opening shows a form. Only submitting it decides.<br><sub>Checked in `test_nothing_goes_out_until…`</sub> |
| **Somebody clicks twice, or two people answer** | The database hands an enquiry over once.<br><sub>Checked in the same test</sub> |
| **The step that records the approval is missing, or a run repeats** | The workflow's database user can only call six functions, and each one demands the state before it.<br><sub>Checked in `test_the_workflow_role_cannot_skip_the_approval`</sub> |
| **Somebody floods the form** | Ten a minute per visitor, sixty in all. What counts is the address Caddy sees, not the one the visitor claims.<br><sub>Checked in `test_one_visitor_cannot_use_up…`</sub> |
| **The model invents a price** | The rules refuse the draft and the template goes on.<br><sub>Checked in `policy/tests`</sub> |
| **A container is taken over** | Read-only disk, no privileges, and only its own secrets. None but Caddy has a route to the internet, and the rules, the model and the panels cannot reach the mail.<br><sub>Checked in `test_there_is_no_way_out…`, `test_the_rules_cannot_even_find_the_mail…` and `./stack check`</sub> |
| **The disk dies** | Nightly copy, checked when made. Restoring it is part of the tests.<br><sub>Checked in `test_a_copy_brings_everything_back…`</sub> |
| **It breaks and nobody notices** | An email that does not go through n8n, because n8n may be what is broken.<br><sub>Checked in `tests/test_alerts.py`</sub> |
| **An image has a known hole** | Pinned by digest, monthly update proposals, and a weekly scan of what we build.<br><sub>Checked in the `known-holes` workflow</sub> |

## What this does not cover

- **Whoever can edit the workflows can do what a workflow can**, and that includes sending an email without asking anybody. The database protects from mistakes, not from that person. Keep the office door inside the VPN and give that password to few people.
- **The approval link is a key.** Whoever has it can decide. It is signed and only works through the office door, so keep that door inside the VPN. In the demo, whoever gets to that door can read the mail too, and therefore decide.
- **The copies are not encrypted** and hold personal data. They are only readable by the user who makes them. Send them to another machine with something that encrypts, such as restic or age.
- **Whoever has root on the server has everything**, including `secrets/`.
- **The injection flag is a hint, not a wall.** It looks for well-known phrases, and it is there so the person reads with more care. What protects is that the model cannot do anything.
- **The rules look at form, not at truth.** They catch a price or a link. They do not catch a polite sentence that is wrong: when we measured it, the model claimed to have found an invoice it had never seen. That is what the person is for.
- **How long data is kept.** n8n forgets finished runs after a week. The enquiries table keeps everything until you decide a period and delete: that is a decision for each business, and here it is not made for you.
- **It has not been through an outside audit.**
