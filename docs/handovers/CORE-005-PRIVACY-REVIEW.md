# CORE-005: authorization, privacy and retention review

For Moayed Mohamed, on [#47](https://github.com/Moayed8728/Platera/issues/47). Reviewed on 25 December 2026 at `569d04f`: the [planning and adaptation draft](../contracts/planning-adaptation-draft.openapi.yaml), its [handover](CORE-005-PLANNING-ADAPTATION.md) and the [ingredient picker](CORE-005-INGREDIENT-PICKER.md). Prepared with AI assistance (Claude Code) for Omar Elnamla. **It is a draft review, not Omar Elnamla's approval.**

The handover records Omar Elnamla's approval as reported by Moayed. #47 asks for actual reviewers and links, so Omar Elnamla should confirm it in their own words on the issue. No endpoint in either draft is live: any route that is not listed in the security configuration is refused.

## Ready to accept

| Point | Why |
|---|---|
| Ingredient picker access | `/api/v1/merchant/**` already requires an approved merchant: signed out gets 401; customers, administrators and pending merchants get 403. The response holds only an ID and a name. No security change is needed |
| Ownership | Java takes the customer from the session. Another customer's plan answers 404. Request bodies reject a customer or account ID |
| Python boundary | Python gets no account ID, raw text or image, and stores nothing |
| Consent | Learning is off by default. With consent off, feedback is refused and not stored. Opting out deletes the learned state |
| Retention periods | Plans and feedback 30 days, inactive pantry 90 days with notice, replay receipts 24 hours. They match decision D22 |

## Change before a provider is built

1. **Name the customer role.** The new customer operations only say "signed in". The accepted recommendation operation says `x-required-role: customer`. Without it, merchants and administrators could be let in. Add the role to all of them. The provider's change then adds the routes to the security configuration with `hasRole(CUSTOMER)`, as for the cart, and Omar Elnamla reviews it.
2. **Decide how allergies are stored.** A plan keeps its constraints for 30 days, including allergies and dietary restrictions. That is health information, and D22 does not mention it. The fields also accept any text up to 80 characters, although the handover says no raw text is stored. Accept only codes from a fixed list, tell the customer that they are saved with the plan, and never log them.
3. **Say what happens to feedback after a reset or opt-out.** Both delete the learned state, but the feedback events may stay for up to 30 days, and the learned state could be rebuilt from them. Delete the events at the same time.
4. **Let customers delete a saved plan.** The draft has no delete operation, so a plan with allergy data stays until it expires.
5. **Say where `snapshotId` comes from.** Every plan request needs one, but no operation returns it before the first plan. State which response issues it, that it belongs to one customer, and that it expires within 24 hours.

## Needs an owner

- **Expiry jobs.** The 24-hour, 30-day and 90-day limits need something that deletes the rows. No such job exists. The change that creates each table should include its cleanup and a test.
- **Account deletion.** The draft relies on it, but accounts can only be disabled today. Decide whether disabling an account also deletes its plans, pantry and learned state.
- **Browser access.** Development CORS does not allow `DELETE` or the `Idempotency-Key` header on the new routes. Both belong in the provider's change.

## For Omar Elnamla to record on #47

- The picker: accept or amend.
- The three retention periods and the 24-hour receipts: accept or amend each one.
- Points 1 to 5: agree or change them, then approve the revised file by its commit.
