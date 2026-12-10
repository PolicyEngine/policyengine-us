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
        spouse = person("is_tax_unit_spouse", period)

        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT

        # NJ-1040 line 9: the spouse can also take the exemption, but only on
        # a joint return; it cannot be claimed for dependents.
        head_eligible = tax_unit.any(veteran & head)
        spouse_eligible = tax_unit.any(veteran & spouse) & joint

        return (head_eligible.astype(int) + spouse_eligible.astype(int)) * p.amount
