from policyengine_us.model_api import *


class mn_child_and_working_families_credits_ctc_eligible_child(Variable):
    value_type = float
    entity = Person
    label = (
        "Minnesota child and working families credits child tax credit eligible child"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.1",
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.4",
        "https://www.revisor.mn.gov/statutes/cite/290.0671",
        "https://www.law.cornell.edu/uscode/text/26/32#c_3",
        "https://www.revenue.state.mn.us/sites/default/files/2025-01/m1cwfc-23.pdf",
        # Who is a qualifying child for the child tax credit (rows 10-11).
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1dqc-26.pdf#page=3",
    )
    defined_for = StateCode.MN

    def formula(person, period, parameters):
        age = person("age", period)
        # Minn. Stat. 290.0661, subd. 1 defines "qualifying child" by IRC 32(c)
        # but explicitly provides that "section 32(m) of the Internal Revenue
        # Code does not apply" (and 290.0671 does the same for the Working
        # Family Credit). Section 32(m) is the SSN-valid-for-employment
        # requirement, so Minnesota deliberately allows ITIN filers and ITIN
        # children. The M1CWFC instructions confirm this: filers whose spouse or
        # qualifying children lack an SSN "may use an Individual Taxpayer
        # Identification Number (ITIN) to claim these credits." We therefore do
        # not apply meets_eitc_identification_requirements (the 32(m) gate).
        # The IRC 32(c)(3) qualifying child (the IRC 152(c) age and
        # relationship tests, before the identification requirement) is
        # is_eitc_qualifying_child; Minnesota then excludes children who
        # attained age 18.
        p = parameters(period).gov.states.mn.tax.income.credits.cwfc.ctc
        age_eligible = age < p.age_limit
        qualifying_child = person("is_eitc_qualifying_child", period)
        return age_eligible & qualifying_child
