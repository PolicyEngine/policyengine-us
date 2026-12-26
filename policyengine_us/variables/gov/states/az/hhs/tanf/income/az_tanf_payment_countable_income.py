from policyengine_us.model_api import *


class az_tanf_payment_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF income countable toward the payment standard"
    unit = USD
    definition_period = MONTH
    # A.R.S. § 46-292(Q)
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        applicants = person("az_tanf_child_only_applicant", period.this_year)
        qualified = person("is_citizen_or_legal_immigrant", period.this_year)
        child_income = add(
            person,
            period,
            [
                "az_tanf_earned_income_after_disregard_person",
                "tanf_gross_unearned_income",
            ],
        )
        family_income = spm_unit("az_tanf_countable_income", period)
        return where(
            spm_unit.any(applicants),
            spm_unit.sum(child_income * (applicants & qualified)),
            family_income,
        )
