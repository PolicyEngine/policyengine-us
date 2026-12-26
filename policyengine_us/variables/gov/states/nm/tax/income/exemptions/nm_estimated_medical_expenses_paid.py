from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income.exemptions._cents import cents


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
        "dependent's. Long-term care premiums count up to the federal limit "
        "for the insured person's age (eligible_long_term_care_premiums). "
        "Over the filers, the amounts add up to the computed "
        "itemized_medical_expenses plus "
        "itemized_medical_expenses_applied_exclusion. Supply "
        "nm_qualifying_medical_expenses_paid when the payers are known."
    )

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        long_term_care = cents(person("eligible_long_term_care_premiums", period))
        other = cents(person("other_medical_expenses", period))
        premiums = cents(person("medical_expense_health_insurance_premiums", period))
        # As in the federal subtotal, a dependent's own health insurance
        # premiums do not count, nor do the long-term care premiums that a
        # dependent deducted on their own return.
        deducted = cents(
            person("self_employed_health_insurance_ald_long_term_care_part", period)
        )
        care_of_dependents = person.tax_unit.sum(
            person("is_tax_unit_dependent", period)
            * (long_term_care - deducted + other)
        )
        share = care_of_dependents / max_(person.tax_unit.sum(filer), 1)
        return filer * (premiums + long_term_care + other + share) / 100
