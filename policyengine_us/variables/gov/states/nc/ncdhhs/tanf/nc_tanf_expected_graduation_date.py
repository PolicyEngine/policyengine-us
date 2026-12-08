from policyengine_us.model_api import *


class nc_tanf_expected_graduation_date(Variable):
    value_type = date
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "Expected Work First high school graduation date"
    documentation = "Expected date as of the budget month. With no date, school attendance stands in for expected timely graduation."
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1"
