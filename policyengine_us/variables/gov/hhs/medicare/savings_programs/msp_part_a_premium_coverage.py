from policyengine_us.model_api import *


class msp_part_a_premium_coverage(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Medicare Part A premium amount covered by MSP"
    definition_period = YEAR
    reference = (
        "https://www.medicare.gov/basics/costs/help/medicare-savings-programs",
        "https://www.law.cornell.edu/uscode/text/42/1396d#p_3",
        "https://www.law.cornell.edu/cfr/text/42/406.26",
    )
    documentation = """
    Annual Part A premium amount paid on the enrollee's behalf through
    Qualified Medicare Beneficiary coverage. A QMB month counts whether or not
    Part A was reported, because the state buys the person into premium Part A
    (gross_medicare_part_a_premium_if_enrolled).

    This gates on QMB rather than the broader MSP income/asset test used by
    msp_part_b_premium_coverage because only QMB pays Part A premiums under
    42 U.S.C. 1396d(p)(3)(A)(i); SLMB and QI cover the Part B premium only.

    The QMB gate is cycle-safe for SPM MOOP: is_qmb_eligible composes
    msp_countable_income (SSI methodology), msp_asset_eligible,
    is_medicare_eligible, and is_federal_medicaid_immigration_status_eligible
    directly, without the modeled Medicaid exclusion used in QI eligibility
    that reaches the medically needy Medicaid formula and its
    medical_out_of_pocket_expenses dependency.
    """

    def formula(person, period, parameters):
        coverage = 0
        for month in period.get_subperiods(MONTH):
            premium = person("gross_medicare_part_a_premium_if_enrolled", month)
            qmb_eligible = person("is_qmb_eligible", month)
            coverage = coverage + premium * qmb_eligible
        return coverage
