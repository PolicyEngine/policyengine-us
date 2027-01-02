from policyengine_us.model_api import *


class ct_pension_annuity_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Connecticut pension and annuity subtraction"
    unit = USD
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_229.htm#sec_12-701",  # Sec. 12-701 (20)(B)(xxi)&(xxii)
        "https://portal.ct.gov/-/media/drs/forms/2024/income/2024-ct-1040-instructions_1224.pdf#page=28",
        # Sec. 18, clauses (xxi) and (xxii), PDF pages 27-28
        "https://www.cga.ct.gov/2026/act/pa/pdf/2026PA-00035-R00HB-05406-PA.pdf#page=27",
        # PDF pages 24-25
        "https://portal.ct.gov/-/media/drs/forms/2026/income/2026-ct-1040-instructions_1226.pdf#page=24",
    )
    definition_period = YEAR
    defined_for = StateCode.CT

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        # The people whose income is in federal adjusted gross income. A filer
        # under 18 can claim a parent, whom the model takes for the head.
        on_return = on_federal_return(person, period)
        agi = tax_unit("adjusted_gross_income", period)

        p = parameters(period).gov.states.ct.tax.income.subtractions.pensions_or_annuity

        # Clauses (xxi) and (xxii) name unmarried individuals, separate,
        # head of household and joint filers but not a surviving spouse,
        # whom Sec. 12-700(a) taxes with joint filers; the joint schedule
        # applies to a surviving spouse.
        is_joint = (filing_status == status.JOINT) | (
            filing_status == status.SURVIVING_SPOUSE
        )

        rate = where(is_joint, p.joint.calc(agi), p.non_joint.calc(agi))

        # Qualifying pension/annuity income (Line 48b)
        pension_income = add(person, period, p.sources)
        # Qualifying non-Roth IRA distributions (Line 48a, statutory phase-in percentage)
        ira_income = add(person, period, p.ira_sources)
        ira_rate = p.ira_rate
        qualifying_retirement_income = (
            pension_income + ira_income * ira_rate
        ) * on_return
        total_qualifying = tax_unit.sum(qualifying_retirement_income)

        return total_qualifying * rate
