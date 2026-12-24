from policyengine_us.model_api import *


class de_ui_weekly_payable(Variable):
    documentation = """
    Benefit paid for one week: the weekly benefit amount less the part of the
    week's payable wages above the greater of $10 or 50% of the weekly benefit
    amount, with any fraction of a dollar dropped (19 Del. C. § 3313(m)). For
    example, a $100 weekly benefit amount and $60 of part-time wages give $100
    - ($60 - $50) = $90.

    Under § 3302(26) a claimant whose wages reach the weekly benefit amount
    plus that allowance is not unemployed for the week, and the formula gives
    zero there too. § 3302(26) also leaves out any full-time week. The formula
    does not test hours, because weeks_unemployed counts only weeks of
    unemployment. de_ui says which weeks those are.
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
        # 19 DE Admin. Code 1202 § 22.1, partially unemployed individual
        "https://regulations.delaware.gov/api/AdminCode/title19/1202/d27f654d-b58c-4057-95cc-ff7e8c264e59#page=10",
        # Partial benefits after a full-time layoff with a continuing part-time job
        "https://labor.delaware.gov/divisions/unemployment-insurance/employer-faqs/",
        # Del. Super. Ct., C.A. No. S10A-05-003 (2011), reduced hours
        "https://courts.delaware.gov/opinions/download.aspx?ID=157380#page=4",
        # Del. Super. Ct., C.A. No. N23A-02-001 (2023), as-needed hours
        "https://courts.delaware.gov/Opinions/Download.aspx?id=348980#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.partial
        weekly_benefit_amount = person("de_ui_weekly_benefit_amount", period)
        weekly_earnings = max_(person("de_ui_gross_weekly_earnings", period), 0)
        disregard = max_(p.disregard_minimum, p.disregard_rate * weekly_benefit_amount)
        countable_earnings = max_(weekly_earnings - disregard, 0)
        return max_(np.floor(weekly_benefit_amount - countable_earnings), 0)
