from policyengine_us.model_api import *


class nm_medical_expense_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico unreimbursed medical expense care exemption"
    definition_period = YEAR
    reference = (
        # NMSA 7-2-2(I) and 7-2-5.9(A) (PDF pages 18, 41).
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=18",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=50",
    )
    defined_for = StateCode.NM

    documentation = (
        "When each filer aged 65 or older reports their qualifying expenses "
        "paid for the tax year, each can qualify separately. Otherwise the "
        "return-level subtotal can establish one exemption. "
        "Senior medical exemption based on gross unreimbursed costs paid, "
        "preserving premiums deducted through the federal self-employed health "
        "insurance ALD. The exclusion applied to the federal medical amount is "
        "restored: by the federal formula, or as supplied with a caller's "
        "subtotal in itemized_medical_expenses_applied_exclusion. A "
        "caller-supplied subtotal without that amount is used unchanged even "
        "with components. "
        "This assumes qualifying costs were funded from income "
        "included in AGI. Premium inputs use payer attribution: each person "
        "reports premiums that person paid, including family coverage regardless "
        "of whom it covers. "
        "With a computed subtotal, a supplied applied exclusion covers the "
        "filers' premiums only, so the model also restores the dependents' "
        "computed medical exclusion, as Montana does."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        p = parameters(
            period
        ).gov.states.nm.tax.income.exemptions.unreimbursed_medical_care_expense
        age = person("age", period)
        # Restore premiums excluded from the federal subtotal (computed, or
        # supplied with a caller's subtotal).
        medical_expense = add(
            tax_unit,
            period,
            [
                "itemized_medical_expenses",
                "itemized_medical_expenses_applied_exclusion",
            ],
        )
        # PIT-ADJ line 18 counts costs "for the care of any combination of
        # you, your spouse, or your dependents". A supplied exclusion beside a
        # computed subtotal covers the filers only, so restore the
        # dependents' computed exclusion as well, as Montana does.
        simulation = tax_unit.simulation
        if not has_input_for_period(
            simulation, "itemized_medical_expenses", period
        ) and has_input_for_period(
            simulation, "itemized_medical_expenses_applied_exclusion", period
        ):
            medical_expense = medical_expense + tax_unit(
                "itemized_medical_expenses_excluded_dependent_premiums", period
            )
        # NMSA 7-2-5.9(A) allows the exemption to "any individual sixty-five
        # years of age or older" for expenses paid "for that individual or
        # for the individual's spouse or dependent", and PIT-ADJ line 18 asks
        # whether "you or your spouse are 65 years of age or older". A
        # dependent aged 65 or older does not qualify the return.
        filer = person("is_tax_unit_head_or_spouse", period)
        eligible_filer = filer & (age >= p.age_eligibility)
        # NMSA 7-2-5.9(A) requires expenses that "exceed twenty-eight thousand
        # dollars ($28,000)", but the PIT-ADJ line 18 instructions say expenses
        # "of $28,000 or more" qualify. The model follows the statute, so
        # expenses of exactly $28,000 do not qualify.
        aggregate_eligible = tax_unit.any(eligible_filer) & (
            medical_expense > p.min_expenses
        )
        # Neither 7-2-5.9 nor the PIT-ADJ line 18 instructions halve the
        # exemption for married individuals filing separately. Sections that
        # do, such as the 65+ medical care credit (7-2-18.13(B)) and the organ
        # donation deduction (7-2-36(B), the next PIT-ADJ line), say so.
        # Candidate: us-nm:medical-exemption-two-qualifying-spouses
        # NMSA 7-2-5.9(A) and 7-2-2(I) allow $3,000 per qualifying payer.
        paid = person("nm_qualifying_medical_expenses_paid", period)
        # Only reports for this tax year establish who paid the expenses.
        have_payer_data = has_input_for_period(
            simulation, "nm_qualifying_medical_expenses_paid", period
        ) & tax_unit.all(~eligible_filer | (paid >= 0))
        qualified_count = tax_unit.sum(eligible_filer & (paid > p.min_expenses))
        return where(have_payer_data, qualified_count, aggregate_eligible) * p.amount
