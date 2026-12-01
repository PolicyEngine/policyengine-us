from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class part_d_lis_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Income eligible for the Medicare Part D low-income subsidy"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395w-114#a_3_A_ii",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.773#p-423.773(a)(1)",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020055",
    )

    def formula_2006(person, period, parameters):
        p = parameters(period).gov.hhs.medicare.part_d.low_income_subsidy.eligibility
        family_size = person("part_d_lis_family_size", period)
        state_group = person.household("state_group_str", period)
        if period.start.year < 2017:
            guidelines = person.filled_array(0.0)
            for region in ("CONTIGUOUS_US", "AK", "HI"):
                amounts = np.asarray(getattr(p.historical_poverty_guidelines, region))
                size = np.clip(family_size, 1, 8)
                regional = amounts[size - 1] + max_(family_size - 8, 0) * amounts[8]
                guidelines = where(state_group == region, regional, guidelines)
        else:
            guidelines = fpg(family_size, state_group, period, parameters)
        months = 13 - np.clip(person("part_d_lis_application_month", period), 1, 12)
        income_limit = p.income_limit * guidelines * months / MONTHS_IN_YEAR
        return person("part_d_lis_countable_income", period) < income_limit
