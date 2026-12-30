from policyengine_us.model_api import *


def partnership_profit(person, period):
    """A partner's profit from the business, without the passive part."""
    share = person("partnership_income", period)
    passive = max_(person("passive_partnership_s_corp_income", period), 0)
    # Schedule K-1, box 14, for a partner whose share isn't entered.
    from_work = max_(person("partnership_self_employment_net_earnings", period), 0)
    return where(share == 0, from_work, max_(share - passive, 0))


class snap_gross_self_employment_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP gross self-employment income per person"
    documentation = (
        "Count partnership_income after subtracting positive "
        "passive_partnership_s_corp_income, assigning the passive amount "
        "to the partnership first. When the share is zero, use positive "
        "partnership_self_employment_net_earnings instead. Neither "
        "s_corp_income, which does not identify cash distributions, nor "
        "an unsplit partnership_s_corp_income total identifies a partner's "
        "earnings. Partnership losses cannot be identified as farm losses."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
    unit = USD

    def formula(person, period, parameters):
        # 7 CFR 273.11(a)(2)(ii) offsets losses against other household
        # income only for farming operations. The self-employment income
        # modeled here is non-farm, so each enterprise's loss is floored
        # at zero rather than netted against other members' income.
        regular = person("self_employment_income_before_lsr", period)
        sstb = person("sstb_self_employment_income_before_lsr", period)
        return max_(regular, 0) + max_(sstb, 0) + partnership_profit(person, period)
