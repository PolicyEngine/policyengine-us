from policyengine_us.model_api import *


class az_ccap_assisted_child(Variable):
    value_type = bool
    entity = Person
    label = "Child selected for Arizona Child Care Assistance"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/46/00803.htm",
        # R6-5-4918(D), PDF pages 36-37.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=36",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.az.hhs.ccap.eligibility
        eligible_child = person("az_ccap_eligible_child", period)
        categorically_eligible = person.spm_unit(
            "az_ccap_categorically_eligible", period
        )
        reimbursement = person("az_ccap_max_reimbursement", period)
        # Assume families choose the largest reimbursements. With equal attendance
        # and a shared daily copay, this choice maximizes the family's payment.
        # Children with equal reimbursements are ranked in input order.
        rank = person.get_rank(
            person.spm_unit, -reimbursement, condition=eligible_child
        )
        return eligible_child & (
            categorically_eligible | (rank < p.max_assisted_children)
        )
