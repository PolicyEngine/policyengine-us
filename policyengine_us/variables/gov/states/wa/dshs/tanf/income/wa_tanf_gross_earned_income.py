from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_assistance_school_status import (
    WACashAssistanceSchoolStatus,
)


class wa_tanf_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF and RCA gross earned income after student exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/rcw/default.aspx?cite=74.08A.230",
        "https://www.dshs.wa.gov/income-special-types",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        people = spm_unit.members
        excluded = school_earnings_excluded(people, period)
        earnings = people("tanf_gross_earned_income", period)
        return spm_unit.sum(where(excluded, 0, earnings))


def school_earnings_excluded(people, period):
    year = period.this_year
    age = people("wa_cash_assistance_age", period)
    status = people("wa_cash_assistance_school_status", period)
    status_values = WACashAssistanceSchoolStatus
    use_annual = status == status_values.UNSPECIFIED

    secondary = people("is_in_secondary_school", year) | people(
        "technical_institution_student", year
    )
    enrolled = where(
        use_annual,
        secondary | people("is_full_time_college_student", year),
        status != status_values.NOT_ENROLLED,
    )
    qualifying_secondary = where(
        use_annual,
        secondary & people("is_full_time_student", year),
        status == status_values.QUALIFYING_SECONDARY,
    )

    # WAC 388-450-0070 and DSHS guidance exclude an enrolled minor's
    # earnings regardless of course load or work hours.
    return ((age < 18) & enrolled) | ((age < 19) & qualifying_secondary)
