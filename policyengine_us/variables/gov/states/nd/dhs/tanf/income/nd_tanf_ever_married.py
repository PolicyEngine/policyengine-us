from policyengine_us.model_api import *


class nd_tanf_ever_married(Variable):
    value_type = bool
    entity = Person
    label = "Has ever married, for North Dakota TANF"
    documentation = (
        "Enter this for a divorced person: the model has no input for divorce. "
        "Otherwise a current marriage, a separation, widowhood or a filing "
        "status that needs a marriage shows it. An entry for one person sets everybody without an "
        "entry to false, so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_15_30.htm"

    def formula(person, period, parameters):
        year = period.this_year
        filing_status = person.tax_unit("filing_status", year)
        status = filing_status.possible_values
        filed_as_married = (
            (filing_status == status.JOINT)
            | (filing_status == status.SEPARATE)
            | (filing_status == status.SURVIVING_SPOUSE)
        )
        married = person.tax_unit("tax_unit_married", year) | filed_as_married
        return (
            (person("is_tax_unit_head_or_spouse", year) & married)
            | person("is_separated", year)
            | person("is_surviving_spouse", year)
        )
