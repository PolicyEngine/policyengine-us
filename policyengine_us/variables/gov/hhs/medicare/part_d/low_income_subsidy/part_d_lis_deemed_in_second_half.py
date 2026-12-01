from policyengine_us.model_api import *
from policyengine_us.tools.general import earliest_input_year
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    full_benefit_medicaid_enrolled,
)


class part_d_lis_deemed_in_second_half(Variable):
    value_type = bool
    entity = Person
    label = "Deemed eligible for Extra Help between July and December"
    documentation = (
        "Deeming in the second half of a year carries into the next year. "
        "Supply the determination if it is known, including deeming from "
        "Medicare Savings Program enrollment. The default uses annual Medicare "
        "and full-benefit Medicaid enrollment and July through December SSI."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.773#p-423.773(c)(2)(ii)",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3010#p-418.3010(b)(11)",
    )

    def formula_2006(person, period, parameters):
        first_input_year = earliest_input_year(person.simulation)
        if first_input_year is None or first_input_year > period.start.year:
            return person.filled_array(False)
        p = parameters(period).gov.hhs.medicare.part_d.low_income_subsidy.eligibility
        state = person.household("state_code_str", period)
        in_jurisdiction = ~np.isin(state, p.ineligible_jurisdictions)
        medicare = person("medicare_enrolled", period) & in_jurisdiction
        if not medicare.any():
            return medicare
        second_half = period.start.offset(6, MONTH).period(MONTH, 6)
        medicaid = full_benefit_medicaid_enrolled(person, period)
        ssi = person("ssi", second_half, options=[ADD]) > 0
        return medicare & (medicaid | ssi)
