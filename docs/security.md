**[Leer en español](security.es.md)** · [Back to the start](../README.md)

# Security: what could go wrong, and what stops it

Four people to think about: a stranger on the internet, a customer who writes something clever, a model that gets fooled, and one of us having a bad day.

Each row says what stops it and where that is checked. If there is no check, it says so.

| What could happen | What stops it | Checked in |
|---|---|---|
| A stranger finds the n8n editor | The public door serves one path. The editor is on another port, which can live on a VPN address | `test_the_public_door_serves_one_thing` |
| The first visitor becomes the owner of n8n | The owner is created before the first start, with a random password | `test_the_owner_already_exists` |
| A customer hides an order in the message | The model has no tools, no keys and no addresses. Whatever it writes is one paragraph that goes through the rules and then to a person | `test_a_message_with_an_order_inside…` |
| A customer draws a fake "Approve" button | The approval page shows their message as text | `test_a_customer_cannot_draw_a_button…` |
| A mail scanner opens the approval link | Opening shows a form. Only submitting it decides | `test_nothing_goes_out_until…` |
| Somebody clicks twice, or two people answer | The database hands an enquiry over once | the same test |
| Somebody changes the workflow and skips the approval | The workflow's database user can only call six functions, and each one demands the state before it | `test_the_workflow_role_cannot_skip_the_approval` |
| The model invents a price | The rules refuse the draft and the template goes on | `policy/tests` |
| A container is taken over | No route to the internet, read-only disk, no privileges, one secret each | `test_there_is_no_way_out…` and `./stack check` |
| The disk dies | Nightly copy, checked when made. Restoring it is part of the tests | `test_a_copy_brings_everything_back…` |
| It breaks and nobody notices | An email that does not go through n8n, because n8n may be what is broken | `tests/test_alerts.py` |
| An image has a known hole | Pinned by digest, weekly proposals, and a scan of what we build | the `known-holes` job |

## What this does not cover

- **The approval link is a key.** Whoever has it can decide. It is signed and only works through the office door, so keep that door inside the VPN.
- **The copies are not encrypted** and hold personal data. They are only readable by the user who makes them. Send them to another machine with something that encrypts, such as restic or age.
- **Whoever has root on the server has everything**, including `secrets/`.
- **The injection flag is a hint, not a wall.** It looks for well-known phrases, and it is there so the person reads with more care. What protects is that the model cannot do anything.
- **The rules look at form, not at truth.** They catch a price or a link. They do not catch a polite sentence that is wrong. That is what the person is for.
- **How long data is kept.** n8n forgets finished runs after a week. The enquiries table keeps everything until you decide a period and delete: that is a decision for each business, and here it is not made for you.
- **It has not been through an outside audit.**
