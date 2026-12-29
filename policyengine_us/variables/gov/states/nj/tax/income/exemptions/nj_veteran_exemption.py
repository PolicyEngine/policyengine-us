from policyengine_us.model_api import *


class nj_veteran_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey veteran exemption"
    documentation = (
        "Each qualifying taxpayer gets one exemption, including both spouses "
        "on a joint return. Without an is_veteran answer, positive veterans "
        "benefits or armed forces retired pay create a presumption of service. "
        "An explicit no overrides both for that person and year only. Set "
        "military_retirement_pay_is_armed_forces to false for NOAA or Public "
        "Health Service commissioned corps pay, including in datasets without "
        "individual situation entries."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-1(b)(7).
        "https://law.justia.com/codes/new-jersey/title-54a/section-54a-3-1/",
        # P.L.2019, c.146 (amount raised to $6,000 from 2019).
        "https://pub.njleg.gov/bills/2018/PL19/146_.HTM",
        # 2026 NJ-1040 instructions, line 9.
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=8",
        # Documents that prove the exemption.
        "https://www.nj.gov/treasury/taxation/military/vetexemption-documentation.shtml",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.exemptions.veteran

        person = tax_unit.members
        # The statute requires a veteran "honorably discharged or released
        # under honorable circumstances from active duty"; is_veteran (service
        # ending other than dishonorably, 38 U.S.C. 101(2)) proxies for it.
        veteran = person("is_veteran", period)
        entered = person("nj_veteran_status_entered", period)
        # Another person's answer can suppress the benefits-based is_veteran
        # formula. Check the same evidence directly for unanswered entries.
        benefits = person("veterans_benefits", period) > 0
        retiree = person("armed_forces_retirement_pay", period) > 0
        qualifies = veteran | (~entered & (benefits | retiree))

        # Each joint filer is a "taxpayer" under N.J.S.A. 54A:3-1(b)(7),
        # consistent with NJ-1040 line 9, regardless of filing order.
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        filer = head | (spouse & tax_unit.project(joint))
        return tax_unit.sum(qualifies & filer) * p.amount
