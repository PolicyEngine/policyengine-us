from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_authorization_date import (
    confirmed_months,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income_person import (
    applying_parents,
)
from policyengine_us.variables.gov.states.ma.eec.ccfa.eligibility.ma_ccfa_family_size import (
    family_size,
)
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


class ma_ccfa_family_size_in_month(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Family size for Massachusetts Child Care Financial Assistance this month"
    documentation = (
        "Count applying parents and their dependents, honoring a reported size. "
        "During a confirmed authorization an arriving parent does not increase "
        "the assessed size until a fresh decision."
    )
    # PDF pages 4-5
    reference = "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        parent = applying_parents(person, period)
        # An arriving parent does not start a new family assessment. Keep
        # the approved parent count while the fee chart updates in October.
        elapsed = confirmed_months(spm_unit, period)
        for offset in np.unique(elapsed[elapsed > 0]):
            start = period.offset(-int(offset), MONTH)
            approved = applying_parents(person, start)
            continuing = spm_unit.project(elapsed == offset)
            parent = where(continuing & ~approved, False, parent)
        changed = spm_unit.any(parent != person("ma_ccfa_is_parent", year))
        # Dependents on the applying return still count, including relatives
        # who are not themselves parents of a child receiving assistance.
        dependent = person("is_tax_unit_dependent", year)
        child = dependent & person("is_child", year)
        relative = dependent & person("is_related_to_head_or_spouse", year)
        # A roster in a different home can mask the other family's filer.
        removed = (
            person("ma_ccfa_is_parent_in_month", period)
            | person("is_tax_unit_head_or_spouse", year)
        ) & ~parent
        separate = person.tax_unit.any(removed) & ~person.tax_unit.any(parent)
        attending = person("ma_ccfa_eligible_child", period) & (
            person("childcare_attending_days_per_month", year) > 0
        )
        outside = (
            separate
            & person.tax_unit.any(child)
            & ~person.tax_unit.any(attending)
            & spm_unit.project(spm_unit.any(attending))
        )
        size = family_size(spm_unit, year, parent) - spm_unit.sum(
            outside & (child | relative)
        )
        reported, supplied = reported_amount(spm_unit, "spm_unit_size", year)
        annual, explicit = reported_amount(spm_unit, "ma_ccfa_family_size", year)
        return where(explicit | ~changed, annual, where(supplied, reported, size))
