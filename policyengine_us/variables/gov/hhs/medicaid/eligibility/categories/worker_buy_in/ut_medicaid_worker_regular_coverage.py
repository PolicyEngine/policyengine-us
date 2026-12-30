from policyengine_us.model_api import *


class ut_medicaid_worker_regular_coverage(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    defined_for = StateCode.UT
    label = "Verified Utah SSI, SSI-protected or 100% poverty Medicaid eligibility"
    documentation = (
        "Report approval under an SSI, SSI-protected or 100% poverty aged, "
        "blind or disabled group in the month it applies. A supplied monthly "
        "Medicaid category takes precedence over reported annual eligibility. "
        "Do not infer approval from the worker's income alone. Utah uses "
        "separate disability findings, deeming rules and asset limits."
    )
    reference = (
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/314_Medicaid_Work_Incentive_Program_%28MWI%29.htm",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/303-2_Proof_of_Blindness_or_Disability.htm",
        "https://oepmanuals.dhhs.utah.gov/500_Assets/503_Household_Size_and_Asset_Limits.htm",
    )

    def formula_2026(person, period, parameters):
        # Read only reported determinations. The calculated category may
        # itself depend on MWI, and a yearly screen cannot date a change.
        sim = person.simulation
        if has_input_for_period(sim, "medicaid_category_monthly", period):
            category = person("medicaid_category_monthly", period)
            group = category.possible_values
            return (category == group.SENIOR_OR_DISABLED) | (
                category == group.SSI_RECIPIENT
            )
        approved = person.filled_array(False)
        for name in (
            "is_optional_senior_or_disabled_for_medicaid",
            "is_ssi_recipient_for_medicaid",
        ):
            if has_input_for_period(sim, name, period.this_year):
                approved |= person(name, period.this_year)
        return approved
