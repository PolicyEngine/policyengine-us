from policyengine_us.model_api import *


class nj_veteran_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey veteran exemption"
    documentation = (
        "An explicit is_veteran answer of false rules out this person’s "
        "retired pay as evidence of veteran service for that year. Without "
        "an answer, armed forces retired pay still qualifies. Set "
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
        head = person("is_tax_unit_head", period)

        # N.J.S.A. 54A:3-1(b) gives the taxpayer's spouse separate exemptions
        # for age (item 4) and blindness or disability (item 6), but item 7
        # names only the "taxpayer who is a veteran", so a veteran spouse adds
        # no exemption. The NJ-1040 instructions also allow a veteran spouse
        # on a joint return; the statute governs.
        head_is_veteran = tax_unit.any(veteran & head)

        # A person who draws armed forces retired pay is a veteran too, without
        # the is_veteran entry: the state's list of accepted proof names the "20
        # Year Retirement Letter". Pay from the NOAA and Public Health Service
        # corps isn't from the "Armed Forces of the United States". A couple
        # filing jointly chooses who is listed first, so a retiree on either
        # side of a joint return gives the one exemption.
        retiree = person("armed_forces_retirement_pay", period) > 0
        entered = person("nj_veteran_status_entered", period)
        retiree = retiree & (~entered | veteran)
        spouse = person("is_tax_unit_spouse", period)
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        filer_is_retiree = tax_unit.any(retiree & head) | (
            joint & tax_unit.any(retiree & spouse)
        )
        return (head_is_veteran | filer_is_retiree) * p.amount
