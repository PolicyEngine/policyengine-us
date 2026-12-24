from policyengine_us.model_api import *


class ca_tanf_other_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs other unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    # PDF pages 11-12,17,39,48
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
        # Per MPP 44-133.21, the income of an SSI/SSP recipient, who is
        # excluded from the AU (MPP 82-832.1(d)), is not counted.
        person = spm_unit.members
        is_member = person("ca_tanf_is_assistance_unit_member", period)
        # Amounts are stored in single precision. Restore each source to the cent
        # and add in double precision, so that the family's total is right to the
        # cent. Adding in single precision can move a family across a limit.
        income = sum(
            np.round(add(person, period, [source]).astype(np.float64), 2)
            for source in p.other_unearned
        )
        return spm_unit.sum(income * is_member)
