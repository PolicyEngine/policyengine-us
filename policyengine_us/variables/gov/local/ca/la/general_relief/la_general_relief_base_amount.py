from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.la_general_relief_spouse_case import (
    SCHEDULE_START,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_gross_income import (
    annual_income,
    income_members,
    dollars,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.la_general_relief_net_income import (
    annual_earnings,
    withholding,
    spouse_excess,
)
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.net_income.la_general_relief_net_income_limit import (
    earnings_exemption,
)


class la_general_relief_base_amount(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Los Angeles County General Relief base amount"
    definition_period = MONTH
    defined_for = "la_general_relief_eligible"
    reference = (
        "https://drive.google.com/file/d/1Oc7UuRFxJj-eDwTeox92PtmRVGnG9RjW/view?usp=sharing",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/issuance/aid-payments.html",
        "https://file.lacounty.gov/SDSInter/dpss/1147880_intake-packet-gr-english.pdf#page=7",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.la.general_relief
        spouse_case = spm_unit("la_general_relief_spouse_case", period)
        base_amount = where(spouse_case, p.amount.married, p.amount.single)
        # The base amount phases out for recipients
        net_income = spm_unit("la_general_relief_net_income", period)
        excess_net_income = max_(net_income - p.phase_out.start, 0)
        phase_out_width = p.phase_out.max - p.phase_out.start
        reduction_percent = min_(excess_net_income / phase_out_width, 1)
        recipient = spm_unit("la_general_relief_recipient", period)
        if period.start.date < SCHEDULE_START:
            reduction = recipient * where(
                spouse_case,
                max_(net_income - earnings_exemption(spm_unit, period, parameters), 0),
                base_amount * reduction_percent,
            )
            return max_(base_amount - reduction, 0)
        # GR 44-101 and County Code 2.102.100(A), (I) also apply at intake.
        year = period.this_year
        person = spm_unit.members
        _, responsible = income_members(spm_unit, period)
        assigned, _, _ = withholding(spm_unit, year, annual_earnings(person, year))
        excess = spouse_excess(
            spm_unit,
            period,
            parameters,
            annual_income(person, year, parameters),
            assigned,
            responsible,
        )
        monthly = dollars(spm_unit("la_general_relief_net_income", year)) / 12
        # GR 44-101: an unaided spouse's income above that spouse's own budget
        # comes off in full. A recipient's own income follows the phase-out.
        charge = min_(monthly, excess)
        own_excess = max_(monthly - charge - p.phase_out.start, 0)
        own_percent = min_(own_excess / phase_out_width, 1)
        reduction = where(
            spouse_case,
            max_(monthly - earnings_exemption(spm_unit, period, parameters), 0),
            charge + recipient * base_amount * own_percent,
        )
        return max_(base_amount - reduction, 0)
