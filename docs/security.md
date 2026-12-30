**[Leer en español](security.es.md)** · [Back to the start](../README.md)

# Security

The cases considered here are a stranger on the internet, a customer who tries to sneak something into the message, a model that gets fooled and a mistake of our own. Under each measure is the test or check that covers it.

| Risk | Measure |
|---|---|
| A stranger finds the n8n editor | The public door serves one path. The editor is on another port, which can be on a VPN address only.<br><sub>`test_the_public_door_serves_one_thing`</sub> |
| The first visitor becomes the owner of n8n | The owner is created before the first start, with a random password.<br><sub>`test_the_owner_already_exists`</sub> |
| A customer hides an order in the message | The model has no tools, keys or addresses. It can only write a paragraph, which goes through the rules and then to a person.<br><sub>`test_a_message_with_an_order_inside…`</sub> |
| A customer draws a fake "Approve" button | The approval page shows their message as text.<br><sub>`test_a_customer_cannot_draw_a_button…`</sub> |
| A mail scanner opens the approval link | The link only opens a form. The decision is made when the form is submitted.<br><sub>`test_nothing_goes_out_until…`</sub> |
| Somebody clicks twice, or two people answer | The database hands an enquiry over once.<br><sub>The same test</sub> |
| The step that records the approval is missing, or a run repeats | The workflow's database user can only call six functions, and each one demands the state before it.<br><sub>`test_the_workflow_role_cannot_skip_the_approval`</sub> |
| Somebody floods the form | Ten a minute per visitor, sixty in all. It counts the address Caddy sees and ignores the one the visitor claims.<br><sub>`test_one_visitor_cannot_use_up…`</sub> |
| The model invents a price | The rules refuse the draft and the template is used.<br><sub>`policy/tests`</sub> |
| A container is taken over | Read-only disk, no privileges, and only its own secrets. Only Caddy has a route to the internet, and the rules, the model and the panels cannot reach the mail.<br><sub>`test_there_is_no_way_out…`, `test_the_rules_cannot_even_find_the_mail…` and `./stack check`</sub> |
| The disk dies | Nightly copy, checked when made. Restoring it is part of the tests.<br><sub>`test_a_copy_brings_everything_back…`</sub> |
| A service stops working | The office gets an email that does not go through n8n, because n8n may be what is broken.<br><sub>`tests/test_alerts.py`</sub> |
| An image has a known vulnerability | Pinned by digest, monthly update proposals, and a weekly scan of what we build.<br><sub>The `known-holes` workflow</sub> |

## Limits

- The database protects from mistakes, but it does not stop somebody who can edit the workflows, and a workflow can send an email without asking anybody. Keep the office door inside the VPN and give the editor's password to few people.
- Anybody with the approval link can decide. The link is signed and only works through the office door, which is another reason to keep that door inside the VPN. In the demo the mail can be read through the same door, so reaching it is enough to decide.
- The copies hold personal data and are not encrypted. They are only readable by the user who makes them. Send them to another machine with something that encrypts, such as restic or age.
- Anybody with root on the server has access to everything, including `secrets/`.
- The injection flag looks for well-known phrases, so take it only as a hint to read with more care. The real protection is that the model has no way to act.
- The rules catch a price or a link, but they can't tell if something is true. When we measured it, the model claimed to have found an invoice it had never seen, and only the person who reads the draft can notice that.
- n8n forgets finished runs after a week, but the enquiries table keeps everything. How long to keep it depends on each business, so you have to set a period and delete the data yourself.
- It has not been through an outside audit.
