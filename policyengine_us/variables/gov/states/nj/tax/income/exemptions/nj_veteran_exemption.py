from policyengine_us.model_api import *


class nj_veteran_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey veteran exemption"
    documentation = (
        "A joint return gets one exemption if either filer qualifies. An "
        "is_veteran answer applies only to that person and year. Without an "
        "answer, armed forces retired pay counts for either filer. Veterans "
        "benefits count only for the first filer and only if nobody in the "
        "household has answered. Set is_veteran to false for a veteran's "
        "survivor. No entry says yet whether a discharge was honorable or under "
        "honorable circumstances, so any veteran gets the exemption. Set "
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
        benefits = person("veterans_benefits", period) > 0
        retiree = person("armed_forces_retirement_pay", period) > 0
        retired_pay = retiree & (~entered | veteran)

        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        filer = head | (spouse & tax_unit.project(joint))

        # Restore the head's benefits presumption when another household's
        # answer suppressed it. A dataset's own column has no entry markers.
        unanswered = benefits & ~person.household.any(entered) & entered.any()
        # Age alone can put a grown child or unmarried partner in the spouse
        # role. Benefits alone can be survivor payments.
        marital = person.marital_unit
        couple = marital.any(head) & ~marital("is_couple_inferred_from_ages", period)
        role = person("tax_unit_role_input", period)
        settled = couple | (role == role.possible_values.SPOUSE)
        spouse_veteran = veteran & (entered | ~benefits) & settled
        qualifies = (
            retired_pay | (head & (veteran | unanswered)) | (spouse & spouse_veteran)
        )

        # N.J.S.A. 54A:3-1(b) names the spouse separately in items 4 and 6.
        # Item 7 names only the taxpayer. The couple chooses who files first,
        # so either can qualify the return for its one exemption.
        return tax_unit.any(qualifies & filer) * p.amount
