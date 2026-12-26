from policyengine_us.model_api import *


class nm_estimated_medical_expenses_paid(Variable):
    value_type = float
    entity = Person
    label = "New Mexico medical expenses each filer is estimated to have paid"
    unit = USD
    definition_period = YEAR
    # NMSA 7-2-5.9(A) (PDF page 41).
    reference = "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=41"
    defined_for = StateCode.NM
    documentation = (
        "The head's and the spouse's own unreimbursed medical payments, before "
        "any self-employed health insurance deduction. NMSA 7-2-5.9(A) counts "
        "expenses 'paid by the individual for that individual or for the "
        "individual's spouse or dependent'. Health insurance premiums sit on "
        "the person who paid them. Other medical expenses and long-term care "
        "premiums sit on the person cared for or insured, so this assumes that "
        "each filer paid their own, and that a couple paid equal shares of a "
        "dependent's. Over the filers, the amounts add up to the computed "
        "itemized_medical_expenses plus "
        "itemized_medical_expenses_applied_exclusion. Supply "
        "nm_qualifying_medical_expenses_paid when the payers are known."
    )

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        own = add(
            person,
            period,
            [
                "medical_expense_health_insurance_premiums",
                "eligible_long_term_care_premiums",
                "other_medical_expenses",
            ],
        )
        # As in the federal subtotal, a dependent's own health insurance
        # premiums do not count, nor do the long-term care premiums that a
        # dependent deducted on their own return.
        care_of_dependents = person.tax_unit.sum(
            person("is_tax_unit_dependent", period)
            * (
                person("eligible_long_term_care_premiums", period)
                - person(
                    "self_employed_health_insurance_ald_long_term_care_part", period
                )
                + person("other_medical_expenses", period)
            )
        )
        filers = person.tax_unit.sum(filer)
        paid = own + care_of_dependents / max_(filers, 1)
        # Payments that add up to a whole cent can miss it in float32, which
        # would put exactly $28,000 over the exemption's threshold.
        return filer * np.round(paid, 2)
