from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class ks_ui_monetarily_eligible(Variable):
    documentation = """
    Monetarily eligible for Kansas Unemployment Insurance: base-period wages of
    at least 30 times the weekly benefit amount, wages in more than one quarter
    and, for a claimant with an earlier benefit year, enough insured wages
    since the earlier claim (ks_ui_meets_requalifying_test), all from K.S.A.
    44-705(e).

    The formula also rejects wage inputs that no real four-quarter base period
    could produce: base-period wages, high-quarter wages and the number of
    quarters with wages must meet the necessary conditions listed in the
    _ui_wage_records module docstring. This is an input-consistency check, not
    a statutory test. High-quarter wages left at zero make the claimant
    ineligible.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Kansas Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.eligibility
        wba = person("ks_ui_weekly_benefit_amount", period)
        bpw = person("ks_ui_base_period_wages", period)
        quarters = person("ks_ui_quarters_with_wages", period)
        wage_record_fits = ui_wage_record_fits(
            bpw,
            person("ks_ui_high_quarter_wages", period),
            quarters_with_wages=quarters,
        )
        return (
            wage_record_fits
            & (bpw >= p.wba_multiplier * wba)
            & (quarters >= p.quarters_with_wages)
            & person("ks_ui_meets_requalifying_test", period)
        )
