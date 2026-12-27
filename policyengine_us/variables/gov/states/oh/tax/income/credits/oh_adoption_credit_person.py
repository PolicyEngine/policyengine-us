from policyengine_us.model_api import *


class oh_adoption_credit_person(Variable):
    value_type = float
    entity = Person
    label = "Ohio adoption credit for each person"
    unit = USD
    definition_period = YEAR
    reference = (
        # Ohio 2022 Instructions for Filing Original and Amended - Line 18 – Ohio Adoption Credit
        "https://dam.assets.ohio.gov/image/upload/tax.ohio.gov/forms/ohio_individual/individual/2022/it1040-sd100-instruction-booklet.pdf#page=21",
        # The ohio adoption credit has been repealed in the newest revised code, but can still be found in the previous legal code and 2022 tax form
        # Ohio H.B. 45 (134th G.A.) §§ 105.10, 107.10 - Repeal of R.C. 5747.37
        "https://search-prod.lis.state.oh.us/api/v2/general_assembly_134/legislation/hb45/07_EN/pdf/#page=100",
        # Former R.C. 5747.37(B): the expenses the taxpayer and the taxpayer's
        # spouse incurred to legally adopt the child
        "https://codes.ohio.gov/assets/laws/revised-code/authenticated/57/5747/5747.37/9-29-2015/5747.37-9-29-2015.pdf#page=1",
    )
    defined_for = StateCode.OH

    def formula(person, period, parameters):
        eligible_adoption_related_expenses = person(
            "unreimbursed_adoption_expenses", period
        )
        p = parameters(period).gov.states.oh.tax.income.credits.adoption
        child_age_eligible = person("age", period) < p.age_limit
        adopted_this_year = person("adopted_this_year", period)
        age_eligible_adopted_child = child_age_eligible & adopted_this_year
        credit_if_eligible = min_(
            max_(eligible_adoption_related_expenses, p.amount.min),
            p.amount.max,
        )
        return credit_if_eligible * age_eligible_adopted_child
