from policyengine_us.model_api import *


class estimated_care_and_support_costs(Variable):
    value_type = float
    entity = Person
    label = "Estimated costs of this person's care and support"
    unit = USD
    documentation = (
        "An estimate, not a reported amount, of what it costs to support this "
        "person for the year. It adds the federal poverty guideline for one "
        "person in their state, for food, lodging, medical care and other "
        "living costs, to their qualified_tuition_expenses, for education. It "
        "adds no scholarships, which IRC 152(f)(5) leaves out of a student's "
        "support. If a full-time student's tuition is entered before "
        "subtracting scholarships, the education part is too high by the "
        "scholarship amount. If a student pays tuition and nobody enters it, "
        "the estimate is too low by the tuition. The IRC 1(g) support tests "
        "for filers and for dependents use the estimate only when "
        "care_and_support_costs is not entered; entering that replaces it. The "
        "qualifying relative support test "
        "(tax_filer_provides_over_half_of_support) uses the estimate only when "
        "the filer's payments are entered without the costs."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/1#g_2_A_ii_II",
        "https://www.law.cornell.edu/uscode/text/26/152#c_1_D",
        "https://www.law.cornell.edu/uscode/text/26/152#f_5",
        # Worksheet 2, Worksheet for Determining Support.
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=16",
    )

    def formula(person, period, parameters):
        first_person = parameters(period).gov.hhs.fpg.first_person
        guideline = first_person[person.household("state_group_str", period)]
        # HHS sets no guideline for Guam, Puerto Rico or the Virgin Islands,
        # where the parameter is zero. Living there still costs something, so
        # the estimate uses the guideline for the contiguous states.
        living_costs = where(guideline > 0, guideline, first_person.CONTIGUOUS_US)
        return living_costs + person("qualified_tuition_expenses", period)
