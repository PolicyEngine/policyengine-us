from policyengine_us.model_api import *
from policyengine_core.periods import instant
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    is_tanf_parent,
    outside_case,
)


class mt_tanf_payment_eligible_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible parent for Montana Temporary Assistance for Needy Families (TANF) payment"
    reference = (
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=37.78.206",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        eligible_requirements = person("mt_tanf_payment_eligible_requirements", period)
        outside, _ = outside_case(person, period, parameters)
        parent = is_tanf_parent(person, period) & ~outside
        paid = parent & eligible_requirements
        if not instant("2013-07-01") <= period.start < instant("2015-01-01"):
            return paid

        # Before 2015 the demographic test still counts a child in paid
        # foster care. Restrict the exception to the child and both named
        # parents so another possible case in the home keeps its treatment.
        year = period.this_year
        unit = person.spm_unit
        foster = person("mt_tanf_eligible_child", period) & person(
            "is_in_foster_care", period
        )
        named = linked_child_count(person, year, foster) > 0
        family = (
            (person.household.nb_persons() == 3)
            & (unit.nb_persons() == 3)
            & unit.any(foster)
            & (unit.sum(paid & named) == 2)
        )
        tanf = parameters(period).gov.states.mt.dhs.tanf
        pregnant = person("is_pregnant", year)
        qualifies = (
            paid
            & named
            & pregnant
            & (person("current_pregnancy_month", period) >= tanf.pregnancy_month)
        )
        # ARM 37.78.206(2)(e) and 37.78.208 give her a case of her own.
        spouse = family & paid & named & ~pregnant & person.marital_unit.any(qualifies)
        # Check each source before disregards, including offsetting amounts.
        sources = tanf.income.sources
        for source in (*sources.earned, *sources.unearned):
            spouse = spouse & (person(source, period) == 0)
        return paid & ~spouse
