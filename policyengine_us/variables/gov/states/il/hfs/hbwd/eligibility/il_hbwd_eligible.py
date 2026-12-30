from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    _entered,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_209b_ssi_recipient_for_medicaid import (
    meets_209b_ssi_recipient_criteria,
    receives_ssi_for_209b_medicaid,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_optional_senior_or_disabled_income_eligible import (
    meets_optional_income_limit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


class il_hbwd_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Health Benefits for Workers with Disabilities eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
        "https://hfs.illinois.gov/medicalprograms/hbwd.html",
        "https://www.law.cornell.edu/cfr/text/42/435.121",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        age_eligible = person("il_hbwd_age_eligible", period)
        disability_eligible = person("il_hbwd_disability_eligible", period)
        employment_eligible = person("il_hbwd_employment_eligible", period)
        income_eligible = person("il_hbwd_income_eligible", period)
        asset_eligible = person("il_hbwd_asset_eligible", period)
        immigration_eligible = person("il_hfs_immigration_status_eligible", period)
        # 89 Ill. Adm. Code 120.510(b) bars a person who is otherwise eligible for
        # medical assistance without a spenddown. Under 120.510(c) a person
        # eligible only with a spenddown may still choose this program, so
        # medically needy coverage does not count. Nor does the SSI recipient
        # group for a person it covers only after a spenddown (42 CFR
        # 435.121(e)(5)), so an SSI recipient counts only with income within
        # the limit before any spenddown.
        year = period.this_year
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories.covered
        without_spenddown = [
            category
            for category in categories
            if category
            not in (
                "is_medically_needy_for_medicaid",
                "is_ssi_recipient_for_medicaid",
                "is_working_disabled_buy_in_for_medicaid",
                "is_medicaid_1115_mec_adult",
            )
        ]
        # Illinois only has reported section 1115 adult coverage. Evaluating
        # another state's demonstration can lead back to this buy-in when
        # both states appear in one simulation.
        demonstration = "is_medicaid_1115_mec_adult"
        if demonstration in categories and has_input_for_period(
            person.simulation, demonstration, year
        ):
            without_spenddown.append(demonstration)
        ssi_recipient_without_spenddown = (
            "is_ssi_recipient_for_medicaid" in categories
        ) & _ssi_coverage_without_spenddown(person, period, parameters)
        otherwise_eligible = (
            (add(person, year, without_spenddown) > 0) | ssi_recipient_without_spenddown
        ) & person("is_medicaid_immigration_status_eligible", year)

        return (
            age_eligible
            & disability_eligible
            & employment_eligible
            & income_eligible
            & asset_eligible
            & immigration_eligible
            & ~otherwise_eligible
        )


def _ssi_coverage_without_spenddown(person, period, parameters):
    # Reported SSI is a monthly flag. Its December value does not establish
    # receipt in other months. Keep explicit annual category overrides.
    year = period.this_year
    receives_ssi = receives_ssi_for_209b_medicaid(person, period)
    recipient = receives_ssi & meets_209b_ssi_recipient_criteria(
        person, year, parameters
    )
    recipient = _with_override(
        person, year, "is_209b_ssi_recipient_for_medicaid", recipient
    )
    recipient = _with_override(person, year, "is_ssi_recipient_for_medicaid", recipient)
    monthly_income = person(
        "medicaid_optional_senior_or_disabled_countable_income_monthly", period
    )
    income_eligible = meets_optional_income_limit(
        person, year, parameters, monthly_income * MONTHS_IN_YEAR
    )
    return recipient & _with_override(
        person, year, "is_optional_senior_or_disabled_income_eligible", income_eligible
    )


def _with_override(person, year, name, calculated):
    supplied = annual_input(person, year, name)
    if supplied is None:
        return calculated
    entered = _entered(person, name, year)
    return supplied if entered is None else where(entered, supplied, calculated)
