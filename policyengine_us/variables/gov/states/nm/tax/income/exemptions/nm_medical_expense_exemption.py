from policyengine_us.model_api import *

# Amounts a caller can supply for the return as a whole.
RETURN_LEVEL_EXPENSES = [
    "itemized_medical_expenses",
    "itemized_medical_expenses_long_term_care_premiums",
]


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
        "Each head or spouse aged 65 or older gets the exemption when their own "
        "payments exceed the threshold; spouses' payments are not pooled. "
        "Payments are gross unreimbursed costs, including premiums deducted "
        "through the federal self-employed health insurance ALD. "
        "A filer's nm_qualifying_medical_expenses_paid for the tax year gives "
        "them; if only one spouse reports it, the other paid the rest of the "
        "return's expenses. Without any report, "
        "nm_estimated_medical_expenses_paid derives them from the person-level "
        "inputs. A caller-supplied itemized_medical_expenses (or "
        "itemized_medical_expenses_long_term_care_premiums) does not say who "
        "paid, so without a report it can establish only one exemption for the "
        "return. A supplied subtotal is used unchanged, even with components, "
        "plus any exclusion supplied in "
        "itemized_medical_expenses_applied_exclusion. "
        "This assumes qualifying costs were funded from income included in AGI."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        simulation = tax_unit.simulation
        p = parameters(
            period
        ).gov.states.nm.tax.income.exemptions.unreimbursed_medical_care_expense
        # NMSA 7-2-5.9(A) allows the exemption to "any individual sixty-five
        # years of age or older" for expenses "paid by the individual for that
        # individual or for the individual's spouse or dependent", and 7-2-2(I)
        # defines an individual as a natural person. So each spouse tests their
        # own payments, and a dependent aged 65 or older does not qualify the
        # return.
        # Candidate: us-nm:medical-exemption-two-qualifying-spouses
        filer = person("is_tax_unit_head_or_spouse", period)
        eligible_filer = filer & (person("age", period) >= p.age_eligibility)
        # The return's gross expenses: restore the premiums that the federal
        # subtotal leaves out.
        total = add(
            tax_unit,
            period,
            [
                "itemized_medical_expenses",
                "itemized_medical_expenses_applied_exclusion",
            ],
        )
        # Only reports for this tax year establish who paid the expenses.
        reported = person("nm_qualifying_medical_expenses_paid", period)
        has_report = (
            filer
            & (reported >= 0)
            & has_input_for_period(
                simulation, "nm_qualifying_medical_expenses_paid", period
            )
        )
        any_report = tax_unit.any(has_report)
        # One spouse's report leaves the rest of the expenses to the other.
        rest = np.round(max_(total - tax_unit.sum(has_report * reported), 0), 2)
        paid = select(
            [has_report, tax_unit.project(any_report)],
            [reported, tax_unit.project(rest)],
            default=person("nm_estimated_medical_expenses_paid", period),
        )
        # NMSA 7-2-5.9(A) requires expenses that "exceed twenty-eight thousand
        # dollars ($28,000)", but the PIT-ADJ line 18 instructions say expenses
        # "of $28,000 or more" qualify. The model follows the statute, so
        # expenses of exactly $28,000 do not qualify.
        exemptions = tax_unit.sum(eligible_filer & (paid > p.min_expenses))
        if any(
            has_input_for_period(simulation, name, period)
            for name in RETURN_LEVEL_EXPENSES
        ):
            # A return-level amount does not say who paid.
            one_exemption = tax_unit.any(eligible_filer) & (total > p.min_expenses)
            exemptions = where(any_report, exemptions, one_exemption)
        # Neither 7-2-5.9 nor the PIT-ADJ line 18 instructions halve the
        # exemption for married individuals filing separately. Sections that
        # do, such as the 65+ medical care credit (7-2-18.13(B)) and the organ
        # donation deduction (7-2-36(B), the next PIT-ADJ line), say so.
        return exemptions * p.amount
