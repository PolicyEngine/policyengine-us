from policyengine_us.model_api import *


class de_ui_weekly_payable(Variable):
    """Benefit paid for a week under 19 Del. C. § 3313(m): the weekly benefit
    amount less the part of the week's payable wages that exceeds the greater
    of $10 or 50% of the weekly benefit amount, rounded down to the next whole
    dollar. Under § 3302(26) a claimant whose wages reach the weekly benefit
    amount plus that allowance is not unemployed for the week; the formula
    gives zero there too. Section 3302(26) also excludes any full-time week;
    the formula does not test hours because weeks_unemployed counts only
    weeks of unemployment, so the earnings it sees must come from an
    otherwise qualifying week of less than full-time work. Such weeks include
    a week after a layoff from a full-time job in which the claimant
    continues unchanged work at a separate part-time job (Delaware DOL
    employer FAQs), and can include a week after a cut in established
    part-time hours (Annand v. Unemployment Insurance Appeal Board, Del.
    Super. Ct. 2011).
    For example, a $100 weekly benefit amount and $60 in payable part-time
    wages give $100 - ($60 - $50) = $90. 19 DE Admin. Code 1202 § 22.1
    supplies the definition for the partial claim procedure of a worker
    still attached to the employer, and ordinary fluctuations in an
    as-needed schedule do not establish eligibility by themselves (Sheene v.
    Unemployment Insurance Appeal Board, Del. Super. Ct. 2023).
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
        # Annand v. Unemployment Insurance Appeal Board (2011), reduced part-time hours
        "https://courts.delaware.gov/opinions/download.aspx?ID=157380#page=4",
        # Sheene v. Unemployment Insurance Appeal Board (2023), as-needed hours
        "https://courts.delaware.gov/Opinions/Download.aspx?id=348980#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance.partial
        weekly_benefit_amount = person("de_ui_weekly_benefit_amount", period)
        weekly_earnings = max_(person("de_ui_gross_weekly_earnings", period), 0)
        disregard = max_(p.disregard_minimum, p.disregard_rate * weekly_benefit_amount)
        countable_earnings = max_(weekly_earnings - disregard, 0)
        return max_(np.floor(weekly_benefit_amount - countable_earnings), 0)
