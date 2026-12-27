from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import railroad_lump_sums


class ct_c4k_countable_railroad_lump_sums(Variable):
    value_type = float
    entity = Person
    label = "Railroad lump sums counted by Connecticut Care 4 Kids"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-05"

    def formula(person, period, parameters):
        # 17b-749-05(b)(2)(I) exempts "lump sum payments from unearned income
        # sources totaling less than six hundred dollars per calendar year", so
        # payments that reach the threshold count from the first dollar. The rule
        # doesn't say whose payments to total. This totals each person's.
        p = parameters(period).gov.states.ct.oec.c4k.income
        retroactive, other = railroad_lump_sums(person, period)
        total = retroactive + other
        return where(total >= p.lump_sum_threshold, total, 0)
