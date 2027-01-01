from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    eaedc_unearned_income,
    receives_ssi_or_supplement,
)


class ma_eaedc_eligible_disabled_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Disabled dependent whose carer can qualify for Massachusetts EAEDC"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "A disabled tax unit dependent whose gross earned and unearned income "
        "does not exceed the monthly limit. None of it counts when they get SSI "
        "or the State Supplement. The person who cares for them may "
        "apply. The disabled person stays out of the assistance unit, and "
        "their income stays out of its net income."
    )
    # 704.340 is on PDF page 56.
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-250",  # (A)(1), (A)(2)
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-340",
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=56",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-703-620",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.income
        disabled = person("is_disabled", period.this_year)
        dependent = person("is_tax_unit_dependent", period.this_year)
        gross_income = person(
            "ma_tcap_gross_earned_income", period
        ) + eaedc_unearned_income(person, period, parameters, in_unit=False)
        # 704.340: "The rules for counting this income are the same as for an
        # EAEDC applicant or client." 704.250 makes it noncountable on SSI.
        income = where(receives_ssi_or_supplement(person, period), 0, gross_income)
        # 704.340: the income "must not exceed" the limit. Compare whole cents.
        within_limit = np.rint(income * 100) <= np.rint(p.disabled_limit * 100)
        return disabled & dependent & within_limit
