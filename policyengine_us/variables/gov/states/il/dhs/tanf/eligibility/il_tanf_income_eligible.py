from datetime import date

from policyengine_us.model_api import *


class il_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Illinois Temporary Assistance for Needy Families (TANF) due to income"
    definition_period = MONTH
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/08900112sections.html",  # 89 Ill. Adm. Code 112.155
        "https://www.dhs.state.il.us/page.aspx?item=15864",  # PM 10-02-02-c
        # IDHS PM 10-01-02 Minimum Payment (WAG 10-01-02):
        # "A family qualifies for TANF benefits, if nonexempt income is at
        #  least $1 less than the Payment Level for the unit's size."
        # "If nonexempt income is equal to or greater than the Payment Level,
        #  eligibility for cash benefits under the TANF program does not exist."
        "https://www.dhs.state.il.us/page.aspx?item=15820",
        "https://www.dhs.state.il.us/page.aspx?item=15867",
        "https://www.dhs.state.il.us/page.aspx?item=15869",  # PM 10-02-04
        "https://www.dhs.state.il.us/page.aspx?item=19815",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        initial_income = spm_unit(
            "il_tanf_countable_income_for_initial_eligibility", period
        )
        initial_level = spm_unit(
            "il_tanf_payment_level_for_initial_eligibility", period
        )
        grant_income = spm_unit(
            "il_tanf_countable_income_for_grant_calculation", period
        )
        grant_level = spm_unit("il_tanf_payment_level_for_grant_calculation", period)
        # Each test must leave at least the minimum payment.
        minimum_payment = parameters(period).gov.states.il.dhs.tanf.minimum_payment
        passes_initial_test = initial_level - initial_income >= minimum_payment
        passes_grant_test = grant_level - grant_income >= minimum_payment
        if period.start.date >= date(2010, 7, 1):
            # The initial test screens applicants. PM 10-02-04 always allows an
            # active case the 3/4 deduction, so only the grant test applies to it.
            enrolled = spm_unit("is_tanf_enrolled", period)
            passes_initial_test = passes_initial_test | enrolled
        return passes_initial_test & passes_grant_test
