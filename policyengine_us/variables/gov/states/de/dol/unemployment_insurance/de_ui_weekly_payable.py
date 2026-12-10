from policyengine_us.model_api import *


class de_ui_weekly_payable(Variable):
    """Benefit paid for a week under 19 Del. C. § 3313(m): the weekly benefit
    amount less the part of the week's payable wages that exceeds the greater
    of $10 or 50% of the weekly benefit amount, rounded down to the next whole
    dollar. Under § 3302(26) a claimant whose wages reach the weekly benefit
    amount plus that allowance is not unemployed for the week; the formula
    gives zero there too. Section 3302(26) also excludes any full-time week;
    the formula does not test hours because weeks_unemployed counts only
    weeks of unemployment, so the earnings it sees come from a week of less
    than full-time work.
    """

    value_type = float
    entity = Person
    label = "Delaware UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "de_ui_monetarily_eligible"
    reference = (
        # 19 Del. C. § 3313(m)
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(26)
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        "https://laborfiles.delaware.gov/main/dui/handbook/UI%20Claimant%20Handbook.pdf#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.partial
        weekly_benefit_amount = person("de_ui_weekly_benefit_amount", period)
        weekly_earnings = max_(person("de_ui_gross_weekly_earnings", period), 0)
        disregard = max_(p.disregard_minimum, p.disregard_rate * weekly_benefit_amount)
        countable_earnings = max_(weekly_earnings - disregard, 0)
        return max_(np.floor(weekly_benefit_amount - countable_earnings), 0)
