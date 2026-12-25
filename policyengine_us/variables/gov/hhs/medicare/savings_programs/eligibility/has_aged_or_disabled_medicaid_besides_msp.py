from policyengine_us.model_api import *


class has_aged_or_disabled_medicaid_besides_msp(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Eligible for aged or disabled Medicaid outside Medicare Savings Programs"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_10_E_iv",
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=37",
    )
    documentation = """
    Reading medicaid_category or is_medicaid_eligible here would loop through
    tax and medical expense calculations back to the Part B premium. Test
    the aged, blind and disabled routes directly, before assigning priority.
    Parent, child, pregnancy, young adult and former foster youth routes keep
    their existing premium treatment. CMS manual section 1.6.3 excludes
    section 1115 demonstrations from the all-groups buy-in.
    """

    def formula(person, period, parameters):
        covered = parameters(period).gov.hhs.medicaid.eligibility.categories.covered
        eligible = person("is_pa_ssp_only_for_medicaid", period)
        for route in (
            "is_ssi_recipient_for_medicaid",
            "is_optional_senior_or_disabled_for_medicaid",
        ):
            if route in covered:
                eligible = eligible | person(route, period)
        working = "is_working_disabled_buy_in_for_medicaid"
        if working in covered and _may_have_working_disabled_coverage(person, period):
            eligible = eligible | person(working, period)
        if "is_medically_needy_for_medicaid" in covered:
            eligible = eligible | person(
                "meets_medicaid_medically_needy_limits", period
            )
        return eligible & person(
            "is_federal_medicaid_immigration_status_eligible", period
        )


def _may_have_working_disabled_coverage(person, period):
    # The Illinois financial test reads childcare expenses, which can depend
    # on Part B through Pennsylvania childcare subsidies in a mixed batch.
    # Avoid that calculation when no worker passes a disability screen.
    month = period.first_month
    return (
        has_input_for_period(
            person.simulation, "is_working_disabled_buy_in_for_medicaid", period
        )
        or has_input_for_period(person.simulation, "ca_wdp_eligible", period)
        or has_input_for_period(person.simulation, "il_hbwd_eligible", month)
        or has_input_for_period(person.simulation, "ms_wd_eligible", month)
        or np.any(person("ca_wdp_disability_eligible", period))
        or np.any(person("il_hbwd_disability_eligible", month))
        or np.any(person("ms_wd_disability_eligible", month))
    )
