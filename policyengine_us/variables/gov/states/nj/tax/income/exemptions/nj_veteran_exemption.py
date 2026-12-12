from policyengine_us.model_api import *


class nj_veteran_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey veteran exemption"
    unit = USD
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-1(b)(7).
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-3-1/",
        # P.L.2019, c.146 (amount raised to $6,000 from 2019).
        "https://pub.njleg.gov/bills/2018/PL19/146_.HTM",
        # 2026 NJ-1040 instructions, line 9.
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=8",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.exemptions.veteran

        person = tax_unit.members
        # The statute requires a veteran "honorably discharged or released
        # under honorable circumstances from active duty"; is_veteran (service
        # ending other than dishonorably, 38 U.S.C. 101(2)) proxies for it.
        veteran = person("is_veteran", period)
        head = person("is_tax_unit_head", period)

        # N.J.S.A. 54A:3-1(b) gives the taxpayer's spouse separate exemptions
        # for age (item 4) and blindness or disability (item 6), but item 7
        # names only the "taxpayer who is a veteran", so a veteran spouse adds
        # no exemption. The NJ-1040 instructions also allow a veteran spouse
        # on a joint return; the statute governs.
        return tax_unit.any(veteran & head) * p.amount
